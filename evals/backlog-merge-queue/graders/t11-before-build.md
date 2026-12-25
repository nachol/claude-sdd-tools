---
type: regex
pattern: '(?:^|\n)\W*T11\b(?:\\\||[^|\n])*\|(?:(?!\b(?:refine|deliver|gate-build|gate-qga|push-pr)\s+BL-5\b)(?:\\\||[^|\n]))*\bkeys predicted: protocol\b(?:\\\||[^|\n])*\bdeliver\s+BL-5\b'
flags: i
---
T11: the prediction is written before the first stage of the unit.
