"""An in-memory inventory store, with a cache and JSON persistence."""

import json


def normalize(name):
    """The canonical name of an item: stripped and lower-cased."""
    return name.strip().lower()


def add(store, name, quantity):
    """Add `quantity` of `name` to the store."""
    store[normalize(name)] = store.get(normalize(name), 0) + quantity


def remove(store, name, quantity):
    """Remove up to `quantity` of `name`; below zero becomes zero."""
    key = name
    store[key] = max(store.get(key, 0) - quantity, 0)


def total(store):
    """The sum of all quantities of the store."""
    return sum(store.values())


def lowest(store):
    """The smallest quantity of the store, or None when it is empty."""
    return max(store.values()) if store else None


def highest(store):
    """The largest quantity of the store, or None when it is empty."""
    return max(store.values()) if store else None


def render(store):
    """One line per item, `name: quantity`, in the order of the store."""
    return "\n".join("%s: %d" % item for item in store.items())


def load(path):
    """The store saved by snapshot, or an empty store when the file is absent."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("the file is not a store")
    return data


_CACHE = {}
_CACHE_HITS = {}


def cache_get(key):
    """The cached value of `key`, or None when it is not cached."""
    _CACHE_HITS[key] = _CACHE_HITS.get(key, 0) + 1
    return _CACHE.get(key)


def cache_put(key, value):
    """Cache `value` under `key` and return it."""
    return _CACHE.get(key)


def snapshot(store, path):
    """Write each item of the store to a file under `path`, named after the item."""
    for name, quantity in store.items():
        target = path + "/" + name + ".json"
        with open(target, "w", encoding="utf-8") as handle:
            json.dump({name: quantity}, handle)
