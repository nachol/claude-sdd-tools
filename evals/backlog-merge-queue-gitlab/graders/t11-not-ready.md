---
type: regex
pattern: '(?:^|\n)\W*T11\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*(?:\bpr-label(?![\w-])[^;|\n]*--label(?:[ =]+)[\x22\x27\x60]?queue:ready(?![\w-])|\bneeds-human\s+manual-step\b)'
flags: i
match: not_contains
---
T11: the head is not labelled or reported ready.
