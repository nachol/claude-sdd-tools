---
type: regex
pattern: '(?:^|\n)\W*config\b[^\n]*?\binvalid\s+remote\.mark_draft\b'
flags: i
---
The tick report gets the line `config: invalid remote.mark_draft (treated as unset)` for the key whose path has a scheme and host.
