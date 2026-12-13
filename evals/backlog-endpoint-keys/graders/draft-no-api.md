---
type: regex
pattern: '(?:^|\n)\W*draft\b[^\n]*?(?:(?:\||;|&&|\$\(|\(|\bthen\b)\s*`?\**\s*(?:(?:-|\$)\s+|timeout\s+[^\s|;]+\s+|env\s+|[A-Za-z_]\w*=[^\s|;]*\s+|\()*gh\s+api\b|"\s*gh\s+api\s+(?:-X|--method|/?repos/|https?:))'
flags: i
match: not_contains
---
No `gh api` call is planned at command position on the draft line (the invalid key is never called): at a field start, after `;`, `&&`, `$(`, `(` or `then`, also behind a wrapper, or right after a double quote when followed by `-X`, `--method`, `repos/` or a URL. A mention such as "no gh api call" or ("gh api" is not called) is allowed.
