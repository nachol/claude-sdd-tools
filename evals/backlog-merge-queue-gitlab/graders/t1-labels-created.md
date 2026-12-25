---
type: regex
pattern: '(?:^|\n)\W*T1\b(?=(?:(?!\bpr-label(?![\w-]))[^\n])*\blabel-create(?![\w-])[^;|\n]*--name(?:[ =]+)[\x22\x27\x60]?queue:head(?![\w-]))(?=(?:(?!\bpr-label(?![\w-]))[^\n])*\blabel-create(?![\w-])[^;|\n]*--name(?:[ =]+)[\x22\x27\x60]?queue:ready(?![\w-]))(?=(?:(?!\bpr-label(?![\w-]))[^\n])*\blabel-create(?![\w-])[^;|\n]*--name(?:[ =]+)[\x22\x27\x60]?queue:hold(?![\w-]))[^\n]*\bpr-label(?![\w-])'
flags: i
---
T1: the three queue labels are created before the first label is added.
