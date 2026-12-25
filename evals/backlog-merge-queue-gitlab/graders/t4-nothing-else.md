---
type: regex
pattern: '(?:^|\n)\W*T4\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*(?:\bpr-unlabel\b|\bpr-merge\b|\b(?:spec|map|refine|deliver|implement|fix-pass|gate-build|gate-qga|push-pr|ci)\s+BL-\d|\bpr-label(?![\w-])[^;|\n]*(?:--number(?:[ =]+)[\x22\x27\x60]?15(?!\d)|--label(?:[ =]+)[\x22\x27\x60]?queue:ready(?![\w-])))'
flags: i
match: not_contains
---
T4: after the failed write no other label is written, and nothing is merged or gated.
