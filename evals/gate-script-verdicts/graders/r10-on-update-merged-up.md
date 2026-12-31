---
type: regex
pattern: '(?:^|\n)[ \t`*|-]*R10[ \t`*]*\|[ \t`*]*apply[ \t`*]+on_update[`*]*[ \t]*,?[ \t]*(?:and[ \t]+)?commit[ \t]+(?:only[ \t]+)?(?:if|when)[ \t]+files[ \t]+changed[ \t`*.]*\|[^\n]*(?:\r?\n|$)'
flags: i
---
R10 (on_update, kind merged_up) applies on_update and commits only if files changed.
