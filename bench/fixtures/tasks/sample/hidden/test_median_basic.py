import unittest

from median import median


class MedianBasicTest(unittest.TestCase):
    def test_odd_length_gives_the_middle_of_the_sorted_values(self):
        self.assertEqual(median([3, 1, 2]), 2)
        self.assertEqual(median([9]), 9)


if __name__ == "__main__":
    unittest.main()
