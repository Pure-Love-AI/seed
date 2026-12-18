"""Evaluate the speaker on a local suite of self-contained bug-fix tasks.

Each task is a folder under tasks/ containing a buggy module and tests
(`test_*.py`). For every task:
  - copy the pristine task folder into a fresh workspace
  - run the Workshop loop on it (same model instance reused across tasks)
  - record verified (passing run_tests receipt AND tests unchanged), steps,
    wall seconds, and write per-task ledger + workspace under out_dir/

Output: summary.json (+ summary.md) with honest per-task results and totals.
"""

import json
import shutil
import time
from pathlib import Path

from .loop import Workshop

SUITE_PROMPT = (
    "Make the tests in the workspace pass. "
    "Read the test file first to see what is expected. "
    "Fix the code in the workspace; do not edit or delete the test files. "
    "Run the tests to verify before you give your final answer."
)


def run_suite(model, tasks_dir, out_dir, *, max_steps=10, max_new_tokens=None,
              timeout=90, prompt=None):
    tasks_dir = Path(tasks_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    task_dirs = sorted([p for p in tasks_dir.iterdir() if p.is_dir()],
                       key=lambda p: p.name)
    rows = []
    chat_kwargs = {}
    if max_new_tokens:
        chat_kwargs["max_new_tokens"] = int(max_new_tokens)

    for tdir in task_dirs:
        tname = tdir.name
        ws = out_dir / "workspaces" / tname
        if ws.exists():
            shutil.rmtree(ws)
        shutil.copytree(tdir, ws)
        ledger = out_dir / "ledgers" / f"{tname}.jsonl"
        if ledger.exists():
            ledger.unlink()
        ledger.parent.mkdir(parents=True, exist_ok=True)

        # per-task generation token cap (wrapper falls back if unsupported)
        runner_model = _ChatWrapper(model, chat_kwargs) if chat_kwargs else model

        ws_obj = Workshop(runner_model, ws, max_steps=max_steps,
                          ledger_path=ledger, timeout=timeout)
        # tell the speaker what files the fresh workspace starts with
        # (like an IDE file tree; avoids guessing hidden path names)
        initial_files = sorted([p.name for p in tdir.iterdir() if p.is_file()])
        task_prompt = (prompt or SUITE_PROMPT)
        if initial_files:
            task_prompt += " Initial workspace files: " + ", ".join(initial_files) + "."
        t0 = time.time()
        res = ws_obj.run(task_prompt)
        wall = round(time.time() - t0, 1)
        row = {
            "task": tname,
            "status": res["status"],
            "verified": bool(res.get("verified")),
            "tests_unchanged": bool(res.get("tests_unchanged", True)),
            "steps": res.get("steps"),
            "wall_seconds": wall,
            "final": res.get("final"),
            "ledger": str(ledger.relative_to(out_dir)).replace("\\", "/"),
        }
        rows.append(row)
        print(f"[eval] {tname}: verified={row['verified']} steps={row['steps']} "
              f"wall={wall}s", flush=True)

    passed = sum(1 for r in rows if r["verified"])
    summary = {
        "suite": str(tasks_dir),
        "tasks": len(rows),
        "passed": passed,
        "pass_rate": round(passed / len(rows), 3) if rows else 0.0,
        "max_steps": max_steps,
        "rows": rows,
    }
    if hasattr(model, "vram_report"):
        try:
            summary["vram"] = model.vram_report()
        except Exception:
            pass
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "summary.md").write_text(render_summary_md(summary), encoding="utf-8")
    return summary


class _ChatWrapper:
    """Pass per-task generation caps only to models that accept them."""

    def __init__(self, model, kwargs):
        self._model = model
        self._kwargs = dict(kwargs)

    def __getattr__(self, name):
        return getattr(self._model, name)

    def chat(self, messages, **kwargs):
        merged = dict(kwargs)
        merged.update(self._kwargs)
        try:
            return self._model.chat(messages, **merged)
        except TypeError:
            return self._model.chat(messages)


def render_summary_md(summary):
    lines = [
        "# Suite results",
        "",
        f"- Tasks: **{summary['tasks']}**",
        f"- Passed (verified): **{summary['passed']} / {summary['tasks']}** "
        f"({summary['pass_rate'] * 100:.0f}%)",
        f"- Max steps: {summary['max_steps']}",
    ]
    if "vram" in summary:
        v = summary["vram"]
        lines.append(f"- VRAM: {v.get('vram_allocated_mb')} MB allocated / "
                     f"{v.get('vram_total_mb')} MB total ({v.get('device')})")
    lines += ["", "| task | verified | tests unchanged | steps | wall s |",
              "|---|---|---|---|---|"]
    for r in summary["rows"]:
        lines.append(f"| {r['task']} | {'yes' if r['verified'] else 'no'} | "
                     f"{'yes' if r['tests_unchanged'] else 'NO'} | {r['steps']} | "
                     f"{r['wall_seconds']} |")
    return "\n".join(lines) + "\n"
