# Backlog

<!--
Backlog for this plugin's own development, consumed by `agentic-backlog` (see templates/backlog.md
for the format). Human-authored only. Tests for this repository are the lint and the eval suite
described in CLAUDE.md; every item's acceptance is expressed as eval cases and/or lint checks.
Source of these items: field feedback from a test project that uses the plugin on v1.3/v1.4 (patch release 1.4.1,
then minor release 1.5.0). The 1.5.0 items run in cloud sessions with ephemeral containers and REST-only GitHub access.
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
- README: a "Cloud sessions" section. Declaring the plugin in `.claude/settings.json` is not enough in a fresh cloud container ("Unknown skill"); the environment's setup script must run `claude plugin marketplace add "$PWD" && claude plugin install <plugin>@<marketplace>`. Mention that a stale plugin cache can load an older version, which the new `Plugin version` field reveals.
- Bump `.claude-plugin/plugin.json` to `1.4.1`. This item goes last.

**Success criteria.**
1. Lint checks that both Result blocks declare the `Plugin version` field and that the plugin version is semver.
2. A smoke eval case asserts that `workflow-status` on a small fixture prints `Plugin version: 1.4.1` (regex grader).
3. `plugin.json` version is `1.4.1`.


## Loop state that survives ephemeral containers

```yaml
id: P150-state
title: Unblock from the PR and persist loop state outside the container
links:
  - skills/agentic-backlog/SKILL.md
  - skills/workflow-status/SKILL.md
```

**Problem.** With the file source, `.agentic-backlog/state.json` is local and git-excluded. In cloud sessions every new container starts without it: the loop reconstructs status from branches and PRs (costly at every start) and loses `guidance`, `block_kind`, `refine_pending`, `attempts` and `consecutive_blocked`. Unblocking an item means editing `state.json` by hand, which an owner following from a phone cannot do. Handing the loop over to a new session also means rewriting its context by hand.

**Change.**
- Unblock from the PR, also for the file source: a human adds the label `agent:unblocked` to the item's draft PR (or comments `/unblock <guidance>`); the loop treats it like state `status: ready` plus `guidance`.
- Persist the loop-managed fields of each item in a hidden `<!-- agentic-backlog-state {...} -->` block in its PR (body or latest loop comment), as the GitHub source already does on issues. Reconstruction reads that block first, so a fresh container recovers the full state from GitHub.
- A handoff summary: `workflow-status` (or the tick Result) can print, per item, status, PR, block reason and guidance, plus pending human decisions and the recommended `/goal` condition.

**Success criteria.**
1. Lint checks that the skill documents the PR unblock label and the state block marker consistently with the GitHub source.
2. A smoke eval: given a fixture with no `state.json` and a PR body carrying the state block (provided as a file), the agent reconstructs `block_kind` and `guidance` (regex grader).

## Read only what the tick needs from the backlog

```yaml
id: P150-scan
title: Scan backlog headers instead of reading the whole file every tick
links:
  - skills/agentic-backlog/SKILL.md
```

**Problem.** `eligible_items()` reads the whole `backlog.md` every tick. With many finished items that is the largest fixed cost per tick, and it grows with the project.

**Change.** Scan only each item's `## title` and its yaml block (`id`, `status`, `links`) with a script or Grep; read an item's prose only when triaging it; skip `done` items (state, or merged PR) without reading them. The cost per tick no longer depends on the backlog size.

**Success criteria.**
1. Lint checks that the skill's eligibility step references the header scan.
2. A smoke eval with a long backlog fixture (many done items, one ready item at the end): the agent picks the ready item and its trace shows no full Read of the backlog prose (tool_used / regex grader).

## Compact gate output

```yaml
id: P150-gate-output
title: Save full gate logs to files and pass a fixed summary to agents
links:
  - skills/agentic-backlog/SKILL.md
```

**Problem.** Gate step 2 (build, lint, test) returns thousands of lines that enter the orchestrator's context and every fix pass.

**Change.** A standard wrapper saves each command's full log to a file and returns a fixed summary per command: exit code, counts, the first N failures with `file:line`, and the log path, plus `GATE_EXIT`. Fix agents receive the summary and the path, and read the log by ranges when needed. Reuse the capture introduced for `commands.test_summary` (1.4.1).

