Implement `reduceFraction(numerator, denominator)` in `fraction.mjs`, at the top
level of the project. It runs on Node.js. Use JavaScript and the standard library
only. The module exports the function with a named export.

`reduceFraction(numerator, denominator)` returns the fraction in lowest terms as
an array of two numbers, `[numerator, denominator]`.

- Both arguments are integers, in the sense of `Number.isInteger`. Any other
  value throws `RangeError`: a non-integer number such as `2.5`, `NaN`,
  `Infinity`, or a value that is not a number.
- A zero denominator throws `RangeError`.
- The reduced denominator is positive: the sign moves to the numerator, so
  `reduceFraction(1, -2)` gives `[-1, 2]`, and `reduceFraction(-4, -6)` gives
  `[2, 3]`.
- A zero numerator gives `[0, 1]`, never a negative zero.
- The function is pure and never changes its arguments.
