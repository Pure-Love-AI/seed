"""Inventory totals."""

from pricing import apply_discount


def total_value(items, discount_percent=0):
    """Sum price * quantity for (price, quantity) pairs, after discount."""
    return sum(apply_discount(price, discount_percent) * qty for price, qty in items)
