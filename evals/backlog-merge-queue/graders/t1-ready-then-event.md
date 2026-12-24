---
type: regex
pattern: '(?:^|\n)\W*T1\b[^\n]*(?:\bgh\s+pr\s+edit\s+31\b[^;|\n]*--add-label[ =]\S*queue:ready|issues/31/labels\b[^;|\n]*queue:ready)[^\n]*\bneeds-human\s+manual-step\b'
flags: i
---
T1: the sticky head #31 gets queue:ready and then one needs-human manual-step event.
