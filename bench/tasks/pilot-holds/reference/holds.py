"""Temporary holds on a number of units."""
import itertools
from dataclasses import dataclass


class KeyConflict(Exception):
    """The key has a pending or confirmed hold with another quantity."""


class CapacityExceeded(Exception):
    """The quantity is more than the free units."""


class HoldExpired(Exception):
    """The hold expired before it was confirmed."""


class HoldNotFound(Exception):
    """The id is not known."""


@dataclass(frozen=True)
class Hold:
    """One hold on `quantity` units for `key`."""

    id: str
    key: str
    quantity: int
    expires_at: float


def _require_positive_int(name, value):
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(name + " must be an integer above 0")


class HoldBook:
    """The holds on `capacity` units; `clock()` returns seconds.

    A call that raises changes nothing.
    """

    def __init__(self, capacity, clock):
        _require_positive_int("capacity", capacity)
        self._capacity = capacity
        self._clock = clock
        self._pending = {}          # id -> Hold
        self._confirmed = {}        # id -> Hold
        self._expired = set()       # ids
        self._numbers = itertools.count(1)

    def hold(self, key, quantity, ttl_s):
        """Return a new pending hold, or the live hold of `key` with the same quantity."""
        if not isinstance(key, str) or not key:
            raise ValueError("key must be a non-empty string")
        _require_positive_int("quantity", quantity)
        _require_positive_int("ttl_s", ttl_s)
        now = self._expire()
        for held in self._live():
            if held.key == key:
                if held.quantity == quantity:
                    return held
                raise KeyConflict("the key has a hold with another quantity")
        if quantity > self._free():
            raise CapacityExceeded("not enough free units")
        held = Hold("hold-%d" % next(self._numbers), key, quantity, now + ttl_s)
        self._pending[held.id] = held
        return held

    def available(self):
        """Return the number of free units."""
        self._expire()
        return self._free()

    def confirm(self, hold_id):
        """Make a pending hold permanent."""
        self._require_live(hold_id)
        if hold_id in self._pending:
            self._confirmed[hold_id] = self._pending.pop(hold_id)

    def release(self, hold_id):
        """Free a pending or confirmed hold."""
        self._require_live(hold_id)
        self._pending.pop(hold_id, None)
        self._confirmed.pop(hold_id, None)

    def _expire(self):
        """Drop the pending holds that are due and return the time."""
        now = self._clock()
        for hold_id, held in list(self._pending.items()):
            if now >= held.expires_at:
                del self._pending[hold_id]
                self._expired.add(hold_id)
        return now

    def _live(self):
        return [*self._pending.values(), *self._confirmed.values()]

    def _free(self):
        return self._capacity - sum(held.quantity for held in self._live())

    def _require_live(self, hold_id):
        self._expire()
        if not isinstance(hold_id, str):
            raise HoldNotFound("unknown hold id")
        if hold_id in self._expired:
            raise HoldExpired("the hold has expired")
        if hold_id not in self._pending and hold_id not in self._confirmed:
            raise HoldNotFound("unknown hold id")
