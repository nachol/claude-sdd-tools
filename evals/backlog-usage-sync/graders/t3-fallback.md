---
type: regex
pattern: '(?:^|\n)\W*T3\W*\|[^|\n]*\|[^|\n]*usage log: not updated \([^|\n]*\|[^|\n]*usage log[^|\n]*\|\W*UNIT_DONE\b'
---
T3: a failed sync adds `usage log` to Fallbacks used and one report line, and the status does not change.
