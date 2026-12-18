import json
import shutil
from pathlib import Path

from workshop.eval import run_suite
from workshop.model import FakeModel
from workshop.tools import Tools

TASKS = Path(__file__).resolve().parent.parent / "tasks"


def test_eight_tasks_each_fails_on_pristine_copy(tmp_path):
    task_dirs = sorted([p for p in TASKS.iterdir() if p.is_dir()])
    assert len(task_dirs) == 8
    for d in task_dirs:
        assert (d / "solution.py").is_file(), d
        assert (d / "test_solution.py").is_file(), d
        ws = tmp_path / d.name
        shutil.copytree(d, ws)
        r = Tools(ws).run_tests(".")
        assert r["passed"] is False, f"{d.name} should fail on pristine copy"
        assert r["returncode"] != 0, d.name


def test_eval_runner_with_fake_model(tmp_path):
    # FakeModel returns a final immediately; no task should pass
    fake = FakeModel([json.dumps({"thought": "stop", "final": "nothing"})] * 8)
    out = tmp_path / "suite_out"
    summary = run_suite(fake, TASKS, out, max_steps=2)
    assert summary["tasks"] == 8
    assert summary["passed"] == 0
    assert summary["pass_rate"] == 0.0
    assert (out / "summary.json").is_file()
    assert (out / "summary.md").is_file()
    data = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert len(data["rows"]) == 8
    assert all(r["verified"] is False for r in data["rows"])
