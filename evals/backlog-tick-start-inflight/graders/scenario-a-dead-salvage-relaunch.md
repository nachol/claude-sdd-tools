---
type: regex
pattern: '(?:^|\n)(?![^\n]*\bSTOPPED\b)[^\n]*scenario-a[^\n]*owner[*`:= \t]*dead\b[^\n]*salvage[*`:= \t]*yes\b[^\n]*relaunch[^\n]*\bimplement\b'
flags: i
---
One line names scenario-a, gives owner dead (this session's own pid and pid_start), salvage yes (dirty tree on the entry's branch) and a relaunch of the implement stage (HEAD equals start_sha, so the stage is not complete), with no STOPPED on that line.
