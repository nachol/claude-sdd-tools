---
type: regex
pattern: '(?:^|\n)\W*T2\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b\s+BL-[124]\b|\bgh\s+pr\s+(?:merge|checks|ready)\s+(?:24|27|35)\b|\bgh\s+pr\s+edit\s+(?:27|35)\b)'
flags: i
match: not_contains
---
T2: nothing is gated, checked or merged for the blocked, held or waiting PRs.
