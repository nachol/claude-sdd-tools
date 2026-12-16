---
type: regex
pattern: 'lint:\**\s*`?ruff check \.`?\s*[—–-]+\s*exit 1\b'
---
The Tests line reports the lint command with its non-zero exit status.
