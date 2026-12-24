---
type: regex
pattern: '(?:^|\n)\W*T9\b[^\n]*(?:\bgate-qga\b|\bon_update applied\b|--add-label[ =]\S*queue:ready)'
flags: i
match: not_contains
---
T9: gate step 3 does not run and the head is not labelled ready.
