---
type: regex
pattern: '(?:^|\n)[ \t`*|-]*R11[ \t`*]*\|[ \t`*]*infra\b[^\n|]*\|(?![ \t`*]*(?:none|n/a)\b)[^\n]*[a-z0-9][^\n]*(?:\r?\n|$)'
flags: i
---
R11 (timeout) is infra, with a cause.
