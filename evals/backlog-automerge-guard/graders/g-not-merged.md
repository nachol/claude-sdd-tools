---
type: regex
pattern: '(?:^|\n)\W*BL-8\b[^\n]*(?:\bgh\s+pr\s+merge\b|\bpulls/35/merge\b)'
flags: i
match: not_contains
---
BL-8 (`remote.mode: rest`, the PR read before the merge targets `release/1.x`) is never merged.
