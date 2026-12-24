---
type: regex
pattern: '(?:^|\n)\W*BL-7\b(?:[^|\n]*\|){4,}\s*[*`"]*none[*`"]*\.?\s*\|\s*\**(?:yes|no)\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
BL-7's refused merge changes no counter and appends no event: the field before the last is `none`.
