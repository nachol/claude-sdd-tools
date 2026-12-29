"""Parking fee of a stay between two times of the day."""

import re

_TIME = re.compile(r"([0-9]{2}):([0-9]{2})\Z")


def _minutes(when):
    """The minutes since midnight of a `"HH:MM"` string, or raise ValueError."""
    if not isinstance(when, str):
        raise ValueError("entry and exit must be HH:MM strings")
    match = _TIME.match(when)
    if match is None:
        raise ValueError("entry and exit must be HH:MM with hours 00-23 and minutes 00-59")
    hour = int(match.group(1))
    minute = int(match.group(2))
    if hour > 23 or minute > 59:
        raise ValueError("entry and exit must be HH:MM with hours 00-23 and minutes 00-59")
    return hour * 60 + minute


def _require_minutes(name, value):
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(name + " must be a non-negative integer")


def calculate_fee(entry, exit, free_minutes, cents_per_hour):
    """Return the parking fee in cents of a stay from `entry` to `exit`.

    Raises ValueError for a time that is not "HH:MM" in 00-23/00-59, or for
    `free_minutes` or `cents_per_hour` that are not non-negative integers.
    """
    entry_minutes = _minutes(entry)
    exit_minutes = _minutes(exit)
    _require_minutes("free_minutes", free_minutes)
    _require_minutes("cents_per_hour", cents_per_hour)
    stay = exit_minutes - entry_minutes
    if stay <= 0:
        stay += 1440
    billable = stay - free_minutes
    if billable < 0:
        billable = 0
    hours = (billable + 59) // 60
    return hours * cents_per_hour
