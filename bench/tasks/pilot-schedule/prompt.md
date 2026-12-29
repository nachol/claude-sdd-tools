Implement `mergeIntervals(intervals)` and `earliestSlot(busy, duration, open,
close)` in `schedule.mjs`, at the top level of the project. It runs on Node.js.
Use JavaScript and the standard library only. The module exports the two
functions with named exports. Times are minutes as integers.

**`mergeIntervals(intervals)`**

`intervals` is an array of `[start, end]` pairs, each with two integers and
`0 <= start <= end`. The function returns the merged intervals, sorted by start,
where two intervals merge when one starts at or before the other ends:
`mergeIntervals([[0, 10], [10, 20]])` gives `[[0, 20]]`. An empty array gives
`[]`. A pair that is not two integers, or has `start > end` or `start < 0`,
throws `RangeError`. The input array is not changed.

**`earliestSlot(busy, duration, open, close)`**

`busy` is an array of `[start, end]` pairs, each with two integers and
`start <= end`. `duration` is a positive integer, and `open` and `close` are
integers with `open < close`. The function returns the earliest free interval of
at least `duration` minutes inside `[open, close]`, as `[start, start + duration]`
for the earliest `start` such that the whole interval is free and inside the
day, or `null` when there is none. A busy interval is clipped to `[open, close]`;
an interval outside it is ignored. Examples: `earliestSlot([], 30, 0, 60)` gives
`[0, 30]`; `earliestSlot([[0, 30]], 30, 0, 60)` gives `[30, 60]`;
`earliestSlot([[0, 45]], 30, 0, 60)` gives `null`. A non-integer, a `duration`
of 0 or less, or `open >= close` throws `RangeError`. The `busy` array is not
changed.