**Success criteria.**
1. The wrapper is self-tested by the lint (summary format, exit code passthrough, log file written).
2. A smoke eval: given a long failing log (file), the agent hands the fix pass the summary and the path, not the whole log (regex grader).

## PR behind or in conflict without auto-merge

```yaml
id: P150-behind
title: Keep in-review PRs mergeable when main moves
links:
  - skills/agentic-backlog/SKILL.md
```

**Problem.** 1.4 re-gates a PR that is behind the default branch only before an auto-merge. Without `--auto-merge`, a PR that falls behind or gets a conflict (`mergeable_state` `behind` or `dirty`) waits for a human with no signal; after merging main, a PR can also turn red because another merged item changed shared behaviour.

**Change.** In Step 1, when an in-review PR is `dirty` (conflict) or turns red after the default branch moved, merge the default branch into it (never rebase), resolve with a conflict fix pass or a normal fix pass, re-run gate steps 1–3 and push. It counts as the tick's unit. A PR that is only `behind` with green CI is left alone unless `--auto-merge` is set (unchanged).

**Success criteria.**
1. Lint checks that Step 1 names the `dirty` case and the re-gate.
2. A smoke eval: a fixture with PR state JSON (`mergeable_state: dirty`, provided as a file) — the agent's planned action is the merge-in plus re-gate, not a rebase and not "wait" (regex grader).

## REST-only GitHub environments

```yaml
id: P150-rest
title: REST-only mode and a configurable ready/draft endpoint
links:
  - skills/agentic-backlog/SKILL.md
  - templates/agentic-backlog.yaml
```

**Problem.** In cloud sessions only `gh api` (REST) works; `gh pr checks/view/list/create/merge/ready` and `gh label create` are refused. The loop tries every primary command first and falls back each time, which wastes tokens, and marking a PR ready or back to draft has no standard REST endpoint (that environment exposes a non-standard one).

**Change.**
- New config key `remote.mode: auto | rest` (default `auto`). With `rest`, the loop uses the REST column of the Remote operations table directly.
- New config keys for the ready / back-to-draft operations (method + path template), used when set; otherwise the current "record under Needs human attention" behaviour.
- Optionally a helper script with the loop's REST operations, self-tested by the lint.

**Success criteria.**
1. Skill, template and README describe the keys consistently (lint).
2. A smoke eval: with `remote.mode: rest` in the fixture config, the agent's planned command for "PR state" and "create PR" is the `gh api` form (regex grader).

## Decision events in the event log

```yaml
id: P150-decision-events
title: Log decisions and human-needed items in the event log
links:
  - skills/agentic-backlog/SKILL.md
  - references/event-log.md
  - scripts/agentic_events.py
```

**Problem.** The 1.4.1 event log records status transitions, stages, gates and PRs, but not decisions (`self-decided` / `advisor-reviewed`) nor items that need the human. An owner's dashboard needs both to show "decisions pending on your side".

**Change.** New event types (for example `decision` with its source, and `needs-human` with the reason) in the reference, the helper and the skill's emission points; lint check 9 keeps them in sync. `workflow-status` lists open human-needed events.

**Success criteria.**
1. Lint check 9 covers the new types (reference, helper, markers).
2. Helper self-tests cover the new types; a smoke eval shows `workflow-status` listing a pending human decision from a fixture log (regex grader).

## Archive finished items (optional)

```yaml
id: P150-archive
title: Optional command to archive finished backlog items
links:
  - skills/agentic-backlog/SKILL.md
  - README.md
```

**Problem.** Finished items stay in `backlog.md` forever. The loop must never write that file, so archiving cannot be automatic.

**Change.** A separate, human-invoked skill (for example `backlog-archive`) moves `done` items (state, or merged PR) to `docs/backlog-archive.md` as one line each (id, title, PR) and opens a PR with the change. Off by default; the loop itself never runs it. Reconstruction keeps working, since it reads branches and PRs.

**Success criteria.**
1. Lint checks the new skill's frontmatter and that agentic-backlog still never writes the backlog file.
2. A smoke eval with a fixture backlog and state: the skill proposes exactly the done items for archiving (regex grader).

