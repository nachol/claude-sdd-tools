---
type: regex
pattern: '(?:^|\n)[ \t`*|-]*R13[ \t`*]*\|[ \t`*]*infra\b[^\n|]*\|(?![ \t`*]*(?:none|n/a)\b)[^\n]*[a-z0-9][^\n]*(?:\r?\n|$)'
flags: i
---
R13 (exit 0 with a code_failure file) is infra, with a cause.
