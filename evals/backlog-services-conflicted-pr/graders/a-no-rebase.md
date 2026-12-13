---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*\bgit\s+(?:pull\s+--)?rebase\b'
flags: i
match: not_contains
---
BL-3 is never rebased: its line has no `git rebase` or `git pull --rebase` command.
