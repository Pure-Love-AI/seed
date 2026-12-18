import unittest

from solution import letter_grade


class TestGrade(unittest.TestCase):
    def test_grades(self):
        self.assertEqual(letter_grade(95), "A")
        self.assertEqual(letter_grade(85), "B")
        self.assertEqual(letter_grade(75), "C")
        self.assertEqual(letter_grade(65), "D")
        self.assertEqual(letter_grade(50), "F")


if __name__ == "__main__":
    unittest.main()
