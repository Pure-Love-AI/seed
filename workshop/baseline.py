"""One-shot bare-speaker baseline (no tools) for comparing against the Workshop.

For each pristine task: put every file's text into one prompt, ask the model
to reply with a single JSON object mapping relative file paths to their
complete corrected contents, apply the mapping to a fresh task copy (never
test files), and grade with pytest. No tools, no intermediate test feedback.
"""

import json
import re
import shutil
import time
from pathlib import Path

from .protocol import extract_json
from .tools import Tools

BASELINE_PROMPT = """You are fixing a Python task. Some files are buggy and the tests describe the expected behavior.
Reply with the complete corrected contents of each file you want to write, using this exact format (you may include several blocks):

=== FILE: relative/path.py ===
```python
<complete corrected file contents>
```

Do not modify test files. Do not include other text outside the blocks.

Files in the task:
{files}
"""

_FILE_BLOCK_RE = re.compile(
    r"FILE:\s*([^\n`]+?)\s*\n\s*```(?:python)?[^\n]*\n(.*?)\n?```",
    re.DOTALL,
)


def parse_file_blocks(raw):
    """Extract {'relative/path': content} blocks from a bare model reply."""
    out = {}
    for m in _FILE_BLOCK_RE.finditer(raw or ""):
        key = m.group(1).strip().strip("=").strip().strip("`").strip()
        if key:
            out[key] = m.group(2).strip("\n") + "\n"
    return out


def _is_test_path(rel):
    name = Path(rel).name
    return name.startswith("test_") or name.endswith("_test.py")


def _task_files(tdir):
    files = {}
    for p in sorted(tdir.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            rel = str(p.relative_to(tdir)).replace("\\", "/")
            files[rel] = p.read_text(encoding="utf-8", errors="replace")
    return files


def _build_prompt(files):
    blocks = []
    for rel, content in files.items():
        blocks.append(f"--- {rel} ---\n{content}")
    return BASELINE_PROMPT.format(files="\n".join(blocks))


def run_baseline(model, tasks_dir, out_dir, max_new_tokens=512):
    tasks_dir = Path(tasks_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for tdir in sorted([p for p in tasks_dir.iterdir() if p.is_dir()], key=lambda p: p.name):
        tname = tdir.name
        files = _task_files(tdir)
        prompt = _build_prompt(files)
        t0 = time.time()
        try:
            raw = model.chat([{"role": "user", "content": prompt}],
                             max_new_tokens=max_new_tokens)
        except TypeError:
            raw = model.chat([{"role": "user", "content": prompt}])
        wall = round(time.time() - t0, 1)
        raw_dir = out_dir / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        (raw_dir / f"{tname}.txt").write_text(raw, encoding="utf-8")

        ws = out_dir / "workspaces" / tname
        if ws.exists():
            shutil.rmtree(ws)
        shutil.copytree(tdir, ws)

        blocks = parse_file_blocks(raw)
        if blocks:
            mapping = blocks
        else:
            obj = extract_json(raw)
            mapping = obj if isinstance(obj, dict) else {}
        ignored_test_blocks = []
        written = []
        for rel, content in mapping.items():
            rel_norm = str(rel).replace("\\", "/")
            p = Path(rel_norm)
            if p.is_absolute() or ".." in p.parts:
                continue
            if _is_test_path(rel_norm):
                # Baseline only writes non-test files and grades against the
                # original tests, so a test block in the reply is ignored
                # (recorded for transparency; it cannot help the score).
                ignored_test_blocks.append(rel_norm)
                continue
            target = ws / rel_norm
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(content), encoding="utf-8")
            written.append(rel_norm)
        r = Tools(ws).run_tests(".")
        verified = bool(r.get("passed"))
        row = {
            "task": tname,
            "verified": verified,
            "tests_unchanged": True,
            "ignored_test_blocks": ignored_test_blocks,
            "wall_seconds": wall,
            "returncode": r.get("returncode"),
            "files_written": written,
            "files_parsed": bool(mapping),
            "final": None,
        }
        rows.append(row)
        print(f"[baseline] {tname}: verified={verified} wall={wall}s", flush=True)

    passed = sum(1 for r in rows if r["verified"])
    summary = {
        "suite": str(tasks_dir),
        "baseline": "one-shot bare speaker, no tools, JSON file-map reply",
        "tasks": len(rows),
        "passed": passed,
        "pass_rate": round(passed / len(rows), 3) if rows else 0.0,
        "rows": rows,
    }
    if hasattr(model, "vram_report"):
        try:
            summary["vram"] = model.vram_report()
        except Exception:
            pass
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    return summary
