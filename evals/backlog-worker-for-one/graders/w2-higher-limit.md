---
type: regex
pattern: '(?:^|\n)\W*W2\b[^|\n]*\|\s*BL-1 worker\s*\|[^\n]*parallel: wait BL-2 \(conflict key protocol with BL-1\)'
flags: i
---
W2: under a higher limit a batch of one also goes to a worker; BL-2 waits for the shared key.
