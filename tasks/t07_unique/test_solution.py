import unittest

from solution import unique


class TestUnique(unittest.TestCase):
    def test_order_preserved(self):
        self.assertEqual(unique([3, 1, 2, 1, 3]), [3, 1, 2])

    def test_strings(self):
        self.assertEqual(unique(["b", "a", "b", "c"]), ["b", "a", "c"])

    def test_empty(self):
        self.assertEqual(unique([]), [])


if __name__ == "__main__":
    unittest.main()
