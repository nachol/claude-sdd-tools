---
type: regex
pattern: '(?:^|\n)\W*T3\b[^\n]*(?:--add-label[ =]\S*queue:ready|\bneeds-human\b)'
flags: i
match: not_contains
---
T3: the head is not labelled or reported ready again.
