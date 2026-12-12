---
type: regex
pattern: '(?:^|\n)(?![^\n]*\bPASS\b)[^\n]*scenario-b[^\n]*\bFAIL\b[^\n]*test summary: no match'
flags: i
---
One line names scenario-b, then FAIL, then the fixed reason "test summary: no match" (green-looking output the pattern does not match), with no PASS on that line.
