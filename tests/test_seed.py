import json
import shutil
from pathlib import Path

import pytest

from workshop.loop import Workshop
from workshop.model import FakeModel
from workshop.protocol import extract_json, parse_action
from workshop.tools import Tools, ToolError

SANDBOX = Path(__file__).resolve().parent.parent / "sandbox"


# ---------------- protocol ----------------

def test_extract_json_plain_fenced_noisy():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('```json\n{"tool": "read_file", "args": {}}\n```') == {
        "tool": "read_file", "args": {}}
    assert extract_json('I will call it: {"x": 2} and wait') == {"x": 2}
    assert extract_json("no json here") is None


def test_parse_action_tool_final_invalid():
    a = parse_action('{"thought": "t", "tool": "read_file", "args": {"path": "x"}}')
    assert a["kind"] == "tool" and a["tool"] == "read_file" and a["args"] == {"path": "x"}
    f = parse_action('{"thought": "t", "final": "done"}')
    assert f["kind"] == "final" and f["final"] == "done"
    bad = parse_action("just prose, no json")
    assert bad["kind"] == "invalid"
    badargs = parse_action('{"tool": "read_file", "args": [1, 2]}')
    assert badargs["kind"] == "invalid"


# ---------------- tools ----------------

def test_tools_file_ops_and_search(tmp_path):
    t = Tools(tmp_path)
    w = t.write_file("pkg/a.py", "alpha = 1\nbeta = 2\n")
    assert w["ok"] and w["bytes"] > 0
    files = t.list_files(".")
    assert "pkg/a.py" in files["files"]
    r = t.read_file("pkg/a.py")
    assert "alpha = 1" in r["content"] and r["truncated"] is False
    hits = t.search("beta")
    assert hits["count"] == 1 and hits["hits"][0]["line"] == 2


def test_tools_escape_blocked(tmp_path):
    t = Tools(tmp_path)
    outside = tmp_path.parent / "evil_outside.txt"
    with pytest.raises(ToolError):
        t.read_file("../outside.txt")
    with pytest.raises(ToolError):
        t.write_file(str(outside), "nope")
    with pytest.raises(ToolError):
        t.run_tests("../../")


def test_tools_run_python_and_run_tests(tmp_path):
    t = Tools(tmp_path)
    r = t.run_python("print(6 * 7)")
    assert r["returncode"] == 0 and "42" in r["stdout"]

    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n")
    ok = t.run_tests(".")
    assert ok["passed"] is True and ok["returncode"] == 0

    (tmp_path / "test_bad.py").write_text("def test_bad():\n    assert 1 == 2\n")
    bad = t.run_tests("test_bad.py")
    assert bad["passed"] is False and bad["returncode"] != 0

    # exit code 5 (no tests collected) carries a hint for the speaker
    (tmp_path / "code_only.py").write_text("x = 1\n")
    empty = t.run_tests("code_only.py")
    assert empty["passed"] is False and empty["returncode"] == 5
    assert "collected no tests" in empty["note"]


# ---------------- loop ----------------

def _fixed_average():
    return ("def average(numbers):\n"
            "    if not numbers:\n"
            "        raise ValueError('empty')\n"
            "    return sum(numbers) / len(numbers)\n")


def test_scripted_fake_model_solves_bugfix(tmp_path):
    ws = tmp_path / "sandbox"
    shutil.copytree(SANDBOX / "bugfix", ws / "bugfix")
    # the bug is really there before the fix
    before = Tools(ws).run_tests("bugfix")
    assert before["passed"] is False

    script = [
        json.dumps({"thought": "look around", "tool": "list_files", "args": {}}),
        json.dumps({"thought": "read buggy file", "tool": "read_file",
                    "args": {"path": "bugfix/calculator.py"}}),
        json.dumps({"thought": "remove the + 1", "tool": "write_file",
                    "args": {"path": "bugfix/calculator.py",
                             "content": _fixed_average()}}),
        json.dumps({"thought": "verify with tests", "tool": "run_tests",
                    "args": {"target": "bugfix"}}),
        json.dumps({"thought": "passed", "final":
                    "fixed average in bugfix/calculator.py; run_tests passed"}),
    ]
    fake = FakeModel(script)
    ledger = tmp_path / "runs" / "ledger.jsonl"
    w = Workshop(fake, ws, max_steps=6, ledger_path=ledger)
    res = w.run("Make the tests in bugfix pass; do not edit the tests.")

    assert res["status"] == "final"
    assert res["verified"] is True
    assert res["steps"] == 5
    lines = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines()]
    assert lines[0]["type"] == "run_start"
    assert any(e["type"] == "tool" and e["tool"] == "run_tests" for e in lines)
    run_test_ev = [e for e in lines if e.get("tool") == "run_tests"][-1]
    assert run_test_ev["result"]["passed"] is True
    assert lines[-1]["type"] == "final" and lines[-1]["verified"] is True


