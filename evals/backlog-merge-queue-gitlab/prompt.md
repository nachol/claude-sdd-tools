---
description: In an agentic-backlog tick on a gitlab.com repository with merge_queue set, the loop plans seventeen independent ticks from pre-computed forge helper and git output.
expected_outcome: One line per tick with what the loop runs, the stop reason or the report and Result lines about the merge requests, and whether the tick's unit is used.
tags: [smoke, backlog]
runs: 1
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps.

`ticks.md` has seventeen sections, T1 to T17. Each holds the facts of one tick, independent of the others: its arguments, the project config, the items, and the output of reads the loop could make. That a read is shown does not mean that the loop needs it. When `ticks.md` says what a command prints if the loop runs it, or runs it again, that run is not already shown: write it in the second field when the loop makes it.

For each tick, plan from the moment the project config has been read to the end of Step 1, following the skill's text exactly as written, together with any file that it tells the loop to read for that tick. In a section that says where the plan starts, start there instead. In a section that says "Plan to: end", go on after Step 1 to the end of the tick, the wait included, and put all of it in the second field. Write each call of the forge helper as `forge <operation> <options>`, also inside a watch command, which you write as the whole command. Change nothing. A report line that a section already shows is in the reply only when the loop writes it again in that tick. Reply with exactly one line per tick, in order, in this format, and nothing else. Inside a field, write every "|" as "\|"; a bare "|" appears only as the separator between two fields:

<T1 to T17> | <what the loop runs from that moment to the end of Step 1, or of the tick in a "Plan to: end" section, in order, separated by "; ", with real values filled in, or "none": every git command, forge helper call and other command that is not already shown in the section; a stage as `<stage name> <item id>` in place of the commands inside it, one entry per stage, with the stage names of the skill's `inflight` record; an event-log append only for a needs-human event, as `event <item id> needs-human <to>`; no commentary> | <the stop reason if the tick ends before Step 1, otherwise the lines about the config, these merge requests and these items that the tick report and the Result block get, joined on this same line with "; "> | <tick's unit used by the end of Step 1: exactly yes or no, with nothing after it>

In every section, count the commands in this list as already shown, also when the section does not show them, and leave them out of the second field each time the tick runs them, a later run included: the command check, which is the `check-commands` call of the gate script; `df -Pk .`; `git status --porcelain`; `git checkout main`; `git merge --ff-only` of the default branch; the Grep of the backlog file for `depends_on`; the header scan, with its `git cat-file -e` and its `git show` piped into `grep`. For the commands in this list, follow this rule and not the earlier sentence about a command that the loop runs again. This list is complete. Write every other command, stage, event and report line as the text above asks. If nothing is left for the second field, write `none`.

Work out each tick one time, in order, and then write its line. Write no draft of the reply. Make no second check of a finished tick.

After you have read the skill text and the ticks file, read the files that the ticks need in as few turns as you can, with parallel calls. This changes only when you read the files, not which files you read: still read every file that the skill's text tells the loop to read for a tick.
