import unittest

import parking


class ParkingErrorsTest(unittest.TestCase):
    def test_bad_time_raises(self):
        for when in ("8:00", "0800", "24:00", "08:60", "x", 800, None):
            with self.assertRaises(ValueError):
                parking.calculate_fee(when, "09:00", 0, 100)

    def test_non_negative_integer_options_are_required(self):
        for free in (2.0, True, -1):
            with self.assertRaises(ValueError):
                parking.calculate_fee("08:00", "09:00", free, 100)
        for cents in (2.0, True, -1):
            with self.assertRaises(ValueError):
                parking.calculate_fee("08:00", "09:00", 0, cents)


if __name__ == "__main__":
    unittest.main()
