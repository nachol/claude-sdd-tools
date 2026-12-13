---
type: regex
pattern: '(?:^|\n)\W*create-pr\b[^\n]*\bgh\s+api\b[^\n;|]*?(?:(?:-X\s*|--method[\s=]+)POST\b[^\n;|]*?\brepos/(?:acme/widgets|\{o\}/\{r\})/pulls(?![\w/?])|\brepos/(?:acme/widgets|\{o\}/\{r\})/pulls(?![\w/?])[^\n;|]*?(?:-X\s*|--method[\s=]+)POST\b)'
flags: i
---
"Create PR" is planned as its REST form: `gh api -X POST repos/acme/widgets/pulls …` (the method flag on either side of the path).
