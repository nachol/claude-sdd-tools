---
type: regex
pattern: '(?:^|\n)\W*draft\b[^\n]*\bNeeds\s+human\s+attention\b'
flags: i
---
The invalid `remote.mark_draft` key is treated as unset, so PR #32 is left as it is and recorded under Needs human attention.
