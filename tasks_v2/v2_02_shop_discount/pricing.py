"""Pricing helpers for the tiny shop."""


def apply_discount(price, percent):
    """Return price after a percentage discount (e.g. percent=10 -> 10% off)."""
    return price * (1 - percent)
