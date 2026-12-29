Implement `caesar(text, shift)` in `caesar.py`, at the top level of the project.
Use Python and the standard library only.

`caesar(text, shift)` returns `text` with every letter shifted `shift` positions
in the alphabet, wrapping around. A letter is a character of A-Z or a-z, and its
case is kept: `caesar("abc", 1)` gives `"bcd"`, and `caesar("Zz", 1)` gives
`"Aa"`.

- `text` is a string. A character outside A-Z and a-z is copied as it is, so
  `caesar("a b", 1)` gives `"b c"`, and `caesar("a!2", 1)` gives `"b!2"`.
- A shift of 26 changes nothing: `caesar("abc", 26)` gives `"abc"`. A negative
  shift goes backwards, so `caesar("a", -1)` gives `"z"` and `caesar("A", -1)`
  gives `"Z"`.
- An empty `text` gives `""`.
- `text` that is not a string raises `ValueError`. `shift` that is not an `int`
  raises `ValueError`; a `bool` does not count as an `int` here, and neither
  does a float such as `2.0`.
- The function does not change the arguments that it is given.
