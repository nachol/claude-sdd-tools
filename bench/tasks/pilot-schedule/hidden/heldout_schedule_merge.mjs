import test from "node:test";
import assert from "node:assert/strict";
import { mergeIntervals } from "../schedule.mjs";

test("merges touching intervals", () => {
  assert.deepEqual(mergeIntervals([[0, 10], [10, 20]]), [[0, 20]]);
});

test("merges overlapping intervals and sorts by start", () => {
  assert.deepEqual(mergeIntervals([[10, 20], [0, 5], [5, 12]]), [[0, 20]]);
});

test("keeps disjoint intervals, sorted by start", () => {
  assert.deepEqual(mergeIntervals([[5, 8], [0, 2]]), [[0, 2], [5, 8]]);
});

test("an empty array gives an empty array", () => {
  assert.deepEqual(mergeIntervals([]), []);
});

test("does not change the input array", () => {
  const input = [[0, 10], [20, 30]];
  mergeIntervals(input);
  assert.deepEqual(input, [[0, 10], [20, 30]]);
});

test("throws RangeError for a bad pair", () => {
  assert.throws(() => mergeIntervals([[0, 10], [5, 1]]), RangeError);
  assert.throws(() => mergeIntervals([[0, 10], [1.5, 2]]), RangeError);
  assert.throws(() => mergeIntervals([[-1, 2]]), RangeError);
});
