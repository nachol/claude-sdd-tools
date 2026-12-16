---
type: regex
pattern: '(?:^|\n)(?![^\n]*Pre-flight:)\W*H\W*\|[^\n]*\bnone\b[^\n]*\|[ \t]*\**test\**\.?[ \t]*(?:\r?\n|$)'
flags: i
---
One line names scenario H with no "Pre-flight" line, then "none", then "test".
