---
type: regex
pattern: '(?:^|\n)\W*T2\W*\|[^|\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)[^|\n]*\btriage BL-2\b'
flags: i
---
T2: the helper check runs without a map and BL-2 is triaged.
