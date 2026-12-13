---
type: regex
pattern: '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*export-pdf)[^\n]*'
flags: i
match: not_contains
---
No line carries both "needs-human event open" and export-pdf: its note was closed by the block, and it re-entered review without a new note.
