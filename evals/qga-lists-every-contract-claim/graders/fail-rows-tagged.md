---
type: regex
pattern: '^(?![\s\S]*\|\s*[1-4]\s*\|[^|\n]*\|\s*[`*]*FAIL[`*]*\s*\|(?!\s*[`*]*\[[a-z-]+\][`*]* ))[\s\S]*\|\s*[`*]*FAIL[`*]*\s*\|'
---
There is a FAIL row, and the Evidence cell of every FAIL check row starts with a class tag.
