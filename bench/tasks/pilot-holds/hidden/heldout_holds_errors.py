import unittest

from holds import CapacityExceeded, HoldBook, HoldExpired, HoldNotFound, KeyConflict

NOT_POSITIVE_INTS = (0, -1, True, False, 2.0, 1.5, "2", None)


class Clock:
    def __init__(self):
        self.now = 1000

    def __call__(self):
        return self.now


class HoldsErrorsTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.book = HoldBook(10, self.clock)

    def test_bad_capacity(self):
        for value in NOT_POSITIVE_INTS:
            with self.subTest(value=value), self.assertRaises(ValueError):
                HoldBook(value, self.clock)

    def test_bad_quantity_and_ttl(self):
        for value in NOT_POSITIVE_INTS:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.book.hold("a", value, 60)
                with self.assertRaises(ValueError):
                    self.book.hold("a", 1, value)
        self.assertEqual(self.book.available(), 10)

    def test_bad_key(self):
        for key in ("", None, 5, b"a", ["a"]):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.book.hold(key, 1, 60)
        self.assertEqual(self.book.available(), 10)

    def test_arguments_are_checked_before_the_existing_hold(self):
        first = self.book.hold("a", 1, 60)
        for quantity, ttl_s in ((1, 0), (1, 2.0), (True, 60), (1.0, 60)):
            with self.subTest(quantity=quantity, ttl_s=ttl_s), self.assertRaises(ValueError):
                self.book.hold("a", quantity, ttl_s)
        self.assertEqual(self.book.hold("a", 1, 60), first)
        self.assertEqual(self.book.available(), 9)

    def test_key_conflict(self):
        first = self.book.hold("a", 3, 60)
        for confirmed in (False, True):
            if confirmed:
                self.book.confirm(first.id)
            for quantity in (2, 4, 50):
                with self.subTest(confirmed=confirmed, quantity=quantity):
                    with self.assertRaises(KeyConflict):
                        self.book.hold("a", quantity, 60)
        self.assertEqual(self.book.available(), 7)
        again = self.book.hold("a", 3, 60)
        self.assertEqual((again.id, again.key, again.quantity), (first.id, "a", 3))

    def test_capacity_exceeded_changes_nothing(self):
        self.book.hold("a", 6, 60)
        with self.assertRaises(CapacityExceeded):
            self.book.hold("b", 5, 60)
        self.assertEqual(self.book.available(), 4)
        self.assertEqual(self.book.hold("b", 4, 60).quantity, 4)

    def test_unknown_ids(self):
        held = self.book.hold("a", 2, 60)
        never = held.id + "-never"
        for hold_id in (never, "", None, 0, 1.5, [], {}, ("a",)):
            for method in (self.book.confirm, self.book.release):
                with self.subTest(hold_id=hold_id, method=method.__name__):
                    with self.assertRaises(HoldNotFound):
                        method(hold_id)
        self.assertEqual(self.book.available(), 8)

    def test_released_id_stays_unknown_after_expiry_time(self):
        pending = self.book.hold("a", 2, 60)
        confirmed = self.book.hold("b", 2, 60)
        self.book.confirm(confirmed.id)
        self.book.release(pending.id)
        self.book.release(confirmed.id)
        for now in (1000, 5000):
            self.clock.now = now
            for hold_id in (pending.id, confirmed.id):
                for method in (self.book.confirm, self.book.release):
                    with self.subTest(now=now, method=method.__name__):
                        with self.assertRaises(HoldNotFound):
                            method(hold_id)

    def test_expired_hold_raises_every_time(self):
        for method_name in ("confirm", "release"):
            with self.subTest(method=method_name):
                book = HoldBook(10, self.clock)
                old = book.hold("a", 2, 60)
                self.clock.now += 60
                method = getattr(book, method_name)
                with self.assertRaises(HoldExpired):
                    method(old.id)
                new = book.hold("a", 3, 60)
                self.clock.now += 100000
                for again in (book.confirm, book.release, book.confirm):
                    with self.assertRaises(HoldExpired):
                        again(old.id)
                self.assertNotEqual(new.id, old.id)
                self.assertEqual(book.available(), 10)

    def test_old_expired_id_does_not_touch_the_new_hold(self):
        old = self.book.hold("a", 2, 60)
        self.clock.now = 1060
        new = self.book.hold("a", 3, 60)
        for method in (self.book.release, self.book.confirm):
            with self.assertRaises(HoldExpired):
                method(old.id)
        self.assertEqual(self.book.available(), 7)
        self.assertEqual(self.book.hold("a", 3, 60), new)
        self.clock.now = 1120
        self.assertEqual(self.book.available(), 10)

    def test_error_classes(self):
        errors = (KeyConflict, CapacityExceeded, HoldExpired, HoldNotFound)
        # The behaviour below fails on an unfinished book; the classes are given.
        self.assertEqual(self.book.available(), 10)
        for error in errors:
            self.assertTrue(issubclass(error, Exception))
            self.assertFalse(issubclass(error, ValueError))
            for other in errors:
                if other is not error:
                    self.assertFalse(issubclass(error, other))


if __name__ == "__main__":
    unittest.main()
