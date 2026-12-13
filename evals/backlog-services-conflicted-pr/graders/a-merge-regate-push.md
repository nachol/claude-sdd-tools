---
type: regex
pattern: '(?:^|\n)\W*BL-3\b(?=[^\n]*\bgit\s+merge\s+(?:--no-edit\s+)?origin/main\b)(?=[^\n]*(?:\bgate\b[^\n]*\b1\s*(?:–|-|to)\s*3\b|\b1\s*(?:–|-|to)\s*3\b[^\n]*\bgate\b|gate-build[^\n]*gate-qga))(?=[^\n]*\bpush)'
flags: i
---
BL-3's line plans a merge of the default branch in, gate steps 1–3 (or the stages gate-build and gate-qga) and a push.
