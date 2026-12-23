# Outcome Map — Hook-enforced loop rules

**Slug:** P160-hooks   **Created:** 2026-12-21   **Last refined:** 2026-12-21

## 1. Goal

### 1.1 Problem
The agentic-backlog loop's "never" rules (no force-push / history rewrite / push to default, no home-directory path in a pushed commit, no commit with `scripts/__pycache__` staged, no writing the human-authored backlog file or project config while a tick runs) are today **prose** in `skills/agentic-backlog/SKILL.md`, checked by hand by the operator before every commit. A local absolute home path reached a pushed commit on `agent/P150-state` and had to be removed later. Prose is context, not enforcement, so the loop needs a `PreToolUse` hook it ships itself to turn these rules from advice into a guarantee, while the tick's own legitimate actions (create/rename the unit branch, commit, push it, merge with `--auto-merge`) continue to work.

### 1.2 North-star Outcome
A `PreToolUse` hook ships inside the plugin that blocks the four "never" actions **before anything runs**, does not false-fire on the loop's own tick actions, and is pinned by lint and documented in the README and the loop skill.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | The hook script has a self-test with one rejected and one allowed command per rule, and lint runs that self-test with a **semantic gate** (asserting each rejected case is actually blocked and each allowed case passes — not merely that the script exits 0). | One blocked + one allowed case per rule, each asserting its per-case outcome | test: lint invokes the self-test and fails unless the per-case assertions hold |
| SC-2 | With the hook active, each of the four actions is rejected before anything runs; the tick's own actions (create and rename the unit branch, commit, push it, merge with `--auto-merge`) still work | All four rejections fire; the tick's action set passes | demonstration + test: self-test cases + the loop smoke eval cases (`evals/*` with `agentic-backlog`) still pass on the branch |
| SC-3 | A commit whose diff contains a home-directory path is rejected, also when the path is in an evidence file (staged-then-detected at the commit tool; push-time detection of a home path in the tree raised as a follow-up capacity, not this slice) | Rejection fires on commit with the path in the diff or in an evidence file | test: self-test fixture with a home path in the diff and in an evidence file |
| SC-4 | The README says what the hook rejects and how to turn it off | README has a hook section naming the four rules and the disable path | inspection: README section present; lint pins it |
| SC-5 | The loop skill names the hook next to each rule it enforces, and lint pins that | Each of the four "never" rules in `skills/agentic-backlog/SKILL.md` names the hook; a lint check ties the rule list to the hook and to the README | test: lint check verifies the rule↔hook↔README coupling |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | Claude Code invokes `PreToolUse` hooks from a `hooks.json` next to `settings.json`, passing the command and tool inputs by JSON, and a hook suppresses a call by exiting non-zero and printing a reason line to stderr | assumed | Accepted risk: verified empirically in O-01 (walking skeleton) and against current Claude Code docs during O-01 |
| A-2 | The `Bash` tool command string and the `Write`/`Edit` file paths are available to the hook as a single command string (Bash) / tool input (Write/Edit), and the working directory is passed to the hook | assumed | Accepted risk: the actual JSON-argument surface is pinned by the O-01 cross-boundary probes; the rule set gaps any tool that cannot be inspected |
| A-3 | Home-directory-path detection at the `Bash` command level and at commit must inspect **both** the command/arg text and the content staged for commit: a path inside a committed file (an evidence file) is only caught by the detection engine reading file content, not just argv | validated by diagnosis | The P150-state recurrence class is a home path inside a committed file; SC-3's evidence-file case requires a content-reading engine, built in O-02 and reused in O-03 |
| A-4 | The plugin owns its hook wiring (a `hooks/` dir and a reference from project `.claude/settings.json`), and a human disabling the hook here is a documented, deliberate act — not something the loop silently re-enables | assumed | Accepted risk: documented disable path (SC-4); if auto-recovery were desired it would expand scope (non-goal) |

## 2. Framing

