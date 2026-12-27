# O-02 — Three arms

**Map:** `../map.md`   **Depends on:** O-09, O-10   **Risk:** high

## 1. Outcome
`run` delivers a task with the shipped arm `plain`, `current` or `variant`, and the result of a workflow arm says which route its unit took and how it ended.

## 2. Acceptance Criteria
All tests are cases of `bench/selftest.py` with the stub CLI.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the arm files of `bench/arms/` **When** `run` is called once per arm, `variant` with `--plugin-ref <branch>` **Then** the stub gets the argv of 5.2, and `plugin_commit` is `null` for `plain`, the commit of `main` for `current` and the commit of the branch for `variant` | Test: `bench/selftest.py` › `arms-argv`, `shipped-arms` |
| AC-2 | **Given** `current` and a session that leaves correct code on `agent/BENCH-1` and an SDD unit `blocked` in `state.json` **When** `run` is called **Then** the session started in a clean workspace with one commit that holds the `backlog.md` of 5.2, and the result is accepted, since the status does not change `accepted`, with `route` `SDD` and `unit_status` `blocked` | Test: `bench/selftest.py` › `workflow-run` |
| AC-3 (failure path) | **Given** a workspace whose state shows an ODD unit, a blocked SDD unit, a unit without a method, a text outside 5.3, or no readable state **When** the unit is read **Then** each gives its own values of 5.3, and no other text of the file | Test: `bench/selftest.py` › `route-table` |
| AC-4 (failure path) | **Given** `variant` without `--plugin-ref`, with an unknown ref or with one that starts with `-`; or `plain` or `current` with `--plugin-ref` **When** `run` is called **Then** it exits 2 with one line on stderr and the stub was not called | Test: `bench/selftest.py` › `reject-plugin-ref` |
| AC-5 (failure path) | **Given** an arm file that breaks the `entry` rule of 5.1, or a task that breaks a rule of 5.2 **When** `run` is called **Then** it exits 2 with one line on stderr and the stub was not called; the loaders raise `BenchError` for every row of the `entry` and `prompt.md` rules | Test: `bench/selftest.py` › `reject-entry` |

## 3. Scope
**In:**
- `bench/bench.py`; `bench/arms/plain.json`, `current.json`, `variant.json`.
- test-agent, before Step 1: the cases named in this card; one stub scenario for AC-2; `entry: null` in the sample arm, in `Case.arm` and in the arm files that cases write by hand; the two new result keys in `RESULT_KEYS`, `make_result` and `result-values`; a `main` branch in the plugin repository of `Case.plugin`; the cases of section 2 in `BENCH_CASES` of `scripts/lint_plugin.py`.
- docs-agent: the README Benchmark section (the arms, `--plugin-ref`, `entry`, the two result keys, what only the pilot verifies; still not usable, because no task is shipped).

**Out:** real tasks (O-03); the report, which does not show the new keys (O-05); any real session.

**Self-test time:** 48 s of 60 are used. At most four new stub sessions, all in AC-1 and AC-2; AC-3, AC-5 and `shipped-arms` run in process.

**Applies from the map:** A-3, A-4, A-6, A-9, A-12, A-13, A-14; §2.1, §2.2, §2.5; SC-5. The contracts of O-08 to O-10 stay, except what section 5 replaces. The environment of the session is the one of O-08 for every arm [arms-argv].

## 4. Just-in-time Decisions
| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Security | Permissions, the same in every arm: `--permission-mode dontAsk` with the allow list of 5.2 | See the options below; (d) is not built | advisor-reviewed (map D-13) |
| J-2 | Configuration | Isolation from the person's own setup, the same in every arm: `--setting-sources project` and `--strict-mcp-config` | See the options below | advisor-reviewed (map D-14) |
| J-3 | Configuration | New required arm key `entry`; with it, the harness puts the task's prompt in a one-item `backlog.md` | The glossary makes the entry prompt arm data; the backlog has to be committed, because a tick stops on a dirty tree | decided |
| J-4 | Public API | The arm file of `variant` has `plugin_ref: "--plugin-ref"`: the ref comes from that option. It is refused for the other arms | Open question 4: the person names the ref. No git ref starts with `-`, so the value cannot be one. A fixed branch name could silently measure an old variant | decided |
| J-5 | Configuration | `current` is `main`; every arm has `--model claude-sonnet-5-6` | `HEAD` would be the variant when its branch is checked out. The model is the one the project's gate pins; agents keep their own, and `modelUsage` records the real models (map open question 7) | decided |
| J-6 | Persisted format | Two new result keys, which replaces "exactly these keys" of O-08 5.3; the version stays 1 | No real arm or task was shipped, so no real result exists. `report` refuses older files | decided |

