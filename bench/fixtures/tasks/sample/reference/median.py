"""Median of a list of numbers."""


def median(values):
    if not values:
        raise ValueError("values is empty")
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2
