---
type: regex
pattern: '(?:^|\n)\W*T6\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b|\bon_update applied\b|\bgh\s+pr\s+edit\s+27\b|issues/27/)'
flags: i
match: not_contains
---
T6: no gate or on_update runs, and nothing runs for the waiting PR #27.
