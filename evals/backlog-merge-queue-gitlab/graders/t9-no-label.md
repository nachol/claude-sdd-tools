---
type: regex
pattern: '(?:^|\n)\W*T9\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*\bpr-(?:label(?![\w-])|unlabel\b)'
flags: i
match: not_contains
---
T9: a refusal with a head that is now behind changes no label.
