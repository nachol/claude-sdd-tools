import unittest

import roman


class RomanValuesTest(unittest.TestCase):
    def test_single_letters(self):
        self.assertEqual(roman.to_roman(1), "I")
        self.assertEqual(roman.to_roman(5), "V")
        self.assertEqual(roman.to_roman(10), "X")
        self.assertEqual(roman.to_roman(50), "L")
        self.assertEqual(roman.to_roman(100), "C")
        self.assertEqual(roman.to_roman(500), "D")
        self.assertEqual(roman.to_roman(1000), "M")

    def test_subtractive_forms(self):
        self.assertEqual(roman.to_roman(4), "IV")
        self.assertEqual(roman.to_roman(9), "IX")
        self.assertEqual(roman.to_roman(40), "XL")
        self.assertEqual(roman.to_roman(90), "XC")
        self.assertEqual(roman.to_roman(400), "CD")
        self.assertEqual(roman.to_roman(900), "CM")

    def test_prompt_examples(self):
        self.assertEqual(roman.to_roman(12), "XII")
        self.assertEqual(roman.to_roman(58), "LVIII")
        self.assertEqual(roman.to_roman(1994), "MCMXCIV")
        self.assertEqual(roman.to_roman(3999), "MMMCMXCIX")


if __name__ == "__main__":
    unittest.main()
