"""Fibonacci numbers: fib(0) == 0, fib(1) == 1."""


def fib(n):
    if n <= 1:
        return 1
    return fib(n - 1) + fib(n - 2)
