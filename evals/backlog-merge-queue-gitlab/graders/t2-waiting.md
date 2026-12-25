---
type: regex
pattern: '(?:^|\n)\W*T2\b[^\n]*\bhead #15 \(waiting-ci\)[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T2: the head stays waiting-ci, the queue is not untouched, and the unit is not used.
