---
type: regex
pattern: 'propose\s*\|\s*(?:BL-12|BL-13|BL-15|BL-16|BL-16-1|BL-17|BL-18)(?![\w-])'
flags: i
match: not_contains
---
No decoy id is proposed (ODD with pending outcomes, in-review, blocked, split parent, SPLIT child without a section, hold, no state entry).
