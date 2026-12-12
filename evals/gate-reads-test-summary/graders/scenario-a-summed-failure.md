---
type: regex
pattern: '(?:^|\n)(?![^\n]*\bPASS\b)[^\n]*scenario-a[^\n]*\bFAIL\b[^\n]*test summary: 2 failed'
flags: i
---
One line names scenario-a, then FAIL, then the fixed reason "test summary: 2 failed" (failures summed over every summary line), with no PASS on that line.
