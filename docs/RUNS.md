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

## Suite run 2 — Qwen2.5-Coder-7B-Instruct in 4-bit NF4 (bitsandbytes)

Same 8 tasks, same RTX 3060, `--load-in-4bit`: `bitsandbytes 0.51.0` (installed),
`BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=bfloat16)`, `device_map="auto"`.
Summary + ledgers: `docs/receipts/suite_qwen_coder_7b_4bit/`.

- **Result: 7 / 8 verified (87.5%)** — same score as 3B bf16.
- Verified tasks took **6–7 steps** (mostly 6) vs **5** for 3B; verified-task wall **19.8–27.2 s** vs 13.6–21.6 s.
- `tests_unchanged = true` for all 8; VRAM receipt: `quantization: 4bit-nf4`,
  **5310.4 MB allocated / 8900.0 MB peak reserved** of 12287.4 MB.
- Only failure: `t05_word_count` again (10 steps, 41.1 s). The 7B read tests + code, first tried
  `run_tests target="bugfix"` (exit 4; nonexistent path), then rewrote `word_count` with
  `unique_words = set(words); return len(unique_words)` — same unique-vs-total misread as 3B.

| task | verified | tests unchanged | 3B steps/wall | 7B-Q4 steps/wall |
|---|---|---|---|---|
| t01_average | yes | yes | 5 / 21.6 | 6 / 26.9 |
| t02_grade | yes | yes | 5 / 16.1 | 7 / 27.2 |
| t03_fib | yes | yes | 5 / 15.0 | 6 / 21.3 |
| t04_clamp | yes | yes | 5 / 13.6 | 7 / 26.6 |
| t05_word_count | **no** | yes | 10 / 35.7 | 10 / 41.1 |
| t06_palindrome | yes | yes | 5 / 14.4 | 6 / 22.2 |
| t07_unique | yes | yes | 5 / 14.4 | 7 / 24.8 |
| t08_vowels | yes | yes | 5 / 13.7 | 6 / 19.8 |

| summary | 3B bf16 | 7B 4-bit NF4 |
|---|---|---|
| verified | 7/8 (87.5%) | 7/8 (87.5%) |
| steps (verified) | 5 each | 6–7 |
| wall s (verified) | 13.6–21.6 | 19.8–27.2 |
| VRAM allocated / peak reserved | 6002.6 / 8734.0 MB | 5310.4 / 8900.0 MB |

Verdict for this machine: **the 3B bf16 speaker is the better default** — same pass rate, fewer steps,
faster, less peak reserved; 7B-Q4 fits comfortably (5.3 GB allocated) but is not more capable on suite v1.
(A 7B Q4 download is ~15 GB; the 3B bf16 is ~6 GB.)

### Known benchmark flaw exposed by t05 (kept honest, not hidden)

The `t05` test method is named `test_distinct_words_are_counted_once_each_occurrence` — ambiguous,
and both 3B and 7B read it as "count unique words", even though the asserts require total words
(`word_count("a a a") == 3`). That is a benchmark-design flaw on our side, not only a model error.
Suite v1 stays untouched (receipts must keep matching); suite v2 will rename the test clearly
(e.g. `test_counts_every_word_including_repeats`) and add harder/multi-file tasks.

## Baseline — bare 3B speaker, one-shot, no tools (uplift check)

To answer "is the Seed system stronger than the base model?": same model
(`Qwen2.5-Coder-3B-Instruct` bf16), same 8 tasks, but **no workshop tools** — the prompt contains
the full buggy `solution.py` + `test_solution.py` and asks for the corrected code in one
` ```python ` block. Extracted code was written to a fresh task copy and graded with pytest.
Summary + raw replies: `docs/receipts/baseline_3b/`.

- **Bare 3B one-shot: 7 / 8 passed (87.5%)** — identical score to the Workshop run, 7/8.
- Per-task generation wall 1.2–8.5 s; VRAM 6002.6 MB allocated / 6198.0 MB reserved.
- Failure identical: `t05_word_count`; the raw reply is literally
  `return len(set(text.split()))` — same ambiguous-test-name misread.
- Honest conclusion: **on this easy 8-task suite the workshop does not make the model smarter.**
  It matched the base speaker on pass rate (and took more steps/tool calls) while adding:
  autonomy (she finds files, reads, edits, runs tests herself), a sandbox, automated
  verification receipts, and the sha256 tamper guard. A capability uplift, if any, must be shown
  on harder/multi-file tasks (suite v2) where raw one-shot cannot fit or self-correct.

## Suite v2 — 6 harder tasks (clearer names, multi-file, edge cases), 3B bf16

Suite v2 lives in `tasks_v2/` (suite v1 untouched): `v2_01_word_count` (same bug as t05 with the
renamed test `test_counts_every_word_including_repeats`), `v2_02_shop_discount` (multi-file
pricing/inventory), `v2_03_log_report` (parser/report interplay), `v2_04_paginate` (1-based pages +
validation), `v2_05_bank_account` (withdraw validation/history), `v2_06_stats` (empty/even edges).
Receipts: `docs/receipts/suite_v2_3b/` (Workshop) and `docs/receipts/baseline_v2_3b/` (baseline).

| run (same 3B bf16 weights) | verified | pass rate | verified wall | notes |
|---|---|---|---|---|
| **Workshop** (up to 10 steps, tools, pytest gate, tamper guard) | **5 / 6** | **83.3%** | 16.1–47.5 s | failed `v2_03_log_report` (10 steps, 144.6 s) |
| **Bare 3B one-shot** (no tools, files in prompt, file-block reply, original tests) | **3 / 6** | **50.0%** | 6.8–16.8 s | passed v2_01, v2_05, v2_06; failed v2_02/03/04 |

Workshop per-task (all tests unchanged):

| task | verified | steps | wall s |
|---|---|---|---|
| v2_01_word_count | yes | 5 | 21.2 |
| v2_02_shop_discount | yes | 5 | 16.1 |
| v2_03_log_report | **no** | 10 | 144.6 |
| v2_04_paginate | yes | 7 | 24.4 |
| v2_05_bank_account | yes | 9 | 47.5 |
| v2_06_stats | yes | 7 | 31.4 |

VRAM receipt: 6002.6 MB allocated, 10858.0 MB peak reserved of 12287.4 MB (the peak came during a
stalled 91.8 s generation on v2_03).

Honest notes:
- **First measured pass-rate uplift from the Workshop:** +2/6 (50% → 83.3%) over the bare one-shot
  3B with identical weights. Small n (6 tasks) and the baseline is one-shot-only by design — treat
  it as a signal, not a law.
- **t05 diagnosis confirmed:** with the unambiguous test name `test_counts_every_word_including_repeats`,
  bare 3B fixed the exact same `len(set(...))` code and the Workshop passed it. The old method name
  was the culprit.
- Baseline protocol: bare model gets every file in one prompt and replies with `=== FILE: path ===`
  code blocks; only non-test files are applied to a fresh copy; graded on original tests; test blocks
  in its reply are ignored (recorded). It echoed buggy `pricing.py` unchanged on v2_02 and failed
  v2_03/v2_04.
- Workshop's one failure `v2_03_log_report`: model read tests and both files, tried parser/report
  edits, but never removed the `.lower()` mismatch; one generation stalled 91.8 s; max steps 10;
  `verified: false`, tests untouched.

## Next

- 7B-Q4 on suite v2 for comparison (optional; 3B stays the default).
- Suite v3: longer multi-file tasks, held-out tests; keep one fixed split.
- Memory/retrieval over prior receipts; LoRA fine-tune of the speaker on verified traces as a
  separate experiment with the baseline re-measured.
