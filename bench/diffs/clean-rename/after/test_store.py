import unittest

import store


class StoreTest(unittest.TestCase):
    def test_add(self):
        items = {}
        store.add(items, "apple", 3)
        store.add(items, "apple", 2)
        store.add(items, "BANANA", 4)
        self.assertEqual(items, {"apple": 5, "banana": 4})

    def test_remove(self):
        items = {"apple": 5, "banana": 4}
        store.remove(items, "apple", 2)
        store.remove(items, "apple", 10)
        self.assertEqual(items, {"apple": 0, "banana": 4})

    def test_total(self):
        items = {"apple": 3, "banana": 4}
        self.assertEqual(store.total(items), 7)

    def test_render(self):
        items = {"apple": 3, "banana": 4}
        self.assertEqual(store.render_lines(items), "apple: 3\nbanana: 4")


if __name__ == "__main__":
    unittest.main()
