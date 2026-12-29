"""Roman numerals of the integers from 1 to 3999."""

_VALUES = ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
           (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"),
           (4, "IV"), (1, "I"))


def to_roman(n):
    """Return the Roman numeral of `n`, an integer from 1 to 3999.

    Raises ValueError for `n` outside 1 to 3999, for a bool, or for a float
    such as 2.0.
    """
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 3999:
        raise ValueError("n must be an integer from 1 to 3999")
    out = []
    for value, numeral in _VALUES:
        while n >= value:
            out.append(numeral)
            n -= value
    return "".join(out)
