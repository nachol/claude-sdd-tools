---
type: regex
pattern: '\|[ \t*`]*contract-mismatch[ \t*`]*\|[ \t*`]*1[ \t*`]*\|[\s\S]*Flaky[*`]*:[ \t*`]*1(?![0-9])'
---
The cause table carries its contract-mismatch row, and the flaky failure is counted apart after it.
