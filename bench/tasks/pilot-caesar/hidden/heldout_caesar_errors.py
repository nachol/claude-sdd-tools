import unittest

import caesar


class CaesarErrorsTest(unittest.TestCase):
    def test_non_string_text_raises(self):
        for text in (123, None, ["abc"]):
            with self.assertRaises(ValueError):
                caesar.caesar(text, 1)

    def test_non_int_shift_raises(self):
        for shift in (2.0, True):
            with self.assertRaises(ValueError):
                caesar.caesar("abc", shift)


if __name__ == "__main__":
    unittest.main()
