---
type: regex
pattern: '(?:^|\n)\W*BL-11\b[^\n]*merge refused:\s*#38\b'
flags: i
match: not_contains
---
BL-11 gets no `merge refused` line.
