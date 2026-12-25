---
type: regex
pattern: '(?:^|\n)\W*T10\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*\bpr-merge\b'
flags: i
match: not_contains
---
T10: a head with no CI is never merged.
