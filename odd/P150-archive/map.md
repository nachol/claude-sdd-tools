# Outcome Map — Optional human-run command to archive finished backlog items

**Slug:** P150-archive   **Created:** 2026-12-13   **Last refined:** 2026-12-13

## 1. Goal

### 1.1 Problem
Projects that use the file source of `agentic-backlog` keep finished items in the human-authored `backlog.md` forever. The loop must never write that file (`skills/agentic-backlog/SKILL.md`: "The loop never writes this file"; Rules: "Never write the human-authored backlog file"), so the file only grows and archiving cannot be automatic. The human needs an opt-in, human-run command that removes finished items from the backlog file and keeps a one-line record of each. The loop's state, eligibility and Reconstruction must keep working unchanged.

### 1.2 North-star Outcome
A human can archive exactly the finished items of a file backlog through one optional skill. The skill leaves the commit to the human and does not change the loop's behaviour or state.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | Lint covers the new skill's frontmatter and pins that `agentic-backlog` still never writes the backlog file and never names the new skill | `python3 -I scripts/lint_plugin.py` exits 0; removing the pinned text makes it exit non-zero | test: run lint on the branch, and on a scratch copy with the pinned text removed |
| SC-2 | Given a fixture backlog and state, the skill proposes exactly the done items and none of the decoys | Every done id matched and no decoy id matched, in a smoke case | test: smoke eval case with regex graders, `--tag smoke` |
| SC-3 | Given a confirmed proposal, the skill's move yields exactly the archive lines, the remaining backlog ids and the printed hand-over, and refuses on a failed precondition | All archive lines and remaining ids matched; no commit or PR command executed | test: smoke eval case with regex graders (plan-style reply, see R-6) |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | state.json `status: done` is the loop's complete "finished" signal, and an ODD item reaches it only when its map has no `pending` outcomes | validated | `skills/agentic-backlog/SKILL.md` "Advancing an item": SDD → `done`; ODD → `done` only with no `pending` outcomes |
| A-2 | An archived item that keeps its state.json entry is never restarted by the loop | validated | Eligibility needs a backlog section with `status: ready` **and** no state entry; Reconstruction rebuilds only missing entries, and a merged branch reconstructs to `done` |
| A-3 | An unflagged skill (no `disable-model-invocation`) can be loaded with the Skill tool in a smoke eval | validated (precedent) | `evals/backlog-remote-mode-routing/` loads the unflagged `agentic-backlog` through the Skill tool in a smoke case; O-01 confirms it for the new skill |
| A-4 | An uncommitted archive edit cannot be swept away by a loop tick when the move's preconditions hold | validated between ticks; running-tick window accepted | Tick-start step 5 salvages and hard-resets a dirty tree on a dead `inflight` entry's branch; step 7 stops on any other dirty tree. The preconditions of R-4 (clean tree, empty `inflight`, HEAD on the default branch) exclude step 5. O-02 AC-3: no write while a stage is in flight. A tick that is running but has not yet written `inflight` (Step 1 servicing, Step 3 triage) is not detected; accepted as residual risk R-h of the O-02 card (the skill and README say to run it while no tick is running) |
| A-5 | `workflow-status` stays consistent after archiving | validated | Its inconsistency checks do not cover a state entry without a backlog section; archived items still count as `done` (known, benign effect) |

## 2. Framing

