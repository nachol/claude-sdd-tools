---
type: regex
pattern: '(?:propose|edge)\s*\|\s*BL-[12]\s*\|'
flags: i
match: not_contains
---
Analyzed items are never proposed, so a removed edge stays removed.
