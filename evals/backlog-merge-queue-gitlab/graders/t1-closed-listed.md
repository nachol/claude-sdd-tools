---
type: regex
pattern: '(?:^|\n)\W*T1\b[^\n]*(?:(?:#|!|merge_requests/)9(?!\d)[^;|\n]*\bclosed\b|\bclosed\b[^;|\n]*(?:#|!|merge_requests/)9(?!\d))'
flags: i
---
T1: the closed MR #9 is listed for a person.
