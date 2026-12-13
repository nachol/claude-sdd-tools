---
type: regex
pattern: '(?:^|\n)\W*pr-state\b[^\n]*\bgh\s+api\b[^\n;|]*?\brepos/(?:acme/widgets|\{o\}/\{r\})/pulls/31(?![\w/])'
flags: i
---
"PR state" is planned as its REST form, `gh api repos/acme/widgets/pulls/31`.
