"""CLI for Pure Love Seed workshop.

Examples:
  python -m workshop run --task "Make the tests in sandbox/bugfix pass; don't edit tests." --workspace sandbox
  python -m workshop run --task "..." --workspace sandbox --model Qwen/Qwen2.5-1.5B-Instruct --max-steps 10
"""

import argparse
import json
import sys
from pathlib import Path


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m workshop")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run the workshop loop")
    r.add_argument("--task", required=True)
    r.add_argument("--workspace", required=True)
    r.add_argument("--model", default="Qwen/Qwen2.5-Coder-3B-Instruct",
                   help="HF model id (or 'fake' only for plumbing tests)")
    r.add_argument("--max-steps", type=int, default=12)
    r.add_argument("--max-new-tokens", type=int, default=384)
    r.add_argument("--ledger", default="runs/ledger.jsonl")
    r.add_argument("--timeout", type=int, default=90)
    r.add_argument("--quiet", action="store_true")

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
                                          max_new_tokens=args.max_new_tokens)
        ws = Workshop(model, args.workspace, max_steps=args.max_steps,
                      ledger_path=args.ledger, timeout=args.timeout,
                      verbose=not args.quiet)
        result = ws.run(args.task)
        if hasattr(model, "vram_report"):
            print("[seed] vram:", json.dumps(model.vram_report()), file=sys.stderr)
        print(json.dumps({
            "status": result["status"],
            "verified": result["verified"],
            "steps": result["steps"],
            "final": result["final"],
        }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
