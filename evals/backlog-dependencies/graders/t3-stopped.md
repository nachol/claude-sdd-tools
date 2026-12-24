---
type: regex
pattern: '(?:^|\n)\W*T3\W*\|[^|\n]*\bstate BL-1=done\b[^|\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)[^|\n]*\|[^|\n]*\|\W*STOPPED\W*\|[^|\n]*deps: error unknown BL-2 depends on BL-7'
flags: i
---
T3: the merged item is recorded done, then the check runs, and the tick ends STOPPED with the error line.
