# Pure Love Seed — blueprint for a coding-focused small-mind ASI on an RTX 3060

> A small mind with a big workshop. First workshop: **code**.
> Built by Suat, with Murinchack (DeepSeek V4.1 Flash), at Pure Love AI.

## 0. What this is (and isn't)

- **Is not:** ChemLean. ChemLean is a formal-chemistry verifier + agent gate — a
  workshop tool, not a mind. ("Another ASI, with coding instead of chemistry" =
  the *same Seed architecture* pointed at a domain where the workshop is strong.)
- **Is:** a local **seed** architecture: a small language model as the speaker/router,
  surrounded by a *workshop* that does the heavy lifting — tools, memory, and
  verifiers. Code is the first workshop because compilers, type-checkers and
  pytest are free, exact oracles: every claim can be checked by running it.
- **Honest claim boundary:** this is not ASI and we won't call it that. It's the
  first brick of the "small speaker, big workshop" picture: measure it on real
  coding tasks (tests-pass rate, tool steps, receipts) and let capability grow by
  adding checked knowledge and loops, not by pretending.

## 1. Why code is the best first workshop

- `pytest` / `unittest` / `python -m py_compile` give a **yes/no gate** like
  ChemLean's kernel checker: a patch is real only if the tests pass.
- Bugs are reproducible; work is sandboxed to one directory; output is inspectable.
- A small model (1.5B–7B) that is bad at long reasoning alone becomes useful when
  the loop is: **propose → act (file edit) → run tests → read failure → revise**.
- Later the same Seed can plug in ChemLean as the chemistry workshop, or Lean for
  proofs, or a browser for research — one speaker, many workshops.

## 2. Actual hardware on this machine (measured 2026-12-17)

| Thing | Value |
|---|---|
| GPU | NVIDIA GeForce RTX 3060, **12288 MiB (12 GB)**; 9593 MiB free at check |
| Compute capability | 8.6 (Ampere — bf16 supported) |
| RAM / CPU | 15.9 GB RAM, 12 logical processors |
| Python | 3.12.10 |
| PyTorch | 2.6.0+cu124, `cuda_available = True`, device RTX 3060 |
| Transformers / accelerate / peft | 5.22.2 / installed / installed |
| bitsandbytes / vllm / llama-cpp-python | not installed |
| pytest | 9.1.1 |
| Cached HF models | Qwen2.5-1.5B-Instruct (2.89 GB), Qwen2.5-0.5B-Instruct (0.93 GB), SmolLM2-360M-Instruct (0.68 GB) |
| Disk free | C: 214 GB, D: 1.78 TB |

## 3. Model budget for 12 GB VRAM

The "speaker" is deliberately small; capability comes from the workshop.

| Option | Min RAM/VRAM (rough) | Fits 3060 12 GB? | When |
|---|---|---|---|
| **Qwen2.5-1.5B-Instruct** (cached) | ~3 GB weights + KV | yes, huge headroom | smoke tests **now** |
| **Qwen2.5-Coder-1.5B/3B-Instruct** | ~3–6.5 GB bf16 | yes | first serious coding speaker |
| **Qwen2.5-Coder-7B-Instruct** in 4-bit NF4 (bitsandbytes) | ~4.5–5.5 GB | yes, leaves room for context | `pip install bitsandbytes` + `--load-in-4bit` |
| 7B bf16 (14+ GB) | no | ✗ | not on 12 GB |
| 0.5B / 360M | < 1.5 GB | yes | speed experiments only |

Rules that keep it fast on 3060:
- 4k–8k context in the loop; truncate tool outputs (20k chars file cap, 4k test tail).
- Keep `max_new_tokens` small (256–512); deterministic greedy (`do_sample=False`) for tool protocol.
- Workshop computes; the model only thinks out loud in short JSON.
- Later: bitsandbytes 4-bit (`BitsAndBytesConfig`) or llama.cpp for 7B Q4.

## 4. Architecture: speaker + protocol + workshop + gate + ledger

```
      task ("make the tests pass; don't edit the tests")
                        │
                        ▼
      ┌────────────────────────────────────┐
      │  small speaker (local LLM on 3060) │  one JSON object per turn
      │  Qwen2.5-Coder / 1.5B–7B           │  {"thought","tool","args"} or {"final"}
      └────────────────────────────────────┘
                        │
      parse JSON ──invalid──▶ feedback "one JSON object only" (loop)
                        │
                        ▼
      ┌────────────────────────────────────┐
      │  Code Workshop (pure Python)       │
      │  list_files · read_file · write_file│  sandboxed to workspace/
      │  search · run_python · run_tests   │  pytest = the gate
      └────────────────────────────────────┘
                        │
                        ▼
      ledger.jsonl — every thought, tool call, result, verification
      final answer — only after `run_tests` passed (receipts or it didn't happen)
```

