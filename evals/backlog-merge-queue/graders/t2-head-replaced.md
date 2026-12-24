---
type: regex
pattern: '(?:^|\n)\W*T2\b[^\n]*(?:\bgh\s+pr\s+edit\s+24\b[^;|\n]*--remove-label[ =]\S*queue:head|DELETE\s+\S*issues/24/labels/queue(?::|%3A)head)[^\n]*(?:\bgh\s+pr\s+edit\s+31\b[^;|\n]*--add-label[ =]\S*queue:head|issues/31/labels\b[^;|\n]*queue:head)'
flags: i
---
T2: queue:head is removed from the blocked draft #24 and then added to #31.
