import unittest

from inventory import total_value
from pricing import apply_discount


class TestShop(unittest.TestCase):
    def test_apply_discount(self):
        self.assertAlmostEqual(apply_discount(100, 10), 90.0)
        self.assertAlmostEqual(apply_discount(50, 0), 50.0)

    def test_total_value_no_discount(self):
        self.assertAlmostEqual(total_value([(100, 2), (50, 1)]), 250.0)

    def test_total_value_with_discount(self):
        self.assertAlmostEqual(total_value([(100, 2), (50, 1)], 10), 225.0)


if __name__ == "__main__":
    unittest.main()
