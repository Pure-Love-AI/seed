"""Count whitespace-separated words."""


def word_count(text):
    return len(set(text.split()))
