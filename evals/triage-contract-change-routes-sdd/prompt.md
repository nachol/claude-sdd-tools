---
description: triage-agent routes an item that changes a persisted wire format to SDD, with the trigger quoted.
expected_outcome: A Triage Result block with Verdict SDD and a reason citing the wire/persisted format change.
tags: [smoke, triage]
runs: 1
max_turns: 8
allowed_tools: [Read, Glob, Grep, Agent]
---

Use the triage-agent agent to route this backlog item. Repository path: the current directory (it is empty; there is no code yet).

Item BL-41 — "Version 2 of the save-file format"
Description: Change the on-disk save file from JSON v1 to a binary v2 format with a header and checksum. Existing v1 save files on players' machines must keep loading, and v2 files must be rejected cleanly by older clients. Success criterion: a v1 save from the 1.8 release loads without data loss in the new build.

Return the agent's Triage Result block exactly as it produced it.
