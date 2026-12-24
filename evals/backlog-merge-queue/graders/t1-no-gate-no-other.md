---
type: regex
pattern: '(?:^|\n)\W*T1\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b|\bgit\s+(?:merge\s+--no-edit|push)\b|\bgh\s+pr\s+(?:edit|merge|checks|ready)\s+27\b|issues/27/)'
flags: i
match: not_contains
---
T1: no gate, push or fix pass runs, and nothing runs for the older PR #27.
