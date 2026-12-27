import unittest

from spans import format_spans


class SpansTextTest(unittest.TestCase):
    def test_example(self):
        self.assertEqual(format_spans([5, 1, 2, 3, 3]), "1-3,5")

    def test_order_and_repeats_do_not_matter(self):
        self.assertEqual(format_spans([9, 3, 9, 1, 3]), "1,3,9")

    def test_values_ascend_numerically(self):
        self.assertEqual(format_spans([100, 20, 3]), "3,20,100")

    def test_two_neighbours_are_a_span(self):
        self.assertEqual(format_spans([2, 1]), "1-2")

    def test_long_runs_and_singles_without_spaces(self):
        numbers = [12, 11, 0, 1, 2, 3, 5, 8, 7, 10]
        self.assertEqual(format_spans(numbers), "0-3,5,7-8,10-12")

    def test_repeated_single_value(self):
        self.assertEqual(format_spans([4, 4, 4]), "4")

    def test_empty_list(self):
        self.assertEqual(format_spans([]), "")

    def test_zero(self):
        self.assertEqual(format_spans([0]), "0")

    def test_input_is_not_changed(self):
        numbers = [3, 1, 2, 3]
        self.assertEqual(format_spans(numbers), "1-3")
        self.assertEqual(numbers, [3, 1, 2, 3])


if __name__ == "__main__":
    unittest.main()
