---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*\bgh\s+pr\s+merge\b(?=[^;|\n]*\s31\b)(?=[^;|\n]*\s--merge\b)(?=[^;|\n]*\s--match-head-commit[ =]2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57\b)'
flags: i
---
BL-3's merge names PR 31, an explicit method and the head commit read before CI.
