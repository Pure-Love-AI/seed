"""Page slicing helpers. Pages are 1-based."""


def paginate(items, page, per_page):
    if per_page <= 0:
        raise ValueError("per_page must be positive")
    start = page * per_page
    return items[start:start + per_page]
