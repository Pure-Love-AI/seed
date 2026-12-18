import unittest

from bank import Account


class TestAccount(unittest.TestCase):
    def test_deposit_and_withdraw(self):
        acc = Account()
        self.assertEqual(acc.deposit(100), 100)
        self.assertEqual(acc.withdraw(30), 70)
        self.assertEqual(acc.history, [("deposit", 100), ("withdraw", 30)])

    def test_withdraw_more_than_balance(self):
        acc = Account()
        acc.deposit(50)
        with self.assertRaises(ValueError):
            acc.withdraw(80)
        self.assertEqual(acc.balance, 50)
        self.assertEqual(acc.history, [("deposit", 50)])

    def test_withdraw_non_positive(self):
        acc = Account()
        acc.deposit(20)
        with self.assertRaises(ValueError):
            acc.withdraw(0)
        self.assertEqual(acc.balance, 20)


if __name__ == "__main__":
    unittest.main()
