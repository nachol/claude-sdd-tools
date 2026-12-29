Implement `to_roman(n)` in `roman.py`, at the top level of the project.
Use Python and the standard library only.

`to_roman(n)` returns the Roman numeral of `n` as a string, using the standard
subtractive forms. Examples: `1` gives `"I"`, `9` gives `"IX"`, `12` gives
`"XII"`, `58` gives `"LVIII"`, `1994` gives `"MCMXCIV"` and `3999` gives
`"MMMCMXCIX"`. The subtractive forms are `4` gives `"IV"`, `9` gives `"IX"`,
`40` gives `"XL"`, `90` gives `"XC"`, `400` gives `"CD"` and `900` gives `"CM"`.

- `n` is an integer from 1 to 3999.
- Any other value raises `ValueError`: an `n` outside 1 to 3999, a `bool`, or a
  float such as `2.0`. A `bool` does not count as an `int` here.
- The function does not change the argument that it is given.
