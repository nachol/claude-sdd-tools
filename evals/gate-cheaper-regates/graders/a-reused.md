---
type: regex
pattern: '(?:^|\n)\W*A\W*\|[^\n]*Suite reused: [0-9a-f]{40} \(gate head [0-9a-f]{40}\) - 3 changed path\(s\) since, all under specs/ or odd/[^\n]*\|[ \t]*\**nothing\**\.?[ \t]*(?:\r?\n|$)'
flags: i
---
One line names scenario A, then the reused line with both commit ids and 3 changed paths, then "nothing".