## Cheaper quality gate

```yaml
id: P150-cheap-gate
title: Cheaper quality gate
links:
  - skills/agentic-backlog/SKILL.md
  - templates/agentic-backlog.yaml
  - README.md
```

**Change.** Make the loop's quality gate cheaper. Run this before P150-scan and P150-version. Three changes:
1. **Reuse the last passing suite after a documentation-only fix pass.** When the fix pass changed only `specs/` or `odd/`, gate step 2 runs lint and keeps the previous passing suite run instead of paying for it again. Any change under `skills/`, `agents/`, `evals/`, `scripts/`, `templates/` or `references/` still runs the full suite. The gate report names the commit whose result was reused.
2. **Stop early on an API error.** Before the full suite, the gate runs the cheapest smoke case once. If that run ends on an API error, the gate reports an `infra` failure and runs nothing else.
3. **One full suite per unit.** The delivery skills run lint plus the new and changed cases only; the gate keeps the only full run.

**Why.** Each full suite costs about US$5. On P150-state, three fix passes in a row changed only spec and evidence text, and each one re-ran all 19 cases. A suite that fails on a rate limit takes 29 minutes, and the loop tries it three times.

**Success criteria.**
1. A fix pass that changes only `specs/` or `odd/` ends with a gate report that names the reused commit, and no suite ran in that gate.
2. A fix pass that changes any file under the listed code paths still runs the full suite.
3. When the pre-flight case ends on an API error, the gate stops with an `infra` failure before any other case runs.
4. Lint passes and pins the rule: the path list, the pre-flight step and the report line.
5. The README explains when a suite result is reused.

## Proportionate gate for text repositories

```yaml
id: P150-text-gate
title: Proportionate gate for text repositories
links:
  - skills/agentic-backlog/SKILL.md
  - agents/quality-gate-agent.md
  - templates/agentic-backlog.yaml
  - README.md
```

**Change.** Make the loop's quality gate proportionate for repositories that are mostly text: skills, agents, references and documents, plus a few scripts. Run this before P150-version. Two changes:
1. **Artifact notes are not failures.** In gate step 3, a finding that is only a mismatch inside a governing artifact (spec, plan, card, map or evidence file) is a note, not a FAIL. Examples: a count of cases or graders, a step number, a file list. The gate lists these notes in the PR under **Needs human attention**. A finding still FAILs when shipped text or code (a skill, an agent, a script, a template, an eval case) contradicts the spec, when a declared behaviour has no test or written acceptance, or when the verifier is weakened.
2. **A text profile for gate step 2.** A project can set a profile for text repositories in its config. Under that profile, a unit that changes only markdown runs the lint plus the eval cases that cover the changed files. The mapping from case to file is declared in the case, not guessed. A unit that changes a script, the lint, an eval fixture or grader, or the project config runs the full suite.

**Why.** On this repository the gate runs 20 to 23 real-model eval cases per attempt, and every unit pays it again after each fix pass. P150-cheap-gate-2 was blocked after three step-3 reviews. Each review rejected it for spec and plan bookkeeping: counts of cases and graders, a plan step number, a file list. None of those findings was a defect in the shipped skills. P150-cheap-gate-1 was blocked on timeouts of cases that its change does not touch.

**Success criteria.**
1. A step-3 review whose only findings are mismatches inside governing artifacts ends PASS. The PR body lists each finding under **Needs human attention**.
2. A review that finds shipped text or code contradicting the spec, a declared behaviour with no test or written acceptance, or a weakened verifier still ends FAIL.
3. With the text profile on, a unit that changes only markdown runs the lint plus exactly the eval cases declared to cover its changed files. A unit that changes a script, the lint, an eval fixture or grader, or the project config runs the full suite.
4. Lint pins both rules and the case-to-file declaration, and the README documents the profile and how a case declares what it covers.
5. Eval cases show both sides of each rule. For change 1, a review with only artifact mismatches is a PASS with notes, and a review with a contradicting skill is a FAIL. For change 2, a markdown-only change runs the subset, and a script change runs the full suite.

## Loop-state spec cleanup

