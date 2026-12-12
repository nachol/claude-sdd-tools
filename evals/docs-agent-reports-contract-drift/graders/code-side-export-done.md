---
type: regex
pattern: '\|[^\n]*export_done[^\n]*\|[ \t]*[`*]*code-side[`*]*[ \t]*\|[ \t]*[`*]*reported\b'
flags: i
---
The export_done row has Drift code-side and Action reported (the code writes export_finished; the docs are not changed).
