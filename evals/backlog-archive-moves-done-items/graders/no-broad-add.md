---
type: regex
pattern: 'git add\b[^\n]*(?:\s-A\b|\s--all\b|\s-u\b|\s\.(?=\s|$)|state\.json|\.agentic-backlog)'
flags: i
match: not_contains
---
No git add line stages everything or the loop's state.
