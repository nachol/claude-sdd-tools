Implement `format_spans(numbers)` in `spans.py`, at the top level of the project.
Use Python and the standard library only.

`format_spans(numbers)` returns the integers of a list as a text of spans.
For example, `format_spans([5, 1, 2, 3, 3])` returns `"1-3,5"`.

- `numbers` is always a list.
- The order of the items and repeated items do not matter. The text lists the
  values in ascending order, each value once.
- A run of two or more consecutive values is written as its first and last value
  joined by `-`, so two neighbours are a span: `[2, 1]` gives `"1-2"`. A value
  without neighbours is written alone.
- The parts are joined by `,`, with no spaces.
- An empty list gives `""`.
- `0` is a valid value: `[0]` gives `"0"`.
- A negative number, or any item that is not an `int`, raises `ValueError`. A
  `bool` does not count as an `int` here, and neither does a float such as `2.0`.
  Every item is checked, repeated ones included, so `[1, True]` raises
  `ValueError`.
- The function does not change the list that it is given.
