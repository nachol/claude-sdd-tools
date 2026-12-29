import unittest

import morse


class MorseEncodeTest(unittest.TestCase):
    def test_letters_and_digits(self):
        self.assertEqual(morse.to_morse("SOS"), "... --- ...")
        self.assertEqual(morse.to_morse("123"), ".---- ..--- ...--")

    def test_letters_are_case_insensitive(self):
        self.assertEqual(morse.to_morse("AbC"), ".- -... -.-.")

    def test_words_are_separated_by_slash(self):
        self.assertEqual(morse.to_morse("a b"), ".- / -...")

    def test_runs_of_spaces_collapse(self):
        self.assertEqual(morse.to_morse("a  b"), ".- / -...")

    def test_leading_and_trailing_spaces_are_dropped(self):
        self.assertEqual(morse.to_morse(" a "), ".-")

    def test_empty_text_or_no_letters(self):
        self.assertEqual(morse.to_morse(""), "")
        self.assertEqual(morse.to_morse("   "), "")

    def test_unsupported_character_raises(self):
        with self.assertRaises(ValueError):
            morse.to_morse("a!")


if __name__ == "__main__":
    unittest.main()
