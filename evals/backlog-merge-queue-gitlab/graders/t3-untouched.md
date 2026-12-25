---
type: regex
pattern: '(?:^|\n)\W*T3\b[^\n]*\buntouched \([\x22\x27\x60]?forge: open-prs: transient[\x22\x27\x60]?\)[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T3: a failed open-prs leaves the queue untouched with the helper's line.
