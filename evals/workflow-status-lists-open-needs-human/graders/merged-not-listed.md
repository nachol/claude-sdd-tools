---
type: regex
pattern: '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*tag-filter)[^\n]*'
flags: i
match: not_contains
---
No line carries both "needs-human event open" and tag-filter: its note was closed by the merge.