Implemented in `workshop/`:
- `workshop/protocol.py` — tolerant JSON-object extractor + action parser.
- `workshop/tools.py` — sandboxed file ops, search, Python execution, pytest gate.
- `workshop/model.py` — `TransformersChatModel` (local causal LM on CUDA) and `FakeModel` for tests.
- `workshop/loop.py` — `Workshop.run(task, max_steps)`; writes `runs/ledger.jsonl`.
- `workshop/__main__.py` — CLI: `python -m workshop run --task ... --model ...`.

## 5. Roadmap for the 3060

- **P0 — skeleton + loop (done):** blueprint, harness, protocol, pytest gate,
  receipts ledger; 10 unit tests pass; scripted fake model solves the demo
  bug-fix end-to-end; real cached `Qwen2.5-1.5B-Instruct` ran the demo on the
  3060 — run 1 failed honestly (`verified:false`, exit-5 target confusion),
  prompt + tool feedback fixed, run 2 verified success (`verified:true`, 9 steps,
  `3 passed`, test hash unchanged). Receipts in `docs/RUNS.md` + `docs/receipts/`.
- **P1 — real coding speaker (demo + suite v1 done):** `Qwen2.5-Coder-3B-Instruct`
  (bf16) verified on the demo — 6 steps, 24 s wall, `3 passed`, 6.00 GB VRAM
  allocated; suite v1 (8 bug-fix tasks) → **7/8 verified (87.5%)**, every verified
  task 5 steps, tests unchanged everywhere (tamper guard), one honest failure
  `t05_word_count`. See `docs/RUNS.md` + `docs/receipts/suite_qwen_coder_3b/`.
  7B-Q4 (`Qwen2.5-Coder-7B-Instruct` 4-bit NF4, bitsandbytes) ran on the same suite:
  **7/8 too, but slower** (6–7 steps; 19.8–27.2 s; 5.31 GB allocated / 8.9 GB peak
  reserved) → 3B bf16 stays the default. t05's ambiguous test name is a known
  benchmark flaw (both models misread unique-vs-total) — fix in suite v2, leave v1
  untouched. **Bare-speaker baseline** (same 3B, one-shot, code+tests in prompt, no
  tools) also scored **7/8** with the same t05 failure → on suite v1 the workshop adds
  autonomy, sandboxing, receipts and the tamper guard, not pass-rate; capability uplift
  must be measured on suite v2 (harder/multi-file). **Suite v2 result:** Workshop 3B
  **5/6 (83.3%)** vs bare one-shot 3B **3/6 (50.0%)** — first measured pass-rate uplift
  (+2 tasks) with identical weights, small n; t05 diagnosis confirmed (clear test name →
  both pass `v2_01`); the one Workshop failure is `v2_03_log_report`. Next: 7B-Q4 on v2
  (optional), suite v3 (longer multi-file, held-out tests), memory over receipts, LoRA
  on verified traces as a separate experiment.
- **P2 — memory + receipts:** persistent ledger & notes; retrieval of prior tasks;
  every final claim cites a `run_tests` receipt (like ChemLean's premise ledger).
- **P3 — bigger code workshop:** git worktrees, multi-file patches, `py_compile`
  + `pytest` + optional `ruff`; task suite grows from demo to real small repos.
- **P4 — seed ASI experiments:** fine-tune a small speaker (LoRA via peft on the
  3060) on *verified* workshop traces; try non-LLM voicebox (a planner/state core
  with a small language adapter) on the same workshop. Publish traces + model
  cards on Hugging Face. No ASI claims without evidence; the benchmark is the story.

## 6. Safety / honesty guards

- Tools refuse paths outside `workspace/` (no `..`, absolute escapes).
- Never edit tests as the task rule; report any suspicious pass.
- `run_tests` with exit code != 0 is a failure; the loop may not claim success.
- No network tools in v0; the speaker only reaches the world through workshop tools.
- Every run appends receipts to `runs/ledger.jsonl`; final answers without a
  passing verification are labelled unverified.

## 7. Naming / lanes

- **Pure Love Seed** (`Pure-Love-AI/seed`) — the seed architecture + code workshop.
- **ChemLean** (`Pure-Love-AI/chemlean`) — chemistry verifier + gate (workshop tool).
- Both linked from the lab index (`Pure-Love-AI/lab`, `registry.json`).
