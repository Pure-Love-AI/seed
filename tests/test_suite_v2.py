import json
import shutil
from pathlib import Path

from workshop.baseline import run_baseline
from workshop.model import FakeModel
from workshop.tools import Tools

TASKS_V2 = Path(__file__).resolve().parent.parent / "tasks_v2"


def test_six_v2_tasks_each_fail_pristine(tmp_path):
    task_dirs = sorted([p for p in TASKS_V2.iterdir() if p.is_dir()])
    assert len(task_dirs) == 6
    for d in task_dirs:
        py = list(d.glob("*.py"))
        tests = [p for p in py if p.name.startswith("test_") or p.name.endswith("_test.py")]
        assert tests, f"{d.name} has no test file"
        ws = tmp_path / d.name
        shutil.copytree(d, ws)
        r = Tools(ws).run_tests(".")
        assert r["passed"] is False, f"{d.name} should fail on pristine copy"


def test_baseline_runner_applies_json_map(tmp_path):
    # tiny synthetic task: buggy solution + test
    task = tmp_path / "tasks" / "mini"
    task.mkdir(parents=True)
    (task / "solution.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    (task / "test_solution.py").write_text(
        "from solution import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8")
    fixed = "def add(a, b):\n    return a + b\n"
    fake = FakeModel([json.dumps({"solution.py": fixed})])
    out = tmp_path / "out"
    summary = run_baseline(fake, tmp_path / "tasks", out, max_new_tokens=64)
    assert summary["tasks"] == 1
    assert summary["passed"] == 1
    assert summary["rows"][0]["verified"] is True
    assert (out / "workspaces" / "mini" / "solution.py").read_text(encoding="utf-8") == fixed
    assert (out / "summary.json").is_file()


def test_baseline_file_block_parser():
    from workshop.baseline import parse_file_blocks
    raw = ("=== FILE: pricing.py ===\n```python\nx = 1\n```\n"
           "=== FILE: inventory.py ===\n```python\ny = 2\n```\n")
    blocks = parse_file_blocks(raw)
    assert blocks == {"pricing.py": "x = 1\n", "inventory.py": "y = 2\n"}


def test_baseline_runner_ignores_test_blocks(tmp_path):
    # Baseline never applies test-file blocks; it grades on the original tests.
    task = tmp_path / "tasks" / "mini"
    task.mkdir(parents=True)
    (task / "solution.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    (task / "test_solution.py").write_text(
        "from solution import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8")
    reply = json.dumps({
        "solution.py": "def add(a, b):\n    return a + b\n",
        "test_solution.py": "def test_ok():\n    assert True\n",
    })
    fake = FakeModel([reply])
    summary = run_baseline(fake, tmp_path / "tasks", tmp_path / "out", max_new_tokens=64)
    assert summary["passed"] == 1
    row = summary["rows"][0]
    assert row["files_written"] == ["solution.py"]
    assert row["ignored_test_blocks"] == ["test_solution.py"]
    # original test file untouched in the graded workspace
    assert "assert add(2, 3) == 5" in (
        tmp_path / "out" / "workspaces" / "mini" / "test_solution.py"
    ).read_text(encoding="utf-8")
