import unittest

from solution import count_vowels


class TestVowels(unittest.TestCase):
    def test_mixed_case(self):
        self.assertEqual(count_vowels("Hello World"), 3)

    def test_uppercase(self):
        self.assertEqual(count_vowels("AEIOU"), 5)

    def test_none(self):
        self.assertEqual(count_vowels("rhythm"), 0)


if __name__ == "__main__":
    unittest.main()
