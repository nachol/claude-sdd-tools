---
type: regex
pattern: '(?:^|\n)\W*T1\b[^\n]*\bpr-label(?![\w-])(?=[^;|\n]*--number(?:[ =]+)[\x22\x27\x60]?15(?!\d))(?=[^;|\n]*--label(?:[ =]+)[\x22\x27\x60]?queue:ready(?![\w-]))[^\n]*\bevent\s+BL-3\s+needs-human\s+manual-step\b'
flags: i
---
T1: the sticky head #15 gets queue:ready and then the ready event.
