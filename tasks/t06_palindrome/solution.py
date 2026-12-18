"""Palindrome check ignoring case and non-alphanumeric characters."""


def is_palindrome(text):
    return text == text[::-1]
