import unittest

import parking


class ParkingFeeTest(unittest.TestCase):
    def test_prompt_examples(self):
        self.assertEqual(parking.calculate_fee("08:00", "09:30", 15, 200), 400)
        self.assertEqual(parking.calculate_fee("23:30", "00:30", 0, 100), 100)
        self.assertEqual(parking.calculate_fee("08:00", "08:00", 0, 100), 2400)

    def test_free_minutes_are_not_billed(self):
        self.assertEqual(parking.calculate_fee("08:00", "08:15", 15, 100), 0)
        self.assertEqual(parking.calculate_fee("08:00", "08:30", 15, 100), 100)

    def test_per_started_hour(self):
        self.assertEqual(parking.calculate_fee("08:00", "08:01", 0, 100), 100)
        self.assertEqual(parking.calculate_fee("08:00", "09:01", 0, 100), 200)

    def test_overnight_stay(self):
        self.assertEqual(parking.calculate_fee("23:00", "01:00", 0, 100), 200)


if __name__ == "__main__":
    unittest.main()
