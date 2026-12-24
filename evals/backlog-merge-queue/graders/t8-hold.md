---
type: regex
pattern: '(?:^|\n)\W*T8\b[^\n]*(?:\bgh\s+pr\s+edit\s+31\b[^;|\n]*--add-label[ =]\S*queue:hold|issues/31/labels\b[^;|\n]*queue:hold)[^\n]*\bon hold:\s*#31\b[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T8: the head whose merge is refused is put on hold and the unit is not used.