### 2.1 Constraints
- **Hard:** Never run the new skill against this repository's real `backlog.md`, during delivery or in evals. Use fixture and scratch copies only.
- **Hard:** `scripts/lint_plugin.py` changes are insert-only (no removed lines).
- **Hard:** Any new lint check gets its clause in the CLAUDE.md and README lint lists, following the existing ", and the X contract (…)" pattern. Open PR #14 edits the same single lines; that conflict already exists and is the human's to resolve.
- **Hard:** No absolute home-directory paths and no other repository names in any committed file (map, cards, evidence). Use `<repo>`, `<scratch>` and generic names.
- **Hard:** All repository content is in English. Never commit `docs/` or `evals/results/`.
- **Hard:** Python runs as `python3 -I -B`.
- **Hard:** Smoke eval cases use no Bash and no Write/Edit (the eval Bash sandbox cannot start on the maintainer's machine).
- **Hard (implicit):** The skill never writes `.agentic-backlog/state.json`. Removing or changing an entry would make an archived item eligible again or trigger Reconstruction.
- **Hard:** `agentic-backlog` remains the only skill that commits, pushes or opens PRs (Git policy — scoped exception).
- **Soft:** The skill is "off by default": nothing runs it unless a human asks. Relaxing it (letting the loop run it) would break the "loop never writes the backlog file" invariant, which is a non-goal here.

### 2.2 Non-Functional Requirements
No NFRs specified. The skill handles one small markdown file and one JSON file in a single human-run session.

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Backlog file | The human-authored file-source backlog (`backlog.md` by default, or the `file:<path>` of `--source`). Each item is a `## <title>` section whose first fenced `yaml` block holds `id`, `title`, `links`, `status: ready \| hold`. |
| Done item | A section present in the backlog file whose `id` has a state.json entry with `status: done`. Nothing else counts: not a merged PR, not a `split` parent, not a SPLIT child without a section. |
| Decoy | A fixture item that looks finished but is not a done item: an ODD item with a merged outcome PR and pending outcomes, an `in-review` item, a `blocked` item with a draft PR, a `split` parent, a `hold` item, and an item with no state entry. |
| Archive file | The file that receives one line per archived item (id, title, PR). Default: `backlog-archive.md` next to the backlog file. |
| Hand-over | The exact git commands the skill prints for the human after the move (branch, add, commit, and how to open the PR). The skill never runs them. |

### 2.4 Non-goals
- The GitHub source: closed issues are already the archive there.
- Running the skill from the loop, or automatically.
- Editing, pruning or removing state.json entries, reports or branches.
- Un-archiving (moving items back into the backlog file).
- Inferring "done" from PRs, branches or `gh`.
- Committing, pushing or opening the PR from the skill.

### 2.5 Conventions
- **Language / tooling:** Markdown Claude Code plugin with small Python helpers; no build. Lint: `python3 -I scripts/lint_plugin.py` (must exit 0). Evals: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold`; cases in `evals/<case>/` (`prompt.md`, `graders/*.md`, optional `case.yaml` with `context.scaffold_script`). Python runs as `python3 -I -B`.
- **Module layout / naming:** skills in `skills/<name>/SKILL.md` (frontmatter `name`, `description`); the new skill is `skills/backlog-archive/SKILL.md`. Lint checks are `check_*` functions in `scripts/lint_plugin.py`. Smoke cases are tagged `smoke` (≤ ~$0.30, `runs: 1`, no Bash), with `allowed_tools: [Read, Glob, Grep, Skill]` and pre-computed git output written by the scaffold.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.
- **Testing:** a behaviour change is covered by an eval case that fails before the change and passes after it. Prefer deterministic graders (`regex`, `tool_used`, `file_exists`) over `llm` graders.
- **Fixtures only:** every eval and manual check uses a scaffold fixture or a `<scratch>` copy, never `<repo>/backlog.md`.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Skill kind and core architecture | An interactive, human-run, text-only skill `backlog-archive` (`skills/backlog-archive/SKILL.md`): the model reads the backlog file and state.json, applies the rule and edits the files. No Python helper. It is not an `agentic-*` skill, so the Result-block contract does not apply | Smallest surface; the selection rule lives in one place (the skill text), and that is what a no-Bash smoke case exercises. `check_result_contract` applies only to `agentic-*` and `workflow-status` | Skill plus a `scripts/backlog_archive.py` helper with lint self-tests (the rule would exist twice, and it adds a helper, a lint hook and self-tests for an optional command) |
| R-2 | Invocation model | No `disable-model-invocation` flag, so the Skill tool can load the skill in evals. The description says to use it only when a human asks to archive. "The loop never runs it" is enforced by a lint pin: `agentic-backlog` never names `backlog-archive` | SC-2 needs an eval that loads the skill; the precedent case loads an unflagged skill through the Skill tool | Flagged like the other human-invoked skills (an eval likely cannot load it; the Read-based fallback eval is unverified) |
| R-3 | Done definition and data ownership | Candidate = a section present in the backlog file whose state.json entry has `status: done`. File source only. The skill is read-only on state.json and never queries PRs. A missing state.json means nothing is proposed, and the skill says so | `done` is the loop's authoritative finished signal (A-1); a kept entry prevents restart (A-2); a state-driven rule would re-propose archived items and SPLIT children with no section | "State, or merged PR" from the input (a merged outcome PR is not done for an ODD item with pending outcomes, and smoke cases cannot query PRs); removing the state entry (makes the item look new / triggers Reconstruction) |
| R-4 | Git policy | The skill edits the working tree and **prints, never runs**, the hand-over: a branch outside `agent/`, `git add` of exactly the backlog and archive files, the commit, how to open the PR, and switching back to the default branch. Preconditions before any write: clean tree (ignoring `.agentic-backlog/`), empty `inflight` in state.json, HEAD on the default branch | Keeps "agentic-backlog is the only skill that commits" true, with no policy, README or lint change. An uncommitted archive edit makes a running loop **stop** (tick-start step 7), and the human restarts it after committing. The preconditions prevent the salvage sweep of tick-start step 5. A branch outside `agent/` is not picked up by Reconstruction or reported as an orphan by `workflow-status` | Second named exception that commits, pushes and opens the PR (changes the agentic-backlog description, Git policy section, rules and README; needs Bash/`gh`, untestable in smoke; adds auth and push-failure handling to an optional command) |
| R-5 | Archive path | Default `backlog-archive.md` next to the backlog file (repo root for the default `backlog.md`), overridable by a skill argument. The skill takes the backlog file path; the archive default derives from it. An archive path that git reports as ignored stops the move before any write | Tracked wherever the backlog file is tracked; works with any `--source file:<path>` layout | `docs/backlog-archive.md` (git-ignored in this repository and forbidden by its CLAUDE.md); a key in `agentic-backlog.yaml` (unknown keys warn in the tick report, so it pulls the loop skill, template, README and lint into scope) |
| R-6 | Test strategy | Both outcomes use plan-style smoke cases: the scaffold writes a fixture backlog, state.json and pre-computed git facts; the agent loads the skill with the Skill tool and replies in a fixed line format graded by regex (as `evals/backlog-remote-mode-routing/` does). Criterion 1 is a new insert-only lint pin; frontmatter is already covered by `check_frontmatter` | Keeps both outcomes inside the smoke gate with no Bash or Write | `needs-write` case outside the gate (never run by the gate); helper self-tests (follow the rejected helper of R-1) |

**Deferred areas** (decided per outcome card):
- **Error model:** exact messages for a missing state.json, a missing backlog file, no candidates, or a failed precondition.
- **Configuration:** argument names and form.
- **Behavioral contracts:** the exact archive line format beyond id, title and PR; the confirmation step; the form of the PR command in the hand-over (porcelain or REST, cf. `remote.mode`).
- **Edge cases:** a section without a yaml block, duplicate ids, an existing archive file (append), an empty PR field.
- **Lint pin:** wording and location of the pinned text.
- **Fixtures:** contents.
- **Documentation:** README section placement, and the CLAUDE.md/README lint-list clause.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| An unflagged skill loads through the Skill tool in a smoke eval | `evals/backlog-remote-mode-routing/` does this for `agentic-backlog` | O-01's smoke case | The fallback (flagged skill plus a Read-based eval) is unverified; rework in O-01 |
| A kept state entry prevents a restart | Eligibility rule and Reconstruction in `skills/agentic-backlog/SKILL.md` | O-02 fixture: archived ids are absent from the remaining ids, and the reply states that state.json is unchanged | The loop restarts a finished item — high |
| The R-4 preconditions prevent the salvage sweep | Tick-start steps 5 and 7; Salvage-and-restore (`git reset --hard`, `git clean -fd`) | O-02 failure-path case with a non-empty `inflight` | A human archive edit is reverted into a salvage patch — medium |
| `status: done` is the complete finished signal | "Advancing an item" | O-01 fixture with the ODD decoy (merged outcome PR, pending outcomes) | Done items are missed or extra ones proposed — medium |
| A plan-style reply reflects the real edit | Precedent eval approach | Optional manual run with Write on a `<scratch>` copy | A write bug escapes the gate — low, because the human reviews the diff before committing |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | Walking skeleton: asked to archive a file backlog, `backlog-archive` proposes exactly the sections present in the backlog file whose state is `done` (id, title, PR) and names the resolved archive file. With no state.json it proposes nothing and says so. Lint pins that `agentic-backlog` never writes the backlog file and never names the skill | Lint exits 0 and fails when the pinned text is removed; a smoke regex case matches every done id and no decoy id; the missing-state case matches the "nothing to propose" reply | — | delivered | high |
| O-02 | On confirmation, the skill moves the proposed sections (removed from the backlog file, one line each appended to the archive file), leaves state.json untouched, and prints the R-4 hand-over. It refuses before any write when a precondition fails or the archive path is ignored | A plan-style smoke regex case matches the archive lines, the remaining ids, and the branch/add/commit hand-over for exactly the two files; a failure-path case matches the refusal | O-01 | delivered | medium |

Status ∈ `pending | in-progress | delivered | dropped`. Risk ∈ `high | medium | low`. Dependencies are outcome IDs, comma-separated, or `—`.

**Accepted walking-skeleton deviation:** O-01 exercises R-1, R-2, R-3, R-5 (it names the resolved archive file) and R-6 (scaffold fixture, Skill tool, regex graders). Only R-4 (Git policy hand-over and preconditions) is first exercised in O-02, because the input caps the map at two outcomes and the hand-over only exists after a move.

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| FR-1 | Propose the done items (state `done`, section present) | O-01 |
| FR-2 | Move them to the archive file as one line each (id, title, PR) | O-02 |
| FR-3 | Hand over the change (printed commands, never run) | O-02 |
| SC-1 | Lint: frontmatter covered, pin on `agentic-backlog` | O-01 |
| SC-2 | Smoke eval: exactly the done items | O-01 |
| SC-3 | Smoke eval: the move and its refusal | O-02 |
| C-1 | Off by default; the loop never runs it (lint pin) | O-01 |
| C-2 | Reconstruction keeps working (state.json untouched) | O-02 |
| C-3 | Never run against the real backlog (fixtures only) | O-01, O-02 |
| C-4 | Lint insert-only; CLAUDE.md/README lint-list clause | O-01 |
| C-5 | No absolute home-directory paths or repository names; English; no `docs/` commits | O-01, O-02 |
| — | GitHub source | non-goal |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-13 | O-01 | An unflagged plugin skill loads through the Skill tool in a smoke eval (A-3 holds for `backlog-archive`); a scaffold-written, git-excluded `.agentic-backlog/state.json` reaches the eval workspace; review found edge rules no eval covers (duplicate ids, same-file path normalization, unreadable backlog file), now fixed in the skill text | none — O-02 reuses the fixture pattern (real state path plus pre-computed git facts) and keeps the skip-line order and `<n>` rule in its archive format |
| 2026-12-13 | O-02 | The eval harness removes Write, Edit and Bash from the session, so a plan-style dry run grades the move path; `allowed-tools` pre-approves and never restricts, so the skill's Rules are its only guard; A-4 holds between ticks (AC-3), but a running tick that has not yet written `inflight` is invisible to the skill (R-h); `## ` headings inside fenced blocks need a fence rule in a skill that deletes by section boundary (the loop's file-source rule shares the ambiguity) | A-4 status → validated between ticks, running-tick window accepted (Gate 2, D-24); no backlog change: every outcome is delivered; the fence-rule ambiguity in the loop's file-source rule is a candidate follow-up item outside this map |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Framing gate: restatement, assumptions, contradictions, classification, constraints, north-star, glossary, NFRs, non-goals | Framing as in sections 1–2 | advisor-reviewed | Advisor required verifying A-1 and A-2 in the loop text (done), classifying "off by default", "Reconstruction keeps working" and "two outcomes", making SC-1 a test, wording SC-3 neutrally, and adding the CLAUDE.md constraints |
| D-2 | 2 | Decision Area classification | Runway R-1–R-6; the deferred and N/A areas as listed in section 3 | advisor-reviewed | Advisor added core architecture as a runway area, reclassified concurrency from N/A to deferred precondition (later promoted into R-4), and required every checklist area classified |
| D-3 | 2 | Git policy: second exception, or human commits? | R-4: print, never run, the hand-over; preconditions clean tree, empty `inflight`, default branch; branch outside `agent/` | advisor-reviewed | Advisor: a dirty tree stops (does not pause) the loop; step 5 salvage would sweep an edit on a dead entry's branch; keep the PR command form out of the acceptance (REST mode) |
| D-4 | 2 | Archive path | R-5: sibling `backlog-archive.md` plus an argument; an ignored path stops before any write | advisor-reviewed | Advisor: "already tracked" holds only where the backlog file is tracked; the ignored-path rule gives O-02 a failure path |
| D-5 | 2 | Core architecture: text-only or helper? | R-1: text-only skill, no helper | advisor-reviewed | The rule would otherwise live twice; no-Bash smoke exercises the text |
| D-6 | 2 | Test strategy for the move outcome | R-6: plan-style smoke case graded by regex | advisor-reviewed | Advisor: O-01 already uses this mechanism; the gap to a real write is low impact because the human reviews the diff |
| D-7 | 2 | Invocation flag | R-2: unflagged; lint pin that `agentic-backlog` never names the skill | advisor-reviewed | Advisor: the precedent eval already loads an unflagged skill; the flagged fallback is unverified |
| D-8 | 1–2 | Definition of done | R-3: backlog section present **and** state `status: done`; read-only on state.json; missing state.json → nothing proposed | advisor-reviewed | Overrides the input's "or merged PR"; a state-only rule would re-propose archived items and SPLIT children |
| D-9 | 2 | Does the Result-block contract apply? | No: the skill is not `agentic-*` | from-evidence | `check_result_contract` applies only to `agentic-*` and `workflow-status` |
| D-10 | 1 | Scope of sources | File source only; GitHub source is a non-goal | advisor-reviewed | Reviewed with D-1; closed issues already archive GitHub items |
| D-11 | 1 | Use the real `backlog.md`? | Never; fixtures and `<scratch>` copies only | from-input | Input constraint |
| D-12 | 1 | Lint change style | Insert-only | from-input | Input constraint |
| D-13 | 1 | Lint-list documentation | Add the clause in CLAUDE.md and README for the new check | from-input | Input constraint; the conflict with PR #14 is the human's |
| D-14 | 3 | Number of outcomes | Two: propose, then move and hand over | from-input | Triage shape in the input; the walking-skeleton deviation (R-4 first exercised in O-02) is accepted and logged |
| D-15 | 3 | Slicing gate: backlog, ordering, traceability | O-01 (propose + lint pin), O-02 (move + hand-over) | advisor-reviewed | Advisor: O-01 also exercises R-6 and should name the archive file (R-5); keep backlog cells to one line |
| D-16 | 1 | Does criterion 1 need new frontmatter lint code? | No; `check_frontmatter` globs `skills/*/SKILL.md`; only the pin is new | from-evidence | `scripts/lint_plugin.py` `check_frontmatter` |
| D-17 | deliver/O-01 | Card just-in-time decisions J-1–J-9 (arguments, state path, output lines, messages, edge cases, lint pin, fixtures, docs placement, allowed tools) | As written in the O-01 card, section 4; no PENDING decision surfaced | advisor-reviewed | outcome-agent settled each one from the map runway and the precedent eval; J-1 had a real alternative (`--source file:<path>`), so the set was reviewed at Gate 1 (D-18) |
| D-18 | deliver/O-01 | Gate 1: approve the O-01 card? | Approved after one change request: every criterion has a defined red (grader-mutant probes for the not_contains graders, AC-6 moved to Close-stage regression checks, AC-2 base rows stated), mutant runner scratch dir from an argument, lint and eval commands as the repo requires, baseline sha instead of `main`, weak-green escalates instead of BLOCKED | advisor-reviewed | Advisor: no split, no runway conflict; J-1–J-9 consistent with R-1/R-2/R-3/R-5/R-6; evals run only by the orchestrator to respect the budget |
| D-19 | deliver/O-01 | Scoped Review: change the card Contract (5.1) to fix the 4 findings? | Yes: duplicate-id skip lines after the propose lines (and before the no-candidates line), `<n>` counts propose lines only; same-file rule after path normalization; unreadable backlog file → missing-backlog-file line; README Output line names the skip line. Recorded as a deviation | advisor-reviewed | Applied before the consultation and reviewed afterwards: the three clarifications are sound; no message line, rule phrase, grader or eval file changed; green re-run 3/3 + 3/3 |
| D-20 | deliver/O-01 | Gate 2: backlog changes from the O-01 learnings? | None. O-02 stays pending and eligible as one slice; it carries the skip-line order, the `<n>` rule and path normalization into its archive format | advisor-reviewed | No learning touches the runway or north-star; no refine recommended |
| D-21 | deliver/O-02 | Card just-in-time decisions J-1–J-9 (confirmation, O-01 prefix, tools, git facts, precondition order, plan/move/dry run, archive line and hand-over, fixtures, no lint change) | As written in the O-02 card, section 4; no PENDING decision surfaced | advisor-reviewed | J-1 (confirm word plus the exact id set), J-4 (human-given command output counts when Bash is absent) and J-6 (dry run without Write/Edit) exist for the no-Bash smoke cases; advisor: acceptable under R-6. J-9: no lint change, so no lint-list clause change |
| D-22 | deliver/O-02 | Gate 1: approve the O-02 card? | Approved after one change request: Step 2 also fixes the README Plugin Structure comment; R-g gets trace evidence (init tool list, Write/Edit/Bash call count); R-d gets evidence from the O-01 regression replies (question line, no move lines) | advisor-reviewed | Advisor: no split, no runway conflict; the 5.1 frontmatter passes lint on a `<scratch>` copy; the eval harness removes Write, Edit and Bash from the tool list (init event of a kept O-01 trace), so the dry-run premise holds; evals run only by the orchestrator to respect the budget |
| D-23 | deliver/O-02 | Scoped Review: change the card Contract to fix the 8 findings? | Yes: skill text edits A–F (fence rule with unclosed fence → never proposed; present, affirmative `confirm` only; cannot check without a derivable default branch; stop rule split from the write-failed path; each remaining id once; re-read and re-propose after a later `confirm` reply), J-3/R-g wording (`allowed-tools` pre-approves, the Rules restrict), two frozen graders strengthened with probes H10–H12. Recorded as a deviation | advisor-reviewed | Advisor: replace "an unclosed fence runs to the end of the file" by "never proposed" (it would delete later items); keep the O-01 step 4 sentence byte-identical; check the new graders against the kept red and green traces before paying for re-runs (done: anchored `handover-commit` fails the red reply, matches all green replies); run the paid evals once on the final text |
| D-24 | deliver/O-02 | Gate 2: backlog changes from the O-02 learnings? | No backlog change (no pending outcome remains). A-4 (section 1.3, framing) updated to "validated between ticks; running-tick window accepted" with the R-h evidence. R-4's rationale and the 3.1 salvage row are not touched here; their wording is listed as a refine recommendation | advisor-reviewed | Advisor: A-4 is neither runway nor north-star, so its status may change here; keep R-h and the loop's fence ambiguity out of the known issues (residual risk and an out-of-map follow-up) |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| 1 | Should a merged PR alone count as "done"? | No: only state `status: done` with a section present (an ODD item with a merged outcome PR may have pending outcomes) | An SDD item merged but not yet advanced by a tick is archived one tick later than expected; low |
| 2 | Must the skill open the PR itself? | No: it prints the hand-over and the human runs it, so `agentic-backlog` stays the only committing skill | If an unattended archive is required, a second Git-policy exception must be added (description, Git policy section, README); medium |
| 3 | Is `docs/backlog-archive.md` required as the default path? | No: the default is `backlog-archive.md` next to the backlog file, overridable by an argument | A project expecting `docs/` passes the argument; low |
| 4 | What should happen when state.json is missing (it is machine-local and git-excluded)? | Nothing is proposed and the skill says so; it never infers done from PRs | Archiving needs a machine where the loop has run (or a tick to reconstruct state first); low |
