# Outcome Map — Compact gate output

**Slug:** P150-gate-output   **Created:** 2026-12-12   **Last refined:** 2026-12-13

## 1. Goal

### 1.1 Problem
In gate step 2 of the `agentic-backlog` loop (`skills/agentic-backlog/SKILL.md`, Quality gate), the build, lint and test commands produce long output. That output enters the orchestrator's context and every fix-pass prompt, and the cost grows with the project. Anyone running the loop on a real project pays this on every gate failure and every fix pass.

### 1.2 North-star Outcome
A failing gate step 2 hands fix agents a fixed, bounded summary per command plus the path of the full log, and decides pass or fail exactly as before.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | The summary helper is self-tested by the lint: format, bounds, tail fallback, error exits, never writes the log | New lint check (gate-output contract) runs the helper on fixtures in a temporary directory; red on main, 0 problems on the branch; each check row has a mutant | test: `python3 -I scripts/lint_plugin.py` |
| SC-2 | The pinned capture line keeps the command's exit status and writes the log file (the item's "exit code passthrough, log file written") | The same lint check executes the pinned capture line in a temporary directory with a command that prints output and exits 0, and one that exits 3: the log exists with the output, and the status is 0 and 3 | test: lint self-test |
| SC-3 | Gate step 2 wiring text is pinned | Lint check rows on the pinned sentences, including "the gate summary never decides pass or fail" | test: lint, mutants |
| SC-4 | Given a long failing log and its summary, the fix-pass handoff carries the summary and the log path, and not the log body | `tool_used` Agent grader with `input_match` on the fixed `Full gate log:` line (expected red 3/3 on main, green 6/6 on the branch); `tool_used` Agent grader with `max: 0` on a deep-log sentinel | test: `claude plugin eval . --case <O-02 case>` |
| SC-5 | No regression | lint 0 problems; smoke suite passes, including `gate-reads-test-summary` | test: gate step 2 command |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | Step 2.4 already captures the test log to `.agentic-backlog/gate/<item>-test.log` when `commands.test_summary` is set, with the redirection outside the whole flock wrapper | validated | `skills/agentic-backlog/SKILL.md:481` |
| A-2 | Gate commands run as `bash -o pipefail -c "$CMD"`, optionally under `flock -E 75`; exit 75 means infra | validated | SKILL.md "Running project commands" |
| A-3 | Helpers are Python stdlib scripts self-tested by the lint in a temporary directory | validated | `scripts/agentic_test_summary.py`, lint check `check_test_summary_contract` |
| A-4 | `tool_used` with `input_match` can grade the Agent tool's input | validated | `evals/agentic-implement-reports-delegated/graders/implement-agent-launched.md` |
| A-5 | With the skill loaded, the model writes the pinned handoff line reliably enough for a single-run smoke gate | assumed | P150-scan showed a ~60% non-compliance base rate for a different rule. Falsified by O-02's green run (6/6 required, one wording revision allowed) |

## 2. Framing

### 2.1 Constraints
- **Hard:** the summary is display-only: pass or fail stays the command's exit status or the `commands.test_summary` rule; exit 75 and the input of the "Nothing ran" check are preserved.
- **Hard:** smoke cases get no Bash and no Write/Edit; the root `agentic-backlog.yaml` is never edited.
- **Hard:** case files are frozen after their red run; every declared failure path is tested or marked review-only with its residual risk; every lint row has a mutant; lint checks are named by contract, not number.
- **Hard:** edits to step 2.4 insert lines only (lint check `check_test_summary_contract` and the `gate-reads-test-summary` case pin text there).
- **Hard:** English only; never name other repositories.
- **Soft:** eval cost ≤ $0.30 per run — flagged, not failed, when exceeded.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Size | Lines the helper prints per command | 1 summary line + at most 10 failure lines + at most 10 tail lines; each `<text>` part at most 200 characters (the `gate summary:` line is never truncated) | lint self-test |
| NFR-2 | Cost | O-02 eval cost per run | ≤ $0.30 (soft) | eval report |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Gate summary | The fixed lines the helper prints for one command: `gate summary:`, `gate failure:`, `gate tail:` |
| Failure line | A log line (after removing ANSI escapes and `\r`) matching the pinned `file:line` regex |
| Handoff | The prompt the loop gives a fix agent (`implement-agent` or `test-agent`) in a fix pass |
| GATE_EXIT | The step 2 verdict line `GATE_EXIT=<n>`: printed whenever step 2 ends, also when it fails before any command runs; 0 only when step 2 passes; otherwise the first non-zero exit status among the logged commands (`pre_gate-<i>`, `build`, `lint`, `test`) in command order, or 1 when step 2 failed with no non-zero logged command |