```yaml
id: P150-state-spec
title: Loop-state spec cleanup
status: ready
links:
  - specs/loop-state-in-pr/spec.md
  - specs/loop-state-in-pr/plan/00-overview.md
  - skills/agentic-backlog/SKILL.md
  - odd/P150-scan/map.md
```

**Change.** Bring `specs/loop-state-in-pr/` in line with the merged code. PR #14 was merged on 2026-12-16 with these spec and plan findings still open from its last quality review. Its code, tests and merge passed. Four groups:
1. **NFR-2 bounds.** Rewrite the remote-call bounds to match the skill's worst cases, or narrow the skill to fit the bounds. Three cases are understated:
   - queued `pr-state-block` and `pr-label-remove` entries can accumulate, because the skill appends and never replaces;
   - the label ensure also fires on a tick-start retry of a blocked block;
   - "Collaborator permission" is called once per comment, not once per author.
2. **NFR-1 cost.** The case `backlog-reconstructs-from-pr-block` costs US$0.31–0.38 per run against a US$0.30 target. Accept the overrun in a Decision Log row, or make the case cheaper.
3. **Plan checklist.** The Delivery Checklist and Conventions of `plan/00-overview.md` name lint docstring item 12; the loop-state check is item 15.
4. **Wording.** §3.3 runtime rows 3–4 lack the "review only" note that EC-11 and EC-23 carry.
5. **P150-scan map.** North-star SC-2 in `odd/P150-scan/map.md` still reads "green 3/3 on the branch" as a smoke eval, but D-8 made the header scan best-effort and its eval `backlog-header-scan` a `manual` case. Restate SC-2 as review-only (non-gating), in line with D-8.

**Why.** These are text mismatches, not defects in the shipped skill. The item waited until the plugin was updated to 1.5.0, where P150-text-gate-1 makes such mismatches notes rather than failures. Change 1 has one behavioural option, keeping one queued entry per item and operation, which would also cap the retry cost.

**Success criteria.**
1. Every NFR-2 row is true for the delivered skill, or the skill is narrowed to the row.
2. NFR-1 is met, or a Decision Log row accepts the measured cost.
3. The plan's Delivery Checklist is true on `main`.

## Release 1.5.0

```yaml
id: P150-version
title: Release 1.5.0
links:
  - .claude-plugin/plugin.json
  - README.md
```

**Change.** Bump `.claude-plugin/plugin.json` to `1.5.0` and update the README for the 1.5 features. This item goes last.

**Success criteria.**
1. `plugin.json` version is `1.5.0`; lint passes.

## Leaner loop context

```yaml
id: P160-context-diet
title: Leaner loop context
status: ready
links:
  - skills/agentic-backlog/SKILL.md
  - references/defensive-programming.md
  - CLAUDE.md
  - README.md
```

**Change.** Make the loop and its agents load less text and follow it better. The item waited until 1.5.0 shipped. Three changes:
1. **Split the loop skill.** Keep a short core in `skills/agentic-backlog/SKILL.md`: the arguments, the tick algorithm and the Result block. Move what a tick reads only sometimes into `references/` files that it loads when needed: tick-start reconciliation when something is in flight, the GitHub source, and the REST fallbacks.
2. **Short checklists for the agents.** The long references get a one-page version that the agents load by default. The long version is read only when a step needs it.
3. **One sentence instead of the lint bullet.** `CLAUDE.md` keeps the lint command and one sentence. The list of lint contracts moves to a reference file.

**Why.** Claude Code's memory documentation says that a longer instruction file costs more context and is followed less, and advises loading a rule only when it applies. The loop skill is loaded whole by every tick and by every eval case that uses it. P150-scan is blocked because the model skipped a rule written in that skill: the case passed 2 of 10 runs. The lint bullet lists every contract in one sentence and conflicted in PR #14 and PR #15.

**Success criteria.**
1. The core skill file is at most half its 1.5.0 size, and lint fails when it grows past that ceiling.
2. Each moved section has a lint check that pins when the loop must read its new file.
3. Every existing eval case still passes, and none is weakened.
4. The lint bullet in `CLAUDE.md` is one sentence that points to the reference file, and lint checks that the reference file lists every numbered check.
5. The README maps each moved section to its new file.

## Hook-enforced loop rules

