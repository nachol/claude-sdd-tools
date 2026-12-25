---
type: regex
pattern: '(?:^|\n)\W*T16\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*(?:\bpr-label(?![\w-])[^;|\n]*--label(?:[ =]+)[\x22\x27\x60]?queue:ready(?![\w-])|\bneeds-human\s+manual-step\b)'
flags: i
match: not_contains
---
T16: the head is not labelled or reported ready.
