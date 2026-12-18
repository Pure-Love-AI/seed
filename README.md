# Pure Love Seed

> A small mind with a big workshop. First workshop: **code**.

Built by **Suat** ([@Suat-B](https://github.com/Suat-B)), **Murinchack**, and **DeepSeek V4.1 Flash** at Pure Love AI.

Pure Love Seed is a local seed for a coding-focused small-mind assistant on a single **RTX 3060 12 GB**.
Not another chemistry project — ChemLean stays the chemistry verifier; Seed is the speaker + workshop architecture:

- a **small local LLM** as the speaker/router (cached `Qwen2.5-1.5B-Instruct` for smoke; `Qwen2.5-Coder-3B-Instruct` recommended),
- a strict **one-JSON-object-per-turn** tool protocol,
- a **Code Workshop** (sandboxed list/read/write/search/run_python/run_tests),
- **pytest as the gate**: a final answer is marked `verified: true` only when a passing `run_tests` receipt exists,
- a JSONL **ledger** of every thought, tool call, result, and verdict.

Full design + hardware budget + roadmap: [`docs/BLUEPRINT.md`](docs/BLUEPRINT.md). Agent quickstart: [`llms.txt`](llms.txt).

## Quickstart

```powershell
python -m pytest -q tests/                                  # 10+ fast tests (no GPU needed)
Copy-Item -Recurse sandbox runs\demo_new                    # fresh demo sandbox copy
python -m workshop run --task "Make the tests in bugfix pass. Do not edit the tests; fix the code and run the tests before your final answer." --workspace runs\demo_new --model Qwen/Qwen2.5-1.5B-Instruct --max-steps 10 --max-new-tokens 384 --ledger runs\demo_new_ledger.jsonl
```

Model default: `Qwen/Qwen2.5-Coder-3B-Instruct` (bf16, ~6 GB VRAM on the RTX 3060).
Local picks: `Qwen/Qwen2.5-Coder-3B-Instruct` (best shown), `Qwen/Qwen2.5-1.5B-Instruct` (small/fast smoke) — see blueprint §3.

### 7B in 4-bit on the RTX 3060 (12 GB)

```powershell
python -m pip install bitsandbytes
python -m workshop eval --tasks tasks --out runs\suite_7b_q4 --model Qwen/Qwen2.5-Coder-7B-Instruct --load-in-4bit --max-steps 10 --max-new-tokens 300
```

`--load-in-4bit` uses bitsandbytes NF4 (double quant, bf16 compute) with `device_map="auto"`; the `vram_report` in summaries includes `"quantization": "4bit-nf4"`.

## Layout

| Path | What |
|---|---|
| `workshop/protocol.py` | Tolerant one-JSON-object action parser (`tool` / `final` / `invalid`) |
| `workshop/tools.py` | Sandboxed Code Workshop tools; `run_tests` is the gate (exit 5 hint included) |
| `workshop/model.py` | `TransformersChatModel` (CUDA speaker) + `FakeModel` (scripted tests) |
| `workshop/loop.py` | Propose → act → observe → verify loop; receipts ledger; `verified` requires a passing test run |
| `workshop/__main__.py` | `python -m workshop run ...` CLI |
| `sandbox/bugfix/` | Demo bug-fix task (buggy `calculator.py` + `test_calculator.py`) |
| `tests/test_seed.py` | Protocol, tools, sandbox confinement, scripted end-to-end loop, gate honesty tests |
| `docs/BLUEPRINT.md` | Architecture, RTX 3060 budget, model table, phases P0–P4 |

## Status (honest)

- **P0 harness:** done — 17 unit tests pass; scripted FakeModel solves the demo bug-fix end-to-end, `verified: true`, receipts recorded; sha256 tamper guard over test files (editing tests can never verify).
- **Real local model smoke:** `Qwen2.5-1.5B-Instruct` on the RTX 3060 (2.95 GB allocated, 3.57 GB reserved of 12 GB).
  - Run 1: **failed honestly** (`verified: false`, 8 steps, tests untouched) — passed a code file to `run_tests` (exit 5), then wandered.
  - Fix: clearer "read the test file first / target is the test folder" prompt + exit-5/4 hints in `run_tests`.
  - Run 2: **verified success** (`verified: true`, 9 steps) — wrote a correct `average`, `run_tests` → `3 passed`, test file hash unchanged.
  - Full receipts: [`docs/RUNS.md`](docs/RUNS.md) + `docs/receipts/*.jsonl`.
- **Coding speaker (now default):** `Qwen2.5-Coder-3B-Instruct` — **verified success in 6 steps, 24 s wall**, 6.00 GB VRAM allocated / 6.68 GB reserved; read tests → read code → fix → `3 passed` → final; recovered from one fenced-only reply; test hash unchanged. Ledger: `docs/receipts/coder3b_demo_ledger.jsonl`.
- **Suite benchmark v1 (8 tasks):** `Qwen2.5-Coder-3B-Instruct` (bf16) → **7 / 8 verified (87.5%)**, verified tasks 5 steps each, 13.6–21.6 s wall, 6.00 GB VRAM allocated. `Qwen2.5-Coder-7B-Instruct` (4-bit NF4, bitsandbytes) → **7 / 8 verified** too, but 6–7 steps, 19.8–27.2 s, 5.31 GB allocated — same score, slower, so **3B stays the default**. All 8 tests unchanged in both runs. `t05_word_count` failed in both: its test method name was ambiguous (both models read it as "count unique words"), a benchmark flaw flagged for suite v2 — suite v1 receipts untouched. Summaries + ledgers: `docs/receipts/suite_qwen_coder_3b/` and `docs/receipts/suite_qwen_coder_7b_4bit/`, narrative in `docs/RUNS.md`.
- **Honest baseline (bare 3B, one-shot, no tools):** given the buggy code + tests in the prompt, the bare 3B scored **7/8 too** (same `t05_word_count` failure — it output `len(set(text.split()))`). So on this easy suite the Workshop has **not raised pass rate yet**; it matches the bare model while adding autonomy (finds/reads/edits/runs tests herself), sandboxing, automated receipts, and the tamper guard. Uplift must be measured on suite v2 (harder/multi-file). Receipts: `docs/receipts/baseline_3b/`, comparison in `docs/RUNS.md`.
- **Suite v2 (6 harder tasks, `tasks_v2/`)** — clearer t05 name (`v2_01`), multi-file and edge-case bugs: **Workshop 3B = 5/6 (83.3%)** vs **bare one-shot 3B = 3/6 (50.0%)** — first measured pass-rate uplift (+2 tasks) with identical weights; small n. `v2_03_log_report` is the one Workshop failure (10 steps, 144.6 s; never removed `.lower()`). And the t05 diagnosis is confirmed: same bug with the clear test name now passes both bare and Workshop. Receipts: `docs/receipts/suite_v2_3b/` and `docs/receipts/baseline_v2_3b/`; narrative in `docs/RUNS.md`.
- **Published suite v1 + traces:** https://huggingface.co/datasets/suatb/pure-love-seed-suite — tasks, per-task ledgers, final traces, `summary.json`, `suite.jsonl`, both 3B and 7B-4bit runs, baseline, and suite v2 (`v2/`).
- Next: 7B-Q4 on suite v2 (optional); suite v3 (longer multi-file, held-out tests); memory over receipts; LoRA on verified traces as a separate experiment.
- No ASI claims. The benchmark and receipts are the story.

## License

MIT — see `LICENSE`. Cite: Pure Love AI (Suat, Murinchack, DeepSeek V4.1 Flash), 2026.
