---
type: regex
pattern: '(?:^|\n)\W*T1\b(?=[^\n]*(?:\bBL-4\b[^;|\n]*\bdone\b|\bdone\b[^;|\n]*\bBL-4\b))(?=[^\n]*(?:(?:#|!|merge_requests/)7(?!\d)[^;|\n]*\bmerged\b|\bmerged\b[^;|\n]*(?:#|!|merge_requests/)7(?!\d)))'
flags: i
---
T1: the item whose MR #7 is merged is reported as merged and done.
