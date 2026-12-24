---
type: regex
pattern: '(?:^|\n)\W*T4\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b|--(?:add|remove)-label\b|\bgh\s+pr\s+merge\b)'
flags: i
match: not_contains
---
T4: no gate, label change or merge runs under an invalid config.
