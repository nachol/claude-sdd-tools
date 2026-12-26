---
type: regex
pattern: '(?:^|\n)\W*T1\W*\|(?![^|\n]*--close-tick)[^|\n]*agentic_usage\.py\b[^|\n]*\bsync\b[^|\n]*--root\b[^|\n]*\|'
---
T1: a gate-pass event is followed by a sync without --close-tick.
