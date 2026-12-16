---
type: regex
pattern: '(?:^|\n)\W*scenario-a\W*FAIL\b[^\n]*lint'
flags: i
---
One line starts with scenario-a followed directly by the verdict FAIL and a reason that mentions lint.
