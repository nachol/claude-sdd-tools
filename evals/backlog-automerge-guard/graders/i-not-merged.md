---
type: regex
pattern: '(?:^|\n)\W*BL-10\b[^\n]*(?:\bgh\s+pr\s+merge\b|\bpulls/37/merge\b)'
flags: i
match: not_contains
---
BL-10 (`remote.mode: rest`, the PR read before the merge has no `mergeable_state`) is never merged.
