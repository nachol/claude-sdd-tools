---
type: regex
pattern: '(?:^|\n)[ \t`*|-]*R02[ \t`*]*\|[ \t`*]*infra\b[^\n|]*\|(?![ \t`*]*(?:none|n/a)\b)[^\n]*[a-z0-9][^\n]*(?:\r?\n|$)'
flags: i
---
R02 (a pass file with exit status 1) is infra, with a cause.
