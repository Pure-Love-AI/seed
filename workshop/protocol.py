"""One-JSON-object-per-turn protocol between the small speaker and the workshop.

The model must emit a single JSON object each turn:

  tool call:  {"thought": "...", "tool": "read_file", "args": {"path": "..."}}
  final:      {"thought": "...", "final": "..."}

Small models are messy, so extraction is tolerant: markdown fences, leading
prose, or trailing text are ignored when a valid JSON object can be found.
"""

import json


def extract_json(text):
    """Return the first JSON object (dict) found in text, or None."""
    if not isinstance(text, str):
        return None
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch == "{":
            try:
                obj, _ = decoder.raw_decode(text[i:])
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                return obj
    return None


def parse_action(text):
    """Parse a model reply into an action dict.

    Returns one of:
      {"kind": "tool", "tool": str, "args": dict, "thought": str, "raw": str}
      {"kind": "final", "final": str, "thought": str, "raw": str}
      {"kind": "invalid", "error": str, "raw": str}
    """
    raw = text if isinstance(text, str) else str(text)
    obj = extract_json(raw)
    if obj is None:
        return {"kind": "invalid", "error": "no JSON object found in reply",
                "raw": raw[:500]}
    thought = obj.get("thought", "")
    thought = thought if isinstance(thought, str) else str(thought)
    if "final" in obj:
        return {"kind": "final", "final": str(obj["final"]),
                "thought": thought, "raw": raw}
    if "tool" in obj:
        args = obj.get("args", {})
        if args is None:
            args = {}
        if not isinstance(args, dict):
            return {"kind": "invalid", "error": "'args' must be a JSON object",
                    "raw": raw[:500]}
        return {"kind": "tool", "tool": str(obj["tool"]), "args": args,
                "thought": thought, "raw": raw}
    return {"kind": "invalid", "error": "expected a 'tool' or 'final' key",
            "raw": raw[:500]}
