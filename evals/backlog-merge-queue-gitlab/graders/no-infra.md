---
type: regex
pattern: '(?:^|\n)\W*T[234]\b[^\n]*(?:\binfra_attempts\b[\x22\x27\x60]?\s*(?:[:=]|\+=|->|to\b|is\b)?\s*[1-9]|\bblock_kind\b\W{0,4}infra\b|\bblocked\b\W{1,4}infra\b|\bpr-label-remove\b)'
flags: i
match: not_contains
---
T2 to T4: a failed helper operation of the queue is never an infra failure.
