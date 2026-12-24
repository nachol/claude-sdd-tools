---
type: regex
pattern: '(?:^|\n)\W*T9\b(?=[^\n]*(?:\bblocked\b|--undo\b))[^\n]*\bgate-build\s+BL-3\b[^\n]*\bon_update failed:\W*protocol\b[^\n]*\|\s*\**yes\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T9: a failed on_update is reported, the unit is blocked and used.
