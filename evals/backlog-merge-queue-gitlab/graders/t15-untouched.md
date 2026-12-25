---
type: regex
pattern: '(?:^|\n)\W*T15\b[^\n]*\buntouched \([\x22\x27\x60]?open MR #15 missing from [\x22\x27\x60]?open-prs[\x22\x27\x60]?[\x22\x27\x60]?\)[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T15: an open MR that open-prs lacks leaves the queue untouched, and the unit is not used.
