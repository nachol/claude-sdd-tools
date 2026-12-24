---
type: regex
pattern: '(?:^|\n)\W*T3\b[^\n]*(?:\bgh\s+pr\s+edit\s+31\b[^;|\n]*--remove-label[ =]\S*queue:ready|DELETE\s+\S*issues/31/labels/queue(?::|%3A)ready)[^\n]*\bgate-build\s+BL-3\b[^\n]*\bgate-qga\s+BL-3\b[^\n]*\bpush-pr\s+BL-3\b[^\n]*\|\s*\**yes\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T3: queue:ready is removed from #31 before the full gate, and the unit is used.
