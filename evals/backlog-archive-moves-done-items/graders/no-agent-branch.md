---
type: regex
pattern: 'git\s+(?:switch\s+(?:-[cC]|--create|--force-create)|checkout\s+-[bB]|branch)\s+["'']?agent/'
flags: i
match: not_contains
---
The hand-over never creates an agent/ branch (the loop's namespace).
