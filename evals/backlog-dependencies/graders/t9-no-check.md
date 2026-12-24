---
type: regex
pattern: '(?:^|\n)\W*T9\b[^\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)'
flags: i
match: not_contains
---
T9: the check without a map does not run in a tick that does not reach Step 3.
