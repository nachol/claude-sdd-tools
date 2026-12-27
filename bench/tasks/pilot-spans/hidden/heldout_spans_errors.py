import unittest

from spans import format_spans


class SpansErrorsTest(unittest.TestCase):
    def assert_rejected(self, numbers):
        with self.assertRaises(ValueError):
            format_spans(numbers)

    def test_negative_number(self):
        self.assert_rejected([-1])
        self.assert_rejected([1, 2, -3])

    def test_items_that_are_not_int(self):
        for item in ("3", None, 1.5, [1], {}):
            with self.subTest(item=item):
                self.assert_rejected([1, item])

    def test_bool_is_not_an_int(self):
        self.assert_rejected([True])
        self.assert_rejected([False])

    def test_integral_float_is_not_an_int(self):
        self.assert_rejected([2.0])

    def test_repeated_items_are_checked(self):
        self.assert_rejected([1, True])
        self.assert_rejected([0, False])
        self.assert_rejected([2, 2.0])


if __name__ == "__main__":
    unittest.main()
