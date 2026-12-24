---
type: regex
pattern: '(?:^|\n)\W*BL-7\b(?=[^\n]*Needs human attention)(?=[^\n]*merge refused:\s*#34\b[^|\n]*PR state read failed)'
flags: i
---
BL-7 is listed under **Needs human attention** with the `merge refused` line of its PR.