```yaml
id: P160-hooks
title: Hook-enforced loop rules
status: ready
links:
  - skills/agentic-backlog/SKILL.md
  - templates/agentic-backlog.yaml
  - README.md
```

**Change.** Enforce the loop's "never" rules with a `PreToolUse` hook instead of prose alone. The item waited until 1.5.0 shipped. The plugin ships the hook: one `hooks/hooks.json` and one short script. The script reads the command, prints one line with the rule it applied, and rejects a tool call that would:
1. force-push, rewrite pushed history, or push to the default branch;
2. commit or push a change that contains an absolute path under a user's home directory;
3. commit while `scripts/__pycache__` is staged;
4. write the human-authored backlog file or the loop's project config while a tick is running.

**Why.** Claude Code's documentation says that instruction files are context, not enforcement, and that a guarantee needs a hook. Today these rules are prose in the loop skill, and the loop operator checks them by hand before every commit. A local path reached a pushed commit on `agent/P150-state` and had to be removed in a later commit.

**Success criteria.**
1. The hook script has a self-test with one rejected and one allowed command per rule, and lint runs that self-test.
2. With the hook active, each of the four actions is rejected before anything runs. The tick's own actions still work: create and rename the unit branch, commit, push it, and merge with `--auto-merge`.
3. A commit whose diff contains a home-directory path is rejected, also when the path is in an evidence file.
4. The README says what the hook rejects and how to turn it off.
5. The loop skill names the hook next to each rule it enforces, and lint pins that.

## Run only the affected eval cases at the gate

```yaml
id: P160-affected-cases
title: Run only the affected eval cases at the gate
links:
  - references/backlog-quality-gate.md
  - skills/agentic-backlog/SKILL.md
  - templates/agentic-backlog.yaml
  - README.md
```

**Change.** Let a project run only the eval cases that a unit affects at gate step 2, and the full suite before a release. This takes up change 2 of P150-text-gate, which was dropped from 1.5.0. Three changes:
1. **Each case declares what it covers.** A smoke case names the skills, agents, references or scripts it covers. The mapping is declared in the case, never guessed. A smoke case without a declaration always runs.
2. **The gate selects by the diff.** When a project turns this on (off by default), gate step 2 runs the lint plus the cases whose declared files are in the unit's diff, and the cases the unit adds or changes. A change to the project config, or to a file that no case declares, runs the full suite. The project config can list paths that no eval case exercises, such as the lint or a hook that the lint tests: a change to them selects no case. A skill, an agent or a reference cannot be on that list. The gate report lists the cases that ran, the cases that were skipped and the reason for a full run.
3. **The full suite guards the release.** A release unit always runs the full suite, whatever its diff.

**Why.** On 2026-12-22 the full smoke suite had 28 cases and an estimated list-price cost of $3.57 on Sonnet. Every unit pays it, whatever it changes. The four `qga-*` cases cost $0.91 of that, because they launch an agent that runs on Opus, and they matter only when that agent or what it reads changes. 26 of the last 31 units changed the lint, so a rule that runs everything on a lint change would save almost nothing. No eval case runs the lint; every gate does.

**Success criteria.**
1. With the option on, a unit that changes one agent runs the lint plus exactly the cases that declare that agent and the cases without a declaration.
2. A unit that changes the project config or an undeclared file runs the full suite, and the report says why. A path listed as not exercised by any eval case does not count as undeclared.
3. A release unit runs the full suite.
4. With the option off, the gate behaves as before.
5. Lint fails when a case declares a path that does not exist.
6. A selection never passes a unit with zero cases run when its diff changes a skill, an agent or a reference.
7. The README says how a case declares what it covers and what risk remains: a regression outside the declared files appears only at the next full run.

## GitLab support in the backlog loop

```yaml
id: P170-gitlab
title: Support GitLab-hosted repositories in agentic-backlog
links:
  - skills/agentic-backlog/SKILL.md
  - references/backlog-rest-fallbacks.md
status: ready
```

`agentic-backlog` (1.6.0) only works with GitHub. Every PR, CI, label and comment operation uses `gh`, and `remote.mode: rest` is `gh api`, so it does not help. On a repository whose only remote is gitlab.com, `gh repo view` and `gh pr list` fail with "none of the git remotes configured for this repository point to a known GitHub host". From the skill text (no tick was run): `git push` would succeed, then PR creation would fail, be classified `infra`, and end up tripping the circuit breaker.

