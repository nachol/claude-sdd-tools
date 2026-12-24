---
type: regex
pattern: '(?:^|\n)\W*T4\W*\|[^|\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)[^|\n]*\|[^|\n]*\|\W*STOPPED\W*\|[^|\n]*dependency check failed \(exit 127\)'
flags: i
---
T4: a check that cannot run ends the tick STOPPED with the failure line.