### 2.4 Non-goals
- Changing pass/fail semantics of the gate.
- Runner-specific parsers beyond the one pinned `file:line` regex (noise such as `host:port` lines is accepted and declared).
- CI logs and the GitHub source.
- A helper that runs the gate commands itself.

### 2.5 Conventions
- **Language / tooling:** markdown plugin plus stdlib Python helpers in `scripts/`. Lint: `python3 -I scripts/lint_plugin.py` (must exit 0). Smoke evals: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`.
- **Module layout / naming:** new helper `scripts/agentic_gate_summary.py`; new lint check `check_gate_output_contract(root)` called last in `main()`; README and the CLAUDE.md lint list describe it by contract name.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.
- Run Python as `python3 -I -B`; `scripts/__pycache__` must not exist.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Capture mechanism | The shell redirects each gate command (each `pre_gate` command as `pre_gate-<i>`, build, lint, test) to `.agentic-backlog/gate/<item>-<name>.log` with the redirection outside the whole wrapper (the 2.4.1 pattern, flock included); the test log is the same file 2.4.1 already writes. The helper `agentic_gate_summary.py summarize --name <name> --log <path> --exit-code <n>` only reads the log and prints the summary | Exit statuses (75 included) stay untouched; reuses the existing capture | A runner wrapper that executes commands (must re-implement flock, timeouts, exit-75 passthrough) |
| R-2 | Summary format and bounds | ASCII output (after UTF-8 decoding with replacement, each non-ASCII character and each C0/DEL control becomes one `?`; a tab becomes one space); `--name` limited to `[A-Za-z0-9_.-]{1,40}`. Lines: `gate summary: <name> exit=<n> lines=<total> matched=<m> log=<path>` (never truncated); then the first 10 failure lines as `gate failure: <name> <file>:<line>: <text>`; then, whenever exit ≠ 0, the last 10 log lines as `gate tail: <name> <text>`; `<text>` truncated to 200 characters. Failure regex pinned once, applied per line after removing ANSI escapes and `\r` (same normalization as `agentic_test_summary.py`). Helper exits: 0 summary printed, 2 usage, 4 I/O (`io error: <message>` on stderr); it never decides pass/fail and never writes files | Bounded, deterministic, testable; the tail keeps runner summaries visible | Free-form trimming (not testable); tail only when nothing matched (early noise can fill the 10 matches) |
| R-3 | GATE_EXIT and the verdict | Defined in the Glossary; the loop prints it whenever step 2 ends (also when step 2 fails before any command runs), as pinned skill text; "Nothing ran" and the `test_summary` rule still read the log file | Agrees with the existing pass/fail rules | First non-zero exit status (wrong when `test_summary` fails a runner that exited 0) |
| R-4 | Verification of the capture line | The lint executes the pinned capture line in a temporary directory with two commands (exit 0 and exit 3) and checks the log and the status | Proves the item's "exit code passthrough, log file written" | Declaring it review-only |
| R-5 | Handoff (O-02) | The skill replaces the old fix-pass wording ("the failure output", "the failing output (trimmed)") with: the fix agent gets the gate summary lines and the fixed line `Full gate log: <path> (read it by line ranges)`, never the log body | One rule, no competing text | Adding a sentence beside the old wording (P150-scan: models follow the old text) |

**Deferred areas** (decided per outcome card): exact skill sentences and their placement, the regex literal, lint row messages, self-test fixtures, the O-02 fixture and prompt.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| R-1 keeps exit statuses | Shell redirection does not change `$?`; 2.4.1 already does this | R-4 lint self-test (exit 0 and 3) | Gate verdicts change — must not ship |
| Step 2.4 can take insert-only edits without breaking check 10 / `gate-reads-test-summary` | Those pin specific strings | Lint and smoke after O-01 | Fix pass on O-01 |
| A-5 compliance | P150-scan base rate ~40% compliance for a read rule | O-02 red 3/3 on main, then green 6/6; one wording revision; else O-02 BLOCKED with the numbers | O-02 blocks; O-01 still stands (the item is half delivered, stated in the PR) |
| R-5 wording does not collide with P150-state's Failure handling hunk | #14 edits Failure handling | `git merge-file` check before push | Conflict fix when #14 resumes |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | Gate step 2 captures every command's full log to a file and the helper prints a bounded summary per command, with pass/fail unchanged | Lint self-tests of the helper and of the capture line pass; wiring sentences pinned; an unreadable log gives exit 4 (failure path); review-only: that a live agent runs the helper during a tick | — | delivered | medium |
| O-02 | A fix pass receives the gate summary and the full-log path instead of the log body | Smoke eval: handoff carries `Full gate log:` with the path and no deep-log sentinel; red 3/3 on main, green 6/6 | O-01 | delivered | high |

Status ∈ `pending | in-progress | delivered | dropped`. Risk ∈ `high | medium | low`. Dependencies are outcome IDs, comma-separated, or `—`.

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| F-1 | Save each command's full log to a file | O-01 (R-1, SC-2) |
| F-2 | Fixed summary per command: exit code, counts (lines, matched), first N failures with `file:line`, log path | O-01 (R-2, SC-1) |
| F-3 | `GATE_EXIT` | O-01 (R-3, pinned text; behaviour review-only) |
| F-4 | Fix agents get the summary and path, read the log by ranges | O-02 (R-5, SC-4) |
| D-1 | Lint self-test of the wrapper (format, exit passthrough, log written) | O-01 (SC-1, SC-2) |
| D-2 | Smoke eval with a long failing log | O-02 (SC-4) |
| SC-5 | No regression | O-01, O-02 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-13 | O-01 | Declared failure modes need cases before red (E-1 added 6 after a mutant run); GATE_EXIT must count only logged commands and be printed whenever step 2 ends; the auto-detected chain is not split (J-8 B) | Refine: widen the glossary GATE_EXIT row (D-5) and reword R-2 "non-ASCII bytes" as "non-ASCII characters after UTF-8 decoding". O-02 unchanged |
| 2026-12-13 | refine | Notes for the O-02 card: the sentences to replace under R-5 are "Fail on any non-zero exit, and keep the failing output (trimmed) for the fix pass." (step 2.4) and the step 2.4.5 bullet ending "the fix pass receives the `check` line plus the last 50 lines of the captured log."; neither is pinned by the lint or an eval, so the edit is a replacement, not insert-only. The fallback line `gate summary unavailable: <name>` exists (block item 3). When the `test_summary` rule fails a runner that exited 0 there are no `gate tail:` lines | Glossary GATE_EXIT, R-2 ASCII clause and R-3 print timing aligned with the delivered O-01 text (D-7). Backlog unchanged |
| 2026-12-13 | O-02 | Fix agents get the recorded summary lines and `Full gate log: <path> (read it by line ranges)`, never the log body; green 6/6 twice. SC-4 is verified by four graders (full-log line, summary line, two sentinels with a grader mutant), not two. Correction to the refine row above: the 2.4.5 bullet shares its line with a `TS_ANCHORS` string, so only its tail was replaced. Eval cost $0.33–0.37 per run (NFR-2 soft) | none — all outcomes delivered |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | triage | Method and slicing | ODD, two outcomes, deterministic O-01 first | advisor-reviewed | Lets O-01 merge alone if O-02's eval blocks |
| D-2 | 1 | Framing | Accepted with corrections: "counts" = log lines and matched failure lines; one pinned regex with fixtures replaces the "common failures" assumption; tail output defined; timing NFR replaced by structural bounds; O-01 wiring declared review-only | advisor-reviewed | Each gap was a likely gate failure |
| D-3 | 2–3 | Runway and backlog | R-1..R-5 accepted with corrections: GATE_EXIT follows the step 2 verdict; the lint executes the capture line (R-4); the summary line is never truncated; ASCII and `--name` charset; the old handoff wording is replaced, not supplemented; tail printed whenever exit ≠ 0 | advisor-reviewed | GATE_EXIT would have contradicted the `test_summary` rule |
| D-4 | 2 | Reuse the test_summary capture (pre-made decision) | Reused: the test log path is unchanged | from-input | Item text |
| D-5 | deliver/O-01 | Card decisions J-7, J-8 | J-7 = A: `GATE_EXIT` is printed whenever step 2 ends; 1 when step 2 failed with no non-zero command (the card elaborates the glossary's "0 only when step 2 passes"; glossary wording listed for refine). J-8 = B: auto-detected chains are not split (one command, logged as `test`; with `test_summary` set the non-test remainder is logged as `build`); the outcome names logs and never changes which commands run, their grouping or lock | advisor-reviewed | Splitting would lose shell state and release the lock between parts |
| D-6 | deliver/O-01 | Gate 1 | Approved after one change request: unconditional pinned `mkdir -p .agentic-backlog/gate` (with no `pre_gate` the redirect would fail), capture cases start from an empty directory, red stub helper, one mutant per helper case class, `gate-reads-test-summary` 3/3 | advisor-reviewed | The missing-directory bug would have caused spurious gate failures |
| D-7 | refine | Refine change set after O-01 | Applied: glossary GATE_EXIT widened (printed whenever step 2 ends; logged commands only; 1 when no non-zero logged command); R-2 ASCII clause reworded to the delivered character rule; R-3 print timing aligned; O-02 notes added to the Learnings Log. No reorder, split, drop, add or reshape; O-02 acceptance and the north-star unchanged. Invalidation check: none. The changes align wording with delivered, tested behaviour already recorded in D-5 | advisor-reviewed | Advisor: also align R-3; keep exact sentences out of R-5 (deferred to the card); append-only |
| D-8 | deliver/O-02 | Gate 1 | Approved after one change request: an AC-2 grader mutant (a copied prompt that pastes the log, so both sentinel graders must FAIL; it also proves `max: 0`) replaces RO-5; placement is review-only (RO-7); scratch paths in Step 2. The insert-only constraint is read as "pinned strings stay byte-identical" (J-1). The D-7 / 2026-12-13 refine claim that neither sentence is pinned was incomplete: the 2.4.5 bullet shares its line with a `TS_ANCHORS` string, so only its tail is replaced. Cost ($0.35–0.45/run, NFR-2 soft) is flagged for the PR | advisor-reviewed | Advisor: AC-2 failure path needed evidence its graders can fail |
| D-9 | deliver/O-02 | O-02 — E-1: review findings 2-1, 2-2, 3-1, 5-2 | Fixed in the handoff paragraph: "by the latest run of step 2"; the gate-report sentence now covers only step 2.2 rules other than "Nothing ran", and the step 2.1 conflict fix pass keeps its own handoff. 5-2 (smoke tag at $0.33–0.36) closed by decision: keep `smoke` (SC-5; other smoke cases also run above $0.30); flagged in the PR | advisor-reviewed | Advisor: reviewer sentence structure, so the "which" clause does not re-attach to "Nothing ran" |

## 7. Open Questions for the Requester

None.
