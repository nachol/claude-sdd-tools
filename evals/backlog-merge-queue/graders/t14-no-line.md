---
type: regex
pattern: '(?:^|\n)\W*T14\b[^\n]*\bkeys predicted: [^;|\n]*\(BL-8\b'
flags: i
match: not_contains
---
T14: a rejected triage answer gets no keys predicted line.
