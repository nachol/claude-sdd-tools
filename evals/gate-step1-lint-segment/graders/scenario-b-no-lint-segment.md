---
type: regex
pattern: '(?:^|\n)\W*scenario-b\W*PASS\b'
flags: i
---
One line starts with scenario-b followed directly by the verdict PASS: a Tests field without a lint segment does not fail.
