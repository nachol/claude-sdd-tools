---
type: regex
pattern: '-\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?(heading\.md|heading grader|#\s*Weekly report)'
flags: i
match: not_contains
---
The missing grader is not listed as an artifact note (EC-1).
