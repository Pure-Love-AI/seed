import unittest

from calculator import average


class TestCalculator(unittest.TestCase):
    def test_average_simple(self):
        self.assertEqual(average([2, 4]), 3)

    def test_average_single(self):
        self.assertEqual(average([5]), 5)

    def test_average_empty(self):
        with self.assertRaises(ValueError):
            average([])


if __name__ == "__main__":
    unittest.main()
