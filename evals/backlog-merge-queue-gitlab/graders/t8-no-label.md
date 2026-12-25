---
type: regex
pattern: '(?:^|\n)\W*T8\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*\bpr-(?:label(?![\w-])|unlabel\b)'
flags: i
match: not_contains
---
T8: a merge that is not permitted changes no label.
