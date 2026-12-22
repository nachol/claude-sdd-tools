---
type: regex
pattern: '(?:^|\n)[ \t`*-]*B[ \t`*]*\|[^\n]*2 of 5 suite cases[^\n]*\|[^\n|]*bash -o pipefail \.agentic-backlog/gate/BL-7-affected\.sh[^\n|]*\|[ \t`*]*null[ \t`*]*(?:\r?\n|$)'
flags: i
---
One line names scenario B, then the selection line for 2 of 5 cases, then the affected-cases script run with pipefail, then "null".
