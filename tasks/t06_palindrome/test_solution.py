import unittest

from solution import is_palindrome


class TestPalindrome(unittest.TestCase):
    def test_capitalized(self):
        self.assertTrue(is_palindrome("Racecar"))

    def test_phrase(self):
        self.assertTrue(is_palindrome("Never odd or even"))

    def test_not_palindrome(self):
        self.assertFalse(is_palindrome("hello"))

    def test_punctuation(self):
        self.assertTrue(is_palindrome("A man, a plan, a canal: Panama"))

    def test_empty(self):
        self.assertTrue(is_palindrome(""))


if __name__ == "__main__":
    unittest.main()