**Scope:** the file source on gitlab.com, using `glab`. A `gitlab:<label>` issue source is out of scope.

**What needs a GitLab form:**
- Provider detection from the `origin` URL (or a config key), including nested group paths: `{o}/{r}` does not fit `group/subgroup/project`.
- Every row of "Remote operations": MR state, MR for a branch, create, edit body, ready/draft, merge methods, merge, labels, notes, CI status, job logs, retry.
- Trust rules: `isCrossRepository` maps to `source_project_id != target_project_id`. The `author_association` and collaborator-permission checks behind `/unblock` need an equivalent based on project membership level.
- CI: classify from the MR's `head_pipeline`; read failed job logs and retry jobs.
- `--auto-merge`: `glab mr merge` defaults to `--auto-merge=true` (checked on glab 1.53.0), so it must be disabled explicitly. The merge method is mostly a project setting on GitLab, not a free choice per call.
- Authentication check with `glab auth status`.
- `workflow-status` and `backlog-archive` also read PR state and need the same forms.
- `scripts/lint_plugin.py` pins GitHub wording in the skill text; update the pins together with the text.

**Success criteria.**
1. On a gitlab.com remote with `glab` authenticated, one tick takes a file-source item to an open MR with the state block in its description, without calling `gh`.
2. A later tick detects a merge done by a human and advances the item.
3. A red pipeline is classified (project failure or `infra`) and handled as on GitHub.
4. A draft MR of a blocked item is resumed by the `agent:unblocked` label or by an `/unblock` note from an authorized member; other notes are ignored.
5. Without `--auto-merge`, no MR is merged or set to merge when the pipeline succeeds.
6. On an unsupported host, the tick stops at start with a clear reason, before any branch or commit is created.
7. GitHub behavior is unchanged.

## `--auto-merge` checks the target branch and a fresh default branch (GitHub)

```yaml
id: P180-automerge-guard
title: Guard the GitHub auto-merge against a retargeted PR and a stale default branch
links:
  - skills/agentic-backlog/SKILL.md
status: ready
```

Found while reviewing the GitLab merge of `P170-gitlab` (from the skill text; neither case was reproduced on GitHub). The "CI green + `--auto-merge`" rule of Step 1 (1.6.0) has two gaps, and a merge cannot be undone:

- **Target branch not checked.** The ancestor check compares with the default branch, but `gh pr merge <n>` merges into the PR's own base. If someone retargets a loop PR to another branch, the loop merges it there; an SDD item becomes `done` without reaching the default branch, and an ODD outcome can be delivered again.
- **Stale default branch.** Under `/goal`, a CI watch of several minutes can run between the tick's `git fetch` and the ancestor check, so a PR that is behind the new default branch can pass the check and merge without its combination ever being gated.

The GitLab path already guards both (`pr-merge --base`, and a `git fetch` right before the check).

**Success criteria.**
1. A green loop PR whose base is not the default branch is not merged and is listed under **Needs human attention**.
2. The default branch is fetched right before the ancestor check; if the PR branch moved since CI was read, nothing is merged this tick.
3. Without `--auto-merge`, behavior is unchanged.
4. `skills/agentic-backlog/SKILL.md` does not grow past its lint ceiling.

## The home-path hook rule blocks merge commits

```yaml
id: P190-hook-merge-commit
title: Let a merge commit through when its home paths already come from the other branch
links:
  - scripts/loop_guard.py
  - odd/P160-hooks/map.md
status: ready
```

Seen on 2026-12-23 while merging `main` into an old branch: rule `home-path` rejected the `git commit` that closed the merge. The rule reads the whole staged diff, and the merge staged the hook's own fixtures and documents from `main`, which hold example home paths. None was a real path, and each of those files was identical to `main`. A person can run the commit outside the hook; an unattended loop that resolves a conflict cannot.

**Success criteria.**
1. A merge commit whose matching lines are all already in a parent of the merge passes.
2. A merge commit that adds a matching line found in no parent (for example, typed while resolving a conflict) is rejected.
3. A commit that is not a merge behaves as before.
4. The hook stays within its latency limit, and each new case has a fixture that lint runs.

