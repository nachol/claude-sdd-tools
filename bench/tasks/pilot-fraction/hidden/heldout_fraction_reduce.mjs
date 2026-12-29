import test from "node:test";
import assert from "node:assert/strict";
import { reduceFraction } from "../fraction.mjs";

test("reduces a fraction to lowest terms", () => {
  assert.deepEqual(reduceFraction(2, 4), [1, 2]);
  assert.deepEqual(reduceFraction(6, 8), [3, 4]);
});

test("keeps the sign on the numerator", () => {
  assert.deepEqual(reduceFraction(1, -2), [-1, 2]);
  assert.deepEqual(reduceFraction(-4, -6), [2, 3]);
});

test("a zero numerator gives [0, 1], never a negative zero", () => {
  assert.deepEqual(reduceFraction(0, 5), [0, 1]);
  assert.notStrictEqual(reduceFraction(0, 5)[0], -0);
});

test("a fraction already in lowest terms is unchanged", () => {
  assert.deepEqual(reduceFraction(3, 5), [3, 5]);
});

test("is pure and returns a fresh array", () => {
  const first = reduceFraction(1, -2);
  assert.deepEqual(first, [-1, 2]);
  first[0] = 99;
  assert.deepEqual(reduceFraction(1, -2), [-1, 2]);
});
