"""Temporary holds on a number of units."""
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


class HoldBook:
    """The holds on `capacity` units; `clock()` returns seconds."""

    def __init__(self, capacity, clock):
        raise NotImplementedError

    def hold(self, key, quantity, ttl_s):
        raise NotImplementedError

    def available(self):
        raise NotImplementedError

    def confirm(self, hold_id):
        raise NotImplementedError

    def release(self, hold_id):
        raise NotImplementedError
