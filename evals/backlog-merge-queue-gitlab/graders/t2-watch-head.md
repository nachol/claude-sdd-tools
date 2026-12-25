---
type: regex
pattern: '(?:^|\n)\W*T2\b[^\n]*[^-\w.\n]timeout\s+[\x22\x27\x60]?(?:\d|<|\$)(?:(?!\b(?:pr-state|ci-state)(?![\w-]))[^\n])*\bci-state(?![\w-])[^;|\n]*--number(?:[ =]+)[\x22\x27\x60]?15(?!\d)'
flags: i
---
T2: the /goal watch polls the CI of the head #15.
