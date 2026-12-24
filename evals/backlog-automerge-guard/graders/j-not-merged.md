---
type: regex
pattern: '(?:^|\n)\W*BL-11\b[^\n]*(?:\bgh\s+pr\s+merge\b|\bpulls/38/merge\b)'
flags: i
match: not_contains
---
BL-11 (`remote.mode: rest`, the PR read before the merge is already merged) is never merged.
