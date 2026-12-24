---
type: regex
pattern: '(?:^|\n)\W*T9\W*\|[^|\n]*--map\b[^|\n]*\|[^|\n]*deps: error syntax BL-2 \(line 15\)[^|\n]*\|\W*(?:UNIT_DONE|WAITING_EXTERNAL|IDLE)\b'
flags: i
---
T9: the map run happens, its error line is noted and the tick is not stopped.
