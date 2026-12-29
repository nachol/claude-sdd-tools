import unittest

import caesar


class CaesarTextTest(unittest.TestCase):
    def test_wraps_and_keeps_case(self):
        self.assertEqual(caesar.caesar("abc", 1), "bcd")
        self.assertEqual(caesar.caesar("Zz", 1), "Aa")

    def test_non_letters_are_copied(self):
        self.assertEqual(caesar.caesar("a b", 1), "b c")
        self.assertEqual(caesar.caesar("a!2", 1), "b!2")

    def test_shift_of_26_changes_nothing(self):
        self.assertEqual(caesar.caesar("abc", 26), "abc")

    def test_negative_shift_goes_backwards(self):
        self.assertEqual(caesar.caesar("a", -1), "z")
        self.assertEqual(caesar.caesar("A", -1), "Z")

    def test_empty_text(self):
        self.assertEqual(caesar.caesar("", 5), "")

    def test_arguments_are_not_changed(self):
        text = "abc"
        self.assertEqual(caesar.caesar(text, 1), "bcd")
        self.assertEqual(text, "abc")


if __name__ == "__main__":
    unittest.main()
