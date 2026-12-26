# Event log — emission points

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the emission points of its [Event log](../skills/agentic-backlog/SKILL.md#event-log) section and, under [Usage log](#usage-log), what to do when the usage log is updated. Every event is appended with the helper command and the rules of that section, and its [Unit Results](../skills/agentic-backlog/SKILL.md#unit-results) and [Logging failures](../skills/agentic-backlog/SKILL.md#logging-failures) rules stay there. Step names (Step 1, Step 1b, Step 2, Step 3) are [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps, and "tick-start step" names a step of [Tick start — reconciliation and preconditions](../skills/agentic-backlog/SKILL.md#tick-start--reconciliation-and-preconditions). The loop reads this file before the tick's first item-level change that the event log records.

## Emission points

1. `event: transition` — every item status change not covered by a more specific type:
   - triage ([Step 3](../skills/agentic-backlog/SKILL.md#step-3--start-the-next-ready-item) item 1): `from` null → the status triage leaves: `triaged`, `needs-input` or `split`;
   - the start of a unit (Step 2 item 1, Step 3 SDD/ODD item 1): `triaged` → `in-progress`;
   - [Reconstruction](../skills/agentic-backlog/SKILL.md#file-source): `from` null → the reconstructed status;
   - any other change, e.g. Step 2 item 3 `in-progress` → `needs-input`, or Step 1b `failed_stage: ci` `in-progress` → `in-review`.
2. `event: stage-start` — when an `inflight` entry is written or moved to a new stage ([Inflight registry](../skills/agentic-backlog/SKILL.md#inflight-registry)); `from` = the previous stage or null, `to` = the new stage. A relaunch or an infra retry emits `relaunch` / `infra-retry` instead.
3. `event: stage-end` — when a non-gate stage's outcome is persisted (`spec`, `map`, `refine`, `deliver`, `implement`, `fix-pass`, `push-pr`, `ci`); `from` = the stage, `to` null.
4. `event: gate-pass` — [gate](../skills/agentic-backlog/SKILL.md#quality-gate) step 2 or 3 passed; `from` = `gate-build` / `gate-qga`. Gate step 1 passing and a green CI emit no event. Before gate step 2, append the `stage-end` of the stage that ran before it and then the `stage-start` of `gate-build`; before gate step 3, the `stage-start` of `gate-qga`.
5. `event: gate-fail` — gate step 2 or 3 failed (`from` = `gate-build` / `gate-qga`); gate step 1 failed (`from` = the delivery stage whose Result was judged: `implement`, `deliver` or `fix-pass`); a red PR CI (`from` = `ci`).
6. `event: pr-open` — a PR is created ([Push and PR](../skills/agentic-backlog/SKILL.md#push-and-pr), the map-only refine PR of Step 2 item 3), or Step 1b item 4 marks the existing draft PR ready: `in-progress` → `in-review`, `ref` = the PR URL. The draft PR opened on a block is part of `block`.
7. `event: pr-push` — a fix or a re-gate pushed to an existing open PR ([Step 1](../skills/agentic-backlog/SKILL.md#step-1--service-open-prs)): `in-review` → `in-review`.
8. `event: pr-merge` — the loop merged, or detected a human merge (Step 1): `in-review` → the advanced status (`done` or `triaged`).
9. `event: block` — the unit becomes `blocked` ([Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling) step 2, [Infra failures](../skills/agentic-backlog/SKILL.md#infra-failures) step 3, a CI rerun not permitted, tick-start step 5.1 "branch lost", tick-start step 6 orphans): `from` = the previous status, `ref` = the draft PR URL when one is opened (no separate `pr-open`).
10. `event: unblock` — the loop resumes an item a human set back to `ready` ([Step 1b](../skills/agentic-backlog/SKILL.md#step-1b--resume-unblocked-items)). `from` follows Step 1b's own rule: an existing `branch` means it was `blocked`; no `branch`, `method: ODD` and a map in `artifacts` means it was `needs-input`. `from` is never the `ready` the human wrote; `to` = the status the loop sets (`in-progress` or `triaged`).
11. `event: relaunch` — reconciliation relaunches a dead stage (tick-start step 5.4), or Step 1b relaunches an unblocked item's `failed_stage`: `from` = `to` = the stage.
12. `event: infra-retry` — an infra failure is retried ([Infra failures](../skills/agentic-backlog/SKILL.md#infra-failures) step 2, or a CI rerun): `from` = `to` = the stage.
13. `event: decision` — how many decisions a stage, or the loop itself, resolved per source. Appended with `--clip`.
    - **After a stage.** Right after the `stage-end` event of stage `spec`, `map`, `refine`, `implement` or `deliver`, read that stage's Result block from the item's report: `spec` → the Agentic Spec Result's `Decisions: <total> (advisor-reviewed: <n>, self-decided: <n>, from-input: <n>, from-evidence: <n>)`; `map` and `refine` → the Agentic ODD Map Result's `Decisions` field (same format); `implement` → the Agentic Implement Result's `Escalations: <total> (advisor-reviewed: <n>, self-decided: <n>)`; `deliver` → the Agentic ODD Deliver Result's `Escalations` field (same format). For each source whose count n > 0, in the order `advisor-reviewed`, `self-decided`, `from-input`, `from-evidence`, append one event: `--type decision --from <stage> --to <source> --ref <ref> --clip`, where `<ref>` is the spec path (`spec`), the map path (`map`, `refine`) or the item's report path (`implement`, `deliver`); summary `<n> <source> decisions in <stage>` (`1 <source> decision in <stage>` when n = 1).
    - This applies to every parsable Result, `BLOCKED` and `PARTIAL` included. A field that is missing or not parsable appends nothing and never fails the unit. Stages `fix-pass`, `gate-build`, `gate-qga`, `push-pr` and `ci` append no decision event.
    - **The loop's own consultations**, after the consultation is recorded in the report: the triage consultation ([Step 3](../skills/agentic-backlog/SKILL.md#step-3--start-the-next-ready-item) item 1, confidence not `high`) appends `--type decision --from - --to <advisor-reviewed | self-decided> --ref <report path> --clip`, summary `1 <source> decision: triage verdict <verdict> (<confidence>)`; the pre-block consultation ([Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling) step 2) appends the same with summary `1 <source> decision: pre-block escalation, <blocked | one targeted fix>`. A `high`-confidence triage appends nothing (no consultation took place).
    - A decision event is a **snapshot**: each run or re-run of a stage appends its own. Consumers MUST NOT sum the events of one stage across a relaunch or a re-run.
14. `event: needs-human` — the notes a unit in review leaves for the human (the entries under **Needs human attention** in the PR body). Appended with `--clip`.
    - **Trigger.** Right after a status-carrying event that makes the item **enter `in-review`** (its `to` is `in-review` and its `from` is not `in-review`, so `pr-push` never triggers), compute the unit's notes from its [unit Results](../skills/agentic-backlog/SKILL.md#unit-results) and append one event per reason with a count n > 0, in the order `assumption`, `deviation`, `self-decided`, `known-issue`, `inline-roles`:

      | Unit Result field | Reason | n | Summary |
      |-------------------|--------|---|---------|
      | Spec/Map `Open questions for the requester: <count>` | `assumption` | the count | `<n> assumption notes: open questions in <spec.md or map.md>` |
      | Delivery `Deviations from plan:` / `Deviations from card:` other than `none` | `deviation` | the number of listed deviations | `<n> deviation notes: <first deviation>` |
      | Spec/Map `Decisions` self-decided count + delivery `Escalations` self-decided count | `self-decided` | the sum | `<n> self-decided notes: <first self-decided escalation line, or "decisions in <spec.md or map.md>">` |
      | Delivery `Known issues:` other than `none` | `known-issue` | the number of listed issues | `<n> known-issue notes: <first issue>` |
      | Delivery `Execution:` present and not `delegated` | `inline-roles` | 1 | `1 inline-roles note: delivered with inline roles; quality gate ran delegated` |

      Every event: `--type needs-human --from - --to <reason> --ref <PR url, or the branch when no PR exists> --clip`; n = 1 uses `note`. A block that is absent contributes nothing (e.g. the map-only refine PR of Step 2 item 3 has no delivery Result).
    - **Entries into `in-review`:**
      - `pr-open` ([Push and PR](../skills/agentic-backlog/SKILL.md#push-and-pr); the refine PR of Step 2 item 3; Step 1b item 4): the full set; `ref` = the PR URL.
      - `transition` → `in-review` of [Step 1b](../skills/agentic-backlog/SKILL.md#step-1b--resume-unblocked-items) `failed_stage: ci`: the full set, recomputed; `ref` = the state `pr`.
      - `transition` → `in-review` when no PR can be opened (no remote, or `gh` not authenticated): the full set, plus one `manual-step` event with summary `1 manual-step note: no PR opened: <reason>`; `ref` = the branch.
      - `transition` → `in-review` of [Reconstruction](../skills/agentic-backlog/SKILL.md#file-source): nothing (no unit Results are known).
    - **`manual-step` on a failed mark-ready.** When the loop cannot mark a PR ready (the "Mark ready / back to draft" row of [Remote operations](../skills/agentic-backlog/SKILL.md#remote-operations) has no REST equivalent, rule (f) of REST mode, or a configured `remote.mark_ready` request failed) and so records it under **Needs human attention**, and the item is `in-review` after the change, append one `manual-step` event with summary `1 manual-step note: PR not marked ready: <reason>` and `ref` = the PR URL, right after the entry event's needs-human events. A failed back-to-draft on a block appends nothing (the `block` event covers it).
    - Because every entry into `in-review` triggers, notes closed by a `block` are appended again when the item returns to `in-review`. A needs-human event stays **open** until a later status-carrying event of the item has a `to` other than `in-review` (the open rule of `${CLAUDE_PLUGIN_ROOT}/references/event-log.md`, Reading the log); no closing event exists.

## Usage log

The loop updates the usage log with this command:

```bash
timeout 110 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" sync \
    --root "$(git rev-parse --show-toplevel)" [--close-tick <tick from state.json>] <<'EOF'
<usage.command_cost exactly as in agentic-backlog.yaml, or an empty line>
EOF
```

- Call it after appending a `stage-end`, `gate-pass` or `gate-fail` event, before any later command can overwrite a gate log; once after the last event when several are appended together.
- Call it at End of tick, after the state is persisted, with `--close-tick`.
- The pattern is copied by hand from the YAML value, as `commands.test_summary` is.
- Only the coordinator calls it, never a worker.
- Never write or type a number, a time or an agent id for it.
- A non-zero exit, a timeout or a missing `python3` adds `usage log` to `Fallbacks used` and one report line `usage log: not updated (<reason>)`, and nothing else: no retry, no failed or blocked unit, no change of the tick's status.
- A `config: invalid usage.command_cost` line on stderr is copied into the tick report, once per tick.
- The format is in `${CLAUDE_PLUGIN_ROOT}/references/usage-log.md`.
