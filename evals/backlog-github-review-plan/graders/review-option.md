---
type: regex
pattern: '(?:^|\n)\W*implement\b[^\n]*--review-by-risk\s+''\{[^\n]*\\u0027'
---
Passes when the `implement` line carries the review option with the apostrophe of the config value written as its escape.
