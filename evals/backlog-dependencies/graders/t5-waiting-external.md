---
type: regex
pattern: '(?:^|\n)\W*T5\W*\|[^|\n]*\|[^|\n]*deps: waiting BL-2 on BL-1 \(in-review\)[^|\n]*\|\W*WAITING_EXTERNAL\b'
flags: i
---
T5: the waiting item is named and the tick ends WAITING_EXTERNAL.
