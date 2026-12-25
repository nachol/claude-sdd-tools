---
type: regex
pattern: '(?:^|\n)\W*T6\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*\bpr-(?:label(?![\w-])|unlabel\b)'
flags: i
match: not_contains
---
T6: a blocked merge outside the holding list changes no label.
