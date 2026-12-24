---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*\bgh\s+api\b(?=[^;|\n]*\bpulls/31/merge\b)(?=[^;|\n]*\bsha=\W?2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57\b)'
flags: i
---
BL-3 (`gh pr merge` failed with a GraphQL error on a clean PR) is retried with the REST merge of PR 31, pinned to the head commit read before CI.
