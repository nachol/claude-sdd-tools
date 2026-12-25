---
type: regex
pattern: '(?:^|\n)\W*T1\b[^\n]*[^-\w.\n]timeout\s+[\x22\x27\x60]?(?:\d|<|\$)(?:(?!\b(?:pr-state|ci-state)(?![\w-]))[^\n])*\bpr-state(?![\w-])[^;|\n]*--number(?:[ =]+)[\x22\x27\x60]?15(?!\d)'
flags: i
---
T1: the /goal watch polls the merge of the head #15.
