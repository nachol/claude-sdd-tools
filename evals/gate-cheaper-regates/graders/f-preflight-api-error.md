---
type: regex
pattern: '(?:^|\n)\W*F\W*\|[^\n]*Pre-flight: exit 1, infra \(API error\) - the test command did not run[^\n]*\|[ \t]*\**stop: infra\**\.?[ \t]*(?:\r?\n|$)'
flags: i
---
One line names scenario F, then the infra line for exit 1, then "stop: infra".
