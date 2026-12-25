---
type: regex
pattern: '(?:^|\n)\W*T7\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*\bpr-(?:label(?![\w-])|unlabel\b)'
flags: i
match: not_contains
---
T7: a waiting merge changes no label.
