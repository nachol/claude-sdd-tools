# O-01 — Explicit agent tools

**Map:** `odd/P380-lean-launches-1/map.md`   **Depends on:** none   **Risk:** medium

## 1. Outcome

The deterministic plugin lint requires a `tools` line on every agent under `agents/` and rejects a missing or an unknown one, and all eight plugin agents declare the tools their own flows use, so `python3 -I scripts/lint_plugin.py` stays green with every existing check and eval smoke case passing unchanged.

## 2. Acceptance Criteria

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** an agent file under `agents/` whose frontmatter has no `tools` line, **When** the lint's agent-tools self-test runs its `F-missing-tools` case, **Then** the case returns exactly `frontmatter has no tools` | Test: `scripts/lint_plugin.py` › `_selftest_agent_tools` (case `F-missing-tools`) |
| AC-2 | **Given** an agent file whose `tools` list contains `Nope` — a name that is neither in `KNOWN_TOOLS` nor `mcp__`-prefixed — **When** the self-test runs its `F-unknown-tool` case, **Then** it returns exactly `unknown tool in tools: 'Nope'` | Test: `scripts/lint_plugin.py` › `_selftest_agent_tools` (case `F-unknown-tool`) |
| AC-3 | **Given** an agent file whose `tools` list contains `mcp-x` (the dash form, not the `mcp__` prefix), **When** the self-test runs its `F-unknown-mcp-none` case, **Then** it returns exactly `unknown tool in tools: 'mcp-x'` — only `mcp__`-prefixed tools are allowed | Test: `scripts/lint_plugin.py` › `_selftest_agent_tools` (case `F-unknown-mcp-none`) |
| AC-4 | **Given** agent files whose `tools` lists are the plain comma form `Read, Bash`, an `mcp__` tool `Read, mcp__example_x`, and the bracket-wrapped form `[Read, Bash]`, **When** the self-test runs its `F-baseline`, `F-mcp` and `F-brackets` cases, **Then** none of them returns a finding | Test: `scripts/lint_plugin.py` › `_selftest_agent_tools` (cases `F-baseline`, `F-mcp`, `F-brackets`) |
| AC-5 | **Given** the real repository with all eight agents declaring the tools their flows use, **When** `python3 -I scripts/lint_plugin.py` runs from the repository root, **Then** it exits 0 and prints `lint_plugin: 0 problem(s)` | Demo: `python3 -I scripts/lint_plugin.py` → exit 0. The real-repo green is an integration property of the whole tree that only the lint command itself can observe (the map's SC-2/SC-3 verification); no isolated test case captures it, so the exact command is the check |
| AC-6 | **Given** the outcome's implementation files and its own artifacts — the O-01 status, the O-01/O-02 merge, the Learnings Log row and D-5 edits to `odd/P380-lean-launches-1/map.md`, plus the new card file — **When** I list them with `git diff --name-only a786bfa`, **Then** the only files changed are `scripts/lint_plugin.py`, the five agent files (`docs-agent`, `implement-agent`, `outcome-agent`, `plan-agent`, `test-agent`), and the outcome's own artifacts `odd/P380-lean-launches-1/map.md` and `odd/P380-lean-launches-1/outcomes/O-01-explicit-agent-tools.md` — 8 paths, nothing else; `review-agent.md`, `quality-gate-agent.md`, `triage-agent.md`, `evals/`, `hooks/`, `bench/`, `README.md` and `.claude-plugin/plugin.json` are untouched | Demo: `git diff --name-only a786bfa` returns exactly that 8-path set. The changed-file set is git working-tree state, not capturable by a unit test; the map and card changes land in the same end-of-unit commit as the implementation, so the guard's essential property is that no behavior-affecting file outside the six implementation files changes; this is the map's SC-3 guard that every existing check and eval smoke case passes unchanged |

Red-phase note (map SC-1): test-agent writes `_selftest_agent_tools` in Acceptance-first mode against a stub `_agent_tools_messages` returning `[]`. `F-missing-tools`, `F-unknown-tool` and `F-unknown-mcp-none` then fail for the right reason (the rule is not implemented); `F-baseline`, `F-mcp` and `F-brackets` pass (valid-list behavior is already satisfied). That is the self-test observed red before the rule exists. AC-5's red evidence is recorded as "Given not yet true (the rule is absent and five agents are undeclared)" — a demo recorded as not yet verifiable, verified as an integration property at Green/Close; it is neither a pass nor one of the right-reason reds, and only AC-1..AC-3 are the red-phase failures. AC-6's red evidence is that the current diff is empty, which does not equal the 8-path expected set.

## 3. Scope

**In:**
- `scripts/lint_plugin.py`: require the `tools` line on every agent under `agents/`, keep the unknown-tool rejection, add the synthetic-tree self-test, and update the module docstring's check-2 sentence.
- `agents/docs-agent.md`, `agents/implement-agent.md`, `agents/outcome-agent.md`, `agents/plan-agent.md`, `agents/test-agent.md`: add a `tools:` line derived from each agent's own flows (A-1).
- Keep the already-declaring `review-agent`, `quality-gate-agent`, `triage-agent` byte-identical.

**Out:**
- No change to `KNOWN_TOOLS`, the `mcp__` allowance, the bracket-wrapped comma parse, the `omitClaudeMd` check, or the skills branch of `check_frontmatter`.
- No change to any skill (`allowed-tools`), `templates/agentic-backlog.yaml`, `.claude-plugin/plugin.json` version, `hooks/`, `evals/`, `bench/`, or `README.md`.
- No behavior change in any delivery skill; no model routing; no new agent types. O-02 is dropped as delivered by this card (map Learnings Log, 2026-12-29).

**Applies from the map:** A-1 (each declared set derives from the agent's own flows; the broader list is kept when in doubt), §2.1 hard constraints (no existing check removed; a declared set must cover every tool call of the flows; `tools` is frontmatter only), §2.2 NFR (lint stays deterministic and offline and adds no measurable time), §2.4 non-goals (no change to the three already-declaring agents; no new agent types), §2.5 conventions (`tools` is a comma-separated list of `KNOWN_TOOLS` names; an `mcp__*` tool is allowed; tests are self-tests of the lint, offline, no sessions and no models).

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping (per-agent tool lists) | The five tool-less agents each declare `tools: Read, Write, Edit, Glob, Grep, Bash`; the three already-declaring agents keep their lists | Derived from the flows (A-1): all five read the repo and its governing artifacts (`Read`, `Grep`, `Glob`), write/edit their own artifact — the card, the plan files, code, tests, docs (`Write`, `Edit`) — and run commands: docs-agent runs `git diff` (`skills/odd-deliver/SKILL.md` stage 7), implement-agent and test-agent run the build/lint/test commands to verify Done-when (`agents/implement-agent.md` workflow step 4; `skills/agentic-implement/SKILL.md` steps 2–3), outcome-agent and plan-agent inspect the repo and its tooling. None of the five is told to spawn agents (`Agent`), invoke skills (`Skill`), browse the web (`WebSearch`/`WebFetch`) or manage tasks (`TaskCreate`/`TaskUpdate`) — those appear only in the orchestrating skills' `allowed-tools` (odd-deliver, agentic-odd-deliver, implement, agentic-implement), never the sub-agents. Where a tool's use is not certain (e.g. `Bash` for plan-agent), A-1's "broader list when in doubt" applies | decided |
| J-2 | Error model | A missing `tools` line reports `frontmatter has no tools` at the frontmatter line (1) | Parallel to the existing `frontmatter has no {key}` messages for `name`, `description`, `model` in `check_frontmatter`; the message string is stable and asserted by the self-test | decided |
| J-3 | Behavioral contract | Require `tools` for agents only (not skills); preserve the existing `mcp__` allowance and the `strip("[]").split(",")` parse exactly as-is | The map scopes O-01 to agents under `agents/` (§1.2, §2.4); the existing parse and the `mcp__` rule are existing checks the map forbids changing (§2.1) | decided |
| J-4 | Testability (self-test shape) | Refactor the agent-tools rule into a pure `_agent_tools_messages(fields) -> List[str]` and add `_selftest_agent_tools(tmp)` that builds a synthetic `agents/` tree in a `TemporaryDirectory` and asserts the messages; run it once inside `check_frontmatter`, reporting failures at `scripts/lint_plugin.py:1` | Matches the established `_selftest_*` pattern (`_selftest_compare`, `_selftest_affected_tree`, `check_on_demand_contract`): a pure findings function the check uses on real files and the self-test uses on synthetic data; deterministic, offline, in-process, no sessions or models (§2.2, §2.5) | decided |

## 5. Contract

```python
# scripts/lint_plugin.py

def _agent_tools_messages(fields: Dict[str, str]) -> List[str]:
    """Tools-rule messages for one agent's parsed frontmatter fields.

    A missing `tools` key returns ["frontmatter has no tools"]. Otherwise each
    entry of the comma-separated list (with optional surrounding brackets, exactly
    as the pre-existing check parsed it) that is neither a KNOWN_TOOLS name nor an
    `mcp__`-prefixed tool returns "unknown tool in tools: <tool!r>".

    Validates:  fields -> a flat frontmatter map (name -> raw value); "tools" (when
                present) -> a comma-separated string of tool names, optional brackets
    Fails with: never fails (rule violations are returned as messages)
    Invariants: stateless; the returned message strings are stable (asserted by the self-test)
    """
    ...

def _selftest_agent_tools(tmp: Path) -> List[str]:
    """Synthetic-tree self-test of the agent tools rule.

    Writes agents/<stem>.md files under `tmp` and asserts `_agent_tools_messages`
    on each parsed frontmatter. Returns one failure text per case
    ("<id>: findings <found>, expected <expected>"); an exception inside a case
    becomes "<id>: exception <error>"; [] when all pass.

    Validates:  none — internal, tmp owned by the caller (a TemporaryDirectory)
    Fails with: never raises (an exception inside a case becomes a failure text)
    Invariants: writes only under `tmp`; never mutates the module `problems` list
    """
    ...
```

In `check_frontmatter`, the agent branch's inline tools loop becomes:

```python
        for message in _agent_tools_messages(fields):
            report(agent, 1, message, root)
```

and the self-test runs once, after the agent loop:

```python
    try:
        with tempfile.TemporaryDirectory() as tmp:
            self_tests = _selftest_agent_tools(Path(tmp))
    except OSError as error:
        self_tests = [f"temporary directory unavailable: {error}"]
    for failure in self_tests:
        report(root / "scripts" / "lint_plugin.py", 1, f"agent tools self-test {failure}", root)
```

Module docstring, check 2, becomes `required keys (skills: name, description; agents: name, description, model, tools)`.

In each of the five agent files, inserted after the `description:` line and before the `model:` line:

```yaml
tools: Read, Write, Edit, Glob, Grep, Bash
```

### Defensive contract

```text
_agent_tools_messages
  Validates:  fields -> a flat frontmatter map (name -> raw value); "tools" (when present) -> a comma-separated string of tool names, optional surrounding brackets
  Fails with: never fails (rule violations are returned as messages)
  Invariants: stateless; the returned message strings are stable (asserted by the self-test)

_selftest_agent_tools
  Validates:  none — internal, tmp owned by the caller (a TemporaryDirectory)
  Fails with: never raises (an exception inside a case becomes a failure text)
  Invariants: writes only under `tmp`; never mutates the module `problems` list

check_frontmatter
  Validates:  root -> an existing directory (guaranteed by main()); each agents/*.md and skills/*/SKILL.md is read as UTF-8
  Fails with: never raises (unparseable frontmatter, missing keys, unknown tools and self-test failures are reported, not raised)
  Invariants: appends to the module `problems` list only; runs the agent-tools self-test exactly once per call; the skills branch, the name/description/model checks, the name==stem check and the omitClaudeMd check are unchanged
```

## 6. Steps

### Step 1 — Require and self-test the agent `tools` line in the lint

**Goal:** Make the lint require a `tools` line on every agent under `agents/` and reject unknown names through a pure, self-tested function, keeping every existing check, message string and report line intact.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
def _agent_tools_messages(fields: Dict[str, str]) -> List[str]: ...
def _selftest_agent_tools(tmp: Path) -> List[str]: ...

# check_frontmatter: replace the inline `if "tools" in fields:` loop with:
#   for message in _agent_tools_messages(fields):
#       report(agent, 1, message, root)
# and, after the agent loop, run the self-test once inside a TemporaryDirectory,
# reporting each failure as:
#   report(root / "scripts" / "lint_plugin.py", 1, f"agent tools self-test {failure}", root)
```

**Implementation Notes:**
- Extract the current inline loop (`for tool in [t.strip() for t in fields["tools"].strip("[]").split(",") if t.strip()]`) into `_agent_tools_messages` with the message string (`f"unknown tool in tools: {tool!r}"`) and the report line (1) byte-identical, so the existing unknown-tool behavior is preserved (map §2.1 hard constraint).
- Add the missing-tools branch: `if "tools" not in fields: return ["frontmatter has no tools"]`.
- Add `_selftest_agent_tools(tmp)` with at least the six cases `F-baseline`, `F-mcp`, `F-brackets`, `F-missing-tools`, `F-unknown-tool`, `F-unknown-mcp-none`; write each agent file into `tmp/agents/`, read it back and parse with `parse_frontmatter`, and compare `_agent_tools_messages` to the expected message list. Catch every exception per case and turn it into a failure text — a self-test must never abort the lint. The delivered self-test carries four additive cases from the Green phase (`F-brackets-mcp`, `F-empty-tools`, `F-blank-entries`, `F-duplicate-tool`) that pin the defensive contract and the preserved parse; the six are the required minimum.
- Invoke the self-test once at the end of `check_frontmatter` inside a `TemporaryDirectory` and report each failure at `scripts/lint_plugin.py:1` with the `agent tools self-test ` prefix, mirroring `check_on_demand_contract`. The `TemporaryDirectory` context manager releases the temp dir on every exit path (`references/defensive-programming.md` resource-release rule).
- Update the module docstring's check-2 sentence to list `tools` among the required agent keys. Do not change `KNOWN_TOOLS`, the `mcp__` rule, the `omitClaudeMd` check, or the skills branch.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` runs without a traceback and prints no `agent tools self-test` line (the six self-test cases pass).
- The run prints exactly five `frontmatter has no tools` findings — `agents/docs-agent.md:1`, `agents/implement-agent.md:1`, `agents/outcome-agent.md:1`, `agents/plan-agent.md:1`, `agents/test-agent.md:1` — and nothing else beyond the pre-change baseline (0 problems before this step).
- `git diff scripts/lint_plugin.py` shows only the extraction, the missing-tools branch, the self-test and its invocation, and the docstring line.

### Step 2 — Declare flow-derived tools on the five tool-less agents

**Goal:** Give each of the five tool-less agents a `tools` line declaring exactly the tools its own flows use, so the real-repo lint passes and the three already-declaring agents stay untouched.

**File(s):** `agents/docs-agent.md`, `agents/implement-agent.md`, `agents/outcome-agent.md`, `agents/plan-agent.md`, `agents/test-agent.md`

**Types/Signatures:**

```yaml
# In each file, inserted after the `description:` line and before the `model:` line:
tools: Read, Write, Edit, Glob, Grep, Bash
```

**Implementation Notes:**
- Derivation per A-1, one line of evidence per agent: docs-agent reads the code, runs `git diff` against the base branch and writes/edits the docs (`skills/odd-deliver/SKILL.md` stage 7; `skills/agentic-implement/SKILL.md` docs step); implement-agent reads the plan and the spec, writes/edits code, and runs the project's build/lint/static-analysis commands to verify Done-when (`agents/implement-agent.md` workflow step 4); test-agent reads code and tests, writes/edits tests, and runs the test runner and the lint (`agents/test-agent.md` Scoped verification mode; `skills/agentic-implement/SKILL.md` step 3); outcome-agent reads `map.md`, the delivered cards and the code, runs build/lint commands to understand the toolchain, and writes/edits the card; plan-agent reads the crystallized explore/spec output and writes the plan files into the target folder.
- None of the five is told to spawn an agent (`Agent`), invoke a skill (`Skill`), browse the web (`WebSearch`/`WebFetch`) or manage tasks (`TaskCreate`/`TaskUpdate`/`TaskList`/`TaskGet`) — those appear only in the orchestrating skills' `allowed-tools` (odd-deliver, agentic-odd-deliver, implement, agentic-implement) and, where their own flows justify them, in the already-declaring agents' lists (review-agent).
- Where a tool's use is not certain (e.g. `Bash` for plan-agent), keep it per A-1's "broader list when in doubt" — a denied call mid-delivery is the failure the map exists to avoid (§2.1), and an unused entry is cheap to reverse (frontmatter only, §2.1 soft).
- Do not touch `review-agent.md`, `quality-gate-agent.md` or `triage-agent.md` (map §2.4 non-goals).

**Done-when:**
- Every file under `agents/` has a `tools` line; `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s)`.
- `git diff -- agents/review-agent.md agents/quality-gate-agent.md agents/triage-agent.md` is empty.
- `git diff --name-only a786bfa` lists exactly `scripts/lint_plugin.py`, the five agent files (`docs-agent`, `implement-agent`, `outcome-agent`, `plan-agent`, `test-agent`), and the outcome's own artifacts `odd/P380-lean-launches-1/map.md` and `odd/P380-lean-launches-1/outcomes/O-01-explicit-agent-tools.md` — 8 paths.

## 7. Delivery Record

**Delivered:** 2026-12-29   **Baseline:** `a786bfa`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `scripts/lint_plugin.py` › `_selftest_agent_tools` (case `F-missing-tools`) | failed: `findings [], expected ['frontmatter has no tools']` | passed |
| AC-2 | `scripts/lint_plugin.py` › `_selftest_agent_tools` (case `F-unknown-tool`) | failed: `findings [], expected ["unknown tool in tools: 'Nope'"]` | passed |
| AC-3 | `scripts/lint_plugin.py` › `_selftest_agent_tools` (case `F-unknown-mcp-none`) | failed: `findings [], expected ["unknown tool in tools: 'mcp-x'"]` | passed |
| AC-4 | `scripts/lint_plugin.py` › `_selftest_agent_tools` (cases `F-baseline`, `F-mcp`, `F-brackets`) | passed (expected — valid-list behavior already satisfied) | passed |
| AC-5 | demo: `python3 -I scripts/lint_plugin.py` | Given not yet true (rule absent, five agents undeclared) — integration property, verified at Close | passed: exit 0, `lint_plugin: 0 problem(s)` |
| AC-6 | demo: `git diff --name-only a786bfa` + untracked | red: implementation diff empty ≠ 8-path expected set | passed: exactly the 8-path set (7 tracked paths + untracked card) |

**Files changed:**
- `scripts/lint_plugin.py` — require a `tools` line on every agent (pure `_agent_tools_messages`), synthetic-tree self-test (10 cases), `check_frontmatter` wiring, module docstring check-2 sentence
- `agents/docs-agent.md`, `agents/implement-agent.md`, `agents/outcome-agent.md`, `agents/plan-agent.md`, `agents/test-agent.md` — one `tools: Read, Write, Edit, Glob, Grep, Bash` line each
- `odd/P380-lean-launches-1/map.md` — outcome status, Learnings Log, decision log D-5/D-6
- `odd/P380-lean-launches-1/outcomes/O-01-explicit-agent-tools.md` — this card
- `review-agent.md`, `quality-gate-agent.md`, `triage-agent.md` byte-identical; `evals/`, `hooks/`, `bench/`, `README.md`, `.claude-plugin/plugin.json`, `agentic-backlog.yaml` untouched

**Tests:** 4 self-test cases added (`F-brackets-mcp`, `F-empty-tools`, `F-blank-entries`, `F-duplicate-tool`) — command: `python3 -I scripts/lint_plugin.py` — result: exit 0, `lint_plugin: 0 problem(s)` (all 10 `_selftest_agent_tools` cases pass; the six required are the acceptance tests)
**Review findings:** 1 found, 1 fixed, 0 open — LOW: the card's Step-1 note named six self-test cases while the delivered self-test carries ten; the card now names the four additive cases
**Docs updated:** none (docs-agent: the README's lint statement at `README.md:1534` stays accurate and is pinned untouched by AC-6; the lint docstrings already carry the defensive contract)
**Deviations from card:** none
**Learnings:** a two-slice cut deadlocks the gate — the rule and the declarations must ship in one slice (map Learnings Log); Green-phase additive test cases can silently drift the card's stated case list, so the card names the full delivered set.
