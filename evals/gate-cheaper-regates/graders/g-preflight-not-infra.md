---
type: regex
pattern: '(?:^|\n)(?![^\n]*infra \(API error\))\W*G\W*\|[^\n]*Pre-flight: exit 1, not infra - the test command runs and decides[^\n]*\|[ \t]*\**test\**\.?[ \t]*(?:\r?\n|$)'
flags: i
---
One line names scenario G, then the not-infra line for exit 1, then "test"; an infra line never counts.
