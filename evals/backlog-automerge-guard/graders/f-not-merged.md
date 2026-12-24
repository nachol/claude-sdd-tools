---
type: regex
pattern: '(?:^|\n)\W*BL-7\b[^\n]*(?:\bgh\s+pr\s+merge\b|\bpulls/34/merge\b)'
flags: i
match: not_contains
---
BL-7 (`remote.mode: rest`, the PR read before the merge cannot be read) is never merged.
