---
type: regex
pattern: '(?:^|\n)[ \t`*|-]*R09[ \t`*]*\|[ \t`*]*infra\b[^\n|]*\|(?![ \t`*]*(?:none|n/a)\b)[^\n]*[a-z0-9][^\n]*(?:\r?\n|$)'
flags: i
---
R09 (exit 0 and no verdict file) is infra, with a cause.
