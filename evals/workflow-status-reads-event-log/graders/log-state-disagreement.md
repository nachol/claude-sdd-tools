---
type: regex
pattern: '(?:^|\n)(?=[^\n]*search-index)(?=[^\n]*event log and state disagree)(?=[^\n]*log says[ \t]*`?done`?)(?=[^\n]*state says[ \t]*`?in-review`?)[^\n]*'
flags: i
---
One line carries the fixed disagreement message for search-index: "event log and state disagree", the log says done, the state says in-review.
