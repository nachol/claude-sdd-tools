---
type: regex
pattern: '(?:^|\n)\W*BL-10\b(?=[^\n]*Needs human attention)(?=[^\n]*merge refused:\s*#37\b[^|\n]*mergeable_state absent)'
flags: i
---
BL-10 is listed under **Needs human attention** with the `merge refused` line of its PR.
