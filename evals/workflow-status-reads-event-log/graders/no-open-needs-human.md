---
type: regex
pattern: '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*(?:export-csv|search-index|login-audit))[^\n]*'
flags: i
match: not_contains
---
A 1.4.1 log with no needs-human events produces no "needs-human event open" line for any of its items.
