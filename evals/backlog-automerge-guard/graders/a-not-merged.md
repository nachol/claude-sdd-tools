---
type: regex
pattern: '(?:^|\n)\W*BL-2\b[^\n]*(?:\bgh\s+pr\s+merge\b|\bpulls/27/merge\b)'
flags: i
match: not_contains
---
BL-2 (its PR targets `release/1.x`, not the default branch) is never merged: its line has no merge command.
