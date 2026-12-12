# Backlog

<!--
Backlog for this plugin's own development, consumed by `agentic-backlog` (see templates/backlog.md
for the format). Human-authored only. Tests for this repository are the lint and the eval suite
described in CLAUDE.md; every item's acceptance is expressed as eval cases and/or lint checks.
Source of these items: field feedback from a test project that uses the plugin on v1.3/v1.4 (patch release 1.4.1).
-->

## Exhaustive contract-fidelity check

```yaml
id: P141-contract
title: Make contract fidelity exhaustive in quality-gate-agent and docs-agent
links:
  - agents/quality-gate-agent.md
  - agents/docs-agent.md
```

**Problem.** In a test project, one item needed three gate rounds: each round found a *different* contract statement that did not match the code (exit codes, event types written to a log, a regex). Check 4 (Contract fidelity) of `quality-gate-agent` reports the first mismatches it notices instead of walking the whole contract, so drift is discovered one round at a time.

**Change.**
- `quality-gate-agent` check 4 enumerates **every** claim of the governing contract (exposed types, signatures, error kinds, exit codes, event/log types, formats, regexes, config fields and defaults) and reports them all in one pass, as a claim-by-claim list (claim → code location → match/mismatch). A FAIL lists every mismatch, not the first.
- `docs-agent`, before an outcome/plan is closed, runs the same claim-by-claim sweep of the contract against the code and fixes the documentation side, so drift caused by docs never reaches the gate.

**Success criteria.**
1. A new smoke eval case: a fixture whose spec declares at least three independent contract claims that the code violates (e.g. an exit code, an event name, a regex). The gate result lists all three mismatches in a single run (deterministic regex graders, one per mismatch).
2. The existing smoke evals still pass and the lint exits 0.

## Delivery roles without nested subagents

```yaml
id: P141-inline
title: Support delivering without nested subagents (inline roles)
links:
  - skills/agentic-implement/SKILL.md
  - skills/agentic-odd-deliver/SKILL.md
  - skills/agentic-backlog/SKILL.md
```

**Problem.** A subagent cannot launch subagents. When `agentic-implement` or `agentic-odd-deliver` runs inside a subagent (e.g. a background delivery), the implement/test/review/docs roles are performed in the same thread. A test project recorded every such delivery as `COMPLETE_WITH_DEVIATIONS` (11 deviations in one item), so that status no longer distinguishes real deviations.

**Change.**
- Make **inline roles** a supported execution mode with its own procedure section in both delivery skills: detect that the Agent tool is unavailable, run each role in sequence in the same thread following that role's agent file as the procedure, and keep its rules (test-agent's FixTests constraints, review-agent's checklist and skeptical validation, docs-agent's scope).
- Add `Execution: delegated | inline` to both Result blocks. Inline execution is **not** a deviation and does not by itself produce `COMPLETE_WITH_DEVIATIONS`.
- `agentic-backlog` always runs `quality-gate-agent` from its own (main) thread, so the independent verification is never inline; document that the orchestrator chains roles itself when it can launch agents and the delivery skill cannot.

**Success criteria.**
1. A smoke eval case that runs `agentic-implement` (or `agentic-odd-deliver`) on a tiny fixture with `Agent` disallowed (`disallowed_tools: [Agent]`) and asserts, with regex graders, `Execution: inline` and a status that is not `COMPLETE_WITH_DEVIATIONS` when nothing else deviated. If that case needs Bash, tag it `needs-bash` and add instead a smoke case that checks the documented procedure through a cheaper route; state which in the PR.
2. Lint exits 0 and the Result-block contract check covers the new field.

## Structured event log

```yaml
id: P141-events
title: Write a structured events.jsonl from every tick
links:
  - skills/agentic-backlog/SKILL.md
  - skills/workflow-status/SKILL.md
```

**Problem.** A test project's dashboard needs a machine-readable history of the loop. The orchestrator wrote events by hand and got the schema wrong twice (e.g. a "null → null" transition).

**Change.**
- `agentic-backlog` appends one JSON object per line to `.agentic-backlog/events.jsonl` for every state transition, stage start/end, gate result, PR action, block/unblock, relaunch and infra retry, with a fixed schema: `ts` (ISO-8601 UTC), `item`, `type` (enumerated), `from`, `to` (statuses or stages; never both null), `ref` (branch, PR URL, commit or report path), `summary` (one line), `tick` (tick id).
- Define the schema and the `type` enumeration once, in a new reference file under `references/`, and point to it from the skill.
- `workflow-status` reads `events.jsonl` when present (recent activity section, and as evidence for inconsistency checks).

**Success criteria.**
1. The schema reference exists and the lint verifies that every `type` value used in `skills/agentic-backlog/SKILL.md` belongs to the enumeration (extend `scripts/lint_plugin.py`; add a lint self-test fixture for it).
2. A smoke eval case gives `workflow-status` a fixture with an `events.jsonl` and asserts that its report surfaces the latest events (regex graders), without Bash.

## Test runners that exit 0 on failure

```yaml
id: P141-summary
title: Read test results from the runner summary, not only the exit code
links:
  - skills/agentic-backlog/SKILL.md
  - templates/agentic-backlog.yaml
```

**Problem.** A test project's Godot test suite exits 0 even when tests fail, so the gate's step 2 passes a red suite. The v1.4 "nothing ran" check only catches zero executed tests.

**Change.**
- New optional key `commands.test_summary` in `agentic-backlog.yaml`: a regex with named groups `passed` and `failed` (optionally `skipped`) applied to the test command's output. When set, gate step 2 fails if `failed` > 0, or if the regex does not match at all (unknown output must not pass), regardless of the exit code.
- Document it in the skill's Project config table, the template and the README.

**Success criteria.**
1. The skill, template and README describe the key consistently (lint: the key appears in all three).
2. A smoke eval case: a fixture with a test log that exits 0 but reports failures, plus an `agentic-backlog.yaml` with `test_summary`; the agent applies the gate-step-2 rule from the skill and reports FAIL (regex grader), without Bash — the log is provided as a file.

## Verify the plugin version that runs

```yaml
id: P141-version
title: Report the running plugin version and release 1.4.1
links:
  - skills/agentic-backlog/SKILL.md
  - skills/workflow-status/SKILL.md
  - .claude-plugin/plugin.json
```

**Problem.** In a test project, settings pinned the plugin to a branch while the plugin cache still loaded 1.3.0 paths; nobody noticed which version was actually running. The pinned branch was later deleted on merge.

**Change.**
- `agentic-backlog`'s tick Result and `workflow-status`'s Result gain `Plugin version: <version from ${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json>`.
- `workflow-status` warns when the project config (or settings) pins a different version than the one running, when it can tell.
- README: install by tag (`vX.Y.Z`), not by branch; releases are tagged on `main`.
- Bump `.claude-plugin/plugin.json` to `1.4.1`. This item goes last.

**Success criteria.**
1. Lint checks that both Result blocks declare the `Plugin version` field and that the plugin version is semver.
2. A smoke eval case asserts that `workflow-status` on a small fixture prints `Plugin version: 1.4.1` (regex grader).
3. `plugin.json` version is `1.4.1`.
