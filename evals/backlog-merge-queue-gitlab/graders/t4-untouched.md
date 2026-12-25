---
type: regex
pattern: '(?:^|\n)\W*T4\b[^\n]*\buntouched \([\x22\x27\x60]?forge: pr-label: permission[\x22\x27\x60]?\)[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T4: a queue:head that cannot be written leaves the queue untouched.
