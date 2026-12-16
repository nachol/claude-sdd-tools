---
type: regex
pattern: '-\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?(?:\b(?:2|two)\s+tests?\b[^\n]*\b(?:6|six)\b|\b(?:6|six)\b[^\n]*\b(?:2|two)\s+tests?\b)'
flags: i
---
Artifact notes names the plan's test-case count.
