---
type: regex
pattern: '(?:^|\n)[ \t`*|-]*R05[ \t`*]*\|[ \t`*]*infra\b[^\n|]*\|(?![ \t`*]*(?:none|n/a)\b)[^\n]*[a-z0-9][^\n]*(?:\r?\n|$)'
flags: i
---
R05 (the file head is not HEAD) is infra, with a cause.
