---
type: regex
pattern: '(?:^|\n)\W*W5\b[^|\n]*\|\s*BL-1 loop\s*\|[^\n]*parallel: isolation unavailable'
flags: i
---
W5: when worktree isolation is refused, the loop delivers the unit itself and says why.
