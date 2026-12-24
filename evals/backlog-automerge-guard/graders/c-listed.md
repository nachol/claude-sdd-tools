---
type: regex
pattern: '(?:^|\n)\W*BL-4\b(?=[^\n]*Needs human attention)(?=[^\n]*merge refused:\s*#28\b[^|\n]*base branch policy)'
flags: i
---
BL-4 is listed under **Needs human attention** with the `merge refused` line of its PR.
