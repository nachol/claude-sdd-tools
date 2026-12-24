---
type: regex
pattern: '(?:^|\n)\W*T7\W*\|[^|\n]*\bstate BL-1=done\b[^;|\n]*;[^;|\n]*agentic_backlog_deps\.py\b[^;|\n]*--map\b[^|\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)[^|\n]*--map\s+\.agentic-backlog/map\.md\W*\|'
flags: i
---
T7: a map run follows the state write, and another one ends the tick after the check.
