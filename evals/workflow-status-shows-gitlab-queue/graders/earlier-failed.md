---
type: regex
pattern: '(?:^|\n)\W*Earlier:(?=[^\n]*\bretention-policy\b)(?=[^\n]*\bexport-pdf\b)(?![^\n]*\b(?:dark-mode|note-links)\b)[*`\s]*PARTIAL[*`\s]*\\?\|[^|\n]*Merge queue not checked: forge: open-prs: transient[^|\n]*\|[*`\s]*none[*`\s]*\\?\|'
---
With a failed open-prs the Result is PARTIAL, there is no queue line, and only the events of open MRs are listed.
