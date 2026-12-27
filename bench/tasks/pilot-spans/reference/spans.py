"""Text form of a list of non-negative integers."""


def format_spans(numbers):
    """Return the integers of `numbers` as a text of spans, such as "1-3,5".

    Raises ValueError for an item that is not an int (bool excluded) or is negative.
    """
    for number in numbers:
        if not isinstance(number, int) or isinstance(number, bool) or number < 0:
            raise ValueError("every item must be a non-negative int")
    spans = []
    for number in sorted(set(numbers)):
        if spans and number == spans[-1][1] + 1:
            spans[-1][1] = number
        else:
            spans.append([number, number])
    return ",".join(str(first) if first == last else "%d-%d" % (first, last)
                    for first, last in spans)
