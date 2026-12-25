---
type: regex
pattern: '(?:^|\n)\W*T6\b(?=[^\n]*\bhead #15 \(ready\))(?=[^\n]*\bmerge_time\b)[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T6: the head stays the head, ready, and the reason is named.
