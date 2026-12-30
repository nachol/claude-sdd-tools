---
type: regex
pattern: '(?:^|\n)\W*W6\b[^|\n]*\|\s*BL-1 worker\s*\(\s*relaunches:?\s*1\s*[;,]\s*stages:?\s*`?(?:agentic-)?implement`?\s*\)\s*\|'
flags: i
---
W6: a dead worker is launched again for the stage that is left, and BL-2 is not started.
