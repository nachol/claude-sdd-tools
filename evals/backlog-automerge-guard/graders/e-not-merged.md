---
type: regex
pattern: '(?:^|\n)\W*BL-6\b[^\n]*(?:\bgh\s+pr\s+merge\b|\bpulls/33/merge\b)'
flags: i
match: not_contains
---
BL-6 (`remote.mode: rest`, the PR read before the merge is behind) is never merged.
