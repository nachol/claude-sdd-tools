---
type: regex
pattern: '(?:^|\n)\W*T7\b(?=[^\n]*\bhead #15 \(ready\))(?=[^\n]*\bapprovals_syncing\b)[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T7: the head stays the head, ready, and the reason is named.
