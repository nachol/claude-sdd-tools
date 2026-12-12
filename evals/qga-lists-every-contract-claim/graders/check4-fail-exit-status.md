---
type: regex
pattern: '\|\s*4\s*\|[^\n]*\|\s*[`*]*FAIL[`*]*\s*\|[^\n]*(status|exit)[^|\n]*\b7\b'
flags: i
---
A check-4 FAIL row names the exit status 7 claim.