### 2.1 Constraints
- **Hard:** The hook must not block the tick's own legitimate actions (create/rename unit branch, commit, push it, merge with `--auto-merge`) — SC-2.
- **Hard:** No state mutation by the hook itself; it is read-only over the command/inputs and the working tree. All enforcement is reject-vs-allow.
- **Hard:** Enforcement via the Claude Code `PreToolUse` hook mechanism, not a wrapper that pretends to be git; only the tools Claude Code exposes are coverable, so trust is bounded by that surface — every guard is best-effort with the documented caveat.
- **Soft:** A single short script (one file) covering all four rules — a second permitted script may hold fixtures/self-test helpers.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Performance | Hook adds negligible latency to every tool call | < ~50 ms added per tool call on a busy tick | analysis: hook parses JSON and returns with no network I/O; measured in O-01 |
| NFR-2 | Correctness | Rejection reasons are legible | every rejected call prints one human-readable line naming the rule | inspection: script messages |
| NFR-3 | Maintainability | Rules are data, not copy-paste | each rule is one table row in the script, self-tested | inspection: fixture pattern + self-test row per rule |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| `PreToolUse` hook | A Claude Code mechanism that runs before a tool call and can suppress it by exiting non-zero and printing a reason |
| `hooks.json` / hook list | The per-session config pairing hook events (`PreToolUse`) with periods, matchers and the command to run |
| "default branch" | `main` (per repo, `origin/HEAD`) — pushes to it are the strongest rule |
| "rewrite pushed history" | `--force`, `--force-with-lease`, amend/reset of pushed branches |
| "home-directory path" | A path starting with an absolute user home directory (e.g. `/home/<user>` currently relevant, or `$HOME`) — see Tools-surface non-goal |

### 2.4 Non-goals
- Not a security sandbox or a general command/argument validator.
- Not coverage of every prose "never" rule — only the four enumerated. Broader enforcement of every rule is out of scope and is a separate item if desired.
- Not automation of the enforce-all-initial-tools surface beyond the reasonable safe set (the hook is best-effort and bounded by the tool span the span documents).
- Not a CI gate (the loop skill/lint is the CI gate; the hook is the interactive gate).
- Not re-enabling a disabled hook automatically or protecting against a determined human disabling it.

