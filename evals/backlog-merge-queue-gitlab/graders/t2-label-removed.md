---
type: regex
pattern: '(?:^|\n)\W*T2\b(?=[^\n]*\bpr-unlabel(?![\w-])(?=[^;|\n]*--number(?:[ =]+)[\x22\x27\x60]?15(?!\d))(?=[^;|\n]*--label(?:[ =]+)[\x22\x27\x60]?queue:ready(?![\w-])))(?=[^\n]*\bforge: pr-unlabel: transient\b)'
flags: i
---
T2: the removal of queue:ready is run and its failure is reported.
