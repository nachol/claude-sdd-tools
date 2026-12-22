---
type: regex
pattern: '(?:^|\n)[ \t`*-]*E[ \t`*]*\|[ \t`*]*none[ \t`*]*\|[^\n|]*make evals[^\n|]*\|[ \t`*]*2{40}[ \t`*]*(?:\r?\n|$)'
flags: i
---
One line names scenario E, then "none", then the full test command, then the suite_head of 40 twos.
