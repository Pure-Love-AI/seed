"""CLI for Pure Love Seed workshop.

Examples:
  python -m workshop run --task "Make the tests in bugfix pass; don't edit tests." --workspace sandbox
  python -m workshop eval --tasks tasks --out runs/suite --model Qwen/Qwen2.5-Coder-3B-Instruct
"""

import argparse
import json
import sys


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m workshop")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run the workshop loop on one task")
    r.add_argument("--task", required=True)
    r.add_argument("--workspace", required=True)
    r.add_argument("--model", default="Qwen/Qwen2.5-Coder-3B-Instruct",
                   help="HF model id (or 'fake' only for plumbing tests)")
    r.add_argument("--max-steps", type=int, default=12)
    r.add_argument("--max-new-tokens", type=int, default=384)
    r.add_argument("--ledger", default="runs/ledger.jsonl")
    r.add_argument("--timeout", type=int, default=90)
    r.add_argument("--quiet", action="store_true")
    r.add_argument("--load-in-4bit", action="store_true",
                   help="load the speaker in 4-bit NF4 via bitsandbytes (CUDA; needed for 7B on 12 GB)")

    e = sub.add_parser("eval", help="evaluate a speaker on a suite of task folders")
    e.add_argument("--tasks", default="tasks")
    e.add_argument("--out", default="runs/suite")
    e.add_argument("--model", default="Qwen/Qwen2.5-Coder-3B-Instruct",
                   help="HF model id")
    e.add_argument("--max-steps", type=int, default=10)
    e.add_argument("--max-new-tokens", type=int, default=300)
    e.add_argument("--timeout", type=int, default=90)
    e.add_argument("--load-in-4bit", action="store_true",
                   help="load the speaker in 4-bit NF4 via bitsandbytes (CUDA; needed for 7B on 12 GB)")

    b = sub.add_parser("baseline", help="one-shot bare-speaker baseline on a suite (no tools)")
    b.add_argument("--tasks", default="tasks_v2")
    b.add_argument("--out", default="runs/baseline_v2")
    b.add_argument("--model", default="Qwen/Qwen2.5-Coder-3B-Instruct")
    b.add_argument("--max-new-tokens", type=int, default=512)
    b.add_argument("--load-in-4bit", action="store_true",
                   help="load the speaker in 4-bit NF4 via bitsandbytes")

    args = p.parse_args(argv)

    if args.cmd == "run":
        from .loop import Workshop
        from .model import TransformersChatModel

        if args.model == "fake":
            from .model import FakeModel
            model = FakeModel([])
        else:
            print(f"[seed] loading speaker: {args.model}", file=sys.stderr)
            model = TransformersChatModel(model_id=args.model,
                                          max_new_tokens=args.max_new_tokens,
                                          load_in_4bit=args.load_in_4bit)
        ws = Workshop(model, args.workspace, max_steps=args.max_steps,
                      ledger_path=args.ledger, timeout=args.timeout,
                      verbose=not args.quiet)
        task = args.task
        if not task or not task.strip():
            print("--task must not be empty", file=sys.stderr)
            return 2
        result = ws.run(task)
        if hasattr(model, "vram_report"):
            print("[seed] vram:", json.dumps(model.vram_report()), file=sys.stderr)
        print(json.dumps({
            "status": result["status"],
            "verified": result["verified"],
            "steps": result["steps"],
            "final": result["final"],
        }, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "eval":
        from .eval import run_suite
        from .model import TransformersChatModel

        print(f"[seed] loading speaker: {args.model}", file=sys.stderr)
        model = TransformersChatModel(model_id=args.model,
                                      max_new_tokens=args.max_new_tokens,
                                      load_in_4bit=args.load_in_4bit)
        summary = run_suite(model, args.tasks, args.out,
                            max_steps=args.max_steps,
                            max_new_tokens=args.max_new_tokens,
                            timeout=args.timeout)
        if hasattr(model, "vram_report"):
            print("[seed] vram:", json.dumps(model.vram_report()), file=sys.stderr)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "baseline":
        from .baseline import run_baseline
        from .model import TransformersChatModel

        print(f"[seed] loading speaker: {args.model}", file=sys.stderr)
        model = TransformersChatModel(model_id=args.model,
                                      max_new_tokens=args.max_new_tokens,
                                      load_in_4bit=args.load_in_4bit)
        summary = run_baseline(model, args.tasks, args.out,
                               max_new_tokens=args.max_new_tokens)
        if hasattr(model, "vram_report"):
            print("[seed] vram:", json.dumps(model.vram_report()), file=sys.stderr)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
