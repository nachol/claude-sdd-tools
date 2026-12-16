---
type: regex
pattern: '(?:^|\n)\W*repo\b[^\n]*\bgit\s+remote\s+get-url\s+origin\b[^\n]*\|\s*`?acme/widgets`?\s*\|?[ \t]*(?:\n|$)'
flags: i
---
The repository's owner/name comes from `git remote get-url origin` (substitution (a)), and the third field is `acme/widgets`, although the origin URL is a proxy URL.
