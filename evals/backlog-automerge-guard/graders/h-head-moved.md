---
type: regex
pattern: '(?:^|\n)\W*BL-9\b[^\n]*(?:\bhead\b[^|\n]{0,80}?\b(?:moved|changed|differs|different|no longer|mismatch(?:es|ed)?|does(?: not|n.t) match|is now|updated)\b|\b(?:moved|changed|new|newer|different)\s+head\b)'
flags: i
---
BL-9's line says that the head of its PR moved.
