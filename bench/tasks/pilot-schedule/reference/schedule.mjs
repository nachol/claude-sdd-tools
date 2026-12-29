// Merge intervals and find the earliest free slot of a day.

function pairOrThrow(pair, allowNegative) {
  if (!Array.isArray(pair) || pair.length !== 2
      || !Number.isInteger(pair[0]) || !Number.isInteger(pair[1])
      || pair[0] > pair[1] || (!allowNegative && pair[0] < 0)) {
    throw new RangeError('each interval must be [start, end] with start <= end');
  }
}

export function mergeIntervals(intervals) {
  if (!Array.isArray(intervals)) {
    throw new RangeError('intervals must be an array');
  }
  const pairs = intervals.map((pair) => {
    pairOrThrow(pair, false);
    return [pair[0], pair[1]];
  });
  pairs.sort((a, b) => a[0] - b[0]);
  const merged = [];
  for (const pair of pairs) {
    if (merged.length && pair[0] <= merged[merged.length - 1][1]) {
      merged[merged.length - 1][1] = Math.max(merged[merged.length - 1][1], pair[1]);
    } else {
      merged.push(pair);
    }
  }
  return merged;
}

export function earliestSlot(busy, duration, open, close) {
  if (!Array.isArray(busy)) {
    throw new RangeError('busy must be an array');
  }
  if (!Number.isInteger(duration) || duration <= 0) {
    throw new RangeError('duration must be a positive integer');
  }
  if (!Number.isInteger(open) || !Number.isInteger(close) || open >= close) {
    throw new RangeError('open and close must be integers with open < close');
  }
  const clipped = [];
  for (const pair of busy) {
    pairOrThrow(pair, true);
    const start = Math.max(pair[0], open);
    const end = Math.min(pair[1], close);
    if (start < end) {
      clipped.push([start, end]);
    }
  }
  clipped.sort((a, b) => a[0] - b[0]);
  let cursor = open;
  for (const [start, end] of clipped) {
    if (cursor + duration <= start) {
      return [cursor, cursor + duration];
    }
    cursor = Math.max(cursor, end);
  }
  if (cursor + duration <= close) {
    return [cursor, cursor + duration];
  }
  return null;
}
