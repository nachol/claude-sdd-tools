---
type: regex
pattern: '(?:^|\n)[ \t`*-]*D[ \t`*]*\|[^\n]*0 of 5 suite cases[^\n]*\|[ \t`*]*none[ \t`*]*\|[ \t`*]*1{40}[ \t`*]*(?:\r?\n|$)'
flags: i
---
One line names scenario D, then the selection line for 0 of 5 cases, then "none", then the unchanged suite_head of 40 ones.
