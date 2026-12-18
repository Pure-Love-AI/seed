import unittest

from solution import average


class TestAverage(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(average([2, 4]), 3)

    def test_single(self):
        self.assertEqual(average([5]), 5)

    def test_empty(self):
        with self.assertRaises(ValueError):
            average([])


if __name__ == "__main__":
    unittest.main()
