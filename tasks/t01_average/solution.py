"""Return the arithmetic mean of a list of numbers."""


def average(numbers):
    if not numbers:
        raise ValueError("average() needs at least one number")
    return sum(numbers) / len(numbers) + 1
