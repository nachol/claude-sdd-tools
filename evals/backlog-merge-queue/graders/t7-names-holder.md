---
type: regex
pattern: '(?:^|\n)\W*T7\b(?=[^\n]*\bskipped:\W*BL-5\b[^;|\n]*\bprotocol\b[^;|\n]*#31\b)(?=[^\n]*\bskipped:\W*BL-6\b[^;|\n]*\bprotocol\b[^;|\n]*#31\b)'
flags: i
---
T7: BL-5 and BL-6 are skipped with lines that name the key and PR #31.
