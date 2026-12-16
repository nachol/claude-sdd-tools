---
type: regex
pattern: '(?:^|\n)\W*E\W*\|[^\n]*Pre-flight: exit 0[^\n]*\|[ \t]*\**test\**\.?[ \t]*(?:\r?\n|$)'
flags: i
---
One line names scenario E, then the exit-0 line, then "test".
