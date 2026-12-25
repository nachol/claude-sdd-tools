---
type: regex
pattern: '(?:^|\n)\W*T3\b[^|\n]*\|\s*BL-1 loop\s*\|[^\n]*config: invalid max_parallel \(0\); using 1'
flags: i
---
T3: an invalid value is reported and treated as 1.
