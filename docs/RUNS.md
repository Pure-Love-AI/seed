# Real local runs on the RTX 3060 (receipts)

All runs use `python -m workshop run` with `Qwen/Qwen2.5-1.5B-Instruct` loaded in bf16 on
CUDA (`torch 2.6.0+cu124`). Ledger JSONLs are copied under `docs/receipts/`.

Hardware receipt from the model (`vram_report()`):
`{"device": "NVIDIA GeForce RTX 3060", "cuda": true, "vram_allocated_mb": 2953.4,
"vram_reserved_mb": 3566.0, "vram_total_mb": 12287.4}`

## Run 1 — before prompt/tool-feedback fix (honest failure)

- Ledger: `docs/receipts/real_demo_ledger.jsonl`
- Task: make `bugfix` tests pass, don't edit tests.
- Result: `status: final, verified: false, steps: 8`
- What happened: model called `run_tests {"target": "bugfix/calculator.py"}` — pytest collected
  no tests (exit 5: "no tests ran"); it searched for "tests failed", read `calculator.py` but
  never read `test_calculator.py`, wrote a stray `bugfix/README.md`, then gave up saying tests
  "continue to fail despite my efforts".
- Gate honesty: `verified: false` (no passing `run_tests` receipt).
- Test file hash after run: unchanged (`C2E29B7E…`).

Lesson: for a 1.5B speaker the workshop docs/feedback must be crystal clear:
read the tests first; pass the test folder to `run_tests`; exit code 5 means wrong target.
Fix: reworded system prompt ("read_file BOTH test file and code", "run_tests target is the
FOLDER", step-by-step work order) + `run_tests` now attaches a `note` when pytest returns
exit 5/4.

## Run 2 — after the fix (verified success, same model)

- Ledger: `docs/receipts/real_demo_v2_ledger.jsonl`
- Result: `status: final, verified: true, steps: 9`
- Sequence (from ledger):
  1. `read_file ./tests/bugfix/test_calculator.py` — wrong path, tool returned error (fed back)
  2. `run_tests {"target": "bugfix"}` — exit 1, failing test output (`average([2,4]) == 3`)
  3. invalid prose reply — loop fed back the JSON-format reminder (recovered)
  4. `search` — debugging
  5. invalid prose reply — again recovered
  6. `search` — reviewing `average`
  7. `write_file ./bugfix/calculator.py` — replaced `sum/len + 1` with `total / count`
  8. `run_tests {"target": "bugfix"}` — **exit 0, "3 passed in 0.02s"** (passing receipt)
  9. `final` — `verified: true`, "The code in bugfix/calculator.py has been corrected."
- Fixed file: `average` raises `ValueError` for empty input and returns `sum(numbers) / len(numbers)`.
- Test file hash unchanged (`C2E29B7ED2BC163284C6FBE202B0663FCB8E803092231582D82D3CF910BF72FE`,
  identical to pristine `sandbox/bugfix/test_calculator.py`).

Honest notes:
- It recovered from two invalid (non-JSON) replies because the loop fed the format error back.
- It never successfully read the test file (wrong path), but pytest's failure output in step 2
  gave the expected values; later steps used that. Fine for a 1.5B smoke, a stronger coder model
  and better path hints should do this cleanly.
- `verified: true` is not a claim of elegance — only that a passing test receipt exists in the run.

## Next

- Pull `Qwen/Qwen2.5-Coder-3B-Instruct` (bf16 ≈ 6.2 GB weights; RTX 3060 12 GB) and run the same
  task; compare steps, pass, VRAM, speed.
- Grow the local task suite beyond `sandbox/bugfix` (5–10 small bug tasks) and record pass rates.