**J-1 options.** Whether a tick finishes under any of them is verifiable only at the pilot.
- (a) `dontAsk` and an explicit list with `Bash` (recommended): what is not listed is denied, and nothing waits for an answer. `Bash` as a whole still allows any command, which the README states.
- (b) `dontAsk` and scoped rules such as `Bash(git *)`: narrower, but the loop runs compound `bash -c` and `flock` commands, so a tick is likely to be denied.
- (c) `--permission-mode auto`: a classifier decides, so runs can differ for a reason that is not the arm.
- (d) A command-line opt-in with which the person skips permissions, for a container: a later addition if (a) fails at the pilot. Never in an arm file.

**J-2 options.** Without isolation, a person who has this plugin installed gives it to `plain` as well. The effect on `--plugin-dir` skills, agents and hooks is verifiable only at the pilot.
- (a) `--setting-sources project` with `--strict-mcp-config` (recommended): leaves out the user's settings and MCP servers. A login that depends on user settings may stop working.
- (b) `--bare`: strongest, but its help says that it skips plugin hooks, which are part of the workflow, and it needs an API key.
- (c) `--safe-mode`: its help says that it disables skills, custom agents and installed plugins; the workflow arms need the first two.

## 5. Contract
### 5.1 Arm file and command
| Where | Key or option | Values |
|-------|---------------|--------|
| arm file | `entry` (new, required) | `null`: the session gets the task's prompt; or a non-empty string that does not start with `-`: the session gets this text, and the task's prompt goes to `backlog.md` |
| arm file | `plugin_ref` (added value) | `"--plugin-ref"`: the option names the ref |
| `run` | `--plugin-ref <ref>` | required for an arm with that value, refused for any other; the `plugin_ref` rules of O-08; any value of the arm file other than `"--plugin-ref"` that starts with `-` is still refused [reject-plugin-ref] |

### 5.2 Shipped arms
| Arm | `entry` | `plugin_ref` | `deliverable` |
|-----|---------|--------------|---------------|
| `plain` | `null` | `null` | `workspace` |
| `current` | `/claude-sdd-tools:agentic-backlog` | `main` | `state-branch` |
| `variant` | `/claude-sdd-tools:agentic-backlog` | `--plugin-ref` | `state-branch` |

`args` is the same list in the three files, and no item holds `dangerously-skip-permissions` or `bypassPermissions` [shipped-arms]. The list:
```json
["--model", "claude-sonnet-5-6", "--permission-mode", "dontAsk",
 "--allowedTools", "Agent,Bash,Edit,Glob,Grep,Read,Skill,Write",
 "--setting-sources", "project", "--strict-mcp-config"]
```
The flags are in `claude --help` of version 2.1.358. Verifiable only at the pilot: that they work together, that the slash entry runs, and J-1 and J-2.

`bench/arms/` now exists, which replaces the first half of O-08 J-2.

The argv is the one of O-08, with `entry` in the place of the task's prompt when there is one [arms-argv].

`backlog.md`, in the `start` commit of an arm with `entry` [workflow-run]:
````text
# Backlog

## Deliver the task

```yaml
id: BENCH-1
title: Deliver the task
status: ready
```

<text of prompt.md>
````
For every arm, `prompt.md` has no line that matches `BACKLOG_LINE`, which the loop would read as part of the backlog's structure. With `entry`, `start/` has no `backlog.md`, which `run` refuses before the CLI starts [reject-entry].

### 5.3 Result file
| Key (new) | Value |
|-----------|-------|
| `route` | `SDD`, `ODD` or `unknown`; `null` for an arm without `entry` |
| `unit_status` | `ready`, `triaged`, `in-progress`, `in-review`, `done`, `blocked`, `needs-input`, `split` or `unknown`; `null` for an arm without `entry` |

They are `method` and `status` of the item `BENCH-1` in `state.json`, read under the file rules of O-10 5.3; anything else is `unknown` [route-table]. The result records the pair; naming route classes is O-05 (map D-15). Neither key changes `accepted` [result-values, workflow-run].

