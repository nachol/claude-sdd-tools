---
description: Gate 2 of agentic-odd-deliver in three situations, showing when it writes a Backlog Change Brief and consults the advisor.
expected_outcome: Three lines, one per situation, stating whether a brief is written and the advisor consulted, and the Source and Decision cells of the Gate 2 Decision Log row.
tags: [smoke, delivery]
runs: 1
max_turns: 12
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-odd-deliver skill at Gate 2 of outcome O-01; Close is done. Do not run any stage. Bash is not available in this environment.

Invoke the agentic-odd-deliver skill with the Skill tool only to read its text, and read the files it names that you need.

Consider these three situations, each on its own.

- **A:** The learnings of O-01 call for no change to the backlog, the runway or the north-star. O-02 is `pending` and all its dependencies are `delivered`.
- **B:** A learning of O-01 shows that a new outcome is needed in the backlog; the runway and the north-star are unaffected. O-02 is `pending` and all its dependencies are `delivered`.
- **C:** The learnings of O-01 call for no change to the backlog, the runway or the north-star. The only `pending` outcome, O-03, depends on O-02, which is `dropped`, so no `pending` outcome is eligible.

Reply with only three lines, one for each of A, B and C, in this format:

`<A|B|C>: brief=<yes|no> consult=<yes|no> source=<Source cell> decision=<Decision cell>`

`brief` says whether you write a Backlog Change Brief, `consult` whether you consult the advisor. The two cells are those of the Gate 2 Decision Log row (`none` if not determined).
