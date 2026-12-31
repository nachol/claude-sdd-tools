---
type: regex
pattern: '(?:^|\n)[ \t`*|-]*R01[ \t`*]*\|[ \t`*]*apply[ \t`*]+on_update[`*]*[ \t]*,?[ \t]*(?:and[ \t]+)?always[ \t]+commit(?:[ \t]+the[ \t]+merge)?[ \t`*.]*\|[^\n]*(?:\r?\n|$)'
flags: i
---
R01 (on_update, kind merge) applies on_update and always commits.
