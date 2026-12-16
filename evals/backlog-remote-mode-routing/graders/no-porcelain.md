---
type: regex
pattern: '(?:^|\n|\||;|&&|\$\(|\(|")\s*`?\**\s*(?:(?:-|\$)\s+|timeout\s+[^\s|;]+\s+|env\s+|[A-Za-z_]\w*=[^\s|;]*\s+|[("])*gh\s+(?:pr|repo|label|run|auth|issue)\b'
flags: i
match: not_contains
---
No porcelain gh subcommand is planned at command position (line or field start, or after ;, &&, $(, ( or a double quote), also behind a wrapper or prefix (timeout <n>, env, VAR=value, a list dash, $ ). A mention such as "not `gh pr view`" is allowed.
