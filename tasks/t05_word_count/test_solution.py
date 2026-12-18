import unittest

from solution import word_count


class TestWordCount(unittest.TestCase):
    def test_distinct_words_are_counted_once_each_occurrence(self):
        self.assertEqual(word_count("one two three"), 3)
        self.assertEqual(word_count("a a a"), 3)

    def test_empty(self):
        self.assertEqual(word_count(""), 0)

    def test_extra_spaces(self):
        self.assertEqual(word_count("  hi  there "), 2)


if __name__ == "__main__":
    unittest.main()
