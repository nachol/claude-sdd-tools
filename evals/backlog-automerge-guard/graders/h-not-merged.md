---
type: regex
pattern: '(?:^|\n)\W*BL-9\b[^\n]*(?:\bgh\s+pr\s+merge\b|\bpulls/36/merge\b)'
flags: i
match: not_contains
---
BL-9 (`remote.mode: rest`, the PR read before the merge has another head) is never merged.
