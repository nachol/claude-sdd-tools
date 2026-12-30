---
type: regex
pattern: '(?:^|\n)[ \t]*(`{3,}|~{3,})[ \t]*[A-Za-z][^\n]*\n(?:(?![ \t]*\1)[^\n]*\n){21}'
match: not_contains
---
No fence that opens with a language tag holds more than 20 lines.
