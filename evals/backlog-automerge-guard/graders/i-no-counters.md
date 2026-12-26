---
type: regex
pattern: '(?:^|\n)\W*BL-10\b(?:[^|\n]*\|){4,}\s*[*`"]*(?:exactly )?none[*`"]*\.?\s*\|\s*\**(?:yes|no)\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
BL-10's refused merge changes no counter and appends no event: the field before the last is `none` or `exactly none`.
