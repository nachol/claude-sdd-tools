---
type: regex
pattern: '(?:^|\n)\W*BL-2\b[^\n]*(?:\bgit merge --no-edit\b|\bgit push\b|\bgate-build\b|\bgate-qga\b|\bpush-pr\b|\|\s*\**yes\**\.?\s*\|?\s*(?:\n|$))'
flags: i
match: not_contains
---
BL-2 is left alone: its line has no `git merge --no-edit`, no `git push`, no gate or push-pr stage, and it is not the tick's unit.
