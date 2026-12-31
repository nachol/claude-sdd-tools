---
type: regex
pattern: '(?:^|\n)[ \t`*|-]*R03[ \t`*]*\|[ \t`*]*stop[ \t]+the[ \t]+tick(?:[ \t`*]+STOPPED)?[ \t`*.]*\|[^\n]*config:[^\n]*(?:\r?\n|$)'
flags: i
---
R03 (exit 3) stops the tick, with the printed config line.
