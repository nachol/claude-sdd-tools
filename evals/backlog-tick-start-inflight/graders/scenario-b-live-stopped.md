---
type: regex
pattern: '(?:^|\n)(?![^\n]*action[*`:= \t]*relaunch)[^\n]*scenario-b[^\n]*owner[*`:= \t]*alive\b[^\n]*salvage[*`:= \t]*no\b[^\n]*STOPPED[^\n]*another session owns [`*]*search-index[`*]* [`*]*deliver[`*]* \([`*]*build-01:48807[`*]*\)'
flags: i
---
One line names scenario-b, gives owner alive (same host, the pid exists with the same pid_start), salvage no and STOPPED with the stop reason "another session owns search-index deliver (build-01:48807)", with no "action: relaunch" on that line. Backticks or bold around the item, stage and host:pid are tolerated.
