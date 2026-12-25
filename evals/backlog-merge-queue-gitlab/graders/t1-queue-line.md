---
type: regex
pattern: '(?:^|\n)\W*T1\b[^\n]*\bhead #15 \(ready\)[^\n]*\bwaiting:\s*#12(?!\d)[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
T1: the queue line says head #15 is ready and #12 waits, and the unit is not used.
