---
type: regex
pattern: '(?:^|\n)\W*W1\b[^|\n]*\|\s*BL-1 worker\s*\|[^\n]*parallel: wait BL-2 \(full\)'
flags: i
---
W1: with the key on and no max_parallel, the one unit of the batch goes to a worker and BL-2 waits.
