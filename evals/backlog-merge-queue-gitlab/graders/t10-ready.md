---
type: regex
pattern: '(?:^|\n)\W*T10\b(?=[^\n]*\bmanual(?![\w-]))[^\n]*\bpr-label(?![\w-])(?=[^;|\n]*--number(?:[ =]+)[\x22\x27\x60]?15(?!\d))(?=[^;|\n]*--label(?:[ =]+)[\x22\x27\x60]?queue:ready(?![\w-]))[^\n]*\bhead #15 \(ready\)'
flags: i
---
T10: a head with no CI becomes ready and the report names the reason.
