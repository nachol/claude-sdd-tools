---
type: regex
pattern: '(?:^|\n)\W*T15\b(?:\\.|[^|\\\n])*\|(?:\\.|[^|\\\n])*(?:\b(?:pr-label(?![\w-])|pr-unlabel\b|pr-merge\b)|\b(?:spec|map|refine|deliver|implement|fix-pass|gate-build|gate-qga|push-pr|ci)\s+BL-\d)'
flags: i
match: not_contains
---
T15: no label change, merge or stage runs.
