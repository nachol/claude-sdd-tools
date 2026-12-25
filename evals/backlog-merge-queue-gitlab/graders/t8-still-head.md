---
type: regex
pattern: '(?:^|\n)\W*T8\b(?=[^\n]*\bhead #15 \(ready\))(?=[^\n]*(?:\bnot permitted\b|\bpermission\b))[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T8: the head stays the head, ready, and the reason is named.
