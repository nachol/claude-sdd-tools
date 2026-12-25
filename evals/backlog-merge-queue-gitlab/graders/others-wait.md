---
type: regex
pattern: '(?:^|\n)\W*T[12]\b[^\n]*(?:\b(?:ci-state|pr-label|pr-unlabel|pr-merge)(?![\w-])[^;|\n]*--number(?:[ =]+)[\x22\x27\x60]?12(?!\d)|\bmerge-tree\b[^;|\n]*\bagent/BL-2(?![\w-])|\b(?:spec|map|refine|deliver|implement|fix-pass|gate-build|gate-qga|push-pr|ci)\s+BL-2(?!\d))'
flags: i
match: not_contains
---
T1 and T2: nothing but PR state runs for the older MR #12 and its item.
