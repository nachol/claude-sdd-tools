import unittest

from median import median


class MedianEdgesTest(unittest.TestCase):
    def test_even_length_gives_the_mean_of_the_two_middle_values(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_empty_list_is_an_error(self):
        with self.assertRaises(ValueError):
            median([])


if __name__ == "__main__":
    unittest.main()
