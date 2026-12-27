import unittest

from holds import Hold, HoldBook


class Clock:
    def __init__(self):
        self.now = 1000

    def __call__(self):
        return self.now


class HoldsFlowTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.book = HoldBook(10, self.clock)

    def test_hold_fields(self):
        hold = self.book.hold("a", 3, 60)
        self.assertIsInstance(hold, Hold)
        self.assertEqual((hold.key, hold.quantity, hold.expires_at), ("a", 3, 1060))
        self.assertIsInstance(hold.id, str)
        self.assertTrue(hold.id)

    def test_ids_are_never_reused(self):
        ids = [self.book.hold("a", 1, 5).id]
        self.book.release(ids[0])
        ids.append(self.book.hold("a", 1, 5).id)
        self.clock.now += 5
        ids.append(self.book.hold("a", 1, 5).id)
        ids.append(self.book.hold("b", 1, 5).id)
        self.assertEqual(len(set(ids)), len(ids))

    def test_repeat_returns_the_same_hold_even_when_full(self):
        first = self.book.hold("a", 10, 60)
        self.clock.now += 10
        for ttl_s in (1, 60, 500):
            self.assertEqual(self.book.hold("a", 10, ttl_s), first)
        self.assertEqual(self.book.available(), 0)
        self.book.confirm(first.id)
        again = self.book.hold("a", 10, 7)
        self.assertEqual((again.id, again.key, again.quantity), (first.id, "a", 10))

    def test_a_repeat_does_not_extend_the_hold(self):
        self.book.hold("a", 3, 60)
        self.clock.now = 1010
        self.book.hold("a", 3, 500)
        self.clock.now = 1060
        self.assertEqual(self.book.available(), 10)

    def test_a_confirmed_hold_keeps_its_key_after_expires_at(self):
        hold = self.book.hold("a", 3, 60)
        self.book.confirm(hold.id)
        self.clock.now = 2000
        self.assertEqual(self.book.hold("a", 3, 60).id, hold.id)
        self.assertIsNone(self.book.release(hold.id))
        self.assertEqual(self.book.available(), 10)

    def test_quantity_equal_to_free_units(self):
        self.book.hold("a", 4, 60)
        self.book.hold("b", 6, 60)
        self.assertEqual(self.book.available(), 0)

    def test_available_counts_pending_and_confirmed(self):
        self.assertEqual(self.book.available(), 10)
        first = self.book.hold("a", 3, 60)
        self.book.hold("b", 2, 60)
        self.assertIsNone(self.book.confirm(first.id))
        self.assertEqual(self.book.available(), 5)

    def test_confirm_is_permanent_and_repeatable(self):
        hold = self.book.hold("a", 3, 60)
        self.book.confirm(hold.id)
        self.assertIsNone(self.book.confirm(hold.id))
        self.clock.now += 100000
        self.assertIsNone(self.book.confirm(hold.id))
        self.assertEqual(self.book.available(), 7)

    def test_release_frees_units_and_key(self):
        pending = self.book.hold("a", 3, 60)
        confirmed = self.book.hold("b", 4, 60)
        self.book.confirm(confirmed.id)
        self.assertIsNone(self.book.release(pending.id))
        self.assertIsNone(self.book.release(confirmed.id))
        self.assertEqual(self.book.available(), 10)
        self.assertEqual(self.book.hold("a", 5, 60).quantity, 5)
        self.assertEqual(self.book.hold("b", 5, 60).quantity, 5)

    def test_expiry_at_expires_at(self):
        hold = self.book.hold("a", 10, 60)
        self.clock.now = 1059
        self.assertEqual(self.book.available(), 0)
        self.clock.now = 1060
        self.assertEqual(self.book.available(), 10)
        again = self.book.hold("a", 2, 60)
        self.assertNotEqual(again.id, hold.id)
        self.assertEqual(again.expires_at, 1120)

    def test_expired_units_are_free_without_an_earlier_call(self):
        self.book.hold("a", 10, 60)
        self.clock.now = 2000
        self.assertEqual(self.book.hold("b", 10, 60).quantity, 10)

    def test_expired_key_is_free_without_an_earlier_call(self):
        self.book.hold("a", 4, 60)
        self.clock.now = 1060
        self.assertEqual(self.book.hold("a", 7, 60).quantity, 7)
        self.assertEqual(self.book.available(), 3)


if __name__ == "__main__":
    unittest.main()
