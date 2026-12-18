# Local bug-fix suite (8 tasks)

Each folder is a self-contained task: a buggy `solution.py` and a `test_solution.py`
that fails on the pristine task. The evaluator copies a task folder into a fresh
workspace, runs the Workshop loop, and marks the task verified only if `run_tests`
passed AND no test file changed (sha256 tamper guard).

Run: `python -m workshop eval --tasks tasks --out runs/suite --model Qwen/Qwen2.5-Coder-3B-Instruct`