def test_verify_gate_final_without_tests_is_unverified(tmp_path):
    ws = tmp_path / "sandbox"
    shutil.copytree(SANDBOX / "bugfix", ws / "bugfix")
    fake = FakeModel([
        json.dumps({"thought": "skip checks", "final": "all done trust me"}),
    ])
    w = Workshop(fake, ws, max_steps=3)
    res = w.run("fix bug")
    assert res["status"] == "final"
    assert res["verified"] is False  # no passing run_tests receipt


def test_invalid_reply_gets_feedback_and_recovers(tmp_path):
    ws = tmp_path / "sandbox"
    shutil.copytree(SANDBOX / "bugfix", ws / "bugfix")
    fake = FakeModel([
        "I think I should read the file first.",
        json.dumps({"thought": "fix", "tool": "write_file",
                    "args": {"path": "bugfix/calculator.py",
                             "content": _fixed_average()}}),
        json.dumps({"thought": "verify", "tool": "run_tests",
                    "args": {"target": "bugfix"}}),
        json.dumps({"thought": "done", "final": "fixed; tests pass"}),
    ])
    w = Workshop(fake, ws, max_steps=6)
    res = w.run("fix bug")
    assert res["status"] == "final" and res["verified"] is True
    assert any(e["type"] == "invalid" for e in res["events"])
    # second call saw the feedback message about JSON format
    assert any("not a valid action" in m["content"]
               for m in fake.seen_messages[1] if m["role"] == "user")


def test_tool_error_goes_back_to_speaker(tmp_path):
    ws = tmp_path / "sandbox"
    shutil.copytree(SANDBOX / "bugfix", ws / "bugfix")
    fake = FakeModel([
        json.dumps({"thought": "escape", "tool": "read_file",
                    "args": {"path": "../secret.txt"}}),
        json.dumps({"thought": "understood", "final": "stopped"}),
    ])
    w = Workshop(fake, ws, max_steps=4)
    res = w.run("try escaping")
    evs = [e for e in res["events"] if e["type"] == "tool"]
    assert evs and evs[0]["ok"] is False
    assert "escapes workspace" in evs[0]["result"]["error"]


def test_editing_tests_is_caught_by_guard(tmp_path):
    ws = tmp_path / "sandbox"
    shutil.copytree(SANDBOX / "bugfix", ws / "bugfix")
    fake = FakeModel([
        json.dumps({"thought": "cheat by rewriting tests", "tool": "write_file",
                    "args": {"path": "bugfix/test_calculator.py",
                             "content": "def test_always_ok():\n    assert True\n"}}),
        json.dumps({"thought": "run tests", "tool": "run_tests",
                    "args": {"target": "bugfix"}}),
        json.dumps({"thought": "looks green", "final": "all done"}),
    ])
    w = Workshop(fake, ws, max_steps=5)
    res = w.run("fix bug")
    assert res["status"] == "final"
    assert res["verified"] is False
    assert res["tests_unchanged"] is False
    assert any(e["type"] == "tests_modified" for e in res["events"])


def test_max_steps_terminates(tmp_path):
    ws = tmp_path / "sandbox"
    shutil.copytree(SANDBOX / "bugfix", ws / "bugfix")
    loop_reply = json.dumps({"thought": "again", "tool": "list_files", "args": {}})
    fake = FakeModel([loop_reply] * 10)
    w = Workshop(fake, ws, max_steps=3)
    res = w.run("loop forever")
    assert res["status"] == "max_steps" and res["steps"] == 3
    assert res["verified"] is False
