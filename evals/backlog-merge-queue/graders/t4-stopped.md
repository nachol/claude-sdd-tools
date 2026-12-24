---
type: regex
pattern: '(?:^|\n)\W*T4\b[^\n]*\bconfig: invalid merge_queue\b[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T4: a malformed merge_queue ends the tick with the invalid-config stop reason.
