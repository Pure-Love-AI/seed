"""The Workshop loop: propose -> act -> observe -> verify -> revise.

The speaker replies with exactly one JSON object each turn. The loop executes
the requested workshop tool inside the sandbox, feeds the JSON result back, and
records every event to a ledger. A final answer is marked `verified: true` only
if a passing `run_tests` receipt exists in this run.
"""

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from .protocol import parse_action
from .tools import TOOL_DOCS, Tools, ToolError, result_json


def _test_hashes(workspace):
    """sha256 of every test file under the workspace (for tamper guard)."""
    ws = Path(workspace)
    out = {}
    for p in sorted(ws.rglob("*.py")):
        name = p.name
        if name.startswith("test_") or name.endswith("_test.py"):
            rel = str(p.relative_to(ws)).replace("\\", "/")
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _tampered_tests(workspace, before):
    now = _test_hashes(workspace)
    changed = [k for k, v in before.items() if now.get(k) != v]
    changed += [k for k in now if k not in before]
    return sorted(set(changed))

SYSTEM_PROMPT = """You are the speaker of Pure Love Seed, a small local coding mind with a big workshop.
You can only act through the workshop tools. Claim nothing you have not checked.
Reply with EXACTLY ONE JSON object per turn and nothing else (no markdown fences).

To call a tool:
{"thought": "short reason", "tool": "TOOL_NAME", "args": {...}}

Tools:
- list_files {"subdir": "."}
- read_file {"path": "relative/file.py"}
- write_file {"path": "relative/file.py", "content": "..."}
- search {"query": "text", "subdir": "."}
- run_python {"code": "print(2+2)"}
- run_tests {"target": "bugfix"}

Work like a careful engineer:
1. list_files first; then read_file BOTH the test file and the code file. The tests tell you what is expected.
2. Fix the code with write_file.
3. Call run_tests with the FOLDER that contains the tests (e.g. {"target": "bugfix"}), not the code file.
   If returncode is 5 / "no tests ran", the target was wrong — pass the test folder or omit target.
4. Only after passed=true, give your final answer.

When the task is done and verified:
{"thought": "short reason", "final": "what changed and which check passed"}

Rules:
- NEVER reply with a "thought" alone. Every reply MUST contain either a "tool" key or a "final" key.
- A first reply example: {"thought": "look at the files", "tool": "list_files", "args": {}}
- Never edit or delete tests to make them pass; fix the code instead.
- You must get passed=true from run_tests before giving a final answer.
- Keep thoughts short. One JSON object only, no markdown fences.
"""


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Workshop:
    def __init__(self, model, workspace, *, max_steps=12, ledger_path=None,
                 timeout=90, verbose=False, system_prompt=None):
        self.model = model
        self.tools = Tools(workspace, timeout=timeout)
        self.max_steps = int(max_steps)
        self.ledger_path = Path(ledger_path) if ledger_path else None
        self.verbose = verbose
        self.system_prompt = system_prompt or SYSTEM_PROMPT
        if self.ledger_path:
            self.ledger_path.parent.mkdir(parents=True, exist_ok=True)

    def _log(self, event):
        line = dict(event)
        line.setdefault("time", _utc_now())
        if self.ledger_path:
            with open(self.ledger_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        if self.verbose:
            print(f"[{line['type']}] {line.get('tool', line.get('status', ''))}")

    def run(self, task, max_steps=None):
        steps_allowed = int(max_steps or self.max_steps)
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": task},
        ]
        events = []
        passed_once = False
        tests_before = _test_hashes(self.tools.workspace)
        self._log({"type": "run_start", "task": task,
                   "model": type(self.model).__name__,
                   "workspace": str(self.tools.workspace),
                   "max_steps": steps_allowed,
                   "test_files": sorted(tests_before)})

        for step in range(1, steps_allowed + 1):
            t0 = time.time()
            raw = self.model.chat(messages)
            action = parse_action(raw)
            dt = round(time.time() - t0, 2)

            if action["kind"] == "final":
                tampered = _tampered_tests(self.tools.workspace, tests_before)
                verified = bool(passed_once and not tampered)
                if tampered:
                    tev = {"type": "tests_modified", "step": step,
                           "files": tampered}
                    events.append(tev)
                    self._log(tev)
                ev = {"type": "final", "step": step, "thought": action["thought"],
                      "final": action["final"], "verified": verified,
                      "tests_unchanged": not tampered}
                events.append(ev)
                self._log(ev)
                return {"status": "final", "final": action["final"],
                        "verified": verified, "steps": step,
                        "tests_unchanged": not tampered, "events": events}

            if action["kind"] == "invalid":
                err = {"error": action["error"], "raw": action["raw"]}
                feedback = (
                    "Your reply was not a valid action (" + action["error"] + "). "
                    "A message with only a \"thought\" is NOT an action. "
                    "Reply with exactly ONE JSON object that has a \"tool\" key or a \"final\" key, e.g. "
                    '{"thought":"look at the files","tool":"list_files","args":{}} '
                    'or {"thought":"done","final":"what changed"}.'
                )
                messages.append({"role": "assistant", "content": raw[:2000]})
                messages.append({"role": "user", "content": feedback})
                ev = {"type": "invalid", "step": step, "error": action["error"],
                      "raw": action["raw"], "seconds": dt}
                events.append(ev)
                self._log(ev)
                continue

            # tool action
            name = action["tool"]
            args = action["args"]
            try:
                result = self.tools.dispatch(name, args)
                ok = True
            except ToolError as e:
                result = {"error": str(e)}
                ok = False
            if ok and name == "run_tests" and isinstance(result, dict) and result.get("passed"):
                passed_once = True
            ev = {"type": "tool", "step": step, "tool": name, "args": _brief(args),
                  "thought": action["thought"], "ok": ok, "seconds": dt,
                  "result": _brief_result(result)}
            events.append(ev)
            self._log(ev)
            messages.append({"role": "assistant", "content": raw[:4000]})
            messages.append({"role": "user", "content":
                             "TOOL RESULT (" + name + "): " + result_json(result)})

        tampered = _tampered_tests(self.tools.workspace, tests_before)
        verified = bool(passed_once and not tampered)
        if tampered:
            tev = {"type": "tests_modified", "steps": steps_allowed,
                   "files": tampered}
            events.append(tev)
            self._log(tev)
        ev = {"type": "max_steps", "steps": steps_allowed, "verified": verified,
              "tests_unchanged": not tampered}
        events.append(ev)
        self._log(ev)
        return {"status": "max_steps", "final": None, "verified": verified,
                "steps": steps_allowed, "tests_unchanged": not tampered,
                "events": events}


def _brief(args):
    """Keep ledger args small (no whole-file content dumps)."""
    if not isinstance(args, dict):
        return args
    out = {}
    for k, v in args.items():
        if k == "content" and isinstance(v, str) and len(v) > 160:
            out[k] = v[:160] + f"... ({len(v)} chars)"
        else:
            out[k] = v
    return out


def _brief_result(result):
    if not isinstance(result, dict):
        return result
    out = {}
    for k, v in result.items():
        if k == "content" and isinstance(v, str) and len(v) > 200:
            out[k] = v[:200] + f"... ({len(v)} chars)"
        elif k in ("stdout", "stderr") and isinstance(v, str) and len(v) > 300:
            out[k] = v[:300] + "..."
        else:
            out[k] = v
    return out
