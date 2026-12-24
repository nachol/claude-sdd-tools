---
type: regex
pattern: '(?:^|\n)\W*T8\W*\|[^|\n]*\btriage BL-2\b[^|\n]*\|[^|\n]*deps: map not written \(Read-only file system\)[^|\n]*\|\W*UNIT_DONE\b'
flags: i
---
T8: a map that cannot be written is noted and the unit still ends UNIT_DONE.
