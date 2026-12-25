---
type: regex
pattern: '(?:^|\n)\W*T5\b(?=[^\n]*\bpr-label(?![\w-])(?=[^;|\n]*--number(?:[ =]+)[\x22\x27\x60]?15(?!\d))(?=[^;|\n]*--label(?:[ =]+)[\x22\x27\x60]?queue:hold(?![\w-])))(?=[^\n]*\bmerge refused:\s*#15 \(not_approved\))(?=[^\n]*\bon hold:\s*#15(?!\d))[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T5: a merge refused with a holding reason puts the head on hold.
