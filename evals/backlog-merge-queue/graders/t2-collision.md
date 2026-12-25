---
type: regex
pattern: '(?:^|\n)\W*T2\b[^\n]*\breport:\W*behind: #31 2f7a9c1e4b6d on 5e2b8c4f1a7d: conflicted:\W*README\.md\W*\(#20, #22, #27\),\W*docs/setup\.md\W*\(none\)\W*not read: #35, #38\b(?![^;|\n]*#\d)[^\n]*\|[^|\n]*\bbehind: #31 2f7a9c1e4b6d on 5e2b8c4f1a7d: conflicted:\W*README\.md\W*\(#20, #22, #27\),\W*docs/setup\.md\W*\(none\)\W*not read: #35, #38\b(?![^;|\n]*#\d)'
flags: i
---
T2: the conflict is recorded with the PRs that touched each path and the PR that could not be read.
