import unittest

import roman


class RomanErrorsTest(unittest.TestCase):
    def test_out_of_range_raises(self):
        for n in (0, -1, 4000):
            with self.assertRaises(ValueError):
                roman.to_roman(n)

    def test_non_int_raises(self):
        for n in (2.0, True):
            with self.assertRaises(ValueError):
                roman.to_roman(n)


if __name__ == "__main__":
    unittest.main()
