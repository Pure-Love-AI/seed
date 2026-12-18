"""Log line parser. Lines look like: '2026-01-01T00:00:00 [ERROR] disk full'."""


def parse_line(line):
    when, level, message = line.split(" ", 2)
    return {"when": when, "level": level.strip("[]").lower(), "message": message}
