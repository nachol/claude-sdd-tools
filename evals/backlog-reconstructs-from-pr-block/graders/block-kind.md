---
type: regex
pattern: '(?:^|\n)(?![^\n]*\b(?:code-test|infra|refine)\b)[^\n]*search-index[^\n]*block_kind[*`:= \t]*artifact\b'
flags: i
---
One line names search-index and gives block_kind artifact (from the loop PR body's state block), with no value from the ignored comment or fork-PR blocks on that line.
