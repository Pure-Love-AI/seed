"""Summaries over parsed log lines."""

from parser import parse_line


def count_errors(lines):
    return sum(1 for line in lines if parse_line(line)["level"] == "ERROR")


def error_messages(lines):
    return [parse_line(line)["message"] for line in lines
            if parse_line(line)["level"] == "ERROR"]
