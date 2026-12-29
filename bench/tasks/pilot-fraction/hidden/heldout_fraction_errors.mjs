import test from "node:test";
import assert from "node:assert/strict";
import { reduceFraction } from "../fraction.mjs";

test("throws RangeError for a non-integer argument", () => {
  assert.throws(() => reduceFraction(2.5, 4), RangeError);
  assert.throws(() => reduceFraction(1, NaN), RangeError);
  assert.throws(() => reduceFraction(1, Infinity), RangeError);
  assert.throws(() => reduceFraction("1", 2), RangeError);
  assert.throws(() => reduceFraction(1, null), RangeError);
});

test("throws RangeError for a zero denominator", () => {
  assert.throws(() => reduceFraction(1, 0), RangeError);
});
