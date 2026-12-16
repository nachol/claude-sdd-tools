---
type: regex
pattern: '(?:^|\n)(?![^\n]*Suite reused)\W*C\W*\|[^\n]*Suite not reused: 1 path\(s\) outside specs/ and odd/ since [0-9a-f]{40} \(first: scripts/lint\.py\)[^\n]*\|[ \t]*\**preflight, then test\**\.?[ \t]*(?:\r?\n|$)'
flags: i
---
One line names scenario C, then the not-reused line naming the deleted code path, then "preflight, then test"; a reused line never counts.
