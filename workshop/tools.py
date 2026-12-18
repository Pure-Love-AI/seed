"""Code Workshop tools — sandboxed to one workspace directory.

Every tool returns a plain JSON-serialisable dict so the loop can feed the
result straight back to the speaker. `run_tests` is the gate: exit code 0
means passed; anything else is a failure.
"""

import json
import subprocess
import sys
from pathlib import Path

MAX_READ_CHARS = 20000
MAX_OUT_CHARS = 4000
MAX_FILES = 200
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".venv"}


class ToolError(Exception):
    pass


class Tools:
    def __init__(self, workspace, timeout=90):
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.timeout = int(timeout)

    # ----- path confinement -----
    def _resolve(self, rel="."):
        if rel is None:
            rel = "."
        raw = str(rel)
        candidate = Path(raw)
        if candidate.is_absolute():
            p = candidate.resolve()
        else:
            p = (self.workspace / raw).resolve()
        try:
            p.relative_to(self.workspace)
        except ValueError:
            raise ToolError(f"path escapes workspace: {rel!r}")
        return p

    def _rel(self, p):
        return str(p.relative_to(self.workspace)).replace("\\", "/")

    def _skipped(self, p):
        return any(part in SKIP_DIRS for part in p.parts)

    # ----- tools -----
    def list_files(self, subdir="."):
        p = self._resolve(subdir)
        if p.is_file():
            return {"files": [self._rel(p)], "count": 1}
        if not p.exists():
            raise ToolError(f"no such directory: {subdir!r}")
        files = []
        for f in sorted(p.rglob("*")):
            if f.is_file() and not self._skipped(f):
                files.append(self._rel(f))
                if len(files) >= MAX_FILES:
                    break
        return {"files": files, "count": len(files)}

    def read_file(self, path):
        p = self._resolve(path)
        if not p.is_file():
            raise ToolError(f"no such file: {path!r}")
        text = p.read_text(encoding="utf-8", errors="replace")
        truncated = len(text) > MAX_READ_CHARS
        return {"path": self._rel(p), "content": text[:MAX_READ_CHARS],
                "truncated": truncated, "chars": len(text)}

    def write_file(self, path, content=""):
        p = self._resolve(path)
        if p == self.workspace:
            raise ToolError("cannot write the workspace directory itself")
        p.parent.mkdir(parents=True, exist_ok=True)
        text = str(content)
        p.write_text(text, encoding="utf-8")
        return {"ok": True, "path": self._rel(p), "bytes": len(text.encode("utf-8"))}

    def search(self, query, subdir="."):
        q = str(query)
        if not q:
            raise ToolError("empty query")
        p = self._resolve(subdir)
        if not p.exists():
            raise ToolError(f"no such path: {subdir!r}")
        hits = []
        targets = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
        for f in targets:
            if self._skipped(f) or f.stat().st_size > 300_000:
                continue
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for lineno, line in enumerate(text.splitlines(), 1):
                if q.lower() in line.lower():
                    hits.append({"path": self._rel(f), "line": lineno,
                                 "text": line.strip()[:240]})
                    if len(hits) >= 100:
                        return {"query": q, "hits": hits, "count": len(hits),
                                "truncated": True}
        return {"query": q, "hits": hits, "count": len(hits), "truncated": False}

    def run_python(self, code):
        code = str(code)
        try:
            r = subprocess.run([sys.executable, "-c", code],
                               cwd=str(self.workspace), capture_output=True,
                               text=True, timeout=self.timeout)
        except subprocess.TimeoutExpired:
            return {"returncode": -1, "stdout": "", "stderr": "timeout",
                    "timed_out": True}
        return {"returncode": r.returncode,
                "stdout": r.stdout[-MAX_OUT_CHARS:],
                "stderr": r.stderr[-MAX_OUT_CHARS:],
                "timed_out": False}

    def run_tests(self, target=None):
        cmd = [sys.executable, "-m", "pytest", "-q"]
        if target:
            self._resolve(target)  # confinement check
            cmd.append(str(target))
        try:
            r = subprocess.run(cmd, cwd=str(self.workspace), capture_output=True,
                               text=True, timeout=self.timeout)
        except subprocess.TimeoutExpired:
            return {"passed": False, "returncode": -1, "stdout": "",
                    "stderr": "timeout", "timed_out": True}
        out = {"passed": r.returncode == 0, "returncode": r.returncode,
               "stdout": r.stdout[-MAX_OUT_CHARS:],
               "stderr": r.stderr[-MAX_OUT_CHARS:],
               "timed_out": False}
        if r.returncode == 5:
            out["note"] = ("pytest collected no tests — target may be a code file or wrong path; "
                           "pass the folder/test file that contains tests, or omit target to run all tests")
        elif r.returncode == 4:
            out["note"] = "pytest usage error — check the target argument"
        return out

    # ----- dispatch + docs -----
    def dispatch(self, name, args):
        table = {
            "list_files": self.list_files,
            "read_file": self.read_file,
            "write_file": self.write_file,
            "search": self.search,
            "run_python": self.run_python,
            "run_tests": self.run_tests,
        }
        fn = table.get(name)
        if fn is None:
            raise ToolError(f"unknown tool: {name!r} (available: {', '.join(sorted(table))})")
        args = args or {}
        try:
            return fn(**args)
        except TypeError as e:
            raise ToolError(f"bad arguments for {name}: {e}")
        except Exception as e:
            # Wrap unexpected tool errors so the speaker can read and react.
            if isinstance(e, ToolError):
                raise
            raise ToolError(f"{type(e).__name__}: {e}")


TOOL_DOCS = """Available tools (call with {"tool": NAME, "args": {...}}):
- list_files   {"subdir": "."}                         list workspace files
- read_file    {"path": "relative/file.py"}            read a file (20000 char cap)
- write_file   {"path": "relative/file.py", "content": "..."}  write/replace a file
- search       {"query": "text", "subdir": "."}        case-insensitive text search
- run_python   {"code": "print(2+2)"}                  run a short Python snippet
- run_tests    {"target": "bugfix"}                    run pytest on a folder or test file (omit target to run all tests); passed=true only on exit code 0
"""


def result_json(result):
    return json.dumps(result, ensure_ascii=False)
