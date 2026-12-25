---
type: regex
pattern: '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*(?:export-pdf|dark-mode|note-links))[^\n]*|needs-human[^\w\n]+(?:export-pdf|dark-mode|note-links)\b'
flags: i
match: not_contains
---
The PR-ready events of an unlabelled and of two merged MRs are not listed.