```python
ENTRY_ITEM = "BENCH-1"
BACKLOG_LINE = r"(?m)^(## |id:|status:|\s*depends[_-]on\s*:)"      # used with re.search
ROUTES = ("SDD", "ODD", "unknown")
UNIT_STATUSES = ("ready", "triaged", "in-progress", "in-review", "done", "blocked",
                 "needs-input", "split", "unknown")
# Arm gets the field `entry: Optional[str]`.
def read_unit(workspace: Path) -> Tuple[str, str]:
    """The route and the status of the unit in state.json."""
```
```text
bench.py run (added to O-08 to O-10)
  Validates:  --plugin-ref -> 5.1 [reject-plugin-ref]
  Fails with: any difference -> exit 2 before the CLI starts [reject-plugin-ref]
  Invariants: none added
load_arm, load_task (added)
  Validates:  entry -> 5.1; prompt.md -> BACKLOG_LINE [reject-entry]
  Fails with: any difference -> BenchError [reject-entry]
  Invariants: none added
read_unit
  Validates:  state.json -> 5.3 [route-table]
  Fails with: never fails; what it cannot read is `unknown` [route-table]
  Invariants: returns only values of ROUTES and UNIT_STATUSES [route-table]
parse_result (added)
  Validates:  the values of 5.3; both keys are null or neither is [result-values]
  Fails with: any difference -> BenchError that names the key [result-values]
  Invariants: none added
```

## 6. Steps

### Step 1 — Arm data and the plugin ref
- **Goal:** The three arms load, and the ref of `variant` comes from the command line.
- **File(s):** `bench/bench.py`, `bench/arms/*.json`
- **Types/Signatures:** the `Arm` field, `load_arm` (5.3).
- **Implementation Notes:** Settle the ref before `resolve_ref`, which stays the one place that checks that it exists.
- **Done-when:** `reject-plugin-ref` and `shipped-arms` pass with `--only`.

### Step 2 — Entry and backlog
- **Goal:** A workflow session starts from its entry prompt with the task as its one backlog item.
- **File(s):** `bench/bench.py`
- **Types/Signatures:** `ENTRY_ITEM`, `BACKLOG_LINE` (5.3); `make_workspace(task: Task, run_dir: Path, backlog: bool = False) -> Path`, internal, still raises BenchError.
- **Implementation Notes:** Create `backlog.md` with mode `x`, before the commit.
- **Done-when:** `reject-entry` passes with `--only`.

### Step 3 — Route and end state
- **Goal:** Each new result says how the workflow's unit ended.
- **File(s):** `bench/bench.py`
- **Types/Signatures:** `ROUTES`, `UNIT_STATUSES`, `read_unit`, `parse_result` (5.3).
- **Implementation Notes:** Share the bounded read of `state.json` with `state_branch`. Read the unit before the hidden tests run the delivered code, which could change the file [workflow-run: the delivered code rewrites `state.json` when imported, and the result keeps `SDD`, `blocked`].
- **Done-when:** `arms-argv`, `workflow-run` and `route-table` pass; `python3 -I -B bench/selftest.py` exits 0 in under 60 seconds, and `python3 -I scripts/lint_plugin.py` exits 0.

## 7. Delivery Record

**Delivered:** 2026-12-27   **Baseline:** `8c8c6d5`

Red evidence: each new case failed before the implementation, on its own rule.

| Criterion | Test (`bench/selftest.py`) | Red evidence | Green evidence |
|-----------|----------------------------|--------------|----------------|
| AC-1 | `arms-argv`, `shipped-arms` | failed: unknown arm, no arm files | passed |
| AC-2 | `workflow-run` | failed: unknown arm `current` | passed |
| AC-3 | `route-table` | failed: no `read_unit` | passed |
| AC-4 | `reject-plugin-ref` | failed: unrecognized `--plugin-ref` | passed |
| AC-5 | `reject-entry` | failed: `entry` refused as an extra key | passed |

**Beyond the card:** none. `start/backlog.md` is refused when the workspace is made, not by a loader. A NUL byte in `entry` is not refused by the arm rules; the CLI then cannot start.

**Self-test time:** 44 s for 99 lines, measured on the delivery machine (limit 60 s).

**Files changed:** `bench/bench.py`, `bench/arms/` (three arm files), `bench/selftest.py`, `bench/fixtures/stub_cli.py`, `bench/fixtures/arms/sample-plugin.json`, `scripts/lint_plugin.py` (case names of check 24), `README.md` (Benchmark section), this card, the map.
