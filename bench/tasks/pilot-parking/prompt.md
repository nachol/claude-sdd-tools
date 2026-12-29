Implement `calculate_fee(entry, exit, free_minutes, cents_per_hour)` in
`parking.py`, at the top level of the project. Use Python and the standard
library only.

`calculate_fee(entry, exit, free_minutes, cents_per_hour)` returns the parking
fee in cents, as an integer.

- `entry` and `exit` are `"HH:MM"` strings: two digits, a colon, two digits,
  with hours 00-23 and minutes 00-59. Anything else raises `ValueError`.
  Minutes since midnight are `HH * 60 + MM`.
- A stay ends at `exit` on the same day when `exit_minutes > entry_minutes`,
  and on the next day otherwise: `exit_minutes <= entry_minutes` adds 1440, so
  `entry == exit` is a 24-hour stay.
- The first `free_minutes` minutes of the stay cost nothing. The rest is billed
  per started hour: `ceil(billable / 60) * cents_per_hour`, where `billable` is
  the billed minutes and `ceil(0 / 60)` is 0.
- `free_minutes` and `cents_per_hour` are non-negative integers. A `bool` does
  not count as an integer here, and neither does a float such as `2.0`. Any
  other value raises `ValueError`.
- Examples: `calculate_fee("08:00", "09:30", 15, 200)` gives `400`;
  `calculate_fee("23:30", "00:30", 0, 100)` gives `100`;
  `calculate_fee("08:00", "08:00", 0, 100)` gives `2400`.
- The function does not change the arguments that it is given.
