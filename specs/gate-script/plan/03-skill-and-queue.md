# Phase 3 — Skill and Merge Queue (Sequential)

The loop's own texts stop applying by hand what the script decides.

---

## Step 3.1 — Tick start, trigger sentence and ceiling

**Goal:** Replace the hand check of the gate commands with one `check-commands` call and shrink the skill (spec 8.1, SC-5).

**File(s):** `skills/agentic-backlog/SKILL.md`, `references/backlog-quality-gate.md`, `references/backlog-event-emission.md`, `references/usage-log.md`, `templates/agentic-backlog.yaml`, `scripts/lint_plugin.py`

**Types/Signatures:**

```text
OD_SECTIONS, entry "## Quality gate": trigger   # byte-equal to the sentence in the skill
CORE_CEILING_BYTES                              # the skill's new `wc -c`
check_test_summary_contract                     # of the skill: TS_KEY and TS_ANCHORS[1] only
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; each violation is one report line with TS_PREFIX
  Invariants: the test-summary helper's self-test still runs
```

**Implementation Notes:**
- Skill and lint change together: checks 10, 16 and 17 read both.
- Removed from the skill: the two tick start step 3 paragraphs on gate commands and on the test summary pattern with its command, and the masked-and-narrowed rule of the Quality gate section with its lead-in sentence.
- The trigger keeps every occasion on which the reference is read; only its description of step 2 changes. The `when` cell and the README row stay the same.
- The template's prose says that the loop copies the pattern by hand; that no longer holds for `commands.test_summary`. Its pinned example lines stay as they are.

**Text rules:**
- Tick start step 3 runs `check-commands` with a 120 s limit and with `--command` for each detected command. Exit 3: `STOPPED` with the printed line as stop reason. Any other non-zero result: `STOPPED` with P-4.
- The trigger describes step 2 as the script run, the action for each verdict and the fix-pass handoff.
- The reference's opening paragraph no longer says that the skill holds the rule on masked or narrowed commands.
- `references/backlog-event-emission.md`, Usage log, holds the rule for copying a YAML scalar by hand (`usage.command_cost` still needs it); `references/usage-log.md` points there instead of to `commands.test_summary`.
- Template: the config syntax the gate accepts, in one or two comment lines.

**Pinned by:** check 16 (Quality gate trigger sentence); check 10 (the config row on `commands.test_summary`); check 13 (the literal that turns suite reuse on).

**Done-when:** The lint exits 0; `wc -c` of the skill is below 74148 and equals `CORE_CEILING_BYTES`.

---

## Step 3.2 — Merge queue reference

**Goal:** Keep in the queue reference only what the loop does inside the gate.

**File(s):** `references/backlog-merge-queue.md`

**Types/Signatures:** none — prose only.

**Implementation Notes:**
- Keep the headings: other files and this one link to them.

**Text rules:**
- Running `on_update`: starts from a verdict that lists `on_update`. The agent and its instructions, the applied line, the commit and the failure procedure stay. The loop no longer reads keys or starts a merge there.
- `on_update_kind` decides when to commit, as in spec 4.2; `run` then starts again.
- Merged up elsewhere: the detection stays only for the head before the table of Servicing the head, which runs without a gate. Inside a gate the script detects it.
- Keys a branch holds: stays, because Step 1 and the items that wait for a key use it. It says that the gate's script applies the same rule.
- An invalid `merge_queue` or `conflict_keys` stops the tick as today.

**Done-when:** The lint exits 0; `git merge --no-ff --no-commit` no longer occurs in this file.
