---
type: regex
pattern: '(?:^|\n)\W*T12\b(?=[^\n]*\bhead #15 \(waiting-ci\))(?=[^\n]*\bother-commit\b)'
flags: i
---
T12: the head is waiting-ci and the report names the reason.
