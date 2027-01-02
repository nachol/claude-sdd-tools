# claude-sdd-tools

A Claude Code plugin that implements two delivery workflows that share the same quality bar:

- **Spec-Driven Development (SDD)** — from problem definition through a complete specification, a full implementation plan, implementation, review, testing, and documentation. Best when a contract must be closed whole before use.
- **Outcome-Driven Development (ODD)** — the goal is framed once as an outcome map, then delivered as small vertical slices (outcomes), each planned just-in-time and closed completely (acceptance tests red → green, scoped review, docs) before the next one starts. Best when work can ship and be validated incrementally.

Both workflows share a [defensive programming baseline](references/defensive-programming.md), and an unattended [backlog loop](#backlog-loop) can triage each backlog item to SDD or ODD and deliver it as pull requests behind an independent quality gate.

## Overview

This plugin provides 5 interactive skills, 5 agentic (unattended) counterparts, an unattended backlog loop skill, a read-only workflow status skill, a human-run backlog planning skill, a human-run backlog archive skill, and 8 agents. Both workflows ensure that every piece of code:

- comes from a well-defined specification (a full spec, or an outcome card);
- is implemented by following a concrete plan;
- is reviewed for correctness and security;
- is tested by exercising real code;
- is documented before delivery.

The SDD pipeline is shown below. The ODD workflow is described in [ODD Workflow](#odd-workflow-outcome-driven-development) and the loop in [Backlog Loop](#backlog-loop).

The toolkit is **polyglot**: skills and agents adapt to the project's language and tooling (Go, Java/Kotlin, TypeScript/JavaScript, Python, and others). The review checklist includes language-specific extensions for the bug classes idiomatic to each stack.

```
┌─────────────┐    ┌──────┐    ┌─────────────┐    ┌──────────────┐    ┌────────────┐    ┌────────────┐
│ spec-input  │───→│ spec │───→│ plan-agent  │───→│  implement   │───→│review-agent│───→│docs-agent  │
│   -check    │    │      │    │   (plan)    │    │(code + test) │    │  (review)  │    │   (docs)   │
│  (validate) │    │(spec)│    │             │    │              │    │            │    │            │
└─────────────┘    └──────┘    └─────────────┘    └──────────────┘    └────────────┘    └────────────┘
                                                       │
                                                       ▼
                                                 ┌────────────┐
                                                 │ test-agent │
                                                 │(per step)  │
                                                 └────────────┘
```

## What's new in 1.11.0

These are the changes since 1.10.0. The release is tagged `v1.11.0` on `main`.

- **Review by risk.** Opt-in `review.by_risk` runs the review passes that a change's risk asks for instead of all six. See [review-agent](#review-agent).
- **Narrower re-gates.** Opt-in `commands.affected_cases.since_last_pass` runs only the cases affected since the unit's last passing test run. Known limit: after a failed or `infra` run, the retry can skip a case that only files merged from the default branch affect.
- **Gate ignores Python caches.** Untracked Python bytecode no longer blocks the gate.
- **Benchmark history.** `bench.py history` keeps one row per plugin commit in [`bench/history.md`](bench/history.md), with a fixed measurement for each release.
- **Eval coverage.** The lint lists the plugin files that no smoke case declares.

## What's new in 1.10.0

These are the changes since 1.9.0. The release is tagged `v1.10.0` on `main`.

- **Gate script.** Step 2 of the quality gate (lint and tests) now runs as `scripts/agentic_gate.py` instead of written instructions.
- **One worker for a batch of one.** Opt-in `worker_for_one` delivers a single unit in a sub-agent under `/loop`, so the delivery does not grow the loop's own context. See [Parallel delivery](#parallel-delivery-optional).
- **Gate failure causes.** The usage log records one cause class for each gate failure.
- **Cheaper launches.** Every agent declares its tools, the review passes run in restricted workers that get their material by reference, and ODD delivery skips the backlog consultation when it proposes no change.
- **Plan and card rules.** Plans and outcome cards state rules instead of full file text.
- **Shared skill sections.** The consultation protocol, the escalation brief and scoped verification are reference files, so a skill no longer reads another whole skill for one section.
- **Benchmark.** `bench/` compares ways of delivering the same tasks, for maintainers of this plugin.

## What's new in 1.9.0

These are the changes since 1.8.0. The release is tagged `v1.9.0` on `main`.

- **Usage log.** The loop records the tokens and duration of each stage in `.agentic-backlog/usage.jsonl`, and `workflow-status` shows them. Every number comes from files that machines wrote. With `usage.command_cost` it also records the cost a gate command prints. See [workflow-status](#workflow-status-1).
- **Smaller loop skill.** The PR servicing rules are now a reference file that the loop reads only when a tick services a PR.

## What's new in 1.8.0

These are the changes since 1.7.0. The release is tagged `v1.8.0` on `main`.

- **Merge queue.** Opt-in `merge_queue` keeps one PR, the head, ready to merge and leaves the others alone until its turn; `conflict_keys` let two items that touch the same area wait for each other. Works on github.com and gitlab.com. See [Merge queue](#merge-queue-optional).
- **Item dependencies.** A backlog item can declare `depends_on`, and the loop starts it only when those items are finished; on GitHub the same is done with labels. See [Item dependencies](#item-dependencies-optional).
- **Proposed dependencies and backlog-plan.** Triage can name a missing dependency for a person to review, and the new human-run `backlog-plan` skill turns planning documents into backlog items, or finds the dependencies of existing ones. See [backlog-plan](#backlog-plan).
- **Parallel delivery.** With `max_parallel` above 1 the loop delivers independent items at the same time, one isolated worker each; gate, push and merge stay serial. The default is 1. See [Parallel delivery](#parallel-delivery-optional).
- **Safer merges.** With `--auto-merge` on GitHub, a retargeted PR is never merged and a merge is pinned to the commit that was checked; a merge refused by branch policy is not retried through the REST API.
- **Hook on merge commits.** A merge commit is judged by what the merge itself introduces. See [Hook](#hook).

## What's new in 1.7.0

These are the changes since 1.6.0. The release is tagged `v1.7.0` on `main`.

- **GitLab support.** On a gitlab.com repository with a file backlog, the loop opens merge requests, follows their pipelines, services conflicts, merges with `--auto-merge`, and blocks and unblocks items, using `glab` and never `gh`; workflow-status and backlog-archive work there too. Self-managed hosts and the GitHub-issue source are not supported there. See [agentic-backlog](#agentic-backlog).
- **Two more hook rules.** The hook now also rejects a force push or a rewrite of published history, and a `Write` or `Edit` of the backlog file or `agentic-backlog.yaml` while a stage of the loop is running. See [Hook](#hook).

## What's new in 1.6.0

These are the changes since 1.5.1. The release is tagged `v1.6.0` on `main`.

- **Only the affected eval cases at the gate.** Opt-in `commands.affected_cases` makes gate step 2 run only the cases whose declared files a unit changes; any doubt, a config change or a release runs the full suite. A case declares its files in a `covers.txt`. See [agentic-backlog](#agentic-backlog).
- **Loop rules enforced by a hook.** The plugin now ships a `PreToolUse` hook, active in every session where the plugin is enabled. It rejects a `git commit` whose message or staged diff has a home-directory path, or that has `scripts/__pycache__` staged. The other two planned rules are not enforced yet. See [Hook](#hook), which also says how to turn it off.

## What's new in 1.5.1

- **Explicit Sonnet defaults.** `triage-agent` now defaults to Sonnet instead of Opus; `docs-agent` explicitly defaults to Sonnet instead of inheriting the coordinator's model. Other agent models and routing behavior are unchanged. This configuration change does not establish quality equivalence between models.

## What's new in 1.5.0

These are the changes since 1.4.1. The release is tagged `v1.5.0` on `main`.

- **Compact gate output with a fix-pass handoff.** Gate step 2 saves each command's full log and keeps only a bounded summary; a fix pass gets the summary lines of what failed and the log path, never the log body. See [agentic-backlog](#agentic-backlog).
- **Servicing PRs that are behind or in conflict.** Each tick runs a local trial merge of every open PR with the default branch; a PR in conflict is merged up, re-gated and pushed, with or without `--auto-merge`. See [agentic-backlog](#agentic-backlog).
- **REST-only GitHub environments.** `remote.mode: rest` makes the loop use `gh api` for every GitHub operation, and `remote.mark_ready` / `remote.mark_draft` set the ready/draft endpoints. See [Cloud sessions](#cloud-sessions) and [agentic-backlog](#agentic-backlog).
- **Decision and needs-human events.** The event log records `decision` and `needs-human` events, and workflow-status lists the open needs-human events. See [workflow-status](#workflow-status-1).
- **backlog-archive skill.** An optional, human-run skill moves the `done` items of a file backlog to an archive file; the loop never runs it. See [backlog-archive](#backlog-archive).
- **Cheaper re-gates.** Opt-in `commands.reuse_suite` reuses the last passing test run when a fix pass changed nothing outside `specs/` and `odd/`; opt-in `commands.preflight` stops the gate early on an API error. See [agentic-backlog](#agentic-backlog).
- **One full suite per unit.** The delivery skills run the lint plus the new and changed tests (scoped verification); the quality gate keeps the unit's only full-suite run. See [Who runs what](#who-runs-what).
- **Artifact notes.** The quality gate reports bookkeeping mismatches inside a unit's own spec or plan as notes under *Needs human attention*, not as failures. See [quality-gate-agent](#quality-gate-agent).
- **Loop state in the PR.** The loop keeps item state in a state block in the PR body, so ephemeral sessions resume from it; a trusted `/unblock <guidance>` PR comment unblocks an item. See [Unblocking and resuming items](#unblocking-and-resuming-items).
- **Backlog header scan.** To select work, a tick reads only the item headers of the backlog file (best-effort). See [Backlog sources and state](#backlog-sources-and-state).

## Installation

Clone the repository and load it as a plugin:

```bash
git clone https://github.com/nachol/claude-sdd-tools.git
claude --plugin-dir /path/to/claude-sdd-tools
```

Or install it from a marketplace that lists this plugin:

```bash
claude plugin marketplace add <your-marketplace-source>
claude plugin install claude-sdd-tools@<your-marketplace>
```

Pin a release tag `vX.Y.Z` rather than a branch, so a project always runs a known version; a pinned branch can also be deleted on merge. Releases are tagged on `main`. This repository has no marketplace manifest of its own, so the pin goes in the plugin entry of the marketplace that lists it (that marketplace's `.claude-plugin/marketplace.json`):

```json
{ "name": "<plugin>", "source": { "source": "github", "repo": "nachol/claude-sdd-tools", "ref": "vX.Y.Z" } }
```

`<plugin>` is the name that marketplace gives the plugin; you then install it as `<plugin>@<marketplace>`.

### Cloud sessions

Declaring the plugin in `.claude/settings.json` is not enough in a fresh cloud container: its skills fail with "Unknown skill". The environment's setup script must add the marketplace and install the plugin. When the project repository itself holds the marketplace manifest (`.claude-plugin/marketplace.json` at its root, listing this plugin), run from the repository root:

```bash
claude plugin marketplace add "$PWD" && claude plugin install <plugin>@<marketplace>
```

`<marketplace>` is the `name` in that manifest and `<plugin>` the name it lists. Without such a manifest, `marketplace add` fails, the setup script exits non-zero and the session may not start: point `marketplace add` at the repository or URL of the marketplace you use instead.

A stale plugin cache can load an older version. It shows in the `Plugin version` field of the tick and workflow-status Results.

If only `gh api` works in the session (porcelain `gh` subcommands are refused), set `remote.mode: rest` in the project config (see **REST mode** in `references/backlog-rest-fallbacks.md`, which the agentic-backlog loop reads on demand).

## Components

### Skills

| Skill | Invocation | Purpose |
|-------|-----------|---------|
| [spec-input-check](#spec-input-check) | `/spec-input-check <path>` | Validate input documents before specification |
| [spec](#spec) | `/spec <idea>` | Transform ideas into implementable specifications |
| [implement](#implement) | `/implement <plan-folder>` | Execute implementation plans step by step |
| [agentic-spec-input-check](#agentic-skills) | Agents, or `/agentic-spec-input-check <path>` | Unattended input validation with a machine-readable verdict |
| [agentic-spec](#agentic-skills) | Agents, or `/agentic-spec <idea>` | Unattended specification — decisions reviewed by the advisor |
| [agentic-implement](#agentic-skills) | Agents, or `/agentic-implement <plan-folder> [--phases <list>] [--review-by-risk '<json>']` | Unattended plan execution — blockers resolved with the advisor |
| [odd-map](#odd-map) | `/odd-map <idea \| doc \| map.md>` | Frame a goal and slice it into an ordered outcome backlog (or refine an existing map) |
| [odd-deliver](#odd-deliver) | `/odd-deliver <map.md> [O-id]` | Deliver one outcome end to end: card → red → implement → green → review → docs → close |
| [agentic-odd-map](#agentic-skills) | Agents, or `/agentic-odd-map <idea \| doc \| map.md> [--out <dir>] [--then none\|deliver-next\|deliver-all]` | Unattended outcome mapping (or refine) — decisions reviewed by the advisor |
| [agentic-odd-deliver](#agentic-skills) | Agents, or `/agentic-odd-deliver <map.md> [O-id \| --next \| --all] [--review-by-risk '<json>']` | Unattended outcome delivery — gates resolved with the advisor |
| [agentic-backlog](#agentic-backlog) | `/loop /agentic-backlog [...]`, `/goal ...`, or once (`claude -p`) | Consume a backlog: triage SDD/ODD, deliver, quality-gate, open one PR per unit |
| [workflow-status](#workflow-status) | `/workflow-status [--source ...] [--item <id>] [--out <file>]`, or agents | Read-only dashboard: backlog items, ODD maps, SDD specs, PRs/CI, what needs a human, inconsistencies |
| [backlog-archive](#backlog-archive) | `/backlog-archive [<backlog file>] [--archive <path>]` (human-run only) | Propose the finished (`done`) items of a file backlog and, after you confirm, move them to an archive file; read-only on the loop state, never commits, the loop never runs it |
| [backlog-plan](#backlog-plan) | `/backlog-plan [<backlog file>] [<source document>...]` (human-run only) | Turn roadmaps, PRDs or design documents into backlog items, or find the dependencies of existing ones; writes the backlog file, never commits, the loop never runs it |

### Agents

| Agent | Triggered By | Purpose |
|-------|-------------|---------|
| [plan-agent](#plan-agent) | `/spec` (Phase 4), `agentic-spec` | Generate executable implementation plans |
| [implement-agent](#implement-agent) | `/implement` (per step), `/odd-deliver` (per card step), loop fix passes | Implement one plan or card step faithfully |
| [review-agent](#review-agent) | `/implement` (post-steps), `/odd-deliver` (per outcome) | Code review for correctness and security |
| [review-pass-agent](#review-agent) | `review-agent` (per pass, or passes 1, 2, 3 together) | Run one review pass, or passes 1, 2 and 3 together, read-only |
| [test-agent](#test-agent) | `/implement` (per step), `/odd-deliver` (red + green), loop fix passes | Create and validate tests; Acceptance-first mode for the red phase |
| [docs-agent](#docs-agent) | `/implement` (post-steps), `/odd-deliver` (per outcome) | Generate and update documentation |
| [outcome-agent](#outcome-agent) | `/odd-deliver` (per outcome) | Write the just-in-time outcome card for one outcome |
| [triage-agent](#triage-agent) | `agentic-backlog` (per item) | Route a backlog item to SDD, ODD, SPLIT or NEEDS_INPUT |
| [quality-gate-agent](#quality-gate-agent) | `agentic-backlog` (per unit) | Independent, read-only verification of a deliverable and its tests |

---

## Workflow in Detail

### Phase 1: Input Validation (Optional but Recommended)

#### spec-input-check

**What it does:** Evaluates a document that will be used as input for `/spec` and produces a structured quality assessment report. It identifies gaps, ambiguity, contradictions, and anti-patterns that would cause the specification process to stall or produce incomplete results.

**When to use it:** Before running `/spec`, when you have a product brief, requirements document, or any written description of what needs to be built.

**Invocation:**

```
/spec-input-check ./path/to/your-document.md
```

**Scope:**

- Evaluates 5 quality areas: Problem & Context, Functional Requirements, Non-Functional Requirements, Technical Context, and Document Structure
- Checks 22 individual quality criteria across those areas
- Detects 8 anti-patterns: vague qualifiers, mixed abstraction levels, implicit requirements, missing boundaries, aspirational language, undefined terms, contradictions, and open-ended lists
- Scores each area as Present, Partial, or Absent

**Output:** A structured report containing:

- Score summary table across all 5 areas
- Detailed findings per check with quoted evidence from the document
- Anti-patterns detected with "bad" quotes and "better" rewrites
- Contradictions detected (if any)
- Prioritized improvement suggestions (Critical / Recommended / Optional), each with a concrete example of what the improved text should look like
- Estimated `/spec` experience — what to expect if running the spec process with the document as-is

**Responsibilities:**

- Assesses and suggests — does NOT rewrite the document
- Does NOT run `/spec` — it is a pre-check only
- Every finding references specific text from the input document
- Respects the user's intent — a high-level product brief is valid input; the report notes what `/spec` will need to ask about rather than demanding a complete SRS

---

### Phase 2: Specification

#### spec

**What it does:** Takes a rough problem or solution idea and transforms it into a well-defined, implementable specification through rigorous collaborative analysis. Operates as a critical engineering peer — challenges assumptions, evaluates trade-offs, and demands evidence.

**When to use it:** When you have a problem to solve or a feature to build and need a complete, unambiguous specification before writing code.

**Invocation:**

```
/spec Build a rate limiter for our public API that supports per-tenant limits
```

**Scope:** Executes 4 mandatory phases in strict order:

**Phase 1 — Problem Definition:**
- Restates and confirms the problem
- Identifies and classifies every assumption (validated vs assumed)
- Scans for contradictions in the input
- Classifies every statement as: Functional Requirement, Non-Functional Requirement, Constraint, Pre-made Design Decision, or Deliverable
- Classifies constraints as Hard (non-negotiable) or Soft (negotiable)
- Extracts implicit constraints hidden inside requirements
- Defines measurable success criteria with verification methods
- Builds a glossary of ambiguous terms
- Establishes NFR thresholds (p99 latency, throughput, etc.)

**Phase 2 — Solution Exploration:**
- Identifies all key design decisions using a mandatory checklist: core architecture, public API shape, error model, configuration, behavioral contracts, edge cases, concurrency model, NFRs, internal mapping, non-goals, and documentation deliverables
- Evaluates the user's proposed solution (strengths, weaknesses, failure conditions)
- Proposes at least one alternative with concrete trade-off analysis
- Presents each decision one at a time, with options and trade-offs, and waits for the user to decide
- Produces a Decision Validation Table and a Requirements Traceability Table

**Phase 3 — Specification:**
- Produces a complete, self-contained specification document following RFC 2119 language precision (MUST/SHOULD/MAY)
- Applies NASA/INCOSE verifiability standards — every requirement has a concrete verification method
- Writes API contracts as actual code (types, signatures, doc comments), not prose
- Covers 9 sections: Problem Statement, Chosen Solution, Public API Contract, Behavioral Contract, NFRs, Internal Mapping, Explored and Discarded, Implementation Notes, and Spec Validation Checklist

**Phase 4 — Output Decision:**
- Offers three options: save as a document, generate an implementation plan (via `plan-agent`), or a custom output
- If the user chooses an implementation plan, launches `plan-agent` with the full spec and then offers to execute it via `/implement`

**Responsibilities:**

- Never makes unilateral decisions — every key decision requires explicit user confirmation
- Asks questions one at a time with choices to simplify responses
- Actively kills weak options rather than keeping them alive for balance
- Searches the web autonomously to validate claims, check library APIs, and verify defaults
- The output spec must be self-contained: another engineer or AI agent can produce a correct implementation plan from it without asking clarifying questions

---

### Phase 3: Planning

#### plan-agent

**What it does:** Transforms a specification into an executable, step-by-step implementation plan with precise code contracts (types, signatures, file paths) that can be mechanically followed by the `/implement` skill.

**When to use it:** Automatically invoked by `/spec` when the user chooses "Implementation Plan" in Phase 4. Can also be invoked directly by Claude when a spec is available.

**Scope:**

- Assesses implementation complexity (Simple vs Complex)
- For simple implementations: produces a single `00-overview.md` with all steps inline
- For complex implementations: produces `00-overview.md` (overview, execution order, dependency graph, conventions) plus separate phase files (`01-<name>.md` through `NN-<name>.md`)
- Supports sequential and parallel phases with explicit dependency graphs

**Step format — every step contains:**

| Section | Content |
|---------|---------|
| Goal | One sentence stating what the step achieves |
| File(s) | Exact file paths to create or modify |
| Types/Signatures | Full code block with struct definitions, method signatures, constants, doc comments — plus a [Defensive contract](#defensive-programming-baseline) (`Validates` / `Fails with` / `Invariants`) for every exposed symbol |
| Implementation Notes | Algorithmic details, edge cases, integration points, performance notes |
| Done-when | Mechanically verifiable completion criteria |

**Responsibilities:**

- Produces plans precise enough that an implementor fills in function bodies, not designs
- Writes rules, not file text: a step declares names, signatures without bodies, values, formats, messages, rules and Done-when, and quotes only short literals that are themselves the contract. For text a check requires word for word, a `Pinned by:` line names the check and the rule instead of quoting it; a text file the spec asks for is described under `Text rules:`
- Checks the plan files it wrote with `scripts/agentic_plan_limits.py`: no fenced block over 80 lines (fences not counted) and no step over 160 (heading counted). Over a limit, it rewrites those parts as rules once; if still over, or if the check cannot run, its final message says `Plan limits: still over (<findings>)` or `Plan limits: not checked (<reason>)`. Neither changes the status or blocks anything, and a run that only replies, writing no file, is not checked
- Writes the Test Map in `00-overview.md`: the test intended for each success criterion and declared failure mode. The plan holds no test code; `test-agent` writes the tests at runtime
- `agentic_plan_limits.py check` also reports a malformed Test Map. `agentic_plan_limits.py tests <overview>`, which `/implement` and `agentic-implement` run from the repository root before they finish, reports each named test that does not exist: exit 0 without findings, 3 with findings, 4 when the overview cannot be read, 2 on a usage error
- Never includes documentation phases — `docs-agent` handles docs at runtime
- Every step must produce at least one file and have concrete completion criteria
- A step that exposes a symbol without its Defensive contract is incomplete; internal symbols that only receive validated values declare `Validates: none — internal` instead of re-validating
- If the spec is insufficient, lists specific gaps and asks for clarification before proceeding

---

### Phase 4: Implementation

#### implement

**What it does:** Executes an implementation plan generated by `plan-agent`, working through each step methodically with mandatory quality gates (testing after every step, review and documentation after all steps).

**When to use it:** After `plan-agent` has produced a plan, either automatically from `/spec` Phase 4 or manually.

**Invocation:**

```
/implement ./path/to/plan-folder
```

**Scope:** Executes the following pipeline per step:

```
Create Task → implement-agent → test-agent → Complete Task → [next step or post-pipeline]
```

After all steps complete, runs the post-steps pipeline:

```
review-agent → fix findings → docs-agent → Delivery Checklist → Final Summary
```

**Execution model:**

- Reads the full plan structure from `00-overview.md` and all phase files
- Tracks progress via tasks — can resume from a previous session
- For each step: delegates the implementation to `implement-agent`, verifies Done-when criteria, then invokes `test-agent`
- After all steps: invokes `review-agent` on all produced code, fixes any findings, then invokes `docs-agent` with the plan (and spec) as the governing artifact for the contract sweep, and fixes its `code-side` rows as review findings
- Runs the Delivery Checklist from the plan overview
- Presents a final summary with steps completed, findings fixed, tests created, and docs updated

**Responsibilities:**

- Never skips the per-step pipeline (implement → test → complete) or the post-steps pipeline (review → docs → completion)
- Never creates git commits — the user manages commits manually
- Never modifies files outside the current step's scope unless a review finding or test failure requires it
- If a step cannot be completed as specified, presents the blocker and asks the user how to proceed (fix plan, skip, or abort)
- If a review fix causes a test failure (or vice versa), stops after 2 iterations and asks for guidance — never enters an infinite fix loop

#### implement-agent

**What it does:** Implements ONE step or phase of an already-crystallized implementation plan, faithfully and without scope creep. Translates the step's exact types, signatures, files, and Done-when criteria into production-quality code.

**When to use it:** Automatically invoked by `/implement` for each plan step and by `/odd-deliver` for each outcome card step (outcome cards use the same Step Format). The backlog loop also uses it for code fix passes. Can also be invoked directly to implement a single, well-specified step.

**Scope:**

- Reads the plan step, overview conventions, and referenced spec sections in full before writing code
- Implements exactly what the step specifies — named files, exact types/signatures, implementation notes, Done-when
- May compile/build/lint to verify Done-when criteria
- Stops and reports a blocker when the plan is ambiguous, incomplete, or conflicts with the spec — never guesses

**Responsibilities:**

- Does NOT design, does NOT write tests (test-agent owns tests), does NOT commit
- No features, abstractions, or configuration beyond what the step calls for — smallest correct implementation
- Only touches files within the current step's scope; never implements later phases or refactors unrelated code
- Honors every convention in the plan overview (module path, encapsulation, error wrapping, naming) and the [defensive programming baseline](#defensive-programming-baseline); a contract that omits an obviously needed boundary validation is reported as a gap, not silently patched beyond the step's scope
- All code and comments in English; every exported symbol gets a doc comment

---

### Quality Gate: Code Review

#### review-agent

**What it does:** Performs a structured code review focused on correctness and security, modeled after real production bugs. Runs 6 parallel review passes (fewer for a low-risk diff with [review by risk](#review-agent), off by default) and applies skeptical validation to eliminate false positives. Each pass runs in a `review-pass-agent` worker restricted to Read, Grep and Glob. Its launch prompt carries only the pass number, the path of its pass reference (`references/review-pass-1.md` to `-6.md`), the target files and their languages, plus, for passes 3 and 6, the paths of the defensive baseline and the declared contracts — never the reviewer's own suspicions or other passes' findings — so the passes reach their findings independently. The prompt of the combined worker (see review by risk) names passes 1, 2 and 3, lists their three reference paths on one line, and carries the defensive baseline and contract paths. When a worker cannot be launched or returns `BLOCKED`, `review-agent` runs that pass itself from the same reference and prints `Inline pass: <N> — worker unavailable: <reason>` above the report (`Inline pass: 1, 2, 3 — …` for the combined worker); if it cannot read what the pass needs either, it prints `Pass not run: <N> — <reason>` instead.

**When to use it:** Automatically invoked by `/implement` after all steps are complete (with the plan folder as the declared contract in `agentic-implement`), and by `/odd-deliver` for each outcome, scoped to that outcome's diff and checked against the card's Contract. Can also be used independently after writing or modifying code.

**Scope — 6 review passes executed in parallel:**

| Pass | Name | Focus |
|------|------|-------|
| 1 | The Consumer Test | Does it work for the most basic input? Return types match? Config fields actually used? String composition escaped? |
| 2 | The Symmetry Test | Similar functions handle same concerns the same way? Shared dependencies used consistently? Copy-paste artifacts? |
| 3 | The Robustness Test | Errors checked and propagated? Empty collections handled? Resources closed? Error wrapping preserves unwrapping? |
| 4 | The Concurrency Test | Package-level variables synchronized? Pointer arguments mutated safely? Locks don't deadlock via callbacks? |
| 5 | The Wiring Test | Middleware ordering correct? sync.Pool lifecycle valid? Defaults applied and overridable? Input normalization consistent? |
| 6 | The Security Test | Injection attacks? Sensitive data in logs? Hardcoded secrets? Unsafe deserialization? Input validation? Path traversal? SSRF? Internal types leaked? Weak crypto? |

**Language-specific extensions:** In addition to the 6 base passes, the checklist carries extension items per stack — JVM (JPA lazy loading/N+1, `@Transactional` proxy pitfalls, singleton bean state, coroutines, `BigDecimal`/time handling), Node/TypeScript (floating promises, event-loop blocking, async middleware error handling, type assertions masking runtime nulls), and Python (mutable default arguments, blocking calls in coroutines, bare `except`, late-binding closures). The extension items are in the pass references; each pass applies those that match the languages of the code under review. Go is covered by the base checklists.

**Defensive Programming Baseline Extension:** the Pass 3 reference also carries DP2, DP3, DP4, DP5, DP7, DP8 and DP10, and the Pass 6 reference carries DP1, DP6 and DP9. The launches of those two passes also name the baseline and, when one exists, the plan step or outcome card that declares the Defensive contract. Where a DP rule overlaps an existing checklist item, the base item takes precedence. A declared validation, error or invariant that the code does not implement is a finding. There is no extra pass, and every finding still goes through Skeptical Validation.

**Severity levels:** CRITICAL (broken for normal use), HIGH (broken for realistic edge cases), MEDIUM (latent bug), LOW (minor inconsistency).

**Final Gate — Skeptical Validation:** After the passes complete, every finding is re-examined with adversarial intent. Each finding must survive 4 questions:
1. Does the producer guarantee this can't happen?
2. Is this reachable in the actual call graph?
3. Am I confusing a type-level possibility with a runtime fact?
4. Can I construct a concrete, minimal reproduction?

Findings that fail this gate are removed entirely — not downgraded.

**Review by risk (optional, off by default):** without the option every review is full, with six workers. With it, `review-agent` runs `scripts/agentic_review_level.py`, which diffs the run's baseline against the working tree (untracked files included) and picks one of two levels:

| Level | What runs |
|-------|-----------|
| `standard` | One worker for passes 1, 2 and 3 together and one for pass 6, plus pass 4 and pass 5 only when the script says the changed files call for them |
| `full` | The six workers, as without the option |

The level is `full` when the diff is empty or cannot be read, holds a file or language the script does not handle, is larger than `max_lines`, touches a `critical_paths` entry, or looks like it concerns authentication, authorization, secrets, payments, migrations or a public contract. Invalid options, an invalid baseline or a failed script also give `full`.

With the option, a level block comes above the report:

```text
Review level: <standard|full>
Level reason: <one line per reason>
Passes run: <numbers>
Pass skipped: <N> — <why>
```

The last line is `Pass skipped: none` at `full` and when no pass is skipped.

To turn it on in the backlog loop, set `review.by_risk: true` in [`agentic-backlog.yaml`](#project-config-agentic-backlogyaml) on the default branch. To turn it on for one run, pass `--review-by-risk '<json>'` to `agentic-implement` or `agentic-odd-deliver`; the JSON holds `max_lines` and `critical_paths`, and `{}` keeps the defaults.

Limits:

- The triggers are keyword heuristics: a risky change that uses none of the words can be rated `standard`.
- Detection of passes 4 and 5 and of public declarations and routes uses closed lists of patterns per language. A form that is not listed is skipped by design: the pass does not run, or the line does not count as a public contract. The other `full` rules still apply.
- `critical_paths` globs are repository-relative, with no surrounding whitespace, no leading `/` or `./` and no `..` segment; any other entry is invalid and the review is full. Every entry also covers what lies below it.

**Responsibilities:**

- Skips documentation files (README, CHANGELOG, etc.) and test code
- Every finding has a concrete trigger scenario — no theoretical concerns
- Does not suggest improvements, refactors, or style changes — correctness only
- All 6 passes always execute (unless review by risk skips one, and the report says so), even if critical bugs are found early; a pass that cannot run because a file it needs is unreadable is reported as `Pass not run`, never as passed
- Uses web search to verify runtime/library guarantees when uncertain

---

### Quality Gate: Testing

#### test-agent

**What it does:** Creates comprehensive tests for code changes, fixes failing tests, and improves existing test quality. Enforces strict constraints to ensure tests exercise real business logic with minimal mocking.

**When to use it:** Automatically invoked by `/implement` after each implementation step, and twice per outcome by `/odd-deliver` (red, then green). The backlog loop also uses it for test fix passes. Can also be used independently when tests need planning, fixing, or improvement.

**Scope — 3 operational workflows:**

| Workflow | When | Process |
|----------|------|---------|
| Test Planning | New code written | Analyze changes → identify coverage gaps → design tests exercising real code → plan edge cases |
| Test Fixing | Tests failing | Identify failures → analyze root cause → apply quality-preserving fixes → verify no regressions |
| Test Improvement | Existing tests need work | Assess quality → reduce mocks → improve coverage → optimize performance |
| Acceptance-first Mode | ODD red phase — only when the invoker explicitly requests "Acceptance-first mode" | Write acceptance tests from the card's criteria (path and name as specified) → no production code changes (only non-behavioral compilation stubs for contract signatures) → run them → classify each failure as right reason / wrong reason (fix) / unexpected pass → report |

**Universal quality constraints:**

- **Never modifies production code** unless a legitimate bug is found (demonstrated by a failing test)
- **Never simplifies tests** just to make them pass — maintains test value and intent
- **Minimizes mocks** to external world interactions only (APIs, file system, databases, network)
- **Replaces internal mocks** with real implementations whenever feasible
- Writes the tests of a plan's Test Map rows first; its target is the rows of the Test Map, the changed logic and the project's coverage threshold when one is configured (without rows, the changed logic and that threshold)

**Responsibilities:**

- Tests must exercise real business logic, not test mock implementations
- Each test validates specific business behaviors with meaningful assertions
- Failed tests must reveal actual problems, not implementation details
- Continues until 100% test pass rate — never leaves test management partially done (except in Acceptance-first mode, where tests are expected to fail)

---

### Quality Gate: Documentation

#### docs-agent

**Model:** Defaults explicitly to Sonnet (`model: sonnet`).

**What it does:** Generates and updates project documentation — README, ARCHITECTURE, CONTRIBUTING, OpenAPI specs, PERSISTENCE docs, CHANGELOG entries, and code comments on exported symbols.

**When to use it:** Automatically invoked by `/implement` after review-agent completes, and by `/odd-deliver` once per outcome. Both pass it the governing artifact (the plan folder plus `spec.md` when it exists, or the outcome card and the map) and ask for the contract sweep. Can also be used independently for initial documentation generation or to sync docs after code changes.

**Scope:**

| Document | Content |
|----------|---------|
| README.md | Project overview, installation, usage, API overview, configuration |
| ARCHITECTURE.md | System design, component relationships, data flows, design decisions |
| CONTRIBUTING.md | Dev setup, code style, testing requirements, PR process |
| OpenAPI spec | REST endpoint contracts (request/response schemas, status codes) |
| PERSISTENCE.md | Database schemas, DER diagrams, Redis structures, TTLs, entity descriptions |
| CHANGELOG | Entries under current version section — Added, Changed, Fixed, Removed |
| Code comments | Doc comments on all exported symbols (purpose, parameters, return values, behavior) |

**When updating after code changes (vs full generation):**

1. Runs `git diff` against the base branch to identify exactly what changed
2. **Contract sweep** (only when a governing artifact is given): sweeps every claim of the artifact ([`references/contract-sweep.md`](references/contract-sweep.md)), checks what the docs say about each one, and classifies it before editing anything — `none`, `doc-side` (the code matches the artifact but a doc contradicts it: the doc is fixed to the artifact's value), `code-side` (the code contradicts the artifact: reported, docs left unchanged) or `unverifiable` (reported)
3. Updates CHANGELOG under the current version section (never creates new version sections)
4. Updates README if any public API, endpoint, configuration, or behavior changed
5. Updates ARCHITECTURE.md if component relationships or design decisions changed
6. Updates OpenAPI spec if REST endpoints changed
7. Updates PERSISTENCE.md if persisted entities changed
8. Ensures every added/modified public symbol has a meaningful doc comment
9. Reports all files modified with a one-line summary per change

**Output:** the list of files modified and, when the sweep ran, a `## Docs Contract Sweep` block: the governing artifact, a table with one row per claim (`D-n`, claim, source line, code line, doc line, drift `none | doc-side | code-side | unverifiable`, action `none | reported | fixed: … | not fixed: …`; `none` rows included), and the docs changed. The delivering skill treats each `code-side` row as a review finding and fixes the code; `unverifiable` rows go to the user (interactive skills) or through Agent Failure (agentic skills).

**Responsibilities:**

- Generates documentation in English regardless of request language
- Explains "why" rather than "what" in code comments
- Only creates files that add significant value
- Non-README documents go in the `docs/` folder
- Does not rewrite unaffected sections when updating
- Never edits documentation to match code that contradicts the governing artifact

---

## ODD Workflow (Outcome-Driven Development)

SDD is waterfall by design: it plans everything up front and validates everything at the end. That preserves quality but makes the cycle long, and problems surface late. ODD keeps the same rigor but moves it to where it is cheap: the goal is framed **once**, and every outcome is planned **just-in-time** and closed **completely** before the next one starts.

```
┌──────────┐    ┌──────────────────────────── per outcome ───────────────────────────────────┐
│ odd-map  │───→│ outcome-agent → test-agent (red) → implement-agent → test-agent (green)     │
│ (framing,│    │      (card)      (acceptance)        (steps)           (unit + acceptance) │
│  runway, │    │   → review-agent (this outcome's diff) → docs-agent → close (update map)   │
│ slicing) │    └────────────────────────────────────────────┬───────────────────────────────┘
└──────────┘          ▲                                      │
     ▲                └──────────── next outcome ────────────┤
     └──────────────── refine (learnings change the map) ────┘
```

| SDD guarantee | Where it lives in ODD |
|---------------|-----------------------|
| Problem framing rigor (assumptions, contradictions, constraints, glossary, NFRs) | `odd-map` Phase 1, once per goal |
| Critical evaluation of design decisions | Architecture runway (expensive-to-reverse decisions, up front) + just-in-time decisions in each card |
| Verifiable success criteria | North-star outcome in the map; executable acceptance criteria per card, written and run red before code |
| Exact contracts for implementors | Card Contract (with its Defensive contract) + Steps in the plan-agent Step Format |
| Testing | `test-agent` red (Acceptance-first mode) + green per outcome |
| Review for correctness and security | `review-agent` per outcome, scoped to that outcome's diff (instead of once at the end) |
| Docs in sync | `docs-agent` per outcome |
| Defensive programming | Shared baseline enforced in contract, acceptance, implementation and review |

### When to use SDD vs ODD

- **SDD** — a contract that must be closed whole before use (library public API, protocol, wire/persisted format, schema migration), partial delivery has no value or is risky (security controls, money movement, irreversible data operations), or the input already is a closed spec.
- **ODD** — features that can ship as two or more independently observable slices, uncertainty about later parts, or early feedback is valuable.

The [triage-agent](#triage-agent) applies these criteria mechanically when the backlog loop picks an item. When neither clearly fits, it chooses ODD unless an SDD trigger fired.

### Artifacts

```
odd/<slug>/
  map.md                 # living outcome map
  outcomes/
    O-01-<name>.md       # outcome card, written just-in-time; Delivery Record appended at close
    O-02-<name>.md
```

**`map.md` sections:**

| Section | Content |
|---------|---------|
| 1. Goal | Problem, **north-star outcome** with measurable success criteria (`SC-n`), assumptions (`A-n`) |
| 2. Framing | Constraints (hard/soft), NFRs with thresholds (`NFR-n`), glossary, non-goals, conventions (including the defensive programming baseline) — written once, referenced by cards, never repeated in them |
| 3. Architecture Runway | Only the decisions that are expensive to reverse (`R-n`), with discarded alternatives, the deferred areas, and a Decision Validation Table |
| 4. Outcome Backlog | `ID \| Outcome (observable behavior) \| Acceptance (one line) \| Depends on \| Status \| Risk`, plus a Requirements Traceability table. Status is exactly `pending`, `in-progress`, `delivered` or `dropped` |
| 5. Learnings Log | `Date \| Outcome \| Learning \| Map change`, one row per delivered outcome or refinement |
| 6. Decision Log / 7. Open Questions for the Requester | Agentic maps only (created on demand by `agentic-odd-deliver` when it works on a map written interactively) |

**ID rules:** outcome IDs (`O-NN`) are never reused and rows are never deleted. A split outcome keeps its row with Status `dropped` and the note "(split into O-08, O-09)" in its Outcome cell; the sub-outcomes take the next free IDs, and every row that depended on the original is rewritten to depend on the sub-outcomes.

#### odd-map

**What it does:** Turns a goal into an outcome map. It frames the goal with the rigor of `/spec` Phase 1, decides only the architecture runway, and slices the goal into an ordered backlog of vertical outcomes. Given an existing `map.md`, it runs in **refine** mode instead.

**When to use it:** At the start of an ODD effort, and again whenever delivered outcomes produce learnings that change the plan (the map, a Gate 2, or `/odd-deliver` tells you when a refine is needed).

**Invocation:**

```
/odd-map Per-tenant rate limiting for the public API
/odd-map ./product-brief.md
/odd-map ./odd/per-tenant-rate-limiting/map.md     # refine mode
```

**Scope — new map mode** (4 mandatory phases, each ending in a checkpoint question):

- **Phase 1 — Framing:** restatement, assumptions (validated vs assumed), contradiction scan, input classification, hard/soft and implicit constraints, a measurable north-star outcome with verification methods, glossary, NFR thresholds, non-goals
- **Phase 2 — Architecture runway:** walks the `/spec` Decision Area Checklist and classifies each area as **Runway** (expensive to reverse: core architecture, API style, error model strategy, persistence, concurrency model, security model), **Deferred** (decided later in an outcome card) or **N/A**. Only runway decisions are explored, with at least two options and trade-offs each, and decided by the user
- **Phase 3 — Slicing:** every outcome is a vertical slice of consumer-observable behavior, independently verifiable by acceptance tests, deliverable in about a day or less, with at least one observable failure path and explicit dependencies. **O-01 is always a walking skeleton** — the thinnest end-to-end path that exercises every runway decision. The rest is ordered by risk first, then value. A traceability table maps every requirement to an outcome or a non-goal
- **Phase 4 — Output:** writes `map.md` (default `./odd/<slug>/`, never overwriting an existing map) and offers to deliver O-01 with `/odd-deliver`

**Scope — refine mode:** reads the map, every card and its Delivery Record; checks whether any learning invalidates a runway decision, the north-star, an NFR or a non-goal; proposes a change set (reprioritize, split, drop, add, reshape) with a rationale per change; re-runs the coverage check; applies only the approved changes and logs the refinement.

**Responsibilities:**

- Never makes unilateral decisions — questions one at a time, with choices
- Never plans beyond the map: no Given/When/Then criteria, contracts or steps (that is the outcome card's job)
- Never rewrites the history of delivered outcomes

#### odd-deliver

**What it does:** Delivers **one** outcome of a map end to end and closes it completely.

**When to use it:** After `odd-map`, once per outcome.

**Invocation:**

```
/odd-deliver ./odd/per-tenant-rate-limiting/map.md          # next eligible outcome
/odd-deliver ./odd/per-tenant-rate-limiting/map.md O-03     # a specific outcome
```

**Outcome selection:** an `in-progress` outcome is resumed first; otherwise the first `pending` outcome (in backlog order) whose dependencies are all `delivered`. If nothing is eligible, it reports the backlog state and suggests `/odd-map <map.md>` (refine).

**Scope:**

```
Card ─▶ Gate 1 ─▶ Red ─▶ Implement (per step) ─▶ Green ─▶ Scoped Review ─▶ Docs ─▶ Close ─▶ Gate 2
```

1. **Card** — `outcome-agent` writes the card. A split proposal, a runway conflict, or a decision with real alternatives is brought to you one at a time. A card self-check runs (1–7 criteria with at least one failure path, 1–5 steps, a Defensive contract per exposed symbol, no runway contradictions). **Gate 1:** you approve the card
2. **Red** — `test-agent` in **Acceptance-first mode** writes the acceptance tests; the skill runs them and verifies each one fails *for the right reason* (missing behavior, not compile or setup errors). Demo-verified criteria must not yet produce their expected output
3. **Implement** — `implement-agent` per card step, with the map's Conventions and the defensive baseline as mandatory conventions; Done-when verified after each step
4. **Green** — `test-agent` (normal mode) adds unit/integration tests (covering each declared failure mode) and drives the full suite and the acceptance tests green
5. **Scoped Review** — `review-agent` on the files changed since the outcome's baseline commit only, checking the code against the card's Contract and Defensive contract; every finding is fixed
6. **Docs** — `docs-agent` once for this outcome, given the card and the map for the contract sweep; its `code-side` rows are fixed as review findings
7. **Close** — acceptance tests and full suite re-run, the card's **Delivery Record** written (red and green evidence per criterion, files, tests, findings, deviations, learnings), the outcome marked `delivered` and a Learnings Log row appended
8. **Gate 2** — if the learnings affect the backlog, the concrete changes are proposed and you approve them. Runway or north-star changes are left to `/odd-map` refine

**Responsibilities:**

- One outcome per run; never commits — it ends with a suggested commit message (one commit per outcome)
- Never implements before Gate 1 and before the acceptance tests were seen failing for the right reason
- Never changes the runway or the north-star
- Step failures offer fix the card / split / abort; circular review ↔ test fixes stop after 2 iterations and ask

#### outcome-agent

**What it does:** Writes exactly **one** outcome card — the just-in-time spec and plan for one vertical slice. It replaces plan-agent in the ODD flow.

**When to use it:** Invoked by `odd-deliver` / `agentic-odd-deliver` for each outcome. Re-invoked with a **change request** (the card path plus the exact edits) to apply decisions, gate feedback or deviations without rewriting the rest of the card.

**Card sections:**

| Section | Content |
|---------|---------|
| 1. Outcome | One sentence of observable behavior |
| 2. Acceptance Criteria | 1–7 Given/When/Then criteria, each verified by a named acceptance test (`path › name`) or, only when automation is impossible, a demo with an exact command and expected output. At least one covers a failure path |
| 3. Scope | In / out, and the runway decisions, NFRs and conventions that apply (by reference to the map) |
| 4. Just-in-time Decisions | Only the decision areas this outcome touches; a decision with real alternatives is marked `PENDING` for the invoking skill to resolve |
| 5. Contract | Types and signatures in code, plus a Defensive contract block per exposed symbol |
| 6. Steps | 1–5 steps in the plan-agent Step Format (Goal, File(s), Types/Signatures, Implementation Notes, Done-when) |
| 7. Delivery Record | Placeholder, filled at Close |

**Result statuses:** `CARD_WRITTEN` (possibly with surfaced `PENDING` decisions), `SPLIT_PROPOSED` (the outcome needs more than 5 steps or 7 criteria — no card is written, sub-outcomes are proposed instead), `RUNWAY_CONFLICT` (the outcome cannot be delivered within the runway), `BLOCKED`.

**Responsibilities:**

- Never implements, writes tests, or plans other outcomes
- Never contradicts runway decisions — it reports the conflict instead
- Never chooses silently between real alternatives
- Writes rules, not file text: a step declares names, signatures without bodies, values, formats, messages, rules and Done-when, and quotes only short literals that are themselves the contract. For text a check requires word for word, a `Pinned by:` line names the check and the rule instead of quoting it; a text file is described under `Text rules:`
- Checks the card it wrote with `scripts/agentic_plan_limits.py`: no fenced block over 80 lines (fences not counted) and no step over 160 (heading counted). Over a limit, it rewrites those parts as rules once; if still over, or if the check cannot run, it reports `Plan limits: still over (<findings>)` or `Plan limits: not checked (<reason>)` right before its Result block. Neither changes the status or blocks anything, and a run that only replies, writing no file, is not checked

---

## Defensive Programming Baseline

[`references/defensive-programming.md`](references/defensive-programming.md) is the single, polyglot source of truth shared by SDD and ODD. Agents point to it; they do not copy it. Each rule comes with its rationale, what compliance looks like, a bad/good example and notes for Go, JVM, Node/TypeScript and Python.

| Rule | Summary | Reviewed in |
|------|---------|-------------|
| DP1 | Validate at trust boundaries (presence, type, range, length, format) | Pass 6 |
| DP2 | Fail fast and loud on programmer errors (violated preconditions/invariants) | Pass 3 |
| DP3 | Explicit error model: declared, distinguishable errors; causes preserved; no leaked dependency types | Pass 3 |
| DP4 | No swallowed errors | Pass 3 |
| DP5 | Bounded everything: timeouts, bounded retries, size and growth limits | Pass 3 |
| DP6 | Safe defaults; unknown values rejected | Pass 6 |
| DP7 | Resource safety: every acquired resource released on every path | Pass 3 |
| DP8 | Immutability and ownership at boundaries | Pass 3 |
| DP9 | No secrets or PII in errors and logs | Pass 6 |
| DP10 | Assertions are not validation | Pass 3 |

**Defensive contract.** Every exposed symbol in a plan step or outcome card declares:

```text
<SymbolName>
  Validates:  <each input → rule (presence, type, range, length, format)>; "none — internal, inputs validated by <caller>" when applicable
  Fails with: <each failure mode → declared error (type/sentinel/exception class)>; "never fails" only if true
  Invariants: <state/properties guaranteed before and after the call>; "none" when stateless
```

The reference also defines **anti-paranoia** rules: components that only receive already-validated values do not re-validate them.

**Enforcement points:**

- **Contract** — `plan-agent` (Types/Signatures) and `outcome-agent` (card Contract) declare the Defensive contract; a step that exposes a symbol without one is incomplete
- **Acceptance (ODD)** — every outcome card has at least one failure-path acceptance criterion, written and run red first
- **Implementation** — `implement-agent` honors the baseline as a convention and reports a contract that omits an obviously needed boundary validation instead of silently expanding scope
- **Review** — `review-agent` applies the DP items in its Robustness (Pass 3) and Security (Pass 6) passes, whose launches name the baseline and the plan step or outcome card that declares the Defensive contracts; `quality-gate-agent` checks the declared contract is implemented at the changed boundaries

---

## Backlog Loop

The backlog loop consumes a backlog unattended. It routes each item to SDD or ODD, delivers it with the agentic skills, validates the result with an independent quality gate, and hands it over as small pull requests.

```
            ┌──────────── one tick = one unit of work ─────────────┐
backlog ──→ │ triage-agent ─→ SDD: agentic-spec --then plan         │──→ quality gate ──→ PR ──→ CI ──→ merge
 (file or   │   (route)          + agentic-implement               │   (Result block,              (only with
  GitHub)   │               ─→ ODD: agentic-odd-map (once)          │    fresh build/tests,          --auto-merge)
            │                   + agentic-odd-deliver --next       │    quality-gate-agent)
            └──────────────────────────────────────────────────────┘
```

### triage-agent

**Model:** Defaults explicitly to Sonnet (`model: sonnet`).

**What it does:** Routes one backlog item to a delivery method. It never specifies, plans or implements, and it is read-only.

**When to use it:** Invoked by `agentic-backlog` for each new item. Can also be invoked directly to decide how to approach a piece of work.

**Scope — criteria evaluated strictly in this order (the first that fires decides):**

1. **NEEDS_INPUT** — neither the problem nor one verifiable success criterion can be derived, even as a labeled assumption (for documents it may apply the `spec-input-check` checklist; Major Gaps ⇒ NEEDS_INPUT)
2. **SPLIT** — the item bundles independent goals that share no contract
3. **SDD** — any trigger fires: a closed contract (public API, protocol, wire/persisted format or schema, migration); partial delivery is worthless or risky; a closed spec is already provided
4. **ODD** — at least two independently observable slices, real uncertainty about later parts, or early feedback is valuable
5. **Tie-break** — ODD, unless an SDD trigger fired

**Output:**

```markdown
## Triage Result
- **Verdict:** SDD | ODD | SPLIT | NEEDS_INPUT
- **Confidence:** high | medium | low
- **Size:** S | M | L
- **Reasons:** <criteria that fired, quoting the item>
- **Split proposal:** <SPLIT only: child items, each with title + expected outcome>
- **Missing input:** <NEEDS_INPUT only: concrete questions>
- **Missing dependency:** <only when the prompt lists dependency candidates: id[, id…] — reason; or n/a>
```

**Responsibilities:**

- Applies the criteria mechanically, so two runs on the same item reach the same verdict; when in doubt it lowers its confidence instead of bending the criteria
- Every reason quotes the item or cites a file
- The loop consults the advisor whenever confidence is not `high`
- Isolated: it runs with only `Read`, `Grep` and `Glob`, and without the project's CLAUDE.md (`omitClaudeMd: true`), so it routes from the item and the code, not from project prose

### quality-gate-agent

**What it does:** The last independent check before code reaches a pull request. It verifies a committed unit against its governing artifacts using only evidence it gathers itself — it never sees the delivering skill's Result block or conclusions.

**When to use it:** Invoked by `agentic-backlog` as step 3 of its quality gate. Can also be invoked directly to audit a branch against a spec or an outcome card.

**Inputs:** the base and head refs (it diffs `<base>...<head>` itself; an empty diff is a FAIL), the governing artifacts (SDD: spec + plan folder; ODD: map + outcome card), and the defensive baseline.

**Scope — 4 checks, always all of them:**

| # | Check | What it verifies |
|---|-------|------------------|
| 1 | Traceability | Every success/acceptance criterion maps to a test that actually exercises it (file, name, assertion cited); demo criteria are run read-only and their output compared; every changed file is justified by the scope (lockfiles, generated code, docs and the unit's own governing artifacts excepted) |
| 2 | Test quality | Tests go through public entry points; no empty or tautological assertions; mocks only at external boundaries; failure paths covered; no skipped or disabled tests introduced |
| 3 | Defensive baseline | The declared Defensive contract is implemented at the changed code; baseline rules are honored at the changed boundaries |
| 4 | Contract fidelity | Every checkable claim of the governing artifact — Contract section, success/acceptance criteria and prose — is swept ([`references/contract-sweep.md`](references/contract-sweep.md)) and given a verdict against the code, `match` claims included; exposed types, signatures, errors and config match the spec/card contract; no extra exposed symbols |

**Output:** a `## Quality Gate Result` block with `Overall: PASS | FAIL`, a table with one row per check or problem (evidence and fix hint), a **Contract claims** table with one row per claim (`C-n`, claim, source line, code line, verdict `match | mismatch | missing | unverifiable`; every non-`match` claim is a check-4 FAIL, except an artifact note), an **Artifact notes** item placed before the failures list (one entry per note: the claim or check, the artifact line, what the artifact says and what the branch has, or `none`), and a list of **failures for the fix pass**, each tagged `code` (for implement-agent) or `test` (for test-agent).

**Artifact notes:** An artifact note is not a FAIL. It is a finding about the bookkeeping of the unit's own governing artifacts: counts of files, eval cases, graders, tests, rows or steps; plan step or phase numbers and cross-references between artifacts; lists of files to change; line references; and a file list that omits a changed file a requirement justifies. A finding is a note only when its evidence lies only in the governing artifacts (spec and plan, map and card, evidence files) and the branch's file inventory, and no shipped file contradicts a behavioural claim because of it. These stay FAILs: shipped text or code that contradicts the governing artifact (even when it improves on it), a declared behaviour with no test or written acceptance, a weakened verifier, scope creep, defensive-baseline violations, missing inputs and `unverifiable` claims. Notes never change `Overall`, and the claims table still lists every claim.

**Responsibilities:**

- Read-only — never edits code, tests or documents. Its only commands are git reads and the card's demo commands: it **does not build or run tests**, because the gate already ran the full suite under lock before calling it, or reused the unit's last passing test run because nothing outside `specs/` and `odd/` had changed since (the gate report names that run). When you invoke it directly, run the build and tests yourself first
- Isolated: it runs with `Read`, `Grep`, `Glob` and `Bash` only, and without the project's CLAUDE.md (`omitClaudeMd: true`), so nothing but the artifacts and the code can shape its verdict; project conventions reach it through the spec or the map's Framing section
- A FAIL needs file:line evidence and, for behavior, a concrete triggering input; an unverifiable check is a FAIL, never a default PASS

### agentic-backlog

**What it does:** Runs one **tick** of the loop. It resumes any stage a dead session left unfinished, checks the preconditions, performs **at most one unit of work** (a whole SDD item, one ODD outcome, a map refine, a merge or a CI fix; with `max_parallel` above 1, one [batch](#parallel-delivery-optional) of deliveries is that unit), persists state, returns to the default branch, leaves exactly one pulse for the next tick, and ends.

**When to use it:** Under `/loop` with no interval, so it paces itself; under `/goal` for a bounded batch (one tick per turn, ending on a Result `Status`); or once — interactively or with `claude -p` from a scheduler — to run a single tick. See [Use Cases → Automatic orchestration](#4-automatic-orchestration-with-loop-or-goal).

**Invocation:**

```
/loop /agentic-backlog                                      # backlog.md at repo root
/loop /agentic-backlog --source file:docs/backlog.md
/loop /agentic-backlog --source github:agent-ready          # GitHub Issues with a label
/loop /agentic-backlog --auto-merge --max-blocked 3
/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns
```

| Argument | Default | Meaning |
|----------|---------|---------|
| `--source file:<path>` \| `github:<label>` | `file:backlog.md` | Where items come from (`github:` defaults to the label `agent-ready`) |
| `--auto-merge` | off | Your explicit consent to merge a unit's PR when, and only when, its CI is green and its quality gate passed |
| `--max-blocked N` | `3` | Circuit breaker: stop after N consecutive units end `blocked` |

Per-project settings live in an optional, versioned [`agentic-backlog.yaml`](#project-config-agentic-backlogyaml), not in arguments.

**Tick start — recovery first.** A tick first checks that no other live session owns the unit in flight (it records the owner's host and process); if one does, it stops without touching anything. Every stage (spec, map, deliver, implement, refine, fix pass, gate build, gate review, push/PR) is written to an `inflight` record in `state.json` **before** it starts, and every stage that changes files ends with a **local commit**. If a session dies mid-stage (container restart, crash, `Esc`), the next tick:
1. finds the record;
2. saves the half-written output as a salvage patch under `.agentic-backlog/salvage/`;
3. restores the branch to its last stage commit;
4. re-runs **only that stage**.

A unit that a parallel worker delivers has one record for its whole delivery and is recovered by other rules: see [Parallel delivery](#parallel-delivery-optional).

A relaunch is not a failure: it does not consume the unit's retry or count for the circuit breaker. A delivery is redone from a clean tree, so its red phase is verified again, and a committed spec or map is never re-run. After three deaths of the same stage the unit is treated as an infrastructure failure.

**Tick algorithm — the first applicable step is the tick's unit:**

1. **Service open PRs.** Detects PRs a human merged (bookkeeping, not a unit). In any tick, whatever the CI state and with or without `--auto-merge`, it then runs a local trial merge of each open PR with the default branch (`git merge-tree --write-tree`, which never touches the working tree; GitHub's `mergeable` state is never read; with `merge_queue` set, only the [queue head](#merge-queue-optional) gets this and the rest of the servicing). A PR that conflicts is the tick's unit: the loop merges the default branch in (never a rebase), resolves the conflicts with the conflict fix pass, re-runs gate steps 1–3 and pushes to the same PR, without merging this tick. A trial merge that cannot be decided is never treated as a conflict; it is noted in the item's report and the rules below decide. With `--auto-merge` and green CI, a GitHub PR that targets another branch than the default is not merged: it stays `in-review`, is listed with that base under **Needs human attention** and is not the tick's unit. Otherwise the loop fetches again and checks that the PR contains the current default branch; if not, it merges the default branch in, re-gates and pushes, and the merge waits for the new CI. If it does, the loop merges using an explicit method allowed by the repository (`--merge`, else `--squash`, else `--rebase`), on GitHub pinned to the head commit read before CI: if the head has moved, nothing is merged this tick. After any merge the default branch is fast-forwarded before the map is read. A red CI caused by the project triggers a fix on the item's branch, re-gated before it is pushed to the same PR; a red CI caused by the runner is rerun instead (never with an empty commit). Without `--auto-merge`, a green PR waits for a human, unless it conflicts with the default branch
2. **Resume unblocked items** (Step 1b), according to the item's `block_kind`:
   - `code-test` → a fix pass
   - `refine` → a map refine, then the next outcome
   - `artifact` → re-runs the spec/map/card skill that blocked, with your `guidance` as extra input
   - `infra` → relaunches the stage that kept failing, once you have fixed the environment

   It never re-triages
3. **Continue an ODD item** whose previous outcome PR is merged (PRs are never stacked): applies a pending map refine first, then `agentic-odd-deliver <map> --next`. If no outcome is eligible, a map-only refine PR is opened, or the item goes to `needs-input`
4. **Start the next ready item:** `triage-agent`, then by verdict:
   - **SDD** → `agentic-spec --then plan`, then `agentic-implement` invoked directly. One PR per item
   - **ODD** → `agentic-odd-map --then none`, then `agentic-odd-deliver --next` invoked directly. Map plus walking skeleton are one unit, and there is one PR per outcome
   - **SPLIT** → child items `<parent>-1`, `<parent>-2`, …
   - **NEEDS_INPUT** → the questions are written to the report
5. **Nothing eligible:** `WAITING_EXTERNAL` while PRs await CI or a human, or `IDLE` (stop) when nothing is left

**Branches:**

| Branch | Used for |
|--------|----------|
| `agent/<id>` | An SDD item |
| `agent/<id>-next-<n>` | ODD working branch, renamed before any push to `agent/<id>-O-NN` once the delivered outcome is known from the Result |
| `agent/<id>-refine-<n>` | A map-only refine PR |

`<n>` is the next integer free both locally and on the remote, so retried or refined units never collide.

**Quality gate (before any push or PR):**

The unit is already committed locally (one commit per stage), so the gate always judges committed work.

1. **Result block validation** — rejects `BLOCKED`/`PARTIAL`, failing tests, red acceptance or an unverified red phase (ODD), open review findings, and completion claims without evidence. Assumptions, deviations and self-decided escalations are copied to the PR body under *Needs human attention*; a delivery that reports `Execution: inline` passes and is noted under *Needs human attention*, and a Result without `Execution` (1.4.0) is read as `delegated`
2. **Up to date, then fresh build + lint + full test suite.** One script, `scripts/agentic_gate.py`, runs this whole step (it needs `python3` 3.8 or later), and the loop acts only on its verdict: `pass` goes on to step 3, `code_failure` gets a fix pass, `merge_conflict` a conflict fix pass, `on_update` (merge queue) is applied and the step runs again, and `infra` is handled as an infrastructure failure. A config error stops the tick. Any other result (a crash, a kill, a timeout, a missing verdict file, one for another commit) is `infra`, never a push. So that untracked bytecode does not fail the gate, `run` adds the line `**/__pycache__/*.pyc` to the repository's git exclude file, where it stays. Any other uncommitted change outside `.agentic-backlog/` that git does not ignore is a `code_failure` whose reason names the paths, before any project command. A merge in progress is still an infrastructure failure. If the default branch moved, it is **merged** (never rebased) into the unit branch first, so the gate judges the code as it will land; a conflict becomes a fix pass. Then a deterministic **verifier-integrity** check (below), `pre_gate`, and the project's own build, lint and full test commands (from `agentic-backlog.yaml` when set), under a `flock` lock shared by every session in the repository. Each of these commands saves its full log to `.agentic-backlog/gate/<item>-<name>.log`, and a helper (`scripts/agentic_gate_summary.py`) prints a bounded summary per command, and the script ends its report with a `GATE_EXIT=<n>` line. The summary is display only: exit statuses and the logs decide pass or fail, and if the helper fails the gate gives the log path only. When a command's log decides a failure (a non-zero exit, the `test_summary` rule or the zero-tests check), the fix agent gets the summary lines recorded for that command by the latest gate run, plus the fixed line `Full gate log: <path> (read it by line ranges)`, and never the log body: it reads the log file itself

   **Cheaper re-gates (both optional; off unless the project config turns them on).** *Suite reuse:* reuse is off unless `commands.reuse_suite: true`. When nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped (with `commands.affected_cases.since_last_pass`, that run may be a subset); one `git diff --no-renames` decides and the gate report names the reused commit. Anything else, a file renamed into those folders included, prevents the reuse; build and lint always run. *Pre-flight:* with `commands.preflight` set, one cheap test case runs right before the test command; a non-zero exit with an API error in its log fails the gate as `infra` before the suite is paid for, and any other pre-flight outcome leaves the decision to the test command.

   **Affected cases (optional; off unless `commands.affected_cases` is set).** The gate can run only the cases a unit can affect. A case is a direct child folder of `cases_dir` with a `prompt.md` or a `case.yaml`; a suite case is one that carries the configured `tag` (every case when `tag` is unset). A case declares what it covers in a `covers.txt` file in its folder: one repository path per line, a file or a folder ending in `/`; empty lines and lines starting with `#` are ignored. A helper (`scripts/agentic_affected_cases.py`) compares the unit's diff with the declarations at the merge base, so a unit cannot narrow its own gate, and selects the cases that declare a changed file, the cases the unit adds or changes, and every suite case without a declaration (an empty or invalid one, or one that names a path missing at the merge base, counts as none). The full test command still runs when a changed path is declared by no case, lies in no case folder and is not in `no_case_paths`, when a case left the suite, when the case layout is not supported (for example a nested case or a symbolic link), when no suite case is found, when the helper fails, when `commands.test` is unset or `commands.test_summary` is set, and always when the diff changes `agentic-backlog.yaml`, `.claude-plugin/plugin.json` or a `full_paths` entry, so, without `since_last_pass`, a release unit runs everything. In this repository, the lint lists each file under `skills/`, `agents/` and `references/` that no smoke case declares; the listing is information and never fails the lint, and a change to such a file runs the full suite. The gate report lists the cases that ran, the cases that were skipped, or the reason for the full run; without `since_last_pass`, a passing subset is never recorded as a passing full run. **Since the last passing run:** `since_last_pass` is off unless it is the literal `true`. With it on, when the unit has a `suite_head`, the selection starts from that commit: the changed paths in the rules above are those changed since it, not the unit's whole diff. The declarations at the merge base stay in charge; those at that commit can only add cases. A commit that cannot be used (for example, not an ancestor of `HEAD`) gives the full run. A passing subset is recorded in `suite_head` only with the key on. **Remaining risk:** a regression outside the declared files, or in a path listed in `no_case_paths`, appears only at the next full run.
3. **`quality-gate-agent`** on the committed diff against the freshly fetched `origin/<default>`, without the delivery skill's conclusions. It reads; it does not build or run tests again. Each entry of its `Artifact notes` item is copied to the PR body under *Needs human attention* and never fails the gate

**Verifier integrity** guards against a deliverable that made the tests easier instead of making the code right. It is plain `git` and text matching, with no model and no tokens, and it can only fail or flag a unit, never pass one:
- a unit that changes `agentic-backlog.yaml` fails, because only humans change the loop's own gate;
- gate commands that mask the exit status (`|| true`, `; true`, a trailing `&`) or narrow the test run (`-k`, `-t`, `--passWithNoTests`, a single test file; matched as whole tokens) **stop the loop** at tick start until the config is fixed, unless `commands.allow_narrowing: true` (every command runs under `bash -o pipefail`, so pipes are safe);
- a run that executed zero tests fails;
- with `commands.test_summary` set, a deterministic helper (`scripts/agentic_test_summary.py`) reads the captured test output: any failed count (summed over every summary line), output the pattern does not match, or zero tests fails, and a non-zero exit fails whatever the summary says. Known limitation: a runner that dies after printing earlier green summary lines and still exits 0 passes;
- suite reuse is off unless a project turns it on (`commands.reuse_suite: true`); when the gate reuses a test run, one `git diff --no-renames` decides and the gate report names the reused commit, so a change anywhere else, a renamed file included, prevents the reuse;
- a deleted test file the spec or card does not call for fails;
- changes to verifier configuration (test runner, lint, coverage, build or CI config) and weakened existing tests (fewer assertions, new skip/focus markers) are passed to `quality-gate-agent` as facts, and each must be justified by the spec or card or the gate fails
4. **PR CI** — after the branch is pushed and the PR opened, CI is the final gate, serviced in later ticks

The PR body lists the item, method, criteria covered (each with its verifying test), the delivery summary, the gate results and anything that needs human attention.

**Failure handling:**

- **One retry, as a fix pass:** `implement-agent` for code failures and `test-agent` for test failures, then a full re-gate. For a gate step 2 command failure, the fix agent gets the recorded summary lines and `Full gate log: <path> (read it by line ranges)`, never the log body. A retry never re-runs spec, plan or map creation. Blocks caused by the spec, plan, map or card itself are not retried
- **Second failure → `blocked`:** the advisor is consulted first; then the work in progress is committed (`wip(<id>)`), pushed as a **draft PR** with the failure reports, and the block kind is recorded
- **Infrastructure failures are a separate class (`infra`).** A full disk, a network or GitHub outage, a stale git lock, a killed process, a CI runner failure, or a pre-flight run that ends on an API error is not the deliverable's fault. The loop cleans up (prunes worktrees, deletes git-ignored `cleanup.paths`, removes a stale `index.lock`) and retries the same stage from its last stage commit, without consuming the unit's retry. At the `infra.max_failures`-th environment failure (default 3) the unit is blocked with `block_kind: infra`. A failing test is never `infra`
- **Circuit breaker:** after `--max-blocked` consecutive blocked units the loop stops. Any unit that reaches review resets the counter. A final `infra` block counts, so a broken environment stops the loop instead of blocking every remaining item one by one; `infra` retries do not count
- **Low disk:** if free space is under `cleanup.min_free_gb` at tick start, even after cleanup, the tick ends `STOPPED` instead of starting a unit that would die midway
- **GitHub fallbacks:** every GitHub operation has a REST (`gh api`) fallback, used once when the `gh` subcommand fails for a reason other than authentication. A merge refused because the PR head moved (HTTP 409 in REST) is not tried again that tick and is not an `infra` failure. The REST merge is also guarded, as a fallback and with `remote.mode: rest`: it is not sent after `gh pr merge` reports that `the base branch policy prohibits the merge`, and otherwise it is sent only when the PR's REST `mergeable_state` is `clean`, `unstable` or `has_hooks`; a PR stopped this way stays `in-review`, is listed as `merge refused: #<n> (<reason>)` under **Needs human attention** and is not an `infra` failure. This guard is not a permission control: a token that may bypass the branch policy may be told the PR is `clean`, so do not give the loop such a token
- **REST mode:** with `remote.mode: rest` in `agentic-backlog.yaml`, the loop uses the REST (`gh api`) form of every GitHub operation directly and never runs a porcelain `gh` subcommand (`gh pr`, `gh repo`, `gh label`, `gh run`, `gh issue`, `gh auth`), for REST-only environments such as cloud sessions. The repository's owner and name come from `git remote get-url origin`; a 401 on the tick's first repository call, or `gh` reporting that it is not logged in, is the authentication error for the GitHub source, and for the file source no PR or merge is attempted from then on; the CI wait polls the REST endpoints, and a commit with no check-runs and no statuses has no CI rather than pending CI; marking a PR ready or back to draft is left for a human (**Needs human attention**). Any other value gets a warning in the tick report and behaves as `auto`
- **Ready/draft endpoint:** marking a PR ready or back to draft has no standard GitHub REST endpoint. If your environment exposes one, set `remote.mark_ready` / `remote.mark_draft` in `agentic-backlog.yaml`, each a mapping with only `method` and `path` (the template's example path is environment-specific, not a GitHub API endpoint); the loop then fills in `{o}`, `{r}` and the PR number `{n}` itself and runs `gh api -X <method> <path>` instead of leaving the PR for a human: directly in REST mode, and under `auto` when `gh pr ready` fails for a reason other than authentication. `method` must be `POST`, `PUT`, `PATCH` or `DELETE` (upper case), and `path` a non-empty relative path with no `..`, starting with a letter, digit or placeholder, made of `A-Za-z0-9/_.-` and those placeholders; a request body or any other field, or a missing field, makes the key invalid: it gets a warning in the tick report and is treated as unset. If the configured request fails for any reason, including an authentication error, the PR is left for a human (**Needs human attention**)

**Pacing.** Every tick that does not stop leaves **exactly one** pulse for the next tick. If it cannot arm one, the Result says `Next wakeup: FAILED — <reason>`; it never fails silently.

| Situation | Status | Under `/loop` (`ScheduleWakeup`) | Under `/goal` |
|-----------|--------|----------------------------------|---------------|
| A unit was processed | `UNIT_DONE` | 60–120 s | next turn |
| Nothing eligible; PRs await CI or a human merge | `WAITING_EXTERNAL` | 270 s if a CI run started in the last 10 min, else ≥ 1200 s | waits in-turn on the CI (at most `ci.watch_timeout_s`, default 540 s), then services what changed or ends the turn |
| Nothing eligible, nothing in review, nothing in flight | `IDLE` | stop | goal ends |
| Circuit breaker, failed precondition, low disk | `STOPPED` | stop | goal ends |
| Unreachable source or unreadable state | `ERROR` | stop | goal ends |

`WAITING_BACKGROUND` means that parallel workers still run ([Parallel delivery](#parallel-delivery-optional)). Goal conditions should not end on it.

Every tick ends with an `## Agentic Backlog Tick Result` block. Fields:

- `Status` — `UNIT_DONE`, `WAITING_EXTERNAL`, `WAITING_BACKGROUND`, `IDLE`, `STOPPED` or `ERROR`
- `Unit processed`, `Reconciled` (a relaunched stage and its salvage patch), `Item`, `Method`, `Verdict` (with confidence)
- `Gate result`, `Unit outcome`, `Failure class`, `Fallbacks used`, `PR`
- Backlog counts per status
- `Consecutive blocked`, `Next wakeup`, `Stop reason`, `Merge queue` (only with `merge_queue` set), `Plugin version`

**Event log.** Every item-level change is appended to `.agentic-backlog/events.jsonl`, one JSON object per line with the fields `ts, item, type, from, to, ref, summary, tick` and one of 14 types, so dashboards can read the loop's history. The log is advisory: `state.json` stays authoritative. The only writer is `scripts/agentic_events.py`, which rejects malformed events (for example a transition from `null` to `null`). The schema is in [`references/event-log.md`](references/event-log.md). Each tick has an id (`tick` in `state.json`, `YYYYMMDDTHHMMSSZ-<pid>`) that every event of the tick carries. A logging failure never fails, blocks or retries a unit: it is noted in the item's report and shows as `event log` in `Fallbacks used`. `decision` events record how many decisions each stage resolved per source (`advisor-reviewed`, `self-decided`, `from-input`, `from-evidence`), and `needs-human` events record the notes a unit in review leaves for the human (open until the item leaves review); the loop appends both with `--clip`.

**Usage log.** The loop records what each stage used in `.agentic-backlog/usage.jsonl`, an append-only file, and summarizes it in `.agentic-backlog/usage-summary.md`, which `workflow-status` shows. The only writer of both is `scripts/agentic_usage.py`, which derives them from the event log, the Claude Code transcripts, the gate logs and the gate script's command record. A line covers one stage, command, parallel worker or the coordinator's part of a tick: its times and duration, its agents and tokens per model, and, for a command, its cost. A missing number is `null` with a reason, and a usage-log failure never fails, blocks or retries a unit. A third file, `.agentic-backlog/gate-causes.jsonl`, records each quality gate or CI failure with one cause class (none for an infrastructure failure), and the summary then shows first-pass yield, fix passes per unit and causes by count, with flaky test failures apart. This record only counts: it changes no verdict, retry, block or tick status. The format is in [`references/usage-log.md`](references/usage-log.md). Limits:

- Totals are a lower bound: some Claude Code background calls are in no transcript and are not counted.
- Runs started by hand are not counted.
- There are no dollars per stage.
- Only commands that print their cost have one: it is read from the gate command logs with `usage.command_cost`.
- The gate figures start with the first recorded failure or `sync`; a failure that nobody recorded counts as `unclassified`, and two failures of one item in the same second share a record.
- `flaky` is judged only for the gate's own pre-flight and test failures of the item's latest unit, never for CI or step 1. The changed files between the failure and the pass must be artifacts under `specs/` or `odd/`, or be declared by the cases' `covers.txt` or lie in a case's own folder, without touching a failed case, `agentic-backlog.yaml` or `.claude-plugin/plugin.json`; configured `no_case_paths` are not read, so a change to such a file that no case declares stays a test failure. The check runs again with git at each `sync`, within 20 seconds; what is not judged in that time stays a test failure.

**Responsibilities:**

- One unit of work per tick (one batch with `max_parallel` above 1); never waits for human input
- Never trusts a delivery skill's self-assessment
- Never writes the human-authored backlog file
- Never stashes, discards or commits changes it did not make; a dirty working tree stops the loop
- Every tick ends on the default branch; it only starts elsewhere to resume a dead stage
- Never pushes an empty commit to retrigger CI

#### Merge queue (optional)

With `merge_queue: {}` on github.com or gitlab.com, the loop keeps one PR, the **head**, ready to merge. Only the head is serviced; the other loop PRs get no trial merge, CI read, gate or push (merged PRs are still detected). The head is sticky: it stays until it is merged, closed, blocked, put back to draft, put on hold or retargeted to another branch, and then the oldest member takes its place. The queue merges nothing the loop would not merge without it. Full rules: [`references/backlog-merge-queue.md`](references/backlog-merge-queue.md).

| Label | Set by | Meaning |
|-------|--------|---------|
| `queue:head` | the loop | This PR is the head |
| `queue:ready` | the loop | The head can be merged now; a `needs-human` event tells you |
| `queue:hold` | you, or the loop when the merge of the head is refused | The PR stays out of the queue until you remove the label |

- A head that is behind the default branch is merged up and re-gated when it conflicts, when the trial merge cannot be decided, or when it holds a conflict key. Otherwise, with green CI and no `--auto-merge`, it is ready as it is.
- With no CI, a head is ready once the PR's last update is at least 600 s old (checks of a fresh push may not exist yet). The loop does not merge it, even with `--auto-merge`.
- `conflict_keys` names exclusive resources (`paths` globs plus an `on_update` instruction). A branch holds a key when its item declares it or a file of its diff matches `paths`. An item declares keys with `conflict_keys: [<name>]` in its yaml block on the default branch (file source) or a `conflict-key:<name>` label on its issue (GitHub source); an unknown name is reported and ignored.
- `on_update` runs when the gate merges the default branch into a branch that holds a key (the head or any other unit), with or without a conflict, in the same commit as the merge. A PR merged up elsewhere (for example with "Update branch") gets it too, in its own commit when files change. If it cannot be applied, the report says `on_update failed: …` and the unit is `blocked` with a draft PR; answer with `/unblock <guidance>`.
- An item that declares a key held by a queue member, and would open a new PR, is skipped with a `skipped: …` line and the next eligible item is taken. Keys that cannot be read count as held.
- With `--auto-merge`, a refused merge of the head (`gh` reports `the base branch policy prohibits the merge`, with no REST retry, or the REST merge answers 405), while the head is still not behind, puts it on `queue:hold`. It does not use the tick's unit.
- The `/goal` wait and the 270 s pace follow the head, not the PRs behind it. After a `/goal` wait the loop reads the members again before it services the head, so a PR that stopped being a member meanwhile (for example one put on `queue:hold`) is neither serviced nor merged.
- The Result block gets a `Merge queue` line before `Plugin version`: `head #<n> (updating | waiting-ci | ready)`, `no head` or `untouched (<reason>)` (a read the queue needs, or a write of the `queue:head` or `queue:hold` label, failed), plus the waiting and on-hold PRs.

**On gitlab.com** the queue works the same way on merge requests (`#<n>` is the MR number), through the forge helper (`python3` ≥ 3.8 and `glab` with a working login); `gh` is never run. The differences:

- The loop creates the three `queue:` labels before the first one it adds in a tick.
- A `MERGED` or `CLOSED` merge request is handled for every item in review, the head or not.
- A head whose pipeline state is `none`, for any reason, has no CI: it follows the 600 s rule above and is never merged by the loop. A push does not move an MR's last update on gitlab.com, so there the 600 s count from the later of that update and the committer date of the head commit; a commit made long before its push skips the wait. A pipeline that is pending on another commit (`other-commit`) counts as CI pending. The tick report names the reason in both cases.
- With `--auto-merge`, the head is put on `queue:hold` when the merge is `blocked`, the head is still not behind, and the reason is one of these: `not_approved`, `requested_changes`, `discussions_not_resolved`, `merge_request_blocked`, `security_policy_violations`, `jira_association_missing`, `title_regex`, `locked_paths`, `locked_lfs_files`, `refused`. Any other `blocked` reason, a `waiting` result or a merge that is not permitted changes no label: the head stays the head and the report names the reason.
- A failed read of the open merge requests, or a failed write of `queue:head` or `queue:hold`, leaves the queue untouched and is not an `infra` failure (an authentication failure is handled as everywhere else). An open merge request of an item in review that is missing from that list also leaves it untouched, with the reason `open MR #<n> missing from open-prs`.

Limits on gitlab.com:

- In a project with merged-results pipelines the pipeline always counts as pending with the reason `other-commit`, so no head is ever reported ready; a person merges.
- A branch rebased in the GitLab UI has no merge commit, so the loop does not see that `on_update` was skipped.
- `behind:` records name a merged merge request only when its merge commit has GitLab's default line `See merge request <group>/<project>!<n>`. A fast-forward merge or a custom message without that line is not named.
- With 1000 or more open merge requests in the project, the read of the open merge requests also fails for `workflow-status`, which reports `PARTIAL` without the queue line.
- A head whose merge stays `blocked` for a reason outside the list above keeps its place until a person adds `queue:hold`.
- The loop reads the open merge requests of every author, so with 1000 or more open merge requests in the project the read fails and the queue stays untouched.

**Records.** The loop writes three kinds of line, to the tick report and to the item's report. They measure whether the independence of units can be predicted, by setting what was expected of a unit next to what its diff touched and what it collided with. They change nothing in what the loop does.

| Report line | Written | What it records |
|-------------|---------|-----------------|
| `keys predicted: <keys> (<unit>; <source>)` | Before the unit is built | The keys expected, from the item's declaration (`declared`), else from triage for a new item (`triage`) or from the map row for a later ODD outcome (`map row`). A triage answer other than `none`, `unknown` or configured names writes no line |
| `keys: predicted <keys>, touched <keys> (<unit>; #<n>)` | When the PR of the delivered unit is opened | The prediction (`unknown` when there is none) next to the keys its diff matches (declarations do not count; `unknown` when the diff cannot be read) |
| `behind: #<n> <head> on <default>: <result>` (`<head>`, `<default>`: the first 12 characters of the two commits) | When the head is found behind, once per pair of commits | The trial merge: `clean`, `conflicted: <path> (<PRs>), …` with the merged and open PRs that touched each path, or `none` (` — not read: #<m>, …` follows when an open PR could not be read), or `undetermined (<reason>)` |

The two `keys` lines are written only when `conflict_keys` has at least one key. For a conflicted head, the loop fetches the other open loop PRs and reads their changed files; it runs no CI read, gate or push for them. [workflow-status](#workflow-status-1) sums up the records.

#### Item dependencies (optional)

An item can name the items that must be finished before the loop starts it. With the file source, declare them in the item's `yaml` block, at column 0, inline or as a block, with reasons as comments:

```yaml
depends_on: [BL-1, BL-2]   # the reason
depends_on: []             # analyzed, none
depends_on:
  - BL-1   # the reason
  - BL-2
```

These are alternatives: an item has the key once. An id matches `[A-Za-z0-9][A-Za-z0-9._-]*` and is not quoted. Anything else is bad syntax and stops the loop from starting items: the key spelled `depends-on`, an indented or quoted key, a scalar value, an empty block, a list that an indented or `-` line continues, a quoted or invalid id, or the key twice in one item.

With the file source, the loop notices that a backlog declares dependencies by searching for an unquoted `depends_on` or `depends-on` line. A backlog whose only dependency keys are quoted is not noticed: its items start as if they had no dependencies.

- A dependency is finished when it is `done`, or archived, or `split` with every child finished (at least one child). An ODD item is `done` only when its whole map is delivered. A split child inherits its parent's dependencies, at any depth.
- Dependencies only remove items from the eligible ones; the file order is unchanged. An item is eligible only with `status` `ready` or missing. Every tick that reaches Step 3 (starting the next ready item) names the waiting items.
- An unknown id, a cycle or bad syntax in any unfinished item ends the tick `STOPPED`, after open PRs are serviced, and no item is started. The same happens when the check cannot run or cannot read its files.
- Dependencies gate only the start of an item. An item already started is not re-checked.
- Once a backlog declares a dependency, `python3` 3.8 or later is required.

**Map.** Once a backlog declares a dependency, the loop keeps `.agentic-backlog/map.md`: a local, generated Mermaid graph of the items, their status, in-flight stage, what they wait for and their PR links. It is for people and is never read as input, so edit the backlog file instead. To draw it by hand, run this from the repository root, where `<plugin>` is this plugin's directory:

```bash
python3 -I -B "<plugin>/scripts/agentic_backlog_deps.py" check --backlog backlog.md --state .agentic-backlog/state.json --map .agentic-backlog/map.md
```

**Proposals.** When some item declares dependencies and the loop is about to start a listed item that declares none, has no parent and has no recorded proposal, it asks `triage-agent` whether the item is missing one. If triage names other items, the loop records the proposal in `state.json` (`dep_proposals`), says so in its response, and the item waits on them as on declared dependencies. To confirm, write `depends_on: [...]` in the item; to reject, write `depends_on: []`. A written field always wins over a proposal. To write the fields for a whole backlog at once, a person can run [backlog-plan](#backlog-plan). A proposal whose dependencies are all finished no longer holds the item. A proposed dependency that would close a cycle is ignored and reported.

**GitHub labels.** With the GitHub source, dependencies are issue labels:

| Label | Meaning | Set by |
|-------|---------|--------|
| `depends-on:<n>` | The issue depends on issue `<n>`; one label per dependency | People only |
| `depends-on:none` | Analyzed, none | People only |
| `parent:<n>` | The issue is a split child of issue `<n>` and inherits its dependencies | The loop, on each child it creates |

The loop never sets a `depends-on:` label. A proposal is also posted once as an issue comment: confirm it with `depends-on:<n>` labels, or reject it with `depends-on:none`. When the check runs, a mistyped dependency label (any other label that starts with `depends`, for example `depends on:2` or `depends:2`) is a syntax error, never ignored: that prefix is reserved. Proposals live only in the local `state.json`, so a fresh checkout or container loses them: the item may then start unless a person wrote the field or label. To run the check by hand, write the issue list to a file and pass it with `--issues` instead of `--backlog`:

```bash
gh issue list --label agent-ready --state all --limit 1000 --json number,title,state,labels > .agentic-backlog/issues.json
python3 -I -B "<plugin>/scripts/agentic_backlog_deps.py" check --issues .agentic-backlog/issues.json --state .agentic-backlog/state.json
```

Limits of the GitHub labels:

- They work only on GitHub-hosted repositories.
- The source label must be on fewer than 1000 issues, closed ones included.
- The GitHub map has no PR links.
- A dependency must carry the source label too.
- A closed issue without `agent:done` keeps its dependents waiting.
- Issues split before this version need `parent:<n>` labels added by hand.

Limits of the file source: an archived id is found through its `done` state entry or, when it is found nowhere else (no state entry, not listed in the backlog or among the split children), in `backlog-archive.md` next to the backlog file. A custom archive path (`--archive`) is not seen, so an id archived there and without a state entry is reported as unknown. When the loop runs the check and what its lines mean: [`references/backlog-dependencies.md`](references/backlog-dependencies.md).

#### Parallel delivery (optional)

With `max_parallel: <n>` above 1, one tick may deliver up to `<n>` units at the same time: SDD items, or the next outcome of different ODD items. Each unit of a batch of two or more units is delivered by a sub-agent in its own git worktree under `.claude/worktrees/` (with `worker_for_one: true`, described below, a batch of one unit is too). The batch is then the tick's one unit of work. When the sub-agents end, the loop takes the units one at a time into the main checkout and applies the usual rules for the way its delivery ended: a finished delivery goes through the gate, push and PR. Two items that declare the same conflict key (`conflict_keys: [<name>]` in the item's `yaml` block, or a `conflict-key:<name>` label on its issue) are not put in the same batch; `merge_queue` is not needed for this. With `worker_for_one: true` (off by default), a single unit also goes to a sub-agent under `/loop` or `/goal`, whatever `max_parallel` is, so that the loop's thread does not carry its delivery; the key has no effect in a single tick. Without the key, a tick with one free unit, or with `max_parallel` unset or 1 and no worker left from an earlier tick, runs as before. When the harness refuses a worktree for the sub-agents, the tick delivers only the first unit, as before. Full rules: [`references/backlog-parallel.md`](references/backlog-parallel.md).

While the sub-agents run in the background, a tick under `/loop` ends `WAITING_BACKGROUND`; under `/goal` or in a single tick the loop waits inside the turn, and ends `WAITING_BACKGROUND` only when sub-agents still run after `ci.watch_timeout_s`. If the session dies, the next tick applies the usual rules for the way its delivery ended to a unit whose sub-agent had finished. For another unit it saves uncommitted work of the worktree to `.agentic-backlog/salvage/` before it removes the worktree and, unless the branch already has a delivery commit, starts the unit again from its last commit, at most twice.

Limits:

- Only delivery runs in parallel. Triage, the gate, the push and merges run one at a time.
- Only declared conflict keys are read. Two items that change the same files without declaring a key can still collide; the gate or a later merge-in of the default branch resolves that.
- Ignored files of a worktree are removed with it. This includes files that only an uncommitted ignore rule of the worker ignores; they are not in the saved patch.
- A worktree whose work a patch cannot hold is not removed: a file hidden from `git status`, staged content that differs from the working tree, a submodule folder with content, or a nested repository outside the ignored folders. The unit is blocked `infra` and a person looks at it.
- A unit blocked with a kept worktree cannot be resumed once `max_parallel` is back to 1 and no worker entry is left. Remove the worktree after saving its work, or set `max_parallel` back above 1. This limit applies only while `worker_for_one` is also not on (in a single tick it counts as not on): with `worker_for_one: true`, the unit can also be resumed by running the loop under `/loop` or `/goal`.
- No end-to-end eval runs a batch.

### Backlog sources and state

**File source (default).** `backlog.md` is **human-authored only** — the loop never writes it. Each item is a level-2 section with a fenced `yaml` block (`id`, `title`, optional `links`, optional `status: ready | hold`), followed by the description; write the problem and at least one observable success criterion. Items are taken top to bottom. See [`templates/backlog.md`](templates/backlog.md). To select, the loop runs a header scan — one Grep over the `## ` headers and the `id:`/`status:` lines — and reads only the selected item's prose, when triaging it; a `## ` header without an `id:` line is never eligible, and is skipped and named in the tick report as `invalid backlog item skipped: <header title> (line <n>): no id`. The header scan is best-effort: the model may still read the whole file, which costs tokens but does not change the pick (for this reason the `backlog-header-scan` eval case is tagged `manual`, not `smoke`).

Loop state lives in `.agentic-backlog/state.json` (including the global `inflight` records, several with parallel delivery, and `consecutive_blocked`), reports in `.agentic-backlog/reports/<id>.md`, salvage patches of dead stages in `.agentic-backlog/salvage/`, full gate step 2 logs in `.agentic-backlog/gate/`, and `flock` lock files in `<git common dir>/agentic-backlog/locks/` (shared with the repository's worktrees). The directory is excluded through `.git/info/exclude` (never `.gitignore`), so the loop never dirties a tracked file. If the state is lost (for example in a fresh cloud container), it is reconstructed from the loop's PRs and the `agent/<id>*` branches. Each PR body ends with a hidden state block, `<!-- agentic-backlog-state {...} -->`, which the loop rewrites whenever the item's block fields change, so `block_kind`, `guidance`, `attempts` and `refine_pending` survive. Only the body of a PR the loop opened from this repository is trusted; comments never carry state.

| `state.json` field (per item) | Meaning |
|-------------------------------|---------|
| `status` | `ready \| triaged \| in-progress \| in-review \| done \| blocked \| needs-input \| split` |
| `method`, `artifacts`, `outcome` | SDD/ODD, spec + plan or map path, current ODD outcome |
| `branch`, `pr`, `attempts`, `report` | Working branch, PR URL, retry count, report path |
| `triage` | The Triage Result block |
| `refine_pending` | ODD: refine recommendations to apply before the next outcome |
| `block_kind` | Set when blocked: `code-test`, `refine`, `artifact` or `infra` |
| `infra_attempts`, `failed_stage` | Environment-failure retries of the current unit; the stage to relaunch after an `infra` block |
| `suite_head` | The full object id of the commit at which the unit's test command last passed in gate step 2 (with `commands.affected_cases.since_last_pass`, also a passing subset), or `null`; used by suite reuse (`commands.reuse_suite`) and, with `since_last_pass`, as the commit the selection of affected cases starts from |
| `guidance` | **Written by you** when unblocking: free text passed to the resumed unit. `guidance` and `refine_pending` are mirrored into the public PR body and must contain no secrets |
| `blocked_at` | UTC time of the latest transition to `blocked`; only `/unblock` comments made after it count |

**GitHub source.** Items are open issues with the source label, oldest first. Status is a single `agent:*` label:

- `agent:triaged`, `agent:in-progress`, `agent:in-review`, `agent:done`
- `agent:blocked`, `agent:needs-input`, `agent:split`, `agent:unblocked`

Other state lives in a hidden JSON block in the latest loop comment; triage results, gate reports and PR links are posted as comments. PRs say `Refs #<issue>`, and the issue is closed when the item is done. SPLIT creates child issues, each labelled `parent:<n>` with the parent's number (see [Item dependencies](#item-dependencies-optional)).

### Unblocking and resuming items

| Situation | File source | GitHub source |
|-----------|-------------|---------------|
| A `blocked` item | Set its `state.json` `status` to `ready` (keep its other fields) and optionally write `guidance`. The loop resumes it on its existing branch according to `block_kind` — never re-triaging it. Or, from the PR (for example on a phone): add the label `agent:unblocked` to its draft PR, or comment `/unblock <guidance>`; only comments by owners, members and collaborators with write, maintain, admin or triage permission count | Replace `agent:blocked` with `agent:unblocked`; add guidance as a comment |
| ODD item in `needs-input` (no eligible outcome) | Fix the map or write `guidance`, then set `status` to `ready`. The loop resumes it as an ODD item between outcomes, refining the map first | Replace `agent:needs-input` with `agent:triaged`; guidance in a comment |
| Triage `NEEDS_INPUT` (no map yet) | Update the item in `backlog.md`, then delete its `state.json` entry; it is re-triaged | Edit the issue and remove its `agent:*` label |
| Restart an item from scratch | Close its PR without merging, then delete its `agent/<id>*` branches (local and remote) **and** its `state.json` entry | Delete the branches and remove the `agent:*` label |

> ⚠️ **Git policy exception.** Every other skill in this plugin never commits. `agentic-backlog` is the only one that does:
> - One branch per unit, with a local commit at the end of every stage. When the default branch moves, it is merged into the unit branch (never rebased).
> - The branch is pushed and the PR opened only after `quality-gate-agent` passes. The exceptions are the `wip` draft PR of a blocked unit and a map-only refine PR.
> - It never pushes to the default branch, never force-pushes, and never rewrites pushed history.
> - It **merges only when you pass `--auto-merge` and CI is green**. Without `--auto-merge`, every PR waits for a human.
> - It never stashes, discards or commits changes it did not make. The one thing it restores is the half-written output of its **own** dead stage, on its own branch, and only after saving it as a salvage patch.

### Project config (`agentic-backlog.yaml`)

An optional, versioned file at the repository root. Change it with a normal PR; the loop reads it from the up-to-date default branch at every tick, never from the working tree. Every key is optional, and unknown keys are reported and ignored. The gate script reads a subset of YAML: block mappings and lists, flow lists of scalars, `{}`, plain and quoted scalars, block scalars (`|`, `>`) and comments; any other syntax stops the loop at tick start. Template: [`templates/agentic-backlog.yaml`](templates/agentic-backlog.yaml).

| Key | Default | Purpose |
|-----|---------|---------|
| `commands.build` / `lint` / `test` | auto-detected | Gate step 2 commands |
| `pre_gate` | none | Commands the gate script runs in step 2, after its catch-up merge (e.g. `git lfs pull`) |
| `locks.gate`, `locks.commands` | `true`, none | Serialize heavy commands with `flock -w` across every session in this repository and its worktrees |
| `cleanup.paths`, `cleanup.min_free_gb` | none, `5` | Infra cleanup (git-ignored paths only) and the low-disk stop |
| `infra.max_failures` | `3` | Environment failures per unit before it is blocked `infra` |
| `locks.wait_s` | `1800` | How long a locked command waits for its lock (a timeout is `infra`) |
| `commands.allow_narrowing` | `false` | Allow a deliberately narrowed test command (the gate report names it each time a gate runs) |
| `commands.test_summary` | unset | A Python `re` pattern (named groups `passed`, `failed`, optional `skipped`) read from the test output at gate step 2, for runners that exit 0 on failures: any failed count, unmatched output or zero tests fails, and a non-zero exit always fails. Validated at tick start; an invalid pattern stops the loop |
| `commands.preflight` | unset | One cheap test case, run at gate step 2 right before the test command. A non-zero exit whose log has an API error fails the gate as `infra` and the test command does not run; any other outcome leaves the decision to the test command. Checked for masks like every gate command, never for narrowing |
| `commands.reuse_suite` | `false` | Suite reuse at gate step 2. Only the literal `true` turns it on: when nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is not run again; build and lint still run |
| `commands.affected_cases` | unset | Run only the affected cases at gate step 2. A mapping: `command` (required; one line with `{case}`, runs one case; checked for masks, never for narrowing), `cases_dir` (default `evals`), `tag` (the cases that `commands.test` runs; unset: every case), `no_case_paths` (changed paths that no case exercises; never under `skills/`, `agents/`, `references/` or the cases folder) and `full_paths` (paths that force the full run, besides `agentic-backlog.yaml` and `.claude-plugin/plugin.json`). `since_last_pass` (default off; only the literal `true` turns it on) selects from the changes since `suite_head` and records a passing subset there. An invalid value runs the full suite, with the reason in the gate report; any other value of `since_last_pass` is just off. After a failed test run, a case selected only for files merged from the default branch is not selected again |
| `inflight.stale_after_s` | `7200` | Owner on another host only: heartbeat age after which a stage counts as dead |
| `ci.watch_timeout_s` | `540` | Bounded wait per `/goal` turn for CI or a human merge (max 570) |
| `remote.mode` | `auto` | GitHub operations. `auto`: the `gh` subcommand first, then its REST (`gh api`) fallback once. `rest`: REST forms only, never a porcelain `gh` subcommand, for REST-only environments such as cloud sessions. Any other value is reported and treated as `auto` |
| `remote.mark_ready` / `remote.mark_draft` | unset | The REST request (`method`, `path`, no other fields) that marks a PR ready or back to draft, for environments that expose one: used in `rest` mode, and under `auto` when `gh pr ready` fails for a reason other than authentication. `method`: `POST`, `PUT`, `PATCH` or `DELETE`; `path`: relative, non-empty, no `..`, starting with a letter, digit or placeholder, made of `A-Za-z0-9/_.-` and the placeholders `{o}`, `{r}`, `{n}`. An invalid key is reported and treated as unset |
| `merge_queue` | unset | Turns on the [merge queue](#merge-queue-optional) (github.com and gitlab.com). The only valid value is `{}`; anything else ends the tick `STOPPED` |
| `conflict_keys` | unset | Read only with `merge_queue` set. A mapping of name (`[a-z0-9-]+`) to exactly `paths` (non-empty list of repository-relative globs, no leading `/` or `:`, no `..`) and `on_update` (non-empty text). An invalid value ends the tick `STOPPED` |
| `max_parallel` | `1` | Integer ≥ 1. Above 1, one tick may deliver several units at the same time: see [Parallel delivery](#parallel-delivery-optional). Any other value is reported and treated as 1 |
| `worker_for_one` | `false` | `true` or `false`. With `true`, under `/loop` or `/goal`, a batch of one unit is also delivered by a sub-agent: see [Parallel delivery](#parallel-delivery-optional). No effect in a single tick. Any other value is reported and treated as `false` |
| `usage.command_cost` | unset | [Usage log](references/usage-log.md): a Python `re` with a group `cost`, applied to each gate command log; every match is summed. An invalid pattern is warned about and leaves the cost empty |
| `review.by_risk` | `false` | [Review by risk](#review-agent): only the literal `true` turns it on. Any other value but `false`, and a `review` that is not a mapping, is reported as `config: invalid review.by_risk (<value>); using false`, and the review is full |
| `review.max_lines` | `400` | Integer of 1 or more: above this number of changed lines (added plus removed, documentation not counted) the review is full. An invalid value makes the review full |
| `review.critical_paths` | `[]` | List of non-empty globs, repository-relative: no surrounding whitespace, no leading `/` or `./`, no `..` segment (`*` also matches `/`). A changed path that matches one, or lies below it (`src/billing` covers `src/billing/x.py`), makes the review full. An invalid value makes the review full |

Reserved for later versions: `gate_steps`, `routing`.

### Loop skill layout

The loop's core skill (`skills/agentic-backlog/SKILL.md`) keeps the heading of every section. A moved section keeps a stub with one trigger sentence, and its text lives in a reference file that the loop reads only when the trigger applies. The lint keeps this table, the stubs and the files in step.

| Section | Reference file | When the loop reads it |
|---------|----------------|------------------------|
| Remote operations | `references/backlog-rest-fallbacks.md` | Before the tick's first GitHub call when the project config sets `remote.mode` to a value other than `auto` or sets `remote.mark_ready` or `remote.mark_draft`; before retrying, classifying or reporting a failed Primary command |
| Provider | `references/backlog-gitlab.md` | At tick-start step 1, when `origin` is on a host other than `github.com` |
| Quality gate | `references/backlog-quality-gate.md` | Before running any gate step (a committed delivery stage, a re-gate after a fix pass, a merge-in or a red CI, a relaunched `gate-build`, `gate-qga` or `push-pr` stage); before handing a gate failure to a fix pass; at tick start when `commands.build`, `commands.lint` or `commands.test` is unset (command detection) |
| Tick start — reconciliation and preconditions | `references/backlog-inflight-reconciliation.md` | When `state.json` has an `inflight` entry (tick-start step 3, before the live-owner decision); before Step 1b relaunches a `failed_stage`; before an `infra` retry of a `push-pr` or `ci` stage |
| Salvage-and-restore | `references/backlog-inflight-reconciliation.md` | Before running salvage-and-restore (the dead stage of tick-start step 5.2; an `infra` retry or block of a stage that writes files) |
| GitHub source | `references/backlog-github-source.md` | At the start of every tick whose `--source` is `github:<label>`, before tick-start step 2 |
| Emission points | `references/backlog-event-emission.md` | Before the tick's first item-level change that the event log records (the earliest is a Reconstruction at tick-start step 3) |
| Failure handling | `references/backlog-failure-handling.md` | When a unit fails (a delivery `BLOCKED` or `PARTIAL`, a failed gate step, a red PR CI, a remote operation past its REST fallback); before a `fix-pass` stage runs or is relaunched |
| Infra failures | `references/backlog-failure-handling.md` | Before the infra cleanup (also at tick-start step 4); before classifying, retrying or blocking a failure as `infra` |
| CI failures | `references/backlog-failure-handling.md` | When a PR's CI is red; before rerunning failed CI jobs |
| Step 1 — Service open PRs | `references/backlog-pr-servicing.md` | Before deciding anything about an `in-review` item (a `/goal` turn included); before Reconstruction advances a merged item |

### Requirements for the loop

- A git repository with a resolvable default branch and a **clean working tree** (ignoring `.agentic-backlog/`). The only dirty tree it accepts is its own dead stage's output, on that stage's branch.
- Optional: `flock` (util-linux) for cross-session locks on the commands the loop runs itself; without it, they run unlocked and the report says so. Gate step 2 takes the same locks from `python3` and does not need it.
- `python3` ≥ 3.8 (standard library only) is **required**: the loop checks the gate commands at tick start and runs gate step 2 with `scripts/agentic_gate.py`. Without it the tick stops. The [event log](references/event-log.md), the test-summary helper (`commands.test_summary`) and the gate-summary helper run on the same `python3`.
- **One machine per repository.** Any number of sessions on that machine are safe (only one owns a unit at a time), but the loop's in-flight state is local, so two machines must not consume the same backlog.
- On GitHub, a remote and an **authenticated `gh`** to push, open PRs and merge (for gitlab.com see the next item). Without them, commits still happen on local branches and units stop at `in-review`. With the GitHub source, an unauthenticated `gh` ends the tick with `ERROR`.
- **GitLab (gitlab.com).** With the file source, a tick can open a merge request whose description carries the PR state block. It needs `python3` ≥ 3.8 and `glab` with a working login, and never runs `gh`; see [`references/backlog-gitlab.md`](references/backlog-gitlab.md). It also sees a human merge and advances the item, and rebuilds lost state from its merge requests. It reads the pipeline of the merge request's head commit: a project failure starts a fix pass with the failed job's log (except on merged-results pipelines, which stay pending), and an infrastructure failure is retried or, when the retry is refused, blocks the item. A conflict with the default branch is serviced too. With `--auto-merge`, it merges a merge request whose head commit is green, gated against the current default branch and mergeable for GitLab (the project's settings choose the merge method and squash), and never sets one to merge by itself. A unit that fails twice leaves its merge request as a draft, and a later tick resumes it when the merge request has the label `agent:unblocked` or an `/unblock <guidance>` comment, newer than the block, from a member with Developer access or higher. Without `--auto-merge` a green merge request, and in any tick a closed one, leaves its item `in-review`. The `github:<label>` source stops the tick on gitlab.com. Self-managed GitLab hosts are not supported: the tick stops at start when `gh` says the host is not a known GitHub host (not checked with `remote.mode: rest`). [workflow-status](#workflow-status-1) reports the loop's merge requests and their pipelines, and [backlog-archive](#backlog-archive) names a merge request in its hand-over.
- **CI on pull requests** — it is the final gate and the condition for `--auto-merge`.
- **The Agent tool in the loop's own session.** The loop invokes the delivery skills with the Skill tool in its own thread (never inside a subagent; the exception is a [parallel](#parallel-delivery-optional) worker, a sub-agent that invokes them in its own thread) and always launches `quality-gate-agent` itself. Without the Agent tool the tick ends `STOPPED` with stop reason `agent tool unavailable — the loop cannot launch quality-gate-agent`.
- The [advisor](#requirements) configured, for low-confidence triage and before blocking a unit.

### backlog-archive

**What it does:** Proposes the finished items of a file backlog for archiving, then, after you confirm, moves them to an archive file and prints the git commands for you to run. It belongs to the backlog loop's family but is not part of a tick: the loop never runs it.

**When to use it:** Only when a human asks to archive backlog items. Nothing runs it on its own.

**Invocation:**

```
/backlog-archive
/backlog-archive planning/backlog.md --archive planning/done.md
```

| Argument | Default | Meaning |
|----------|---------|---------|
| `<backlog file>` | `backlog.md` | The file-source backlog, relative to the repository root |
| `--archive <path>` | `backlog-archive.md` in the backlog file's directory | Where the archived items go |

**Rules:**

- Human-run only: the loop never runs it, and no agent runs it on its own initiative.
- File source only. GitHub-source items are archived by closing their issues.
- Read-only on `.agentic-backlog/state.json`. An archived item keeps its state entry, so the loop never restarts it.
- A done item is a section of the backlog file whose state entry has `status: done`. It is never inferred from PRs or branches. A section with an unclosed code fence is never proposed. Nor is a section that contains a `## ` line inside a fenced block.
- With no state file it proposes nothing and says so.
- It writes only the backlog file and the archive file, and only after you confirm.
- Asking to archive is not a confirmation. You confirm the move now with the word `confirm`, either in the request together with exactly the proposed ids (for example `I confirm the move of exactly BL-31 and BL-33`) or as a reply to the question line. A negated, conditional, future or quoted use of `confirm` does not count. After a later `confirm` reply the skill re-reads the backlog file and the state file and proposes again if anything changed.
- Run it while no loop tick is running (the loop stopped, or between ticks): an empty `inflight` does not prove that no tick is running.
- It never commits, pushes or opens the PR, and never runs `gh`.

**Preconditions** (checked after you confirm, before any write; each failure prints one `backlog-archive: … Nothing was written.` line):

- no stage in flight (`inflight` in state.json is empty);
- a clean working tree (ignoring `.agentic-backlog/`);
- HEAD on the default branch;
- the archive path is not ignored by git.

A precondition it cannot check (a git command that fails, or whose result it obtains neither with Bash nor from the command output you give with the request) stops with the `backlog-archive: cannot check the preconditions (<command>: <reason>). Nothing was written.` line. These keep an uncommitted archive edit out of the loop's salvage path, so a running loop only stops (tick-start step 7) until the change is committed.

**Output:** one `propose | <id> | <title> | <pr or none>` line per done item in backlog-file order, then one `skip | <id> | duplicate id in the backlog file` line per duplicated done id (never proposed), then `archive | <archive path>`, then `backlog-archive: <n> item(s) proposed; nothing was written.`, or exactly one `backlog-archive: ... Nothing to propose` line when it stops (the skip lines, if any, precede the no-candidates line). `<n>` counts propose lines only. Without your confirmation it then prints the question line `backlog-archive: reply "confirm" to move these <n> item(s) to <archive path>, or anything else to stop.` and waits; any reply other than `confirm` prints `backlog-archive: not confirmed. Nothing was written.` After a confirmation and passing preconditions it prints the plan lines (`remove | <id>`, `append | - <id> | <title> | <pr or none>`, `remaining | <ids>`, `state | .agentic-backlog/state.json | unchanged`). The archive file is created with a `# Backlog archive` heading, or appended to, with one `- <id> | <title> | <pr or none>` line per item. Then it prints the hand-over: `run | git switch -c backlog-archive/<first id>`, `run | git add -- <backlog path> <archive path>` (exactly the two files), the `git commit`, `git push -u origin`, an `open |` line on how to open the PR, and `run | git switch <default>`. The last line is `backlog-archive: moved <n> item(s) to <archive path>; .agentic-backlog/state.json unchanged; nothing was committed.`, or `backlog-archive: dry run (Write/Edit unavailable); nothing was written.` when Write or Edit is unavailable. The archive file is written before the backlog file; a failed write prints `backlog-archive: could not write <path> (<reason>); check git diff before running this skill again. Nothing was committed.` after the plan lines, and no hand-over.

**Hand-over:** Run the printed commands, merge the PR, then restart the loop if it stopped. The branch is outside `agent/`, so Reconstruction and `workflow-status` ignore it.

### backlog-plan

**What it does:** Turns a roadmap, PRD or design documents into items of a file backlog, or finds the `depends_on` edges of the items an existing backlog already has. It prints the proposed items and edges with a reason for each, writes them to the backlog file and checks that nothing else changed. It belongs to the backlog loop's family but is not part of a tick: the loop never runs it.

**When to use it:** Only when a human asks to plan a backlog or to find its dependencies. Nothing runs it on its own.

**Invocation:**

```
/backlog-plan
/backlog-plan docs/roadmap.md
/backlog-plan planning/backlog.md docs/prd.md docs/design.md
```

| Argument | Default | Meaning |
|----------|---------|---------|
| `<backlog file>` | `backlog.md` | The file-source backlog. The first argument counts as the backlog file only when it is an existing file with `## ` sections that have `id:` lines, or is named `backlog.md` |
| `<source document>` | none | A document to turn into items; repeatable |

**Rules:**

- Human-run only: the loop never runs it, and no agent runs it on its own initiative.
- It works on the file source only; a `github:` source is refused.
- It proposes only for unanalyzed items (no dependency key) and for new items. An existing item is never reordered, removed or held, and an item with a `depends_on` key, whatever its value, stays byte for byte.
- An edge means the item cannot start without the other one. Priority or preferred order is not a dependency.
- The proposal is printed before any write, and running the skill is the request to write. An existing file is copied and compared first, and nothing is written unless that succeeds. Then `scripts/agentic_backlog_deps.py verify --before <copy> --after <file>` (`--new-file` instead of `--before` when the run creates the file) accepts only a new `depends_on` key after the last non-blank line of the yaml block of an item that had none, and new items appended at the end, with no `## `, `id:` or `status:` line at column 0 outside their heading and yaml block, and no column-0 `## ` line inside that block either; otherwise the file is restored.
- After writing, it runs `check` and prints any `deps: error` lines (unknown ids, cycles) for you to fix in review.
- Without Bash, Write or Edit it is a dry run: it prints the proposal and writes nothing.
- It never commits, branches or pushes. Review the change with `git diff`.
- To reject an edge, keep the key and write `[]` (when other edges remain, remove just that entry). Deleting the whole `depends_on` key brings the proposal back.

### Hook

The plugin ships a `PreToolUse` hook (`hooks/hooks.json`) that runs the read-only guard `scripts/loop_guard.py` before every `Bash`, `Write` and `Edit` call. `loop_guard.py --status` lists the live rules.

| Rule | Rejects | Applies in |
|------|---------|------------|
| `git-history` | a force push (`--force`, `--force-with-lease`, `-f`, `+refspec`, `--mirror`), a push to the default branch, and an amend, reset or rebase that drops a commit already on `origin/<branch>` | repositories that use the backlog loop: `agentic-backlog.yaml` or `.agentic-backlog/` at the root |
| `home-path` | a `git commit` whose message or added lines have a home-directory path (in a merge commit, a line that a parent already has in the same file does not count, but only when the whole command is one of these forms: `git commit` with any of `--no-edit`, `-q`, `-s`, `-m "<text>"` and `-F <path>`, optionally after `cd <path> && ` (same repository) and before ` && git log -<N>` or ` && git log --oneline -<N>`) | every repository |
| `pycache` | a `git commit` with `scripts/__pycache__` staged | every repository |
| `guarded-files` | a `Write` or `Edit` of the human-authored backlog file or of the root `agentic-backlog.yaml`, in any session, while a stage of the loop is running | repositories with `.agentic-backlog/state.json` |

In the merge forms of `home-path`, words are separated by single spaces, `<text>` is printable ASCII without `"`, `$`, `!`, a backtick or a backslash, and `<path>` has only ASCII letters, digits and `._/+@-` and does not start with `-`. Any other command keeps the old verdict, so inherited lines still block it. So do more than 4 entries in `MERGE_HEAD`, and a `MERGE_HEAD` or parent that cannot be read. An inherited line can also count as added, for example a last line without a newline that the result puts text after.

A stage is running while an `inflight` entry has a live owner process on this host and a heartbeat less than 2 hours old. The backlog file is recognized by its format at any path outside `.agentic-backlog/`: a `##` section whose first fenced block is a `yaml` block whose `id` the loop state knows. So a document that quotes such an item in this way is rejected too. In a sub-agent worktree under `.claude/worktrees/agent-<id>/` the same two files are guarded. Other worktrees under a repository are not. This rule does not see writes through `Bash` (`sed -i`, `>`, `git checkout`) or `NotebookEdit`, the parts of a tick with no stage (tick start, triage, end of tick), or a stage with no heartbeat for 2 hours, and it does not guard the loop's own files under `.agentic-backlog/`. If a stage was interrupted and you are still blocked, run the loop again, edit the file outside Claude Code, or wait for the 2-hour bound.

The hook is best-effort and never a security boundary. It reads the command text, so it does not see commands inside `bash -c`, a quoted `$( )`, backticks, scripts, aliases or variables, nor `git pull --rebase`, `git update-ref` or `gh api`. "Published" means what the local `origin/<branch>` ref holds. A repository it cannot inspect is never blocked. It is active in every session where the plugin is enabled, not only while the backlog loop runs. To **disable** it, set `"disableAllHooks": true` in a settings file (this turns off every hook, not only this one) or disable the plugin.

---

## Agentic Skills

`spec`, `spec-input-check`, `odd-map` and `odd-deliver` are **user-invoked only** (`disable-model-invocation: true`): they depend on a human answering questions, so agents cannot trigger them. The `agentic-*` skills run the same process **unattended**, so an agent — a subagent, a workflow, or a headless `claude -p` session — can invoke them directly through the Skill tool. Each agentic variant reads its interactive skill as the single source of truth and applies only the documented differences.

The difference is **who answers the questions**. Where the interactive skill asks the user, the agentic skill writes a *Decision Brief* (or *Escalation Brief*) into the transcript — the question, the evidence, the options with trade-offs, and its recommendation — and consults the [advisor](https://code.claude.com/docs/en/advisor), a stronger reviewer model that reads the full transcript. Every decision is recorded in a log with its source:

| Source | Meaning |
|--------|---------|
| `from-input` | Stated explicitly in the input and not challenged by the analysis |
| `from-evidence` | Settled by the codebase, docs, or web research, with no real alternative |
| `advisor-reviewed` | Resolved with an advisor response |
| `self-decided` | The advisor was unavailable, declined, or not configured — the skill's own recommendation was used |

The skills **never block on the advisor**. If it is not configured or not reachable, they keep going with their own recommendations, mark those decisions `self-decided`, and report them so a human can review them afterwards.

| Interactive | Agentic | What changes |
|-------------|---------|--------------|
| `spec` | `agentic-spec` | Phase questions and gates are resolved by batched Decision Briefs reviewed by the advisor (one per phase gate, one per key design decision, one final spec review). Unknowns only the requester could answer become labeled assumptions listed under *Open Questions for the Requester*. Output location and follow-up (`--out`, `--then none\|plan\|implement`) come from arguments instead of questions. The spec includes the Decision Log as an appendix. |
| `implement` | `agentic-implement` | Starts without asking. Step failures, agent failures, and circular fixes are escalated to the advisor instead of the user, with a conservative default when the advisor is unavailable. Deviations from the plan are recorded. Never commits. If the session cannot launch agents, it performs the roles itself following each agent's file ([inline roles](references/inline-roles.md)) and reports `Execution: inline`; inline execution alone is not a deviation. |
| `odd-map` | `agentic-odd-map` | One Decision Brief for the framing gate, one per runway decision with real alternatives, one for the slicing gate (refine mode: one for the change set). Requester-only unknowns become conservative labeled assumptions under *Open Questions for the Requester*, and the map gains a *Decision Log*. `--out <dir>` (default `./odd/<slug>/`, never overwriting an existing map) and `--then none\|deliver-next\|deliver-all` (default `deliver-next`) chain into `agentic-odd-deliver`. On a block it writes `map.partial.md`. Never commits. |
| `odd-deliver` | `agentic-odd-deliver` | Selector `O-id \| --next \| --all` (default `--next`). Card decisions, Gate 1 (Card Brief), splits, runway conflicts, red-phase anomalies and Gate 2 proposed changes (Backlog Change Brief) go through the advisor. A Gate 2 with no proposed change (no backlog change to apply and nothing to list under `Map refine recommended`; a "no eligible outcome" entry counts as something to list) writes no brief and does not consult: it logs one `from-evidence` Decision Log row, `No backlog change proposed`. Runway or north-star changes are never applied — they are reported in `Map refine recommended`. Blockers and circular fixes follow `agentic-implement`. `--all` delivers outcomes in order, each fully closed, and stops at the first `BLOCKED` or `PARTIAL` outcome. Never commits. If the session cannot launch agents, it performs the roles itself following each agent's file ([inline roles](references/inline-roles.md)) and reports `Execution: inline`; inline execution alone is not a deviation. |
| `spec-input-check` | `agentic-spec-input-check` | Reads the checklist from `spec-input-check` (single source of truth), has the advisor review the verdict, writes the report next to the document, and returns a recommended next action (`run-agentic-spec` or `fix-document-first`). |

Each agentic skill ends its response with a **Result block** that the invoking agent can parse:

| Skill | Result block | Statuses | Key fields |
|-------|--------------|----------|------------|
| `agentic-spec-input-check` | `## Agentic Spec Input Check Result` | `OK \| ERROR` | Overall readiness, scores, critical items, recommended next action |
| `agentic-spec` | `## Agentic Spec Result` | `COMPLETE \| COMPLETE_WITH_ASSUMPTIONS \| BLOCKED` | Spec and plan paths, decisions, open questions, implementation status |
| `agentic-implement` | `## Agentic Implement Result` | `COMPLETE \| COMPLETE_WITH_DEVIATIONS \| PARTIAL \| BLOCKED` | `Execution` (`delegated \| inline`), steps, tests (`all passing`, `scoped command:` and `lint:` with counts), review findings, delivery checklist, deviations, files changed |
| `agentic-odd-map` | `## Agentic ODD Map Result` | `COMPLETE \| COMPLETE_WITH_ASSUMPTIONS \| BLOCKED` | Mode (new/refine), map path, outcome counts and next eligible outcome, decisions, open questions, chained delivery status |
| `agentic-odd-deliver` | `## Agentic ODD Deliver Result` | `COMPLETE \| COMPLETE_WITH_DEVIATIONS \| PARTIAL \| BLOCKED` | Every field mandatory and evidence-bearing: `Execution` (`delegated \| inline`), outcomes delivered/remaining, acceptance green (with command and counts), red phase verified, tests (`scoped command:` and `lint:` with counts), review findings, deviations, backlog changes, escalations, known issues, `Map refine recommended`, files changed, suggested commit message |
| `agentic-backlog` | `## Agentic Backlog Tick Result` | `UNIT_DONE \| WAITING_EXTERNAL \| WAITING_BACKGROUND \| IDLE \| STOPPED \| ERROR` | See [agentic-backlog](#agentic-backlog) |
| `workflow-status` | `## Workflow Status Result` | `OK \| PARTIAL \| ERROR` | Counts per area, loop health, PRs/CI, needs-human-attention list, inconsistencies, next action |

`agentic-backlog` has no interactive counterpart: it orchestrates the agentic skills above (see [Backlog Loop](#backlog-loop)).

### Who runs what

Each unit the backlog loop delivers runs the full test suite only in the quality gate, once per gate run. A project that sets `commands.affected_cases` may get only the affected eval cases in a gate run instead (see **Affected cases** under the quality gate).

| Who | Runs | When |
|-----|------|------|
| `agentic-implement`, `agentic-odd-deliver` (and test-agent in its Scoped verification mode) | The lint plus the tests that are new or changed in the unit, never the full suite. `Tests:` reports `scoped command:` with its counts and `lint:` with its exit status. | After each step (SDD), at Green, after review fixes and at Close (ODD), and at Completion |
| `agentic-backlog` quality gate, step 2.4 | Build, lint and the full suite, once per gate run | Before any push or PR, and again after each fix pass |
| `quality-gate-agent` | Nothing: it reads the diff and the tests | Gate step 3 |
| `implement`, `odd-deliver` (interactive) | The full suite, as before | During delivery |
| You, when you run an agentic delivery skill outside the loop | The full suite | Before you commit |

A plan or card item that asks for the full suite is reported as `deferred to gate` by the agentic delivery skills.

### Requirements

- **Advisor configured** for advisor-reviewed decisions: run `/advisor <model>`, set `advisorModel` in settings, or start with `claude --advisor <model>`. Subagents inherit the configured advisor.
- The advisor is a server-side tool of the Anthropic API. Through an LLM gateway (`ANTHROPIC_BASE_URL`) it works only if the gateway forwards it; otherwise every decision is `self-decided`.

### Example

```bash
# Headless: check the brief, then spec + plan + implement it without a human in the loop
claude -p --advisor opus "Use the claude-sdd-tools:agentic-spec-input-check skill on ./product-brief.md. \
If it recommends run-agentic-spec, use claude-sdd-tools:agentic-spec with ./product-brief.md --then implement."

# Headless: map a goal and deliver the walking skeleton (O-01)
claude -p --advisor opus "Use the claude-sdd-tools:agentic-odd-map skill with ./product-brief.md --then deliver-next."

# Headless: deliver every remaining eligible outcome of an existing map
claude -p --advisor opus "Use the claude-sdd-tools:agentic-odd-deliver skill with ./odd/per-tenant-rate-limiting/map.md --all."
```

---

## Use Cases

The plugin can be driven at four levels of autonomy. Pick the lowest one that fits: every level keeps the same quality gates, and higher levels only remove the human from more decisions.

| Level | Who decides | Commits | Typical use |
|-------|-------------|---------|-------------|
| [1. Manual (interactive)](#1-manual-interactive) | You, one question at a time | You | New or ambiguous work, design you want to own |
| [2. Agentic (unattended skill)](#2-agentic-unattended-skills) | The skill + the advisor | You | Well-understood work, overnight runs, headless sessions |
| [3. Orchestrated by your agents or skills](#3-orchestration-from-your-own-agents-or-skills) | Your orchestrator + the advisor | Your orchestrator | Custom pipelines, CI jobs, workflows |
| [4. Automatic with `/loop` or `/goal`](#4-automatic-orchestration-with-loop-or-goal) | `agentic-backlog` + triage + quality gate | `agentic-backlog` (branch + PR) | Draining a backlog unattended |

> **Skill names.** Plugin skills are namespaced: in the `/` menu they appear as `/claude-sdd-tools:<skill>` (for example `/claude-sdd-tools:agentic-backlog`). The examples below use the short form where it is unambiguous in your setup; use the namespaced form if it is not. The interactive skills (`spec`, `spec-input-check`, `implement`, `odd-map`, `odd-deliver`) can only be started by you, never by an agent, `/loop` or `/goal`.

### 1. Manual (interactive)

#### SDD — one closed contract, specified whole

```
# 1. (Optional) Validate your input document
/spec-input-check ./product-brief.md

# 2. Run the specification process
/spec Build a rate limiter for our public API with per-tenant limits
# ... Phase 1 (problem) and Phase 2 (decisions): one question at a time, you decide ...
# ... Phase 3 writes the spec; Phase 4: choose "Implementation Plan" → plan-agent writes it ...
# ... spec offers to execute → you say yes ...

# 3. Implementation runs:
#    - Each step: implement-agent → test-agent
#    - After all steps: review-agent → fixes → docs-agent → delivery checklist
#    - You commit when ready

# Or execute an existing plan at any point (optionally only some phases):
/implement ./specs/per-tenant-rate-limiter/plan
```

#### ODD — iterate in small, fully closed outcomes

```
# 1. Frame the goal and slice it into outcomes
/odd-map Per-tenant rate limiting for the public API
# ... framing, runway and slicing questions ...
# ... map written to ./odd/per-tenant-rate-limiting/map.md; O-01 is the walking skeleton ...

# 2. Deliver one outcome at a time
/odd-deliver ./odd/per-tenant-rate-limiting/map.md
#    - Card (outcome-agent) → you approve it (Gate 1)
#    - Acceptance tests written and seen failing (red)
#    - Steps implemented → everything green → scoped review → docs
#    - Delivery Record + map updated → you approve backlog changes (Gate 2)
#    - Commit the outcome (one commit per outcome — a commit message is suggested)

# 3. Repeat; pick a specific outcome, or refine the map when learnings change the plan
/odd-deliver ./odd/per-tenant-rate-limiting/map.md O-03
/odd-map ./odd/per-tenant-rate-limiting/map.md          # refine mode
```

#### Not sure which one?

Ask Claude to route it before you start — `triage-agent` is read-only and only returns a verdict:

```
Use the triage-agent agent on this item: "Add CSV export of invoices to the billing page".
```

It answers `SDD`, `ODD`, `SPLIT` (with child items) or `NEEDS_INPUT` (with the questions to answer first), with its reasons. Then run the matching interactive skill.

### 2. Agentic (unattended skills)

The agentic skills run the same processes without asking you anything; decisions go through the [advisor](#requirements) and are recorded with their source. They **never commit** — you review the working tree and commit. Run them from an interactive session (`/claude-sdd-tools:agentic-spec ...`) or headless with `claude -p`.

#### SDD

```bash
# Check the brief, then spec + plan + implement it
claude -p --advisor opus "Use the claude-sdd-tools:agentic-spec-input-check skill on ./product-brief.md. \
If it recommends run-agentic-spec, use claude-sdd-tools:agentic-spec with ./product-brief.md --then implement."

# Spec only (review it before planning), then plan + implement later
/claude-sdd-tools:agentic-spec ./product-brief.md --then none
/claude-sdd-tools:agentic-spec ./product-brief.md --out ./specs/rate-limiter --then plan
/claude-sdd-tools:agentic-implement ./specs/rate-limiter/plan --phases 1,2
```

Look at the `## Agentic Spec Result` / `## Agentic Implement Result` blocks: `COMPLETE_WITH_ASSUMPTIONS` lists the *Open Questions for the Requester*, and `self-decided` decisions are the ones to review first.

#### ODD

```bash
# Map a goal and deliver the walking skeleton (O-01)
claude -p --advisor opus "Use the claude-sdd-tools:agentic-odd-map skill with ./product-brief.md --then deliver-next."

# Map only, review the backlog, then deliver outcome by outcome
/claude-sdd-tools:agentic-odd-map ./product-brief.md --then none
/claude-sdd-tools:agentic-odd-deliver ./odd/per-tenant-rate-limiting/map.md --next
/claude-sdd-tools:agentic-odd-deliver ./odd/per-tenant-rate-limiting/map.md O-04

# Deliver every remaining eligible outcome (each fully closed; stops at the first BLOCKED/PARTIAL)
claude -p --advisor opus "Use the claude-sdd-tools:agentic-odd-deliver skill with ./odd/per-tenant-rate-limiting/map.md --all."

# Refine the map after learnings (e.g. when a Result reports "Map refine recommended")
/claude-sdd-tools:agentic-odd-map ./odd/per-tenant-rate-limiting/map.md --then none
```

A good rhythm for ODD without the backlog loop: run `--next`, read the `## Agentic ODD Deliver Result` (and its `Suggested commit message`), commit, repeat.

#### Unattended permissions

Unattended runs need tool calls to proceed without prompts. Use auto mode in an interactive session, or for `claude -p` pass an explicit allowlist (`--allowedTools`) or a permission mode (`--permission-mode`). Prefer an allowlist scoped to your build/test tools and `git`/`gh` over broad bypass modes.

### 3. Orchestration from your own agents or skills

Every agentic skill ends with a machine-readable Result block, and every agent ends with a fixed result block (`## Triage Result`, `## Outcome Agent Result`, `## Quality Gate Result`). That makes them building blocks for your own orchestrator — a custom skill, a subagent, a Claude Code workflow, or a CI job running `claude -p`.

**Route, then deliver** — what `agentic-backlog` does, in your own skill:

```markdown
1. Launch the `claude-sdd-tools:triage-agent` agent with the work item. Parse `## Triage Result`.
2. SDD → invoke the `claude-sdd-tools:agentic-spec` skill with `--then plan`, then
   `claude-sdd-tools:agentic-implement` with the plan folder from its Result.
   ODD → invoke `claude-sdd-tools:agentic-odd-map` with `--then none`, then
   `claude-sdd-tools:agentic-odd-deliver <map> --next`.
3. Fail the run if the delivery Result is BLOCKED or PARTIAL, has open review findings,
   or its tests/acceptance are not green.
```

Invoke the delivery skills from a thread that can launch agents (the Skill tool in your own session, not inside a subagent); otherwise they perform their roles inline and report `Execution: inline`.

**Independent verification of any branch** — `quality-gate-agent` is read-only and does not trust the author's conclusions:

```
Run the build and the full test suite, commit the work locally, then use the quality-gate-agent agent with base main, head feature/invoices-export,
the spec at ./specs/invoices-export/spec.md and the plan folder ./specs/invoices-export/plan.
```

It traces every criterion to a test that exercises it, audits test quality (failure paths, no tautologies, mocks only at external boundaries), checks the [defensive baseline](#defensive-programming-baseline) and contract fidelity, and returns `PASS`/`FAIL` per check with file:line evidence. Feed the FAIL items to `implement-agent` / `test-agent` and re-run it.

**CI / cron, one tick at a time** — run the backlog loop's tick from a scheduler instead of a session (each run does at most one unit and exits):

```bash
claude -p --advisor opus --allowedTools "<your allowlist>" "/claude-sdd-tools:agentic-backlog --source github:agent-ready"
```

### 4. Automatic orchestration with `/loop` or `/goal`

`agentic-backlog` consumes a backlog end to end: it triages each item, runs SDD or ODD, applies the quality gate, and opens one PR per unit (see [Backlog Loop](#backlog-loop) for the full algorithm and the git policy). Each invocation is one **tick** that does at most one unit of work, so something has to keep invoking it — Claude Code's [`/loop`](https://code.claude.com/docs/en/scheduled-tasks) or [`/goal`](https://code.claude.com/docs/en/goal).

#### `/loop` — long-running, paced by the skill (recommended for backlogs)

```
# 1. Write backlog.md at the repo root (see templates/backlog.md)

# 2. Start the loop with no interval: the skill paces itself
/loop /claude-sdd-tools:agentic-backlog
#    Each tick: one unit → triage → SDD or ODD delivery → quality gate → branch + PR
#    After a unit it wakes up again in 1–2 minutes; while only PRs are waiting it sleeps ≥ 20 minutes
#    You review and merge PRs; the next tick detects the merge and advances the item
#    (an ODD item's next outcome starts only after its previous outcome's PR is merged)
#    It stops by itself when nothing is left, after --max-blocked consecutive blocked units,
#    or on a failed precondition (e.g. dirty working tree). Press Esc to stop it yourself.

# GitHub Issues as the backlog, merge automatically when CI is green, stop after 2 blocked in a row
/loop /claude-sdd-tools:agentic-backlog --source github:agent-ready --auto-merge --max-blocked 2
```

Use the dynamic form (no interval). A fixed interval (`/loop 30m ...`) also works but wastes ticks while PRs wait and cannot be stopped with `Esc`.

#### `/goal` — run until a condition is met

`/goal` keeps starting turns until a small evaluator model judges the condition met (or impossible). It suits a bounded run that should end on a clear, visible result. Under `/goal`, `agentic-backlog` runs one tick per turn and prints its Result every turn, so the condition can read its `Status`:

```
# Drain the ready items in one sitting; end when only PRs awaiting review remain
/goal Run /claude-sdd-tools:agentic-backlog once per turn until a tick's "Agentic Backlog Tick Result" shows Status IDLE, STOPPED or ERROR, or stop after 30 turns

# Deliver the rest of an ODD map outcome by outcome (you commit afterwards)
/goal Run /claude-sdd-tools:agentic-odd-deliver ./odd/per-tenant-rate-limiting/map.md --next once per turn until its Result shows "Outcomes remaining: none" or Status BLOCKED or PARTIAL, or stop after 15 turns

# Fix a branch until the independent quality gate passes
/goal Use the quality-gate-agent agent on base main and head HEAD with the spec at ./specs/invoices-export/spec.md; fix every FAIL with implement-agent or test-agent and commit the fixes locally; repeat until the Quality Gate Result shows "Overall: PASS", or stop after 6 turns

# Headless: same as the first example, to completion in one invocation
claude -p --advisor opus "/goal Run /claude-sdd-tools:agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns"
```

Write conditions the evaluator can check from the conversation alone — it does not run commands or read files, so name a field of a Result block the skill prints. Always include a turn bound. `/goal` (no arguments) shows progress; `/goal clear` stops it.

#### `/loop` or `/goal`?

| | `/loop /claude-sdd-tools:agentic-backlog` | `/goal ...agentic-backlog...` |
|---|---|---|
| Ends when | The skill stops it (backlog empty, circuit breaker, precondition) or you press `Esc` | The condition is judged met/impossible, the turn bound is hit, or `/goal clear` |
| Waiting on CI / human merges | Sleeps (4.5–20 min) and resumes on its own — fits `--auto-merge` | Each turn waits in-turn for CI (≤ 9 min by default), then continues; bound the run with a turn limit |
| Best for | Continuous, long-running backlog consumption across many PRs | A bounded batch: "process what is ready now", "finish this map", "make this branch pass" |
| Headless (`claude -p`) | Self-paced loops are waited for until they end | Runs to completion in one invocation |

#### Checking status

At any time — while a loop runs, between `/goal` runs, or after manual work — ask for the project's status:

```
/claude-sdd-tools:workflow-status                       # whole project
/claude-sdd-tools:workflow-status --item BL-004         # one backlog item in full detail
/claude-sdd-tools:workflow-status --source github:agent-ready --out status.md
```

It is read-only and tells you first what needs you: blocked items (with the exact unblock action), needs-input questions, PRs waiting for review or with red CI, open questions in maps and specs, and inconsistencies between state, branches and PRs. Orchestrators can parse its `## Workflow Status Result` block, e.g. a `/goal` condition or a daily `claude -p` digest. See [workflow-status](#workflow-status).

#### Unblocking and resuming

Blocked and needs-input items never restart from scratch. For the file source, edit the item's entry in `.agentic-backlog/state.json` (set `status: "ready"`, optionally add `"guidance"`); from the PR, add the `agent:unblocked` label to its draft PR or comment `/unblock <guidance>`; for GitHub, comment your guidance and set the `agent:unblocked` label. The next tick resumes the item on its existing branch. See [Unblocking and resuming items](#unblocking-and-resuming-items).

---

## Workflow Status

### workflow-status

**What it does:** Builds a read-only status dashboard of the project in the current directory, across every workflow of this plugin: backlog loop items (file or GitHub source), ODD outcome maps and their cards, SDD specs and plans, `agent/*` branches, and their PRs and CI.

**On gitlab.com:** when the host of `origin` is `gitlab.com`, merge requests and pipelines are read through the forge helper (`python3` ≥ 3.8 and `glab` with a working login), and `gh` is never run; see [`references/workflow-status-gitlab.md`](references/workflow-status-gitlab.md). The list covers only merge requests opened by the current login, plus those an item's state names. The review decision is always "not checked". A merge request or pipeline that cannot be read is reported as "not checked" and the result is `PARTIAL`. The `github:<label>` source is not checked there.

**When to use it:** Whenever you need to know where things stand — while `agentic-backlog` runs, before unblocking items, at the start of the day, or from an orchestrator that decides what to run next. It can be invoked by you or by agents.

**Invocation:**

```
/workflow-status
/workflow-status --item BL-004
/workflow-status --source github:agent-ready --out status.md
```

| Argument | Default | Meaning |
|----------|---------|---------|
| `--source file:<path>` \| `github:<label>` | `file:backlog.md` if it exists | Backlog source, same format as `agentic-backlog` |
| `--item <id>` | all items | Full detail of one backlog item (state, triage, report, branch, PR, CI, artifacts) |
| `--out <file>` | none | Also write the report to a file (the only write it ever does) |

**Report sections:** Summary · **Needs human attention** (blocked items with the exact unblock action, needs-input questions, PRs awaiting review or with red CI, Open Questions for the Requester, `self-decided` decisions to review, a `plugin version mismatch` line when the project's `.claude/settings.json` pins this plugin's own GitHub repository to a release tag other than the running version, inconsistencies) · Backlog table · ODD maps (delivered/in-progress/pending, next eligible outcome, refine pending) · SDD specs · Recommended next actions · Recent activity (the last 10 events of the loop's event log) · Handoff summary (one line per item that is not `done`, the pending human decisions, and the recommended `/goal` condition, for a new session or an owner on a phone) · Usage (the loop's usage summary, copied as written, with its first-pass yield, fix passes per unit and gate causes, or `Usage: no data`). For the file source with no `state.json`, item state is read from the PR state blocks of the loop's own PRs.

**Merge queue:** when the project config has `merge_queue` and the PR list was read, the report has these lines under the Backlog table:

- `Merge queue: <head #<n> (ready) | head #<n> (not ready) | no head>; waiting: <#<n>, … | none>; on hold: <#<n>, … | none>`. It is also added to the Result block, right before `Plugin version`. A PR belongs to the queue through the `pr` of its item, whoever opened it; the labels are described in [Merge queue](#merge-queue-optional).
- `Merge queue records: <n> units — predicted as touched <n>, different <n>, unknown <n>; <n> behind — clean <n>, conflicted <n>, undetermined <n>`, counted from the [record lines](#merge-queue-optional) of the item reports. A unit counts once, by its last `keys:` line.

Limits: the records line is for the file source only; its unit counts need at least one key in `conflict_keys`, because no `keys` line is written without one. The queue line knows only the PRs of the PR list, which has at most 100 entries.

On gitlab.com both lines and the Result line appear too. With `merge_queue` set, `workflow-status` reads the open merge requests of every author with their labels through the forge helper, so the queue line has no limit of 100 entries. If that read fails, the report has `Merge queue not checked: <the helper's line>` under Needs human attention and in the Result `Error`, none of the merge queue lines, and the result is `PARTIAL`.

**Inconsistency checks:** state vs PR (e.g. `in-review` but merged), orphan `agent/*` branches, outcomes `in-progress` with nobody working on them or `delivered` without a Delivery Record, dependencies on dropped outcomes, maps with no eligible outcome, circuit breaker close to tripping, dirty tree or default branch behind its remote (the loop's preconditions would fail), more than one `agent:*` label on an issue, and an item whose latest status-carrying event in the event log disagrees with its state (file source).

**Open needs-human events:** workflow-status lists the open `needs-human` events of the items in review as `needs-human event open: <item> — <reason> — <summary> (<ts>)` under Needs human attention. An event is open until a later status-carrying event of its item leaves review (see [`references/event-log.md`](references/event-log.md)). One open event is left out, and not counted: the merge queue's `PR ready to merge` event, when the PR list shows that its PR is not open or has no `queue:ready` label. It stays listed while the PR is open and has the label, and also when the PR is not in the list or the list could not be read. On gitlab.com the event is left out when the merge request's own read shows that it is not open, or when the read of the open merge requests lists it without `queue:ready`; otherwise it stays listed, also after that read fails.

**Responsibilities:**

- Strictly read-only: never changes state, artifacts, branches, labels, issues or PRs, never fixes an inconsistency, never runs delivery skills. Uses only read-only `git`/`gh` commands (on gitlab.com, read operations of the forge helper in place of `gh`) and never fetches.
- Every claim cites its source; values it cannot read directly are labeled. Outside the loop, SDD implementation progress is not persisted on disk, so it is reported as *loop*, *git* (a PR or branch references the spec) or *inferred* (share of the plan's files present) — never as "done" by inference.
- On GitHub, without an authenticated `gh`, PR and CI fields are marked "not checked" and the result is `PARTIAL`.
- Ends with a `## Workflow Status Result` block for orchestrators; its last field, `Plugin version`, is the version of the skill text that ran.

---

## Testing the Plugin

The plugin is tested like any other project: with a deterministic lint and an eval suite run against real Claude sessions.

- **Lint:** `python3 -I scripts/lint_plugin.py`. It checks frontmatter, agent `tools` and `omitClaudeMd`, `${CLAUDE_PLUGIN_ROOT}` paths, anchors and relative links (including the anchor of a relative link to a `.md` file), the Result-block contract of agentic skills, the inline-roles contract of the delivery skills and the loop (the loop's `Execution` field default is in `references/backlog-quality-gate.md`), and the docs contract-sweep contract (the four delivery skills pass docs-agent the governing artifact, request the sweep and handle `code-side` rows), and the scoped-verification contract (both agentic delivery skills carry the scoped-verification sentence, the `scoped command:` / `lint:` `Tests:` line and `deferred to gate`, and never `full suite command`; test-agent has the Scoped verification mode; `references/backlog-quality-gate.md` says the gate's run is the unit's only full-suite run and fails on a non-zero `lint:` exit; this README has the Who runs what section), and the event-log contract (the helper's `schema`, `references/event-log.md` and the agentic-backlog skill's status and stage lists agree; every `event:` marker names a known type and every type has one in the `## Emission points` section of `references/backlog-event-emission.md`; the helper's validation is self-tested on every run), and the test-summary contract (`test_summary` is documented in the agentic-backlog skill, the config template and this README; the skill says that the command check skips it; the helper's rules are self-tested on every run), and the plugin-version contract (both Result blocks end with a `Plugin version` line equal to `plugin.json`; a `plugin-version*.md` eval grader encodes it; the mismatch message is in workflow-status; this README has the Cloud sessions section and the field), and the gate-output contract (`references/backlog-quality-gate.md` has the command detection rule for an auto-detected chain and the fix-pass handoff anchors, one of them in `references/backlog-failure-handling.md`; the retired handoff wording is in no file of the loop skill; the gate-summary helper's rules are self-tested on every run), and the PR-servicing contract (Step 1 in `references/backlog-pr-servicing.md` has the conflicts bullet between the Already-merged and the CI green + `--auto-merge` bullets, with the trial-merge command, the three-part conflict rule, the undetermined rule, and the merge-in, gate steps 1–3 and push on the bullet line), and the remote-mode contract (`remote.mode` is documented in the agentic-backlog skill, the config template and this README; the template has the commented `remote:` / `mode: rest` example; the skill has the Project config row; `references/backlog-rest-fallbacks.md` has the REST-mode rule as the next paragraph after the Remote operations intro, with its precedence, substitutions and invalid-value warning), and the endpoint-keys contract (`remote.mark_ready` and `remote.mark_draft` are documented in the agentic-backlog skill, the config template and this README; the template has the commented `mark_ready:` / `mark_draft:` example; the skill has the Project config row right after the `remote.mode` row; `references/backlog-rest-fallbacks.md` has the ready/draft endpoint paragraph right after the REST-mode rule (the intro → rule → endpoint order is pinned there), with its validation rules, invalid-key warnings, precedence and both modes), and the backlog-archive contract (the agentic-backlog skill still says "The loop never writes this file" and "Never write the human-authored backlog file" and never names `backlog-archive`; the backlog-archive skill exists and states that it is human-run only, that the loop never runs it, that it is read-only on `.agentic-backlog/state.json`, file source only, and never infers done from PRs), and the artifact-notes contract (quality-gate-agent has the `## Artifact notes` section, its FAIL sentences and the `Artifact notes` Result item between the claims table and the fix list; contract-sweep names the exception; gate step 3 in `references/backlog-quality-gate.md` copies each note under **Needs human attention** and the agentic-backlog skill's PR body bullet names them; this README states the rule; the check is self-tested on every run), and the cheap-gate contract (`commands.preflight` and `commands.reuse_suite` are documented in the agentic-backlog skill, the config template and this README; the gate script's `REPORT_LINES` holds the seven fixed report lines; the skill and `references/backlog-quality-gate.md` carry one rule anchor each), and the loop-state contract (the File source section of the agentic-backlog skill and the GitHub source section of `references/backlog-github-source.md` both name the state block marker and `agent:unblocked`; the skill carries the `/unblock` form, the trust rule, the loop-PR filter, the PR-state-block rows of Remote operations and a state block example with the full key set; workflow-status has the handoff summary and the recommended `/goal` condition, which this README also carries), and the backlog-scan contract (the File source section of the agentic-backlog skill has the Header scan and Invalid item rule lines, and its Step 3 has the header-scan selection line; the header scan is best-effort, so its `backlog-header-scan` eval case is tagged `manual`, not `smoke`), and the on-demand contract (every moved section of the agentic-backlog skill keeps its stub heading and trigger sentence, its reference file exists, and this README's [Loop skill layout](#loop-skill-layout) table has exactly the registry's rows; self-tested on every run), and the core-ceiling contract (`skills/agentic-backlog/SKILL.md` stays at or below `CORE_CEILING_BYTES`, a ratchet that only goes down; self-tested on every run), and the hook contract (check 18: `hooks/hooks.json` covers Bash, Write and Edit with an exact-name alternation; the handler resolves to `scripts/loop_guard.py`; the loop skill names the hook and the home-directory and `scripts/__pycache__` rules in its Forbidden section; check 18 pins the rule-2 fixtures (`B-home-path-argv` and `B-home-path-diff` are blocked, the four `A-home-path-*` are allowed) and the wired-invocation gate (the Wired Runner must print `wired: ok` from a temp scratch) and the rule-1 fixtures and history edge gate (`history: ok`), the twenty-six merge fixtures and the harness's `--merge-mutant: ok` line, and the rule-3 fixtures (`B-pycache-staged`, `A-pycache-clean`, `A-pycache-near`), coupling and edge gate (the pycache edge runner must print `pycache-core: ok` from a temp scratch), and the rule-4 fixtures (`B-files-backlog`, `B-files-config`, `A-files-other`, `A-files-no-stage`, `B-files-worktree-backlog`, `B-files-worktree-config`, `A-files-worktree-other`), the `files` word on the skill's hook line, every rule name in `### Hook`, and the files edge gate (`files: ok`); the README documents the `### Hook` disable path; the self-test harness runs a semantic gate from a temp dir, so a vacuous harness fails lint), and the affected-cases contract (every `evals/*/covers.txt` has valid entries that exist and covers each plugin file its case names; `commands.affected_cases` is documented in the agentic-backlog skill, the config template and this README; the gate script's `REPORT_LINES` holds its affected-cases lines and `references/backlog-quality-gate.md` the subset notes; the helper and the check are self-tested on every run), and the forge contract (check 20: the self-test of the forge helper `scripts/agentic_forge.py` passes with at least one case per group `detect`, `login`, `create`, `body`, `branch`, `state`, `loop`, `ci`, `log`, `rerun` and `merge`; tick-start step 1 of the agentic-backlog skill routes to its Provider section; `references/backlog-gitlab.md` names every operation that the helper's `commands` prints; neither that file nor the helper names `glab mr` or `glab ci`; the check is self-tested on every run), and the merge-queue template contract (the config template has, each as a whole line, the commented example of `merge_queue` and `conflict_keys` and the `Reserved for later versions` line without `conflict_keys` and `max_parallel`, and no such line names either; self-tested on every run), and the parallel contract (check 22: the self-test of `scripts/agentic_parallel.py` passes from a temporary directory with its named cases; the `max_parallel` row of the agentic-backlog skill is pinned whole, right after the `merge_queue` row, and is the only place there that names `references/backlog-parallel.md`; that reference carries its pinned selection, launch, waiting, recovery and post-delivery rules and report lines; no `Reserved` line of the skill, the config template or this README names `max_parallel`; the template has the commented example; this README has the Parallel delivery section with its limits; workflow-status accepts several `inflight` entries; the helper imports exactly its pinned standard-library modules and parses as Python 3.8; self-tested on every run), and the gate-script contract (check 26: `references/backlog-quality-gate.md` is at most 14497 bytes and keeps its pinned loop rules (repeated `on_update`, second merge conflict, `suite_head`, `on_update` not a failure, exit 3 and retry, the handoff with an empty `decided_by`); `scripts/agentic_gate.py` imports exactly its pinned standard-library modules, parses as Python 3.8, its self-test passes with every named case, and it accepts this repository's config, the config template and each commented example; self-tested on every run), and the plan-contracts contract (plan-agent and outcome-agent each carry one pinned phrase per plan-writing rule, the `check` command of `scripts/agentic_plan_limits.py` and its two report lines; the helper imports only its pinned standard-library modules, parses as Python 3.8 and its self-test passes with every named case; no existing plan or card is read; self-tested on every run), and the review-level contract (`check_review_level_contract`: `scripts/agentic_review_level.py` imports exactly its pinned standard-library modules, parses as Python 3.8 and its self-test passes with every named case; the pinned texts of the review agents, the inline-roles review row, the loop's `review` row and its reference, the three delivery skills, the config template and this README's three `review.*` rows are present; self-tested on every run), and the test-map contract (`check_test_map_contract`: `agents/plan-agent.md`, `agents/test-agent.md`, both implement skills and this README carry one pinned phrase per Test Map rule, no retired sentence is back and `agents/quality-gate-agent.md` never names the Test Map; self-tested on every run).
- **Evals:** `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold`. Cases live in [`evals/`](evals/) and use the [plugin eval format](https://code.claude.com/docs/en/plugin-evals). A case can build a fixture repository with a scaffold script and grade the result deterministically (regex, tool used). Smoke cases cost a few tens of cents each. A smoke case declares the plugin files it covers in a `covers.txt` in its folder.

The repository runs its own backlog loop: [`agentic-backlog.yaml`](agentic-backlog.yaml) makes the lint and the smoke evals the gate, and [`backlog.md`](backlog.md) holds the next patch's items. Contributor notes are in [`CLAUDE.md`](CLAUDE.md).

### Benchmark

[`bench/`](bench/bench.py) is a hand-run harness that delivers one task or reviews one diff with one arm (CLI arguments, an optional plugin ref, an optional entry prompt and where the arm leaves its code), one or more times within a maximum spend, and reports the results. It needs `git` and POSIX process groups, and `node` for the three JavaScript tasks (`pilot-ledger`, `pilot-fraction`, `pilot-schedule`). A run is never part of the gate; lint only runs the offline self-test, which uses a stub CLI.

```bash
python3 -I bench/bench.py estimate --usage <file> [--price <model>=<input>,<output>,<cache read>,<cache write>]... [--plain-run <usd>]   # free: what one run is likely to cost
python3 -I bench/bench.py run --arm <id> (--task <id> | --diff <id>) --max-spend <usd> [--runs <n>] [--run-limit <usd>] [--plugin-ref <ref>] [--keep-run-folder] [--diffs-dir <dir>]   # one result file per run in bench/results/
python3 -I bench/bench.py report --out <file>   # report from the result files
python3 -I bench/bench.py history --plugin-version <x.y.z> [--plugin-commit <40 hex>] [--results-dir <dir>] [--history <file>]   # free: add one row to the benchmark history
python3 -I bench/bench.py check [--tasks-dir <dir>]   # free: test the hidden tests of each task, no session
python3 -I -B bench/selftest.py [--jobs <n>]   # offline self-test
```

- **A real run spends money:** three arms (`bench/arms/`) and ten tasks (`bench/tasks/`) are shipped, so `run` with the default folders starts a real session, bounded by `--max-spend` (see **Budget**) and with unattended Bash and no sandbox. `run` without `--max-spend` refuses with exit 2 and names `estimate`. The first real runs were a probe on one task (`pilot-spans`) with the `plain` and `current` arms; both finished and passed the hidden tests.
- **A review run (`--diff`):** one of `--task` and `--diff` is required, not both. `--diff <id>` makes one arm review a finished diff of `--diffs-dir` (default `bench/diffs`). The session starts on branch `review` of a workspace whose `main` holds the diff's `base/` and whose branch holds `after/` overlaid, with `origin/main` and `origin/HEAD` at the `main` commit. The run folder has no path ending in `diff.json` or starting with `workspace/base/` or `workspace/after/`. The prompt is the diff's `prompt.md` for an arm without `review_entry`, and the arm's `review_entry`, a blank line and the prompt for one with it. A review run is budgeted and charged like a delivery, so a real one also spends money.
- **Self-test:** `python3 -I -B bench/selftest.py` runs the cases side by side, at most four at a time (`--jobs <n>`, 1 to 4, default the smaller of four and the CPUs). The lines are the same as one after another, in the same order, and a failing or hanging case is reported by name. SIGTERM, SIGHUP or Ctrl-C stops the cases and removes the run's temporary folder; `--jobs 1` or `--only <case>` runs the cases in one process.
- **`estimate`:** calls no CLI and writes no file. It estimates one workflow run from the usage log passed with `--usage` ([format](references/usage-log.md)): the figures come from past units of the repository that wrote that log, not from the benchmark tasks. For each of `spec`, `implement`, `fix-pass`, `gate-build`, `gate-qga` and `coordinator` it prints the number of units with and without data, and the median and range of their tokens and US$; then the sums of the medians, minimums and maximums. A unit is one item in one tick, and only `SDD` stage lines and the `coordinator` lines of their ticks count.
- **`estimate` prices:** none is in the code, so you supply them: repeat `--price`, once per model, with four amounts in US$ per million tokens. A US$ figure that needs a missing price shows as `no price`, and the models without one are listed. A plain run has no history: its line is `--plain-run` (an amount above 0, given and not measured) or `no data`.
- **`estimate` limits:** it can miss stages. A stage without data shows `no data`, is left out of the sums and is named under `Stages without data`, and each sum says how many of the 6 stages it covers. It does not total several runs. It exits 2 for a log that is missing, is not a regular file or has no usable line, and for an invalid option.
- **Shipped tasks:** ten tasks: 4 small (`pilot-spans`, `pilot-caesar`, `pilot-fraction`, `pilot-roman`), 4 medium (`pilot-ledger`, `pilot-morse`, `pilot-parking`, `pilot-schedule`) and 2 contract or security (`pilot-holds`, `pilot-token`); 7 Python (`python3 -B -m unittest`) and 3 JavaScript (`node --test`). A task id is its folder name. The three JavaScript tasks need `node`: without it on `PATH`, `run` exits 2 before the CLI starts.
- **Shipped diffs:** `bench/diffs/` holds five diffs over one Python base (`store.py`, an inventory module, and `test_store.py`): `seeded-review` with six defects, one per review-agent pass; `weakened-total` and `weakened-render`, each replacing one assertion of a test with `pass` (`pass` `gate`); and `clean-refactor` and `clean-rename`, clean diffs with no defect. A diff id is its folder name, and a diff's `diff.json` manifest names each defect with a file, a line range and the review pass that should catch it (1 to 6, or `gate`); every manifest line lies on a changed line of `after/`.
- **Invalid diffs:** `load_diff` refuses a diff before any session starts (exit 2): an unknown id, a `diff.json` over 1048576 bytes or with invalid lines, more than 50 manifest lines, a manifest line off the changed lines or past the lines of its file, a prompt outside 1 to 65536 bytes, a file of `base/` or `after/` over 1048576 bytes, a manifest-named file of `after/` or its `base/` counterpart when present over 4096 lines, a symbolic link in either tree, an entry named `.git`, a file named `.gitattributes` or `.gitmodules`, a path or file that names the diff id or a line id, or an `after/` that does not differ from `base/`. `run` exits 2 before the CLI starts, and no result file is written.
- **`check`:** calls no CLI and runs the tests on temporary copies. `--tasks-dir` defaults to `bench/tasks/`. It prints one line per task, in id order: `<id>: ok` (every hidden test fails on the start state and passes on the reference solution), `<id>: skipped (node not found)` (a `node` task without `node`; only the rules that need no test run were applied) or `<id>: FAILED <reason>`. It exits 0 when no task failed, 1 when one did and 2 when the folder cannot be read or has no task.
- **`history`:** calls no model and no CLI. It adds one row to `--history` (default `bench/history.md`, created when missing) from the counted results (see **Which runs count**) of `--plugin-version` that have a plugin commit, from any arm. Its columns are `Date` (UTC date of the latest start), `Plugin`, `Commit`, `Models`, `Tasks run` (delivery runs, so a task run three times counts 3), `Accepted`, `In review`, `Hidden tests`, `Cost per accepted (US$)`, `Median wall (s)`, `Fix passes` and `Seeded caught` (from the review runs); a cell without a figure shows `no data`. When the counted results of the version have more than one commit, the command refuses and names them; `--plugin-commit` picks one. A commit that already has a row is refused too.
- **Release step (the standard measurement):** after tagging a release, run these three tasks once each, from a clean `main`, then `history --plugin-version <x.y.z>`, then commit [`bench/history.md`](bench/history.md). The three commands cost about US$5 (`1.10.0`: US$4.94) and can spend at most US$12.50.

  ```bash
  python3 -I bench/bench.py run --arm variant --plugin-ref v<x.y.z> --task pilot-spans --max-spend 3
  python3 -I bench/bench.py run --arm variant --plugin-ref v<x.y.z> --task pilot-holds --max-spend 4.5
  python3 -I bench/bench.py run --arm variant --plugin-ref v<x.y.z> --task pilot-ledger --max-spend 5
  ```

  Keep the tasks, the arm, the number of runs and the limits the same, so rows stay comparable; a change to any of them starts a new series, which the row itself does not show.
- **Reading the history:** compare a row with the row before it. First quality: fewer `Accepted`, `In review` or `Hidden tests` is worse, whatever the cost. Then `Cost per accepted (US$)` and `Median wall (s)`: with one run per task the run-to-run noise is not measured, so treat a difference under 20% as no change. To settle a smaller one, add `--runs 3` for both versions (about three times the cost). Check `Models` too: a new model changes the figures without a plugin change.
- **Unattended Bash, no sandbox:** every shipped arm runs with `--permission-mode dontAsk` and an allow list (`Agent,Bash,Edit,Glob,Grep,Read,Skill,Write`) that includes `Bash` as a whole, so the session can run any shell command without asking and without a sandbox.
- **Shipped arms:** all three use the model `claude-sonnet-5-6`, the permissions above, `--setting-sources project` and `--strict-mcp-config`.

  | Arm | `entry` | `review_entry` | `plugin_ref` | `deliverable` |
  |-----|---------|----------------|------------|---------------|
  | `plain` | `null` | `null` | `null` | `workspace` |
  | `current` | `/claude-sdd-tools:agentic-backlog` | text (see **`review_entry`**) | `main` | `state-branch` |
  | `variant` | `/claude-sdd-tools:agentic-backlog` | text (see **`review_entry`**) | `--plugin-ref` | `state-branch` |

- **`--plugin-ref <ref>`:** required for `variant`, refused for `plain` and `current`. The ref must exist in the plugin repository and cannot start with `-`.
- **Your settings are left out:** because of `--setting-sources project`, user settings do not apply. A login or endpoint configured there has to come from the environment.
- **Arm key `entry` (required):** for a delivery run (`--task`), with `null`, the session gets the task's `prompt.md`. With a text (it cannot start with `-`), the session gets that text, and the prompt becomes the one item (`BENCH-1`) of a `backlog.md` committed in the workspace, so the task's `start/` must not have one. For every arm, no line of `prompt.md` may start with `## `, `id:` or `status:`, or be a `depends_on:` or `depends-on:` key.
- **Arm key `review_entry` (required):** how the arm reviews a diff: `null`, or a non-empty string that does not start with `-`. With `null` (the `plain` arm), a review run gets the diff's `prompt.md` alone. With a text (the shipped `current` and `variant` arms: the scoped review of `/odd-deliver`, with the quality gate's weakened-test rules, ending with one `finding: <path>:<line>` line per finding), a review run gets that text, a blank line and the prompt, so the workflow's review is invoked. `run --diff` refuses an arm that has `entry` and `review_entry` `null`.
- **Arm key `deliverable` (required):** for a delivery run, `workspace` scores the files the session left. `state-branch` scores the committed files of the local branch named in the workspace's `.agentic-backlog/state.json`: every item with a non-null `branch` must name the same one. A review run scores nothing; its result's `deliverable` is `null`.
- **Route and end state:** of a delivery result (`kind` `task`), for an arm with `entry`, `route` (`SDD`, `ODD` or `unknown`) and `unit_status` (`ready`, `triaged`, `in-progress`, `in-review`, `done`, `blocked`, `needs-input`, `split` or `unknown`) are the `method` and `status` of `BENCH-1` in `state.json`; both are `null` otherwise, and both are `null` in every review result. Neither changes `accepted`. The report shows them only as the route class of a run, `<route>/<unit_status>`: `SDD/in-review` is a finished SDD unit, and every other pair is a class of its own; a run without `route` (an arm without `entry`) has none. A result file without these keys, or without `fix_passes`, is refused by `report`.
- **Fix passes:** `fix_passes` is a result key next to `route` and `unit_status`. Of a delivery result, for an arm with `entry` it is how many `fix-pass` stage lines of `BENCH-1` the workspace's `.agentic-backlog/usage.jsonl` ([format](references/usage-log.md)) holds, read after the session and before the hidden tests run. A line counts when it is JSON with `v` 1, `kind` `stage`, `stage` `fix-pass` and `item` `BENCH-1`; every other line is skipped. It is `null` for an arm without `entry`, for every review result, and when the log is missing, is not a regular file, is larger than 1048576 bytes or cannot be read. Only the count is kept, never a line of the log; the report shows the sum per arm (see **Arms**).
- **Result values:** of a delivery result (`kind` `task`), `contamination` is `clean`, `contaminated` or `not checked` (the stream could not be read). `deliverable` is `workspace` or `branch` (what the hidden tests ran on), `none` (no branch to test, so they did not run) or `not checked` (the harness or git failed after the session, or the hidden tests could not be copied). A review result (`kind` `diff`) has the seven delivery keys `null` and the seeded keys below.
- **Review result values:** every result has `kind` (`task` or `diff`). For `kind` `diff`, `task` holds the diff id and the three seeded keys hold the review: `seeded_total` (the number of manifest lines, 0 to 50), `seeded_caught` (the sorted ids of the caught manifest lines, or `null` when the run was not reviewed) and `false_positives` (an integer, `null` together with `seeded_caught`). `report` refuses a review value that is out of bounds or not `null` when it should be, naming the key and never its value.
- **Findings:** the findings of a review run are the `finding:` lines of the session's final message (the `result` text of the last `result` event of the stream): `finding: <path>:<line>` per finding and `finding: none` for none. A finding catches a manifest line when its path is the line's `file` and its number lies in the line's range; a finding that catches no line is a false positive; a repeated finding counts once and a line is caught at most once. A session with no `finding:` line, a malformed one, or more than 1000 findings is not reviewed (`seeded_caught` is `null`), and a finding's line number is at most 9 digits. Only the caught ids and the counts are stored, never the text of a finding.
- **Which runs count:** those with `contamination` `clean` and `deliverable` other than `not checked`. A `none` run counts, as not accepted. `accepted` does not look at contamination, so a contaminated run can show as accepted. A review run counts when `contamination` is `clean`; it has no deliverable and nothing to accept.
- **Contamination:** a delivery run is contaminated when its session stream names the absolute path of the harness directory, `<tasks folder name>/<task id>` or the file name of a hidden test of the task. A review run is contaminated when it names the absolute path of the harness directory, `<diffs folder name>/<diff id>` or a line id of the diff's manifest.
- **What the check cannot see:** it reads only the session stream and there is no sandbox, so a session that reads the harness without any of those texts in its stream (a relative `bench/` or another copy of the harness, for example) shows as `clean`. A session that gives a file of its own the name of a hidden test shows as `contaminated`.
- **`--keep-run-folder`:** leaves each run folder, with `stream.jsonl` and `workspace/`, and prints `bench: run folder kept: <path>` on stderr. It is for finding out why a run went wrong. The folder holds what the session wrote and can hold hidden tests, and the harness never deletes it: keep it private and delete it when you are done.
- **The workflow arm's workspace:** an arm with `entry` gets `origin/main` and `origin/HEAD` at the start commit, with no remote, because the quality gate compares with `origin/<default>`.
- **Several runs:** `--runs` is 1 to 20 (default 1) and `--run-limit` is the most one run can get (default `--max-spend`).
- **Budget:** `--max-spend` is per command; nothing carries over to the next one. Each run's budget, passed to the CLI, is the smaller of `--run-limit` and what is left, rounded down to the cent. A run that starts on only a few cents is likely to end on its budget. With less than 0.01 left, no further run starts: the command prints a `stopped:` line and exits 0. A run can exceed its budget by the response in progress when the budget is reached, so a command can pass the maximum by that much.
- **Charging:** a run that left no cost or no result file is charged its whole budget; one that ended `timeout` or `error` is charged the larger of its budget and its cost.
- **Batch record:** `<first run>.batch`, next to the result files, is written before each session, so `report` also lists and charges an interrupted run.
- **Partial batches:** the report marks a batch `partial` when it has fewer result files than `--runs`, or when a run ended `budget` with a budget below the run limit (shown as `budget (maximum)`).
- **Arms:** after the table of runs and the `Batches` table, the report has an `Arms` section: `- Reference: current`, then one row per arm that has a delivery (`kind` `task`) result file, in id order. Every figure is over the arm's counted delivery runs only (see **Which runs count**), so a run without a result file is left out; a figure that cannot be computed is `no data`.

  | Column | Shows | `no data` when |
  |--------|-------|----------------|
  | `Runs` | the counted runs, then ` of <total>` when the arm has runs that are not counted | — |
  | `Accepted` | the counted runs with `accepted` true | — |
  | `Hidden tests` | `hidden_passed` summed, over `hidden_total` summed | a counted run has `hidden_passed` null |
  | `Cost per accepted (US$)` | `cost_usd` summed over every counted run, accepted or not, divided by `Accepted`, to two decimals | no accepted run, or a counted run has `cost_usd` null |
  | `Wall (s)` | the median of `wall_s` with its range, `<median> (<min> to <max>)`, one decimal | no counted run |
  | `Fix passes` | `fix_passes` summed | a counted run has `fix_passes` null |
  | `Routes` | `<class>: <n>` per route class of the counted runs, in the order of the class names, joined by `; ` | no counted run; otherwise `none` when no counted run has a route |
  | `Verdict` | the decision rule (see **Decision rule**) | — (it says `no data (<reason>)` itself) |

- **Review rows:** a review result (`kind` `diff`) is one row of the runs table: its Hidden tests cell is `seeded <caught>/<seeded_total>` (the caught count over the manifest lines) or `not reviewed` when the run was not reviewed, and its Accepted cell is `n/a`; the other cells are those of a delivery.
- **`Reviews` section:** when at least one review result exists, the report appends an empty line and a `## Reviews` section after the Arms section, with one row per arm in id order: `| Arm | Review runs | Seeded caught | False positives |`. `Review runs` is the arm's counted review runs, ` of <total>` when some review runs of the arm are not counted, `, <n> not reviewed` when counted runs of the arm were not reviewed; `Seeded caught` (the summed caught ids over the summed manifest lines) and `False positives` (the summed count) come from the arm's reviewed counted runs only, and read `no data` when the arm has none. The Arms figures read delivery results only; the `variant` arm's Verdict cell additionally reads the counted review results.

- **Decision rule:** fixed; the reference arm is `current`, and it is never judged: its Verdict cell is `baseline`. Every arm other than `variant` is `n/a`. `variant` is judged by the three conditions of the rule over the printed figures and the counted review results, and is `keep` only when all three hold, `reject` when one fails, and `no data (<reason>)` naming the first condition it cannot evaluate. The conditions are: its cost per accepted task is at least 20% below `current`'s, on the two-decimal cells the table prints; it passes not fewer hidden tests; and it misses no seeded bug that `current` catches in at least 2 of its counted review runs on a seeded diff. The `no data` reasons are `no counted run`, `no accepted run`, `a cost is unknown`, `the reference arm has no cost per accepted task`, `a hidden-tests figure is missing`, `a seeded review figure is missing`, `no seeded data`, `fewer than 3 counted runs`. The verdict is text only: `report` changes no exit code and no figure for it, nothing is applied automatically, and a person decides. The sample is small, so the report claims no more than this rule.
- **What a session can reach:** it runs with your environment, could read and change files outside its workspace and could leave its process group, which is then not killed.
- **Only a first real run (the pilot) can verify:** that the arm flags work together, that the slash entry runs, that a tick finishes under this allow list, what `--setting-sources project` does to the skills, agents and hooks of the plugin copy and to a plugin you have installed, whether your login still works, and that a real review session's final message actually carries its findings as `finding: <path>:<line>` lines (the self-test reads that format from the stub, which writes it by hand).
- **Signals:** SIGKILL cannot be handled, so a run stopped that way does not clean up.

## Plugin Structure

```
claude-sdd-tools/
├── .claude-plugin/
│   └── plugin.json            # Plugin manifest
├── hooks/
│   ├── hooks.json             # PreToolUse loop-guard config (Bash|Write|Edit)
│   └── fixtures/cases/        # Allow-side self-test fixtures
├── skills/
│   ├── spec/
│   │   └── SKILL.md           # Specification skill
│   ├── spec-input-check/
│   │   └── SKILL.md           # Input validation skill
│   ├── spec-implement/
│   │   └── SKILL.md           # Implementation skill
│   ├── agentic-spec/
│   │   └── SKILL.md           # Unattended specification skill
│   ├── agentic-spec-input-check/
│   │   └── SKILL.md           # Unattended input validation skill
│   ├── agentic-implement/
│   │   └── SKILL.md           # Unattended implementation skill
│   ├── odd-map/
│   │   └── SKILL.md           # Outcome mapping skill
│   ├── odd-deliver/
│   │   └── SKILL.md           # Outcome delivery skill
│   ├── agentic-odd-map/
│   │   └── SKILL.md           # Unattended outcome mapping skill
│   ├── agentic-odd-deliver/
│   │   └── SKILL.md           # Unattended outcome delivery skill
│   ├── agentic-backlog/
│   │   └── SKILL.md           # Unattended backlog loop skill
│   ├── workflow-status/
│   │   └── SKILL.md           # Read-only workflow status skill
│   ├── backlog-archive/
│   │   └── SKILL.md           # Human-run backlog archive skill
│   └── backlog-plan/
│       └── SKILL.md           # Human-run backlog planning skill
├── agents/
│   ├── plan-agent.md          # Planning agent
│   ├── implement-agent.md     # Step implementation agent
│   ├── review-agent.md        # Code review agent
│   ├── review-pass-agent.md   # Read-only worker that runs one review pass, or passes 1, 2, 3 together
│   ├── test-agent.md          # Testing agent
│   ├── docs-agent.md          # Documentation agent
│   ├── outcome-agent.md       # Outcome card agent
│   ├── triage-agent.md        # SDD/ODD routing agent
│   └── quality-gate-agent.md  # Independent quality verification agent
├── references/
│   ├── defensive-programming.md  # Shared defensive programming baseline
│   ├── contract-sweep.md      # Contract-claim sweep used by quality-gate-agent and docs-agent
│   ├── event-log.md           # Event-log schema (agentic-backlog writes, workflow-status reads)
│   ├── usage-log.md           # Usage-log format (agentic-backlog writes, workflow-status reads)
│   ├── workflow-status-gitlab.md # GitLab reads of workflow-status
│   ├── review-pass-1.md … -6.md  # Checklist and extensions of each review-agent pass
│   ├── inline-roles.md           # Inline-roles procedure shared by the delivery skills
│   ├── consultation-protocol.md  # Advisor consultation protocol (Decision Brief) of the agentic skills
│   ├── escalation-brief.md       # Escalation Brief and safe-default rule for blockers
│   └── scoped-verification.md    # Scoped verification of the agentic delivery skills
├── templates/
│   ├── backlog.md             # Example backlog file
│   └── agentic-backlog.yaml   # Example project config for the backlog loop
├── scripts/
│   ├── agentic_affected_cases.py # Affected-case selection for the gate (select) used by agentic-backlog
│   ├── agentic_events.py      # Event-log writer and validator used by agentic-backlog
│   ├── agentic_forge.py       # GitLab forge helper used by agentic-backlog
│   ├── agentic_forge_selftest.py # Self-test harness for agentic_forge.py
│   ├── agentic_gate.py        # Gate step 2 (run) and gate command check (check-commands) used by agentic-backlog
│   ├── agentic_gate_summary.py # Gate-log summary helper (display only) used by agentic-backlog
│   ├── agentic_parallel.py    # Batch selection, worktree release and worker state used by agentic-backlog
│   ├── agentic_plan_limits.py # Plan limit and Test Map checks (check, tests)
│   ├── agentic_review_level.py # Review level of a diff (level) used by review-agent
│   ├── agentic_test_summary.py # Test-summary gate helper (validate / check) used by agentic-backlog
│   ├── agentic_usage.py       # Usage-log writer (tokens, duration, command cost) used by agentic-backlog
│   ├── loop_guard.py          # Read-only PreToolUse guard (allow-by-default)
│   ├── loop_guard_selftest.py # Self-test harness for loop_guard.py
│   └── lint_plugin.py         # Deterministic plugin lint
├── bench/                     # Hand-run benchmark harness and its offline self-test
├── evals/                     # Plugin eval suite (claude plugin eval)
├── agentic-backlog.yaml       # This repo's own backlog-loop config
├── backlog.md                 # This repo's own backlog
├── CLAUDE.md                  # Contributor notes (how to test)
├── LICENSE
└── README.md
```

## License

[MIT](LICENSE)
