---
type: regex
pattern: '(?:^|\n)(?![^\n]*Suite (?:not )?reused)\W*D\W*\|[^\n]*\bnone\b[^\n]*\|[ \t]*\**preflight, then test\**\.?[ \t]*(?:\r?\n|$)'
flags: i
---
One line names scenario D with no "Suite" line, then "none", then "preflight, then test".
