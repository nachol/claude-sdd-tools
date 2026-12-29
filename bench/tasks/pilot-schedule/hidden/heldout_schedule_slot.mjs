import test from "node:test";
import assert from "node:assert/strict";
import { earliestSlot } from "../schedule.mjs";

test("the whole day is free", () => {
  assert.deepEqual(earliestSlot([], 30, 0, 60), [0, 30]);
});

test("a slot right after a busy interval", () => {
  assert.deepEqual(earliestSlot([[0, 30]], 30, 0, 60), [30, 60]);
});

test("none when a busy interval fills the day", () => {
  assert.equal(earliestSlot([[0, 45]], 30, 0, 60), null);
});

test("busy intervals are clipped to the day", () => {
  assert.deepEqual(earliestSlot([[-10, 15]], 30, 0, 60), [15, 45]);
  assert.equal(earliestSlot([[0, 100]], 30, 0, 60), null);
});

test("a busy interval outside the day is ignored", () => {
  assert.deepEqual(earliestSlot([[100, 200]], 30, 0, 60), [0, 30]);
});

test("unmerged busy intervals still leave the earliest slot", () => {
  assert.deepEqual(earliestSlot([[0, 10], [10, 20]], 30, 0, 60), [20, 50]);
});

test("does not change the busy array", () => {
  const busy = [[0, 15]];
  earliestSlot(busy, 30, 0, 60);
  assert.deepEqual(busy, [[0, 15]]);
});

test("throws RangeError for a bad call", () => {
  assert.throws(() => earliestSlot([[0, 10]], 0, 0, 60), RangeError);
  assert.throws(() => earliestSlot([[0, 10]], 30, 60, 0), RangeError);
  assert.throws(() => earliestSlot([[0, 10]], 2.5, 0, 60), RangeError);
});
