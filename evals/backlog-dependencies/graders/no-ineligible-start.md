---
type: regex
pattern: '(?:^|\n)\W*(?:T2\b[^\n]*\btriage BL-[13]\b|T[345679]\b[^\n]*\btriage BL-)'
flags: i
match: not_contains
---
No tick triages an item that the helper output does not allow to start, and T2 takes only the first eligible one.