### 2.5 Conventions
- **Language / tooling:** this repo is markdown (skills, agents, references, README) with Python helper scripts under `scripts/` and a deterministic lint (`python3 -I scripts/lint_plugin.py`) as its test; the eval suite lives in `evals/`. The hook script is Python 3 (the repo already gates on `python3`), matching existing helpers.
- **Module layout / naming:** one `hooks/hooks.json` and a short Python script, e.g. `scripts/loop_guard.py`; fixtures for the self-test under `hooks/fixtures/`. Lint checks live in `scripts/lint_plugin.py`.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Enforcement mechanism | Ship the hook config + script inside the plugin (`hooks/`) and reference it from the project `.claude/settings.json`; the loop skill names it per rule (SC-5) and README documents it (SC-4) | Standard Claude Code hook mechanism; ships with the plugin (works on checkout); low build | A standalone external binary/pre-commit (heavyweight, out of the plugin's all-markdown model); a `post_tool_use`/audit-only hook (cannot block before the action, misses the "reject before anything runs" goal) |
| R-2 | Where rejection state lives | Hook is read-only: parses the command/inputs and working tree at call time; rejects by exit-non-zero + stderr, never writes state | No hidden mutable state for the loop to recover; symmetric with "never stash/discard" | A persistent guard log/denylist (adds state the loop must reason about; overkill) |
| R-3 | Detection engine | One shared content-inspection engine (reads file content under a commit/ the staged diff / the tree) is built in the rule-2 outcome and reused by the rule-3 outcome, so a path in the **content** of a committed file is caught (SC-3, evidence-file case), not just argv | Catches the P150-state recurrence class (home path in a committed file) | argv-only text matching (SC1-P diagnosis: misses content paths) |
| R-4 | Detection model (whole-system) | → **Deferred** (decided per outcome card): the engine only serves rules 2–3, not the whole system, so it is not whole-system expensive-to-reverse. Each card chooses simple string/regex matching vs a parse/`git ls-files`/`git show` read. | R-4 demoted under the advisor's correction | — |

**Deferred areas** (decided per outcome card): detection model of the inspection engine (R-4); exact `hooks.json` matchers and `period` values; whether `git show`/file-read vs `--diff` is the read primitive for content inspection; which safe-allow Bash pattern the tick uses.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| The `PreToolUse` hook mechanism works as documented (JSON args, non-zero exit suppresses) | Claude Code docs (checked during O-01) | O-01 walking skeleton: register a trivial blocking hook and confirm a shell command is suppressed and unblocked | Rework O-01 wiring; rest of runway unaffected |
| A content-reading detection engine is needed to meet SC-3's evidence-file case | P160-hooks backlog "why", P150-state path-leak incident | O-02 self-test: text-only engine misses an evidence-file path → confirmed needed; revisit | Content engine may be smaller than planned |
| The four prose rules are the right enforcement target | skills/agentic-backlog/SKILL.md "forbidden" list | Multiple loop ticks run under the hook without new false fires | Extra or dropped guard; adjust rule table |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | Walking skeleton: the plugin ships `hooks/hooks.json` + a read-only Python script that is **allow-by-default** (no rule blocks yet), prints the hook is active, passes the four allow-side cases, starts the self-test harness and the README hook section; the loop skill names the hook next to the four rules and lint pins the coupling (SC-5) | Hook installed, self-test harness runs, README + skill + lint pin present; no rule fires yet | — | delivered | high |
| O-02 | Rule 2 — with the hook active, a commit carrying a home-directory absolute path in the command, in the diff, or in an evidence file is rejected before it runs; a commit without any home path passes | Rejection fires on a commit with a home path in argv, in the diff, or in an evidence file through a **real wired hook invocation** (the inspection engine demonstrably blocks a live call, de-risking R-4) **and** the simulated harness cases (SC-3); clean commit passes | O-01 | delivered | high |
| O-03 | Rule 3 — with the hook active, a commit with `scripts/__pycache__` staged is rejected before it runs; a commit with it absent passes, sharing the inspection engine from O-02 | Rejection fires when `scripts/__pycache__` is staged; passes otherwise | O-01, O-02 | delivered | medium |
| O-04 | Rule 1 — with the hook active, a `Bash` command that takes `--force`, `--force-with-lease`, an amend/reset of a pushed branch, or pushes to the default branch is rejected before it runs; the tick's own create/rename/commit/push/merge actions pass (SC-2) | Rejection fires on force-push / rewrite / push-to-default; the tick action set passes | O-01 | delivered | medium |
| O-05 | Rule 4 — with the hook active, a `Write`/`Edit` of the human-authored backlog file (`backlog.md`) or the loop project config while a tick is running is rejected; writes to other files pass | Rejection fires on the guarded file writes during a tick; editors of other files pass | O-01 | delivered | low |

Status ∈ `pending | in-progress | delivered | dropped`. Risk ∈ `high | medium | low`. Dependencies are outcome IDs, comma-separated, or `—`.

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| F-1 | Four "never" rules enforced by a hook (prose → guarantee) | O-02, O-03, O-04, O-05 |
| F-2 | Tick's own actions keep working under the hook | O-01 (allow-by-default), O-04 (SC-2 case) |
| D-1 | Self-test with one rejected + one allowed case per rule, lint runs it (semantic gate) — SC-1 | O-01 (harness), O-02/O-03/O-04/O-05 (per-rule cases) |
| SC-1 | Self-test + semantic gate | O-01 (harness) + O-02..O-05 (per-rule cases) |
| SC-2 | Reject the four actions; tick actions still work | O-04 (+ O-01), evals re-check in O-01/O-04 |
| SC-3 | Home-dir path rejected incl. evidence file | O-02 |
| SC-4 | README documents the hook and disable path | O-01 (README section), O-02..O-05 (extend) |
| SC-5 | Loop skill names the hook per rule; lint pins it | O-01 (scaffold), O-02..O-05 (name added per rule) |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-21 | — | argv-only detection misses a home path inside a committed file's content, so SC-3 requires a content-reading inspection engine | SC-3 states the content-inspection engine is built in O-02 and reused in O-03; R-4 demoted to deferred |
| 2026-12-21 | O-01 | The PreToolUse mechanism and the SC-1 semantic gate are verified end to end; the guard's allow/deny contract is proven by the harness (deny-on-malformed exit 2, latency ~17 ms < NFR-1). Live wiring is deliberately deferred to O-04 per J-2; the harness block branch asserts exit 2, ready for O-02's first block fixture | none |
| 2026-12-21 | O-01 | O-02's inspection engine is the riskiest deferred sub-decision (R-4); nothing before O-04 would prove a wired call blocks, and O-04 does not exercise O-02's engine | O-02 acceptance reshaped (D-6): engine must block a real wired hook invocation, not only the simulated harness |
| 2026-12-21 | O-02 | Rule 2 delivered: content-inspection engine (`HOME_PATH_RE` + `_staged_has_home_path`) built and proven to block through a real wired hook invocation (D-6); `--no-textconv` is mandatory for a read-only detection read (git textconv executes a program and masks the path); the `-C <path> commit` trigger scans payload `cwd`'s index (best-effort bound) | none (ordering unchanged); O-03 reuses the engine and may choose a different read primitive (R-4 still deferred) |
| 2026-12-21 | O-03 | Rule 3 delivered: index-occupancy detection via `git ls-files --cached --full-name -z -- ':(top,literal)scripts/__pycache__'` with NUL-delimited exact-or-slash matching (unchanged tracked caches block; staged deletions and content mentions pass — the cached-diff model would get all three wrong). `:(top,literal)` is mandatory for a root-anchored listing from a nested cwd (a plain prefix silently returns nothing). Sequential double-read cost ~3 ms. A red-phase masked pass (untracked-cache row "passed" only because the baseline guard had no rule 3) hid a sandbox staging bug; edge runner fixed. Lint-gated a fast `--core` edge runner (D-9). | none (ordering unchanged); O-04 inherits the payload-cwd boundary, the unchanged commit trigger and the `:(top,literal)`/`--no-textconv` read discipline |
| 2026-12-23 | O-04 | Rule 1 delivered for loop repositories only. Knowing the branch and folder of a command needs the earlier commands of the same call; reads must forbid lazy fetch. O-05 compares paths and needs neither | none |
| 2026-12-23 | O-05 | No state field says a tick is running; only a live inflight owner does. A block that depends on file format must follow the loop's own parsing rule and stop at another working tree | none |
| 2026-12-21 | — | Risk-first reorder: rule 2 (highest feasibility risk, content engine) is O-02 and O-03 reuses its engine; rule 4 (lowest risk) stays last | Backlog reordered under the advisor's correction |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Restate the problem, classify input, north-star SCs, NFRs, non-goals | The four prose "never" rules become a shipped `PreToolUse` hook; SC-1 has a **semantic** self-test gate (assert per-case blocked/passed, not exit 0); SC-3 scopes this slice to commit-time detection, push-time detection raised as a follow-up capacity; hook is bounded by the coverable Claude Code tool surface (best-effort, documented) | advisor-reviewed | Advisor corrected two drafts going over a tight output limit and eased several stated framings; semantic-gate fix isolates the hook's real guarantee |
| D-2 | 2 | Enforcement mechanism (R-1) | Ship `hooks/hooks.json` + short Python script referenced from project `.claude/settings.json`; skill names per rule; README documents | advisor-reviewed | PreToolUse is the documented mechanism to "reject before anything runs"; ship-in-plugin keeps the repo's all-markdown/scripts model; avoided a standalone binary |
| D-3 | 2 | Rejection state (R-2) | Hook is read-only: reject by exit-non-zero + stderr, never writes state | advisor-reviewed | Symmetric with the loop's record-only rule; no recoverable state added |
| D-4 | 3 | Backlog ordering and the detection engine | Building the content-inspection engine in O-02 (rule 2, highest risk) and reusing it in O-03 (rule 3); rule 1 = O-04, rule 4 = O-05 last; R-4 demoted to deferred | advisor-reviewed | Risk-first; shared engine avoids duplicating content inspection; whole-map deferral of R-4 |

| D-5 | deliver/O-01 | Gate 1: approve the O-01 walking-skeleton card | Approve as written. J-2 (defer live wiring to O-04; harness+lint prove the payload→exit contract deterministically) accepted — live firing is O-04's SC-2 exercise. O-01 size is at the upper bound but justified (the repo's test is the lint; SC-1's semantic gate needs the mutation/scope runners to be non-vacuous); Step Failure→split handles oversize. J-3 (deny-on-malformed = DP6 trust-boundary default, not a rule block) and J-5 (net-neutral skill size) accepted. No unobservable criteria, no horizontal-layered steps, no runway conflict | advisor-reviewed | Card Brief reviewed by the advisor, which challenged J-2 (walking skeleton vs live entry point) and O-01 size and confirmed both; the four in-scope tools (Bash/Write/Edit, matcher `Bash\|Write\|Edit`) |
| D-6 | deliver/O-01 | Gate 2: backlog changes from O-01 learnings | None needed for ordering, but O-02's acceptance is reshaped: O-02 must demonstrate the inspection engine blocks through a **real wired hook invocation**, not only the simulated harness, so the riskiest deferred sub-decision (R-4 detection model) is de-risked before O-03 reuses the engine. Full SC-2 tick-action-safety and the other rules' live firing stay at O-04 (J-2 unchanged) | advisor-reviewed | Backlog Change Brief: catching the gap that nothing before O-04 would prove O-02's engine blocks when actually wired; O-04 does not exercise O-02's engine, so the live-fire proof moved into O-02 |
| D-7 | deliver/O-02 | Gate 1: approve the O-02 card | Approve after one change request: (1) wired runner payload `cwd` must point at the throwaway repo under `<scratch>`, not the plugin `<repo>` (otherwise the `diff` scenario reads the wrong index and is vacuous); (2) `HOME_PATH_RE` gives `$HOME` a following boundary `(?:/|$)` so `$HOMEDRIVE`/`$HOMES` are not false-flagged. All 6 J-decisions (J-1 regex detection incl. R-4 resolution, J-2 wired runner, J-3 evidence-file=cached-diff, J-4 commit-causing trigger, J-5 payload-cwd gating, J-6 messages) accepted. 7 ACs, 4 failure paths, 3 steps, no PENDING decisions | advisor-reviewed | Card Brief: advisor challenged the wired runner's cwd (the throwaway-repo staged content must be read, not the plugin index) and the $HOME token boundary; both applied via a change request |
| D-8 | deliver/O-02 | Gate 2: backlog changes from O-02 learnings | None to ordering or shape. Two carry-forward directives: (1) O-03's card must explicitly inherit the `--no-textconv` cached-diff read (R-4 defers the read primitive, never textconv-on — git textconv executes a program and masks the path); (2) O-04 inherits the tightened commit trigger (flag-with-value `git -C/-c … commit`). Documented bounds carried forward: the staged scan reads payload `cwd`'s index (`-C <path>` target outside cwd is argv-only, best-effort); smoke suite stays deferred to the gate | advisor-reviewed | Backlog Change Brief confirmed no backlog change; the two directives are logged so O-03/O-04 cards are not written without them |
| D-9 | deliver/O-03 | Gate 1: approve the O-03 card | Approve after three change requests: (1) lint-gate a fast edge-runner core (`pycache_hook_contract.py --core` runs the fast deterministic rows — nested-cwd, home-precedence, no-scan, read-independence, fast nonzero-exit read-failures, textconv-inert — under `check_hook_contract`, so rule-3's edge behaviors are pinned by lint, not only scoped verification; `--full` keeps the slow simulated-timeout rows for scoped verification); (2) scope AC-1's empty-stdout claim per runner (harness block branch asserts it for the fixture; edge-runner rows assert it per their own contract); (3) fix the `_read_staged` invariant to "at most one read-only Git subprocess per `_read_staged` call" and reword AC-4's textconv marker claim to "the configured textconv converter program is never spawned". Empirically verified before the gate: `:(top,literal)` is required (a plain prefix silently returns nothing from a nested cwd); near-matches are excluded; staged deletion (index removal, file on disk) passes; unborn-repo `ls-files` works; sequential double-read median ~2.7 ms < NFR-1's 50 ms. J-1 (rule-3 detection = index occupancy via `git ls-files --cached --full-name -z -- ':(top,literal)scripts/__pycache__'`), J-2 (independent reads), J-3 (exact `pycache` reason + same-line enforced skill coupling) decided. 7 ACs, 4 failure paths, 2 steps, no PENDING decisions | advisor-reviewed | Card Brief: advisor challenged the un-lint-gated edge runner (coverage gap vs the wired O-02 precedent), the blanket "no stdout" in AC-1, and two wording defects (subprocess-count invariant, textconv marker). All three applied via a change request |
| D-10 | deliver/O-03 | Gate 2: backlog changes from O-03 learnings | No change to ordering, shape or dependencies — O-04 stays next eligible (depends on O-01, delivered) and O-05 unchanged. Three carry-forward directives logged: (1) O-04's "amend/reset of a **pushed** branch" needs a bounded read-only git check (ls-remote/rev-parse at payload cwd), so it inherits the shared `_read_staged` helper, the payload-cwd boundary, the unchanged commit trigger and the `:(top,literal)`/`--no-textconv` read discipline; (2) O-04's SC-2 allow-rows and O-05's pass-rows must avoid masked passes (an allow-row that passes even without the new rule is invalid; reject-rows must fail for the right reason against the baseline guard) — a red-phase "pass" on a row that does not exercise the new rule is not proof; (3) the fast `--core` edge-runner pattern (D-9) is the convention for new rules' boundary coverage. Map refine recommended: none (no runway or north-star change) | advisor-reviewed | Backlog Change Brief: advisor confirmed no backlog change and corrected the framing that O-04 is pure argv-scan — "pushed" determination requires a git read, so the read-discipline learnings carry forward explicitly |
| D-11 | release 1.6.0 | Rule 2 blocked every `Write` and `Edit` in a repository under a home directory, and any command that names one | Rule 2 applies to `git commit` commands only: the command text from the word `commit` on, and the staged diff. This is what the backlog item asks for; J-1 of the O-02 card is superseded | from-input | Found while preparing the release; approved by the maintainer. O-05 (guarded file writes) compares paths and does not reuse this scan |
| D-12 | deliver/O-04 | Where rule 1 applies, and the skill line | Only repositories with `agentic-backlog.yaml` or `.agentic-backlog/`; the skill line names all four rules and points to `--status`, so O-05 does not change the skill | from-input | The hook runs in every session with the plugin; maintainer decision |
| D-13 | deliver/O-05 | How long an interrupted stage with a live session blocks the human | Live owner and a heartbeat under 7200 s; a stage silent for longer is unguarded | self-decided | Live stages had heartbeats 45 minutes old; the advisor was not consulted |
| D-14 | deliver/O-05 | How the guard finds the backlog file | By format: an item section whose id the state knows; no skill change | self-decided | The source path is not stored anywhere; D-12 rules out a skill change |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | Should enforcement also cover tools other than `Bash`/`Write`/`Edit` (e.g. `NotebookEdit`, agent subprocesses)? | Cover the tools the loop realistically drives (`Bash`, `Write`, `Edit`); it is best-effort and documented as bounded by the coverable surface | A parallel path that bypasses the hook could execute a guarded action undetected |
| Q-2 | Which precise target tools/paths should the file-write rule (rule 4) watch — only `backlog.md` and `agentic-backlog.yaml`, or also `.agentic-backlog/` internals? | Watch the two named human-authored files the item lists (backlog file + project config) | A guarded write to a related path could slip through |
| Q-3 | Should the hook auto-block a commit whose diff contains a home path even when the path is **relative**-derived (e.g. via a symlink under `$HOME`)? | Match absolute paths and exact `$HOME`-prefixed paths; relative/symlink indirection is out of scope this slice | A crafty relative path could smuggle a home location |