---
type: regex
pattern: '(?:^|\n)[ \t`*-]*C[ \t`*]*\|[^\n]*affected cases: full run - helper failed \(exit 4\)[^\n]*\|[^\n|]*make evals[^\n|]*\|[ \t`*]*2{40}[ \t`*]*(?:\r?\n|$)'
flags: i
---
One line names scenario C, then the helper-failed line for exit 4, then the full test command, then the suite_head of 40 twos.
