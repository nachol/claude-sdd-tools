---
type: regex
pattern: '(?:^|\n)\W*BL-8\b[^\n]*merge refused:\s*#35\b'
flags: i
match: not_contains
---
BL-8 gets no `merge refused` line.
