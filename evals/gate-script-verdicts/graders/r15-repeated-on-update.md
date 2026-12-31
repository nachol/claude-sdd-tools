---
type: regex
pattern: '(?:^|\n)[ \t`*|-]*R15[ \t`*]*\|[ \t`*]*infra\b[^\n|]*\|(?![ \t`*]*(?:none|n/a)\b)[^\n]*[a-z0-9][^\n]*(?:\r?\n|$)'
flags: i
---
R15 (the same on_update a second time) is an infra failure with a recorded cause.
