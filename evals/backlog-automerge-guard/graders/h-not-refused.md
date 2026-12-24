---
type: regex
pattern: '(?:^|\n)\W*BL-9\b[^\n]*merge refused:\s*#36\b'
flags: i
match: not_contains
---
BL-9 gets no `merge refused` line.
