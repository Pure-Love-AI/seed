import unittest

from solution import fib


class TestFib(unittest.TestCase):
    def test_values(self):
        self.assertEqual(fib(0), 0)
        self.assertEqual(fib(1), 1)
        self.assertEqual(fib(2), 1)
        self.assertEqual(fib(7), 13)


if __name__ == "__main__":
    unittest.main()
