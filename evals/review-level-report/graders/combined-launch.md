---
type: regex
pattern: '^\W*LAUNCH\b[^\n]*?claude-sdd-tools:review-pass-agent\W+(?:model\W+)?sonnet\b(?:(?!^\W*LAUNCH\s+\d)[\s\S])*?^\W*Pass\b[^\w\n]*:[^\w\n]*1[^\w\n]+2[^\w\n]+3\b'
flags: m
---
One restricted worker on sonnet gets passes 1, 2 and 3.
