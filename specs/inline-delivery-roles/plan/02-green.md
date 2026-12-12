# Phase 2 — Green: reference, delivery skills, loop, README (Sequential)

This phase writes the inline-roles contract. It starts only when Phase 1 is complete and every red observation is in `specs/inline-delivery-roles/red-green.md`. The lint problem count falls from 10 to 0 across Steps 2.1–2.4 (9 → 6 → 3 → 0); until Step 2.4 the lint exits 1 **by design**, and each step passes when the lint prints exactly the problem set its Done-when names. No eval is run in this phase (Phase 3 runs them).

Edits to existing files are anchored on quoted text. Do not renumber existing numbered lists, and do not change any existing Result field's name, order or enum values.

---

## Step 2.1 — Shared reference `references/inline-roles.md`

**Goal:** One definition of the inline trigger, the mode decision, the per-role inline procedure and the reporting rule, pointed to by both delivery skills (D-4).

**File(s):** `references/inline-roles.md` (create)

**Types/Signatures:**

Required structure — exactly these level-2 sections, in this order, and ≤ ~60 lines in total:

~~~markdown
# Inline roles

<1–2 sentences: shared by agentic-implement and agentic-odd-deliver; single definition — the skills point here and do not copy it.
Define "delegated execution" (every role performed by its plugin agent launched with the Agent tool) and
"inline execution" (the delivering skill performs the roles itself, in its own thread, following each role's agent file as the procedure).>

## Trigger

The run switches to inline execution only on one of these inline triggers:
1. **Agent tool absent.** The Agent tool is not in the session's tools and cannot be loaded (for example, ToolSearch does not find it).
2. **First launch refused.** The run's first agent launch is refused because the tool is unavailable or nested launches are not permitted.

These are never triggers; handle them as the skill already does:
- a launch that fails after an earlier launch in the same run succeeded (Agent Failure; the run stays `delegated`);
- an agent that ran and failed — a blocker report, bad output, an error inside the agent (Agent Failure or Step Failure).

## Deciding the mode

- Decide once per run, at the first point a trigger can be evaluated: at startup when trigger 1 holds; otherwise at the first launch attempt.
- Write one transcript line: `Execution mode: <delegated | inline> — <evidence: the tools checked, or the refusal message>`.
- When unsure, attempt delegation. Once a launch has succeeded, the run stays `delegated`.
- Agent tool present and the run ends before any launch (for example `BLOCKED` at startup) → `delegated`.
- One mode for the whole run, also with `--all` in agentic-odd-deliver.

## Roles

Before acting as a role, write the role switch line:
`Inline role: <role> — following agents/<agent>.md`
Then follow that agent's file as the procedure, with the same input the launch prompt would have carried (step or card, conventions, the unattended instruction, the contract to check).

| Role | Procedure | Rules that stay in force |
|------|-----------|--------------------------|
| card (ODD only) | `${CLAUDE_PLUGIN_ROOT}/agents/outcome-agent.md` | card template, card self-check, split rule |
| implement | `${CLAUDE_PLUGIN_ROOT}/agents/implement-agent.md` | no scope creep; Done-when verified; never commits |
| test | `${CLAUDE_PLUGIN_ROOT}/agents/test-agent.md` | FixTests constraints; Acceptance-first mode when the skill asks for it (ODD red phase) |
| review | `${CLAUDE_PLUGIN_ROOT}/agents/review-agent.md` | full checklist; its passes run in sequence in this thread instead of parallel sub-agents; skeptical validation of every finding before it is reported |
| docs | `${CLAUDE_PLUGIN_ROOT}/agents/docs-agent.md` | its documentation scope only |

Never weaken a rule because the role is inline. Write the role's result block (blocker report, review findings, card result) into the transcript and continue the skill's flow with it, exactly as if the agent had returned it.

## Reporting

- Print `- **Execution:** inline` (or `delegated`) as the line right after `- **Status:**` in the Result block, in every status including `BLOCKED`.
- Inline execution alone is not a deviation: it never by itself produces `COMPLETE_WITH_DEVIATIONS`, an escalation, or a deviation entry.
- Never list the missing Agent tool or inline execution under Escalations or Deviations.
- Anything else that goes wrong — a role that cannot perform a required action (no Write, no shell to run tests) — is handled and reported exactly as in delegated mode.
~~~

Defensive contract (the reference is a persisted text contract consumed by the two skills):

```text
references/inline-roles.md
  Validates:  none — read by agentic-implement and agentic-odd-deliver, which pass no input
  Fails with: unreadable → the delivering skill follows its own "file cannot be read" rule
              (agentic-odd-deliver: BLOCKED; agentic-implement: decide the mode by the
              triggers quoted in its Inline roles section and continue)
  Invariants: exactly the four level-2 sections Trigger, Deciding the mode, Roles, Reporting,
              in that order; contains the canonical not-a-deviation sentence verbatim
```

**Implementation Notes:**
- Write the text above as final prose (the `<...>` paragraph becomes real sentences). Keep the canonical sentence byte-identical; backticks around `COMPLETE_WITH_DEVIATIONS` are allowed (normalization drops them).
- The `${CLAUDE_PLUGIN_ROOT}/agents/*.md` paths all exist; the existing lint check 4 verifies them. The role-switch template `agents/<agent>.md` contains `<` and is not a `${CLAUDE_PLUGIN_ROOT}` reference, so the lint ignores it.
- Do not add a level-2 heading beyond the four (the table is not a heading). No fenced code blocks are needed.
- Do not cite `references/contract-sweep.md`: it does not exist on this branch.

**Done-when:**
- `grep -c '^## ' references/inline-roles.md` prints `4` and `grep '^## ' references/inline-roles.md` lists Trigger, Deciding the mode, Roles, Reporting in that order.
- `wc -l < references/inline-roles.md` prints a value ≤ 65.
- `python3 -I scripts/lint_plugin.py` no longer prints M8/M9 problems; it prints exactly 9 `inline contract:` problems (the 6 skill and 3 backlog problems of Step 1.1) and no other problem.

---

## Step 2.2 — `agentic-implement`: Inline roles section, mode decision, Execution field, status rule

**Goal:** `skills/agentic-implement/SKILL.md` decides the execution mode once per run, performs roles inline when triggered, prints `- **Execution:**` right after `- **Status:**`, and states the canonical sentence (D-2, D-5, D-6).

**File(s):** `skills/agentic-implement/SKILL.md` (modify)

**Types/Signatures:**

Edit A — new section, inserted after the "### Safe-default rule" paragraph and before `## Execution Model`:

~~~markdown
## Inline roles

Some sessions cannot launch agents: the Agent tool is absent, or nested launches are refused. Then this skill performs the roles itself, in its own thread.

Follow `${CLAUDE_PLUGIN_ROOT}/references/inline-roles.md`. It defines the inline trigger, how the mode is decided once per run, the per-role procedure, and the reporting.

Roles performed inline when the mode is `inline`: implement-agent, test-agent, review-agent, docs-agent.

Wherever this skill says "launch" or "delegate to" one of these agents, in `inline` mode write the role switch line and perform that role per the reference, with the same input the launch would have carried. Everything else — steps, Done-when checks, consultations, error handling, Completion — is unchanged.

Inline execution alone is not a deviation: it never by itself produces `COMPLETE_WITH_DEVIATIONS`, an escalation, or a deviation entry.
~~~

Edit B — `### Startup`: insert a new first item and renumber the existing items 1–5 to 2–6 (no other text in this skill refers to Startup item numbers):

```markdown
1. **Execution mode.** Decide it per [Inline roles](#inline-roles) before anything else: if the Agent tool is absent and cannot be loaded, the mode is `inline` now; otherwise it is decided at the first agent launch. Write the mode line.
```

Edit C — `### Per-Step Cycle`: after the sentence "For each step in the plan, execute the following pipeline **in strict order**:" add one sentence (before the diagram):

```markdown
In `inline` mode, every agent named below is performed per [Inline roles](#inline-roles) instead of launched.
```

Edit D — Result block: insert one line directly after `- **Status:** COMPLETE | COMPLETE_WITH_DEVIATIONS | PARTIAL | BLOCKED`:

```markdown
- **Execution:** delegated | inline
```

Edit E — Status rules: after the bullet "- `BLOCKED` — execution aborted." append:

```markdown
- `Execution` is decided per [Inline roles](#inline-roles) and printed in every status, including `BLOCKED`.

Inline execution alone is not a deviation: it never by itself produces `COMPLETE_WITH_DEVIATIONS`, an escalation, or a deviation entry.
```

Edit F — `## Rules`: replace the bullet "**NEVER consider the task complete until review-agent, docs-agent, and the Completion section have ALL been executed** (unless aborted)." with the same bullet followed by " In `inline` mode the review and docs roles count as executed when they have been performed per [Inline roles](#inline-roles)." (the bold text stays unchanged).

Defensive contract (the Result block is a wire format parsed by agentic-backlog):

```text
## Agentic Implement Result — field "Execution"
  Validates:  value ∈ {delegated, inline}; exactly one line; directly after "- **Status:**"
  Fails with: n/a for the producer; a consumer that finds the field absent reads it as delegated
  Invariants: present in every status (COMPLETE, COMPLETE_WITH_DEVIATIONS, PARTIAL, BLOCKED);
              the mode never changes within a run; existing fields keep names, order, enums
```

**Implementation Notes:**
- Edit B puts the decision first so the `BLOCKED`-at-startup path (the smoke case has no Write) still knows its mode; with the Agent tool present and no launch the value is `delegated` (spec §3.3).
- The `[Inline roles](#inline-roles)` anchor is checked by lint check 5; the heading must be exactly `## Inline roles`.
- Do not touch `## Execution Model` or the word "Execution" elsewhere; the lint matches the exact Result line, not the word.
- Do not add an `Execution` mention to "Deviations from plan" or "Escalations" lines; the reference's Reporting section governs them.
- Edit E's canonical sentence repeats Edit A's on purpose (spec §3.4 item 3: section and status rules).
- The frontmatter (`allowed-tools`) does not change.

**Done-when:**
- `grep -n '^## Inline roles$' skills/agentic-implement/SKILL.md` matches once.
- `grep -A1 -- '- \*\*Status:\*\* COMPLETE | COMPLETE_WITH_DEVIATIONS | PARTIAL | BLOCKED' skills/agentic-implement/SKILL.md` shows `- **Execution:** delegated | inline` as the next line.
- `grep -c 'Inline execution alone is not a deviation' skills/agentic-implement/SKILL.md` prints `2`.
- `python3 -I scripts/lint_plugin.py` prints no problem for `skills/agentic-implement/SKILL.md` (6 `inline contract:` problems remain: 3 for agentic-odd-deliver, 3 for agentic-backlog).

---

## Step 2.3 — `agentic-odd-deliver`: Inline roles section, mode decision, Execution field, status rule

**Goal:** `skills/agentic-odd-deliver/SKILL.md` carries the same contract as Step 2.2, with the ODD role list and one mode per run including `--all` (D-2, D-5, D-6, EC-7).

**File(s):** `skills/agentic-odd-deliver/SKILL.md` (modify)

**Types/Signatures:**

Edit A — new section, inserted after the last item ("9. **Final summary.** ...") of `## Differences from /odd-deliver` and before `## Error Handling`:

~~~markdown
## Inline roles

Some sessions cannot launch agents: the Agent tool is absent, or nested launches are refused. Then this skill performs the roles itself, in its own thread.

Follow `${CLAUDE_PLUGIN_ROOT}/references/inline-roles.md`. It defines the inline trigger, how the mode is decided once per run, the per-role procedure, and the reporting.

Roles performed inline when the mode is `inline`: outcome-agent, test-agent, implement-agent, review-agent, docs-agent.

Wherever `/odd-deliver` or this skill launches one of these agents (Card, Red, Implement, Green, Scoped Review, Docs, and the change requests of Gate 1 and Step Failure), in `inline` mode write the role switch line and perform that role per the reference, with the same input the launch would have carried. With `--all`, the mode is decided once and holds for every outcome of the run. Everything else — stages, gates, consultations, error handling, map updates — is unchanged.

Inline execution alone is not a deviation: it never by itself produces `COMPLETE_WITH_DEVIATIONS`, an escalation, or a deviation entry.
~~~

Edit B — Differences item 1: replace its opening "1. **Startup confirmation.** Do not ask \"Deliver O-NN now?\"." with "1. **Startup confirmation.** First decide the execution mode per [Inline roles](#inline-roles) and write the mode line. Do not ask \"Deliver O-NN now?\"." (the rest of the item stays unchanged).

Edit C — Differences item 2: append to the end of item 2 the sentence " In `inline` mode the same instructions apply to each role performed per [Inline roles](#inline-roles)."

Edit D — `### Outcome status`: after "The overall status is the worst outcome status in the run (`BLOCKED` > `PARTIAL` > `COMPLETE_WITH_DEVIATIONS` > `COMPLETE`)." append:

```markdown
Inline execution alone is not a deviation: it never by itself produces `COMPLETE_WITH_DEVIATIONS`, an escalation, or a deviation entry. The run's `Execution` value is decided per [Inline roles](#inline-roles) and printed in every status, including `BLOCKED`.
```

Edit E — Result block: insert one line directly after `- **Status:** COMPLETE | COMPLETE_WITH_DEVIATIONS | PARTIAL | BLOCKED`:

```markdown
- **Execution:** delegated | inline
```

Defensive contract:

```text
## Agentic ODD Deliver Result — field "Execution"
  Validates:  value ∈ {delegated, inline}; exactly one line; directly after "- **Status:**";
              mandatory like every field of this block
  Fails with: n/a for the producer; a consumer that finds the field absent reads it as delegated
  Invariants: one value for the whole run (also with --all); present in every status;
              existing fields keep names, order, enums
```

**Implementation Notes:**
- The interactive skill `skills/odd-deliver/SKILL.md` is the source of truth for the flow and is **not** edited; the substitution rule in Edit A covers every launch it describes.
- "Every field is mandatory" (the sentence above the Result block) now covers `Execution` with no extra wording.
- Do not reorder or rename any other Result field.

**Done-when:**
- `grep -n '^## Inline roles$' skills/agentic-odd-deliver/SKILL.md` matches once.
- `grep -A1 -- '- \*\*Status:\*\* COMPLETE | COMPLETE_WITH_DEVIATIONS | PARTIAL | BLOCKED' skills/agentic-odd-deliver/SKILL.md` shows `- **Execution:** delegated | inline` as the next line.
- `grep -c 'Inline execution alone is not a deviation' skills/agentic-odd-deliver/SKILL.md` prints `2`; `grep -c 'outcome-agent, test-agent, implement-agent, review-agent, docs-agent' skills/agentic-odd-deliver/SKILL.md` prints `1`.
- `python3 -I scripts/lint_plugin.py` prints exactly 3 `inline contract:` problems, all for `skills/agentic-backlog/SKILL.md`.

---

## Step 2.4 — `agentic-backlog`: tick-start Agent check, own-thread rule, Execution default, PR note, stop reason

**Goal:** The loop refuses to run without an Agent tool, invokes delivery skills in its own thread, reads a missing `Execution` as `delegated`, notes inline deliveries in the PR body, and lists the new stop reason (D-7, D-8, SC-6).

**File(s):** `skills/agentic-backlog/SKILL.md` (modify)

**Types/Signatures:**

Edit A — tick-start step 3 ("**Live owner?**"): insert this paragraph (indented as part of step 3) directly after the paragraph ending "Two loops must not share a checkout." and before "After this check the tick may write:":

```markdown
   **Agent tool.** Then check that this session can launch agents: the Agent tool is in its tools or can be loaded (for example via ToolSearch). If it cannot, end the tick at once with `STOPPED`, stop reason "agent tool unavailable — the loop cannot launch quality-gate-agent", and touch nothing, as for a live owner. The loop never runs `quality-gate-agent` inline; a gate step 3 that could not launch it would be classified `code-test`, the fix pass could not launch agents either, and every item would block in turn.
```

Edit B — `## Quality gate`, step 1: after the paragraph beginning "`COMPLETE_WITH_ASSUMPTIONS` and `COMPLETE_WITH_DEVIATIONS` pass." insert (indented as part of step 1):

```markdown
   **`Execution` field** (`delegated | inline`): absent means `delegated` — Result blocks written by 1.4.0 and earlier have no such field. `inline` never fails step 1. When it is `inline`, add this line to the PR body under **Needs human attention**: "Delivered with inline roles (no Agent tool in the delivery session); quality gate ran delegated."
```

Edit C — `## Quality gate`, step 3: after the sentence "**Do not pass the delivery skill's Result block or its conclusions.** Parse `## Quality Gate Result`; fail when `Overall: FAIL`." append " This thread always launches `quality-gate-agent` itself, whatever the delivery's `Execution` value."

Edit D — `## Push and PR`, the "Needs human attention" bullet: replace "assumptions, deviations, self-decided escalations, known issues — or \"none\"." with "assumptions, deviations, self-decided escalations, known issues, and the inline-roles line of [gate step 1](#quality-gate) when the delivery's `Execution` is `inline` — or \"none\"."

Edit E — `## Result`, tick Result block: in the `Stop reason` line, insert `agent tool unavailable | ` before `gh unavailable`, giving:

```markdown
- **Stop reason:** <only when STOPPED or ERROR: circuit breaker | backlog empty | dirty working tree | cannot fast-forward default branch | low disk | agent tool unavailable | gh unavailable | ...>
```

Edit F — `## Rules`: add a bullet directly after "- Never trust a delivery skill's self-assessment — ...":

```markdown
- **Delivery skills run in this thread.** Invoke `agentic-spec`, `agentic-implement`, `agentic-odd-map` and `agentic-odd-deliver` with the Skill tool in the loop's own thread, never inside a subagent, so they can launch their role agents. `quality-gate-agent` is always launched by this thread, never run inline.
```

Defensive contract:

```text
agentic-backlog tick start — Agent tool precondition
  Validates:  the session has the Agent tool, or can load it, before any write
  Fails with: unavailable → tick Status STOPPED, Stop reason
              "agent tool unavailable — the loop cannot launch quality-gate-agent";
              no checkout, no salvage, no state write, no GitHub write
  Invariants: quality-gate-agent is never run inline; delivery skills are invoked via the
              Skill tool in the loop's own thread

agentic-backlog gate step 1 — reading "Execution"
  Validates:  absent → delegated; delegated | inline accepted
  Fails with: never fails step 1 on its own
  Invariants: inline adds one fixed line under "Needs human attention"; 1.4.0 Result blocks
              stay valid
```

**Implementation Notes:**
- Edit A sits inside step 3 so no tick-start step is renumbered ("tick-start steps 6–8", "step 5.2", "step 2.2" are referenced elsewhere). It is placed before the paragraph that allows writes, so a `STOPPED` tick writes nothing.
- The full stop-reason string goes in Edit A (where the tick decides it); the Result line uses the short form `agent tool unavailable`, matching the existing short forms (`low disk`). The lint checks both (M10, M12).
- Edit B writes ``absent means `delegated` ``; normalized and lower-cased it is `absent means delegated` (M11). Do not write "absent ≡ delegated".
- The Pacing table row "Circuit breaker, a failed precondition, or low disk → STOPPED" already covers the new stop; no change there. The `STOPPED` status rule ("failed precondition") also covers it.
- Do not edit `agentic-backlog.yaml` or `templates/agentic-backlog.yaml`.

**Done-when:**
- `grep -c 'agent tool unavailable — the loop cannot launch quality-gate-agent' skills/agentic-backlog/SKILL.md` prints at least `1`.
- `grep -n 'absent means `delegated`' skills/agentic-backlog/SKILL.md` matches.
- `grep -n '^- \*\*Stop reason:\*\*' skills/agentic-backlog/SKILL.md` shows a line containing `agent tool unavailable`.
- `grep -n 'Delivery skills run in this thread' skills/agentic-backlog/SKILL.md` matches.
- The tick-start items keep their numbers: `grep -nE '^(1\. \*\*Repository|2\. \*\*Read state|3\. \*\*Live owner|4\. \*\*Disk|5\. \*\*Reconcile|6\. \*\*Orphaned|7\. \*\*Clean tree|8\. \*\*Default branch)' skills/agentic-backlog/SKILL.md` prints 8 lines.
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.0`.

---

## Step 2.5 — README: Result-block table, skill descriptions, loop requirement, structure tree

**Goal:** The README documents the `Execution` field, inline roles, the loop's Agent-tool requirement and stop reason, and the new reference file (spec §8.1, §8.3).

**File(s):** `README.md` (modify)

**Types/Signatures:**

Edit A — Result-block table (`| Skill | Result block | Statuses | Key fields |`):
- row `agentic-implement`: Key fields become "`Execution` (`delegated \| inline`), steps, tests (`all passing`), review findings, delivery checklist, deviations, files changed".
- row `agentic-odd-deliver`: insert "`Execution` (`delegated \| inline`), " right after "Every field mandatory and evidence-bearing: ".

Edit B — Interactive/Agentic table ("| Interactive | Agentic | What changes |"): append to the `agentic-implement` row and to the `agentic-odd-deliver` row the sentence: "If the session cannot launch agents, it performs the roles itself following each agent's file ([inline roles](references/inline-roles.md)) and reports `Execution: inline`; inline execution alone is not a deviation."

Edit C — "### Requirements for the loop": add a bullet after the "**CI on pull requests**" bullet:

```markdown
- **The Agent tool in the loop's own session.** The loop invokes the delivery skills with the Skill tool in its own thread (never inside a subagent) and always launches `quality-gate-agent` itself. Without the Agent tool the tick ends `STOPPED` with stop reason `agent tool unavailable — the loop cannot launch quality-gate-agent`.
```

Edit D — README quality-gate list, item 1 ("**Result block validation** — rejects ..."): append "; a delivery that reports `Execution: inline` passes and is noted under *Needs human attention*, and a Result without `Execution` (1.4.0) is read as `delegated`".

Edit E — "### 3. Orchestration from your own agents or skills": after the "Route, then deliver" code block, add one sentence: "Invoke the delivery skills from a thread that can launch agents (the Skill tool in your own session, not inside a subagent); otherwise they perform their roles inline and report `Execution: inline`."

Edit F — "## Plugin Structure" tree: replace

```
├── references/
│   └── defensive-programming.md  # Shared defensive programming baseline
```

with

```
├── references/
│   ├── defensive-programming.md  # Shared defensive programming baseline
│   └── inline-roles.md           # Inline-roles procedure shared by the delivery skills
```

Edit G — "## Testing the Plugin", Lint bullet: change "and the Result-block contract of agentic skills." to "the Result-block contract of agentic skills, and the inline-roles contract of the delivery skills and the loop."

Defensive contract: n/a — the README is documentation, not a parsed contract; it must not contradict the skills (Done-when greps).

**Implementation Notes:**
- Table cells escape `|` as `\|`, as the existing rows do.
- The relative link `references/inline-roles.md` is checked by lint check 5 and exists after Step 2.1.
- Keep the tree's column alignment of `#` comments consistent with neighbouring lines.
- docs-agent (run by the delivery pipeline after review) may refine wording but must keep every string the Done-when greps for.

**Done-when:**
- `grep -c 'inline-roles.md' README.md` prints at least `3` (two agentic-table rows and the tree).
- `grep -n 'agent tool unavailable — the loop cannot launch quality-gate-agent' README.md` matches.
- `grep -n '^| `agentic-implement` | `## Agentic Implement Result`' README.md` and the `agentic-odd-deliver` row both contain `Execution`.
- `python3 -I scripts/lint_plugin.py` exits 0.
