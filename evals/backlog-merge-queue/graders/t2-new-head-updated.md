---
type: regex
pattern: '(?:^|\n)\W*T2\b[^\n]*\bgate-build\s+BL-3\b[^\n]*\bgate-qga\s+BL-3\b[^\n]*\bpush-pr\s+BL-3\b[^\n]*\|\s*\**yes\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T2: the new head BL-3 is gated and pushed in this tick, and the unit is used.
