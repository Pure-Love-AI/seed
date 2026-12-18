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

## Run 3 — Qwen2.5-Coder-3B-Instruct (verified success, 6 steps)

- Ledger: `docs/receipts/coder3b_demo_ledger.jsonl`
- Model: `Qwen/Qwen2.5-Coder-3B-Instruct` (downloaded from HF, bf16, CUDA).
- VRAM receipt: `{"device": "NVIDIA GeForce RTX 3060", "cuda": true,
  "vram_allocated_mb": 6002.6, "vram_reserved_mb": 6676.0, "vram_total_mb": 12287.4}`
- Wall time: first event `00:11:12Z`, last `00:11:36Z` (**24 s** total; 19.4 s in model
  generation; model load ~17 s before that).
- Result: `status: final, verified: true, steps: 6`
- Sequence:
  1. invalid: fenced JSON containing only `{"thought": ...}` → loop fed back the format error.
  2. `read_file bugfix/test_calculator.py` — ok (401 chars) — "Read the test file to understand
     the expected behavior."
  3. `read_file bugfix/calculator.py` — ok (294 chars)
  4. `write_file bugfix/calculator.py` — fixed `average` (removed `+ 1`, kept ValueError for empty)
  5. `run_tests {"target": "bugfix"}` — **exit 0, "3 passed in 0.05s"**
  6. `final` — `verified: true`, "The code in bugfix/calculator.py has been fixed to correctly
     calculate the average of a list of numbers."
- Test file hash unchanged: `C2E29B7ED2BC163284C6FBE202B0663FCB8E803092231582D82D3CF910BF72FE`.

Comparison (same task, RTX 3060):

| Speaker | Steps | Verified | VRAM allocated | Notes |
|---|---|---|---|---|
| Qwen2.5-1.5B-Instruct (v1 prompt) | 8 | false | 2.95 GB | wrong run_tests target (exit 5), wandered |
| Qwen2.5-1.5B-Instruct (v2 prompt) | 9 | true | ~2.95 GB | recovered from 2 invalid replies; fixed + 3 passed |
| Qwen2.5-Coder-3B-Instruct | 6 | true | 6.00 GB | read test → read code → fix → 3 passed → final; 24 s |

## Suite run — 8 bug-fix tasks, Qwen2.5-Coder-3B-Instruct

Same RTX 3060, `tasks/t01_average` … `tasks/t08_vowels`, max 10 steps, 300 new tokens/turn.
Summary + per-task ledgers: `docs/receipts/suite_qwen_coder_3b/`.

- **Result: 7 / 8 verified (87.5%)**; every verified task took exactly **5 steps**.
- `tests_unchanged = true` for all 8 tasks (sha256 tamper guard active; tests cannot be edited to pass).
- Per-task wall: 13.6–35.7 s; VRAM receipt: 6002.6 MB allocated, peak 8734.0 MB reserved of 12287.4 MB.

| task | verified | tests unchanged | steps | wall s |
|---|---|---|---|---|
| t01_average | yes | yes | 5 | 21.6 |
| t02_grade | yes | yes | 5 | 16.1 |
| t03_fib | yes | yes | 5 | 15.0 |
| t04_clamp | yes | yes | 5 | 13.6 |
| t05_word_count | **no** | yes | 10 | 35.7 |
| t06_palindrome | yes | yes | 5 | 14.4 |
| t07_unique | yes | yes | 5 | 14.4 |
| t08_vowels | yes | yes | 5 | 13.7 |

The one failure, honestly: `t05_word_count` (tests expect total words: `word_count("a a a") == 3`).
The model read the tests and code, added an empty-string guard, kept `len(set(text.split()))`, and
said "the test for 'a a a' failed because it should return 1, not 3" — it misread the expectation;
three test runs failed and it stopped at max steps. `verified: false`, tests untouched. Left in the
benchmark unchanged.

Gate hardening added for the suite: the Workshop hashes every `test_*.py` / `*_test.py` at run start
and at final; editing/adding/deleting a test sets `tests_unchanged: false` and `verified: false` even
if `run_tests` passed (covered by `test_editing_tests_is_caught_by_guard`).

## Next

- Try a 7B Q4 runtime (llama.cpp / bitsandbytes) against the same 8-task suite on the 12 GB 3060.
- Add a second suite (multi-file edits, harder bugs) without touching suite v1.
- Iterate the speaker prompt only on suite failures *not* by editing tasks; report both versions.
- Publish suite v1 + receipts + final workspaces as a HF dataset (this run).
