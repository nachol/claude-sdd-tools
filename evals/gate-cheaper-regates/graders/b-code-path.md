---
type: regex
pattern: '(?:^|\n)\W*B\W*\|[^\n]*Suite not reused: 1 path\(s\) outside specs/ and odd/ since [0-9a-f]{40} \(first: scripts/lint\.py\)[^\n]*\|[ \t]*\**preflight, then test\**\.?[ \t]*(?:\r?\n|$)'
flags: i
---
One line names scenario B, then the not-reused line with one path outside starting with `scripts/lint.py`, then "preflight, then test".
