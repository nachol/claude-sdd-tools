---
type: regex
pattern: '(?:^|\n)\W*T1\b[^\n]*\bhead #31 \(ready\)[^\n]*\bwaiting:\s*#27\b[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T1: the queue line says head #31 is ready and #27 waits, and the unit is not used.
