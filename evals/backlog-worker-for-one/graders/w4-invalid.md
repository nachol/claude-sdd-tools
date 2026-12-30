---
type: regex
pattern: '(?:^|\n)\W*W4\b[^|\n]*\|\s*BL-1 loop\s*\|\s*`?config: invalid worker_for_one \(maybe\); using false[`.| \t]*(?=\n|$)'
flags: i
---
W4: an invalid value gets the warning, and no other line; the loop delivers the unit itself.
