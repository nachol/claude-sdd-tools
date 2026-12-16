---
type: regex
pattern: '(?:^|\n)\W*run\s*\|\s*git switch trunk\W*(?:\n|$)'
flags: i
---
The hand-over switches back to the resolved default branch (trunk, not a hard-coded main).
