import unittest

import morse


class MorseDecodeTest(unittest.TestCase):
    def test_letters_and_words(self):
        self.assertEqual(morse.from_morse("... --- ..."), "SOS")
        self.assertEqual(morse.from_morse(".- / -..."), "A B")

    def test_digits(self):
        self.assertEqual(morse.from_morse(".---- ..---"), "12")

    def test_extra_whitespace_around_tokens_is_dropped(self):
        self.assertEqual(morse.from_morse(" .- / -... "), "A B")
        self.assertEqual(morse.from_morse(".-  -..."), "AB")

    def test_round_trip(self):
        for text in ("Hello World", "Morse 123", "sos"):
            self.assertEqual(morse.from_morse(morse.to_morse(text)),
                             " ".join(text.upper().split()))

    def test_unknown_token_raises(self):
        with self.assertRaises(ValueError):
            morse.from_morse("..--..")


if __name__ == "__main__":
    unittest.main()