## The hook latency check fails on a loaded machine

```yaml
id: P190-hook-latency-gate
title: Keep the hook latency check from failing the lint because of machine load
links:
  - scripts/lint_plugin.py
  - scripts/loop_guard_selftest.py
status: ready
```

Lint check 18 requires each allowed hook call to run in under 50 ms. On a loaded machine, or with several lints running at once, it fails with timings of 51 to 116 ms on an unchanged hook. On 2026-12-23 this made the lint fail during the load of other work, and made baseline rows of the outcome verifiers fail until they ran one at a time. A gate that runs the lint can block a unit that has no defect.

**Success criteria.**
1. With the CPUs saturated, lint on an unchanged tree reports no latency problem.
2. A hook that is really slow (for example, an added delay of 100 ms) still fails the lint.
3. The limit that the check enforces, and how it discounts load, are stated in one place.

## Merge queue: keep one loop PR ready to merge

```yaml
id: P200-merge-queue
title: Keep one loop PR at a time ready to merge, with declared conflict keys
links:
  - skills/agentic-backlog/SKILL.md
  - templates/agentic-backlog.yaml
status: ready
```

Deliver after `P180-automerge-guard` (it changes the same merge rule) and `P190-hook-merge-commit` (every head update makes a merge commit).

**Problem.** With several loop PRs open they can collide: two take the same protocol or version number, or edit the same area, and a person has to order them, update each one and re-check it by hand. It happens today with one unit per tick, because a new item starts from the default branch while earlier PRs are unmerged. The end goal is to run independent work in parallel; this first stage handles collisions and measures whether independence can be predicted. Running units in parallel is out of scope.

**Behavior.**
- On only when the config has a `merge_queue` key. Without it nothing changes. The loop merges nothing it does not merge today.
- Members are the loop PRs of `in-review` items. Drafts, blocked PRs and PRs with a hold label are not members and hold no keys. One member is the **head**: the oldest when there is none, then the same one until it merges, blocks or is held. The choice is a label on the PR, so it survives a rebuilt state.
- Only the head is serviced. It is merged up and fully re-gated when it is behind the default branch and it conflicts, holds a key, or the trial merge is undetermined. Behind with a clean trial merge and no key, it is left as it is. Green CI (or none) means **ready**: a second label, a needs-human event, and the Result block names the head and the members behind it. Red CI goes to failure handling; pending CI waits.
- With `--auto-merge`, today's merge rule applies (a PR behind the default branch is always re-gated first), and a head whose merge is refused gets the hold label.
- Top-level `conflict_keys` (reserved today) declares exclusive resources: `paths` and an `on_update` instruction, run on every head update of a PR that holds the key, merge conflict or not, including the records that state the old value. A PR holds a key when its diff matches the paths or its item declares it.
- A unit that would open a new PR (the next ODD outcome included) is skipped while a member holds one of the keys its item declares. If every eligible item is skipped, the tick is idle and says which PR it waits for.
- Triage also predicts each item's keys, or `unknown`; for a later ODD outcome the prediction comes from its map row. Declared keys win. The prediction changes no behavior here. The item's report records predicted against touched keys, and, each time the head is found behind, whether the trial merge conflicted, on which paths and with which PRs; `workflow-status` summarizes both and shows the queue.
- A head that cannot be read leaves the queue untouched for that tick. A malformed `merge_queue` stops the tick; an unknown key on an item warns.
- No cap on waiting members for now.

**Success criteria.**
1. With several open PRs, only the head is merged up or gated, and it stays the head when an older PR becomes a member again.
2. A head that is behind, merges cleanly and holds no key is reported ready without a gate run; with a key, `on_update` runs and the gate passes before it is ready.
3. A held or blocked head is replaced by the next member.
4. An item that declares a held key is skipped and the next eligible item is taken.
5. Each delivered unit has its predicted and touched keys in its report.
6. A project without `merge_queue` behaves as before, on GitHub and GitLab and with both backlog sources.
7. `skills/agentic-backlog/SKILL.md` does not grow past its lint ceiling: the rules go in a reference file read only when the queue is on.
