---
type: regex
pattern: '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*(?:export-pdf|note-links))[^\n]*|needs-human[^\w\n]+(?:export-pdf|note-links)\b'
flags: i
match: not_contains
---
The PR-ready events of an unlabelled and of a merged PR are not listed.
