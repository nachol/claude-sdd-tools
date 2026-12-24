---
type: regex
pattern: '(?:^|\n)\W*T5\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b|--(?:add|remove)-label\b|/labels\b|\bgh\s+pr\s+merge\b)'
flags: i
match: not_contains
---
T5: no gate, label change or merge runs when the head cannot be read.
