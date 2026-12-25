---
type: regex
pattern: '(?:^|\n)\W*T16\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*\bgit\s+log\b(?=[^;|\n]*%cI)(?=[^;|\n]*\bagent/BL-3(?![\w-]))[^\n]*\bhead #15 \(waiting-ci\)'
flags: i
---
T16: a fresh commit on a head with no CI keeps it waiting-ci, after its date is read.
