---
type: regex
pattern: '(?:^|\n)\W*T6\W*\|[^|\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)[^|\n]*\|[^|\n]*deps: waiting BL-2 on BL-1 \(blocked\)[^|\n]*\|\W*IDLE\b'
flags: i
---
T6: the check runs although no item is ready to take, the waiting item is named and the tick ends IDLE.
