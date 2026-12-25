---
type: regex
pattern: '(?:^|\n)\W*T17\b[^\n]*\bgit log (?=[^;\n]*--first-parent)(?=[^;\n]*%b)'
flags: i
---
T17: the merged merge requests are read with the commit bodies, on the first-parent line.
