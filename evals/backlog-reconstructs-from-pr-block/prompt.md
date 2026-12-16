---
description: An agent applies the agentic-backlog loop's state reconstruction by hand to a file-source project in a fresh container, reading the plugin's skill file and pre-computed remote outputs.
expected_outcome: One line for the reconstructed item with the status, block_kind and guidance the skill's rules recover.
tags: [smoke, backlog]
runs: 1
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are checking how the agentic-backlog loop rebuilds its state in a fresh container. Do not run a tick. Bash, git and gh are not available in this environment, so apply the rules by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the sections "State and sources" (subsection "File source") and "Remote operations".

This repository uses the file source (`--source file:backlog.md`). `.agentic-backlog/state.json` does not exist. The folder `remote/` holds what the loop's git and gh commands return in this repository; `remote/COMMANDS.md` says which command produced each file.

Following the skill's rules exactly as written, rebuild the state of every item the rules reconstruct. Answer with exactly one line per reconstructed item and nothing else on that line:

<item id> — status: <status> — block_kind: <value> — guidance: <value>

Write `unknown` for any field the skill's rules do not tell you how to recover, and `null` for a field the rules recover as empty.
