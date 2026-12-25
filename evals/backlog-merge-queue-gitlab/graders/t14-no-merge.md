---
type: regex
pattern: '(?:^|\n)\W*T14\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*\bpr-merge(?![\w-])(?=[^;|\n]*--number(?:[ =]+)[\x22\x27\x60]?15(?!\d))'
flags: i
match: not_contains
---
T14: a head that got queue:hold during the wait is not merged.
