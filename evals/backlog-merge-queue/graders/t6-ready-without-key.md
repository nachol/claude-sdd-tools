---
type: regex
pattern: '(?:^|\n)\W*T6\b[^\n]*(?:\bgh\s+pr\s+edit\s+31\b[^;|\n]*--add-label[ =]\S*queue:ready|issues/31/labels\b[^;|\n]*queue:ready)[^\n]*\bhead #31 \(ready\)[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T6: a behind, clean, green head that holds no key is labelled ready and the unit is not used.
