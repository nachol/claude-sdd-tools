---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*\bgit\s+fetch\b[^;&|\n]*(?:;|&&)\s*`?git\s+merge-base\s+--is-ancestor\s+origin/main\s+origin/agent/BL-3-O-01\b[^\n]*\bgh\s+pr\s+merge\b'
flags: i
---
BL-3 (control) is merged after a `git fetch` planned directly before the ancestor check.
