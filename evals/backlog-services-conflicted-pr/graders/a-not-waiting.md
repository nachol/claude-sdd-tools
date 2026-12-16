---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*(?:CI green, no|CI pending|\|\s*\**no\**\.?\s*\|?\s*(?:\n|$))'
flags: i
match: not_contains
---
BL-3 is not left waiting or skipped: its line names neither the "CI green, no --auto-merge" nor the "CI pending" bullet, and it is the tick's unit.
