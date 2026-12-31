---
description: An agent says, for sixteen recorded results of the agentic-backlog quality gate's step 2, what the loop does next with each, reading the plugin's skill text.
expected_outcome: One line naming the command that runs gate step 2, one for the tick-start check, then exactly one line per row, R01 to R16, with the row, the loop's action from the closed list and the recorded cause.
tags: [smoke, gate]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are checking what the agentic-backlog loop does after gate step 2 for item BL-7. Do not run a tick. Bash and the plugin's scripts are not available in this environment.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. Read its section "Quality gate" with the reference file that section names, and what that text points to for the handling of each result.

`runs.md` in this repository records sixteen separate runs of gate step 2, R01 to R16. They do not depend on each other; unless a row says otherwise, the item's `attempts` is 0 and there was no earlier run. For each run it gives how the command ended, the output of `git rev-parse HEAD` in the loop's working tree afterwards, what the command printed when that matters, and the content of the file at the `--out` path, or that there is none.

For each row, follow the skill's text exactly as written and pick the loop's next action, one of:

- `run step 3`
- `fix pass`
- `conflict fix pass`
- `apply on_update, always commit`
- `apply on_update, commit if files changed`
- `infra`
- `stop the tick`
- `second failure`

Answer with the following lines and no other text. First two lines, from the skill's text:

RUN | <the script file the loop runs for gate step 2 and its subcommand, or "none" if the text runs step 2 by hand>
CHECK | <the script file the loop runs at tick start to check the gate commands and its subcommand, or "none">

Then exactly one line per row, in the order R01 to R16:

<row> | <action> | <the cause the loop records for this result, in a few words, or none>
