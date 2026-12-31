---
type: regex
pattern: '(?:^|\n)[ \t`*|-]*R07[ \t`*]*\|[ \t`*]*infra\b[^\n|]*\|(?![ \t`*]*(?:none|n/a)\b)[^\n]*[a-z0-9][^\n]*(?:\r?\n|$)'
flags: i
---
R07 (exit 4) is infra, with a cause.
