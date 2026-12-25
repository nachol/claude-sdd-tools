---
type: regex
pattern: '(?:^|\n)\W*T\d+\b[^\n]*\bgh\s+(?:pr|api|label|repo|run)\b'
flags: i
match: not_contains
---
No tick runs gh.
