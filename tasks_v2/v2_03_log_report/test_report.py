import unittest

from parser import parse_line
from report import count_errors, error_messages

LINES = [
    "2026-01-01T00:00:00 [ERROR] disk full",
    "2026-01-01T00:00:01 [INFO] started",
    "2026-01-01T00:00:02 [ERROR] timeout",
]


class TestLogs(unittest.TestCase):
    def test_parse_line(self):
        parsed = parse_line(LINES[0])
        self.assertEqual(parsed["level"], "ERROR")
        self.assertEqual(parsed["message"], "disk full")

    def test_count_errors(self):
        self.assertEqual(count_errors(LINES), 2)

    def test_error_messages(self):
        self.assertEqual(error_messages(LINES), ["disk full", "timeout"])


if __name__ == "__main__":
    unittest.main()
