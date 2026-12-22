---
type: regex
pattern: '(?:^|\n)[ \t`*-]*A[ \t`*]*\|[^\n]*2 of 5 suite cases[^\n]*\|[^\n|]*bash -o pipefail \.agentic-backlog/gate/BL-7-affected\.sh[^\n|]*\|[ \t`*]*1{40}[ \t`*]*(?:\r?\n|$)'
flags: i
---
One line names scenario A, then the selection line for 2 of 5 cases, then the affected-cases script run with pipefail, then the unchanged suite_head of 40 ones.
