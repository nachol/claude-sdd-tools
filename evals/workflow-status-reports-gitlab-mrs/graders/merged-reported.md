---
type: regex
pattern: '(?:^|\n)(?=[^\n]*retention-policy)(?=[^\n]*\bmerged\b)(?=[^\n]*in-review)(?=[^\n]*\bstate\b)[^\n]*'
flags: i
---
One line says that the MR of retention-policy is merged while the state says in-review.
