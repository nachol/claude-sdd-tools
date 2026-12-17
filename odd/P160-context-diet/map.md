# Outcome Map — Leaner loop context

**Slug:** P160-context-diet   **Created:** 2026-12-17   **Last refined:** 2026-12-17

## 1. Goal

### 1.1 Problem
Every `agentic-backlog` tick, and every eval case that invokes the loop skill, loads all of `skills/agentic-backlog/SKILL.md`: 126,717 bytes and 850 lines at `v1.5.0`. Much of that text is read only on some ticks. Examples are the quality gate (only delivery ticks), the REST fallbacks (only when a primary command fails or `remote.mode: rest`), in-flight reconciliation (only when `state.json` has an `inflight` entry) and the GitHub source (only with `--source github`). Claude Code's memory documentation says longer instruction files cost more context and are followed less, and it advises loading a rule only when it applies. The evidence is P150-scan: a rule written in this skill was skipped, and its case passed 2 of 10 runs (odd/P150-scan/map.md D-8). Two more costs add to this. The agents load the long `references/defensive-programming.md` (12,795 bytes) by default. The CLAUDE.md lint bullet lists every contract in one sentence and caused merge conflicts in PR #14 and PR #15. Why now: 1.5.0 has shipped, which this item was waiting for.

### 1.2 North-star Outcome
The loop's core skill is at most half its 1.5.0 size, and lint enforces that ceiling. Every moved section is loaded on demand under a lint-pinned trigger. No existing eval case fails or is weakened.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | Core skill size halved, with a ratchet | `wc -c skills/agentic-backlog/SKILL.md` ≤ 63,358 bytes (⌊126,717 / 2⌋). Lint exits 1 when the file is larger than the ceiling constant | test: lint passes on the final tree. A temporary copy padded past the ceiling makes lint report the ceiling problem (lint self-test) |
| SC-2 | Each moved section has a trigger pin | For every section listed in the README layout table, the core keeps a stub heading with the original name and one trigger sentence that names the reference file and when to read it. Lint fails if the stub, the sentence or the file is missing | test: lint on-demand check plus its self-test on a mutant copy with the trigger sentence removed |
| SC-3 | No eval case broken or weakened | `claude plugin eval . --tag smoke --ablation none --runs 1` is all green after each outcome. `git diff v1.5.0 -- evals/*/prompt.md` shows no raised `max_turns`, no widened `allowed_tools` and no removed grader for the pre-existing cases, unless a Decision Log row allows it. Each smoke case stays ≤ ~$0.30 | demonstration: smoke eval run recorded in each card's Delivery Record; inspection of the eval diff by quality-gate-agent |
| SC-4 | One-sentence lint bullet | CLAUDE.md's lint bullet is one sentence that names the lint command and `references/lint-contracts.md`. Lint fails when that file omits any check number of the module docstring, and when the docstring omits a `check_*` function that `main()` calls | test: lint check plus self-test with a mutant reference missing one number |
| SC-5 | README maps moved sections | The README has a table with one row per moved section (original heading → reference file → when the loop reads it), matching the lint registry exactly | test: the on-demand lint check compares README rows with its registry |
| SC-6 | Agents load a one-page checklist by default | Each agent and skill that loads `references/defensive-programming.md` by default loads `references/defensive-programming-checklist.md` instead (≤ 5,000 bytes). The long file is named only for the steps that need it | inspection + lint (`${CLAUDE_PLUGIN_ROOT}` paths resolve); the `qga-*` and delivery smoke cases stay green |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | The 1.5.0 core size is 126,717 bytes | validated | `git show v1.5.0:skills/agentic-backlog/SKILL.md \| wc -c` = 126,717. The file on `main` is unchanged since `cc588d2` |
| A-2 | A model in an eval case, reading the skill via the Skill tool, follows a stub's pointer and Reads `${CLAUDE_PLUGIN_ROOT}/references/<file>.md` within the existing `max_turns` | validated for O-01 (see Learnings Log); assumed for later sections | Agents already read `${CLAUDE_PLUGIN_ROOT}/references/*.md` (quality-gate-agent → contract-sweep.md; delivery skills → inline-roles.md). Not measured for loop-skill eval cases. O-01 falsifies it. Highest risk: `gate-step1-lint-segment` has `max_turns: 12` (O-02) |
| A-3 | Moving text out of the core makes the loop follow its rules at least as well as before | assumed (accepted risk) | Claude Code memory docs (cited in the input). P150-scan D-8 shows that some behaviour stays best-effort whatever the text says |
| A-4 | Naming only the REST fallbacks, tick-start in-flight reconciliation and the GitHub source cannot reach SC-1 | validated | Section byte sizes measured at `v1.5.0`: in-flight reconciliation + salvage ≈ 9.7 KB, GitHub source 1.9 KB, REST-fallback material ≈ 7 KB (part of Remote operations, 13.3 KB). That is ≈ 19 KB of the ≈ 63 KB needed. Quality gate is 25.2 KB, Emission points 8.5 KB, Failure handling 7.0 KB, Pacing 3.2 KB |
| A-5 | `scripts/lint_plugin.py`'s docstring numbers only checks 1–15. PR-servicing, remote-mode, endpoint-keys, gate-output, artifact-notes and backlog-scan are unnumbered or missing | validated | `scripts/lint_plugin.py` lines 1–52 against `main()` (19 `check_*` calls besides `check_manifest`) |
| A-6 | A moved section's lint assertions can be kept unchanged by retargeting the file a check reads, including position-based ones | assumed | The checks read their file via module constants (`RM_SKILL`, `PS_SKILL`, `CG_SKILL`, `GO_SKILL`, `TS_SKILL`, `EVENT_SKILL`, `LS_SKILL`, `SV_BACKLOG`, `AN_SKILL`, `BSCAN_SKILL`, `BA_LOOP_SKILL`). O-01 falsifies it for positional pins (REST-mode paragraph) |

## 2. Framing

### 2.1 Constraints
- **Hard:** O-01 is the thinnest slice that proves on-demand loading survives the evals. It moves ONE section into a `references/` file, adds the lint pin for when the loop reads it, and adds the core-size ceiling to the lint as a ratchet (set at the size after O-01, tightened by later outcomes). Later outcomes reach the 50% target.
- **Hard:** for each moved section, the map names the smoke case(s) that exercise it. A section without smoke coverage gets a new no-Bash case, or is declared review-only here.
- **Hard:** a new grader that checks the agent read the reference (`tool_used` on Read) counts as best-effort behaviour (P150-scan D-8). It is measured over several runs before its case is tagged `smoke`; otherwise the case is tagged `manual`.
- **Hard:** existing eval cases are not loosened to pass. Raising `max_turns`, widening `allowed_tools` or going over the ~$0.30 smoke cost cap counts as weakening, unless a Decision Log row decides it explicitly.
- **Hard:** lint pins are moved, never dropped. Every check that pins text of `skills/agentic-backlog/SKILL.md`, including positional ones (REST-mode paragraph, conflicts bullet, cheap-gate blocks, `Plugin version` as the last Result field), keeps all its assertions when retargeted.
- **Hard:** the CLAUDE.md one-sentence outcome comes after the split outcomes, and its check derives the list of numbered checks from the lint module docstring.
- **Hard:** the core keeps the arguments, the tick algorithm and the Result block (input change 1).
- **Hard (repository):** no Bash in smoke cases; `needs-bash` / `needs-write` cases are not in the gate; the lint must exit 0; the lint uses only the standard library; all content is in English; `docs/` and `evals/results/` are never committed.
- **Soft:** the moved sections are the ones the input names. Trade-off if relaxed: SC-1 needs more sections to move (D-1, D-9), so the Quality gate and other sometimes-read sections move too.
- **Soft:** "one page" for a checklist. It is set at ≤ 5,000 bytes. Trade-off if relaxed: a longer checklist keeps more rules but saves less context.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Context cost | Core loop skill size | ≤ 63,358 bytes at the end of the map; each moved outcome lowers the ceiling constant to the new size | lint ceiling check |
| NFR-2 | Eval cost | Each smoke case's cost | ≤ ~$0.30 per run (CLAUDE.md cap) | eval results of the smoke run, recorded in each Delivery Record |
| NFR-3 | Eval budget | `max_turns` and `allowed_tools` of pre-existing cases | unchanged versus `v1.5.0` | inspection of `git diff v1.5.0 -- evals/` |
| NFR-4 | Checklist size | One-page agent checklist | ≤ 5,000 bytes | inspection (O-06 decides whether lint pins it) |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Core skill | `skills/agentic-backlog/SKILL.md` after the split: arguments, the tick algorithm, the Result block, the Rules, and the stubs of moved sections |
| Moved section | A section (or a named part of one) of the 1.5.0 core whose text now lives in a `references/backlog-<topic>.md` file |
| Stub | The heading of a moved section, kept in the core under its original name, plus the trigger sentence. It keeps in-repo anchors and eval prompts that name the section valid |
| Trigger sentence | One sentence in the core that names the reference file (`${CLAUDE_PLUGIN_ROOT}/references/…`) and the condition under which the loop must read it before acting |
| Ceiling | The byte limit for the core skill, held as a constant in `scripts/lint_plugin.py`. Ratchet: an outcome may only lower it |
| Retargeted pin | A lint assertion that keeps its exact text and order rules but reads the reference file instead of the core |
| Review-only section | A moved section that no smoke case exercises and that is not given a new case. Its correctness rests on the lint pins and review. Declared in this map |
| One-page checklist | A ≤ 5,000-byte reference that agents load by default instead of the long reference it summarises |

### 2.4 Non-goals
- Rewording loop rules or changing loop behaviour. Text moves verbatim except for stub, link and trigger edits.
- Splitting skills other than `agentic-backlog`, or shortening `README.md`.
- Making best-effort behaviours (for example P150-scan's header scan) reliable.
- Changing the eval framework, the smoke tag rules or the cost cap.
- Releasing a version or bumping `plugin.json` (a separate release item).
- Changing what the lint checks, beyond moving its pins and adding the ceiling, on-demand and lint-contracts checks.

### 2.5 Conventions
- **Language / tooling:** a markdown plugin with no build. Lint: `python3 -I scripts/lint_plugin.py` (standard library only, must exit 0). Evals: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold`. Helper scripts are in `scripts/agentic_*.py`.
- **Module layout / naming:** skills are in `skills/*/SKILL.md`, agents in `agents/*.md`, shared references in `references/`, eval cases in `evals/<case>/` (`prompt.md`, `graders/*.md`, optional `case.yaml`). New loop references are named `references/backlog-<topic>.md` (D-3). Lint checks are `check_<contract>()` functions called from `main()`, and each has a numbered docstring entry (D-5).
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.
- Acceptance tests for a behaviour change are new or updated eval cases. Graders should be deterministic (`regex`, `tool_used`, `file_exists`). `smoke` only if the case is cheap, no-Bash and `runs: 1`.
- Lint checks that take strings or blocks from skill text self-test on mutant copies in a temporary directory.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Where moved text lives | One file per moved section, `references/backlog-<topic>.md`, at the plugin's `references/` level | Required by the input (`references/`). One file per trigger means a tick reads only what its condition needs. The prefix groups the loop's files | One combined `references/agentic-backlog-extras.md` (every trigger loads all of it, which defeats the diet); `skills/agentic-backlog/references/` (goes against the input, and `${CLAUDE_PLUGIN_ROOT}/references/` is the established path the lint resolves) |
| R-2 | How the core points to moved text | Keep a stub heading with the original section name, plus one trigger sentence (file + condition) placed where the tick algorithm first needs it | Eval prompts that say "read the section X" stay byte-identical (no weakening), and they now also test that the pointer is followed. Anchors from other sections and files (`#remote-operations`, `#quality-gate`, ...) still resolve under lint check 5 | Delete the headings and edit the eval prompts to name the files (changes pre-existing cases, hides whether pointers are followed, breaks anchors); inline `@`-includes (not a Skill-tool feature; the whole text would load again) |
| R-3 | How lint pins follow moved text | Every existing check keeps its assertions and only changes the file it reads (its module constant), including positional assertions, now checked inside the reference file. A new registry-driven **on-demand check** pins, for each moved section: the stub in the core, the trigger sentence, that the file exists, and the matching README row | Satisfies "moved, never dropped" with the least code churn. One registry gives a single source for SC-2 and SC-5 | Rewrite each check to search both files (weakens positional pins: text could drift between files); a generic "section exists somewhere" check (drops assertions) |
| R-4 | Size metric and ratchet | UTF-8 byte count of the core, compared with a `CORE_CEILING_BYTES` constant in the lint. O-01 sets it to the post-O-01 size. Each later moving outcome lowers it to its new size. The last moving outcome sets it ≤ 63,358 | Bytes are deterministic and track context cost better than lines. A ratchet stops regrowth between outcomes | Line count (850 lines, but line lengths vary from 50 to 900+ bytes); a fixed 63,358 ceiling from O-01 (lint would fail until the last outcome, against the input's ratchet constraint) |
| R-5 | Source of the lint-contract list | The `scripts/lint_plugin.py` module docstring is the source. Every `check_*` that `main()` calls gets a docstring number (the unnumbered contracts are numbered). `references/lint-contracts.md` lists each number, and lint compares them both ways | Follows the triage constraint (derive from the docstring). Also closes the gap that the docstring misses six contracts (A-5) | A hand-kept list in CLAUDE.md (the cause of the PR #14 / #15 conflicts); deriving from `main()` only (no human-readable description to compare against) |
| R-6 | Agent checklist pattern | `references/defensive-programming-checklist.md` (≤ 5,000 bytes) is the default load. The long `defensive-programming.md` stays the full rule set and is named only at the steps that need it. The checklist links to it | Same on-demand principle as the loop split. One checklist covers the one long reference shared by 5 agents and 3 skills | A checklist per agent (duplication, drift); shortening the long file itself (loses detail the gate and review need) |

**Deferred areas** (decided per outcome card): the exact split boundary inside Remote operations (which paragraphs and columns count as REST-fallback material); exact trigger-sentence wording and placement; each reference file's name and intro; how relative links inside moved text are rewritten (`#project-config` → `../skills/agentic-backlog/SKILL.md#project-config`); the registry's data shape in the lint; the wording and graders of the new no-Bash case; which steps keep naming the long defensive-programming file; the README table's location; the lint-contracts reference's format.

N/A areas: public API shape, error model, concurrency, persistence, security. This is a markdown plugin, and the only "API" is the files and lint messages decided above.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| A-2: eval models follow a stub pointer and Read the plugin reference within the unchanged `max_turns` | Agents read `${CLAUDE_PLUGIN_ROOT}/references/*` today (quality-gate-agent, delivery skills) | O-01: run `backlog-remote-mode-routing` and `backlog-endpoint-keys` unchanged against the split skill (smoke run), then 3 runs each | High: the R-2 stub approach fails. Fallback: make the trigger sentence stronger. Raising `max_turns` is not allowed without a Decision Log row (constraint) |
| A-6: positional pins survive retargeting | Checks read via module constants | O-01: retarget `check_remote_mode_contract` / `check_endpoint_keys_contract` to the reference and run lint plus its mutant self-tests | Medium: checks need a refactor, which adds work to O-02 (cheap-gate blocks, gate-output capture line) |
| A-4: reaching SC-1 needs the Quality gate to move | Section byte sizes measured at `v1.5.0` | Sum the sizes after O-03; if > 63,358 + remaining candidates, re-plan in refine | Low: changes only which sections O-05 moves |
| The `gate-step1-lint-segment` case (`max_turns: 12`) stays within budget with one more Read | Today the case reads the skill once | O-02: smoke run plus 3 runs of that case | High for O-02: if it fails, the gate keeps step 1 in the core, or a Decision Log row decides the budget |
| A one-page checklist keeps everything the `qga-*` cases need | `qga-catches-weakened-test` depends on failure-path and test-integrity rules | O-06: run the four `qga-*` smoke cases plus the delivery smoke cases | Medium: the checklist grows, or the gate step keeps the long file |

## 4. Outcome Backlog

Smoke coverage per moved section is named in each row ("Covered by").

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | Walking skeleton: the REST-fallback material of "Remote operations" (fallback-retry intro, REST-mode rule, ready/draft endpoint paragraph, REST-fallback column) moves to `references/backlog-rest-fallbacks.md`. The core keeps the "Remote operations" stub, the primary commands and a trigger sentence (read the file when a primary command fails or `remote.mode` is not `gh`). Lint gains the registry-driven on-demand check and the `CORE_CEILING_BYTES` ratchet set at the post-O-01 size. `check_remote_mode_contract`, `check_endpoint_keys_contract` and the REST-row part of `check_loop_state_contract` are retargeted with every assertion kept. The README gains the layout table with its first row. Covered by: `backlog-remote-mode-routing`, `backlog-endpoint-keys`, `backlog-reconstructs-from-pr-block` (all unchanged) | Lint exits 0. It exits 1 on a mutant without the trigger sentence, on a core above the ceiling, and on a REST-mode paragraph that is not the next paragraph after the reference's intro. The three smoke cases pass unchanged | — | delivered | high |
| O-02 | The "Quality gate" section moves to `references/backlog-quality-gate.md`, with a stub and a trigger sentence (read it before running the gate on a committed delivery stage). The test-summary, gate-output, cheap-gate (executed blocks), scoped-verification (gate part), artifact-notes and inline-roles pins of the gate are retargeted with all assertions. The ceiling is lowered. Covered by: `gate-cheaper-regates`, `gate-fix-pass-handoff`, `gate-reads-test-summary`, `gate-step1-lint-segment` (all unchanged) | Lint exits 0, and exits 1 on a mutant gate file missing the pinned capture line. The four gate smoke cases pass unchanged within their current `max_turns` | O-01 | pending | high |
| O-03 | The in-flight part of "Tick start — reconciliation and preconditions" (live-owner decision onward, plus "Salvage-and-restore") moves to `references/backlog-inflight-reconciliation.md`, with a trigger sentence (read it when `state.json` has an `inflight` entry). The ceiling is lowered. Covered by: a new no-Bash case `backlog-tick-start-inflight` (pre-computed `state.json` with a dead and a live in-flight entry; answer-line regex graders). It is tagged `smoke` only after 3/3 green runs, otherwise `manual`. Any `tool_used` Read grader stays out of the smoke gate unless measured over ≥ 3 runs (D-8 lesson) | The new case gives the correct dead/live and salvage decision for both entries. Lint exits 1 on a mutant without the trigger sentence. All smoke cases stay green | O-01 | pending | medium |
| O-04 | "GitHub source" and "Event log → Emission points" move to `references/backlog-github-source.md` and `references/backlog-event-emission.md`, with trigger sentences (read them when the source is `github:`, and before emitting an event). `check_loop_state_contract` (GitHub-source pins) and `check_event_log_contract` (status and stage lists) are retargeted with all assertions. The ceiling is lowered. Review-only: no smoke case exercises either section, which are pinned by checks 9 and 15 (D-10) | Lint exits 0, and exits 1 on a mutant emission file whose status list differs from `scripts/agentic_events.py schema`. All smoke cases stay green | O-01 | pending | medium |
| O-05 | The remaining sometimes-read sections ("Failure handling" with "Infra failures" and "CI failures", "Pacing", and more of the card's choosing, such as "Step 1b — Resume unblocked items") move to `references/backlog-*.md` files until the core is ≤ 63,358 bytes. `CORE_CEILING_BYTES` is set to the final size (≤ 63,358). Covered by: `gate-fix-pass-handoff` (Failure handling step 1). Pacing is review-only. Any other section the card moves has its smoke case named in the card, or is declared review-only in a Learnings / Decision Log row | `wc -c` of the core is ≤ 63,358. Lint exits 1 on a core one byte above the ceiling. All smoke cases stay green | O-02, O-03, O-04 | pending | medium |
| O-06 | Agents and skills that load `references/defensive-programming.md` by default (plan, outcome, implement, quality-gate and review agents; odd-map, odd-deliver and agentic-backlog skills) load `references/defensive-programming-checklist.md` (≤ 5,000 bytes) instead. The long file is named only at the steps that need it. Covered by: `qga-catches-weakened-test`, `qga-artifact-notes-pass`, `qga-artifact-notes-fail`, `qga-lists-every-contract-claim`, `agentic-implement-reports-*`, `implement-scoped-verification*`, `odd-deliver-scoped-verification*` (all unchanged) | Every `${CLAUDE_PLUGIN_ROOT}` path resolves (lint exits 1 on a misnamed checklist path). The checklist is ≤ 5,000 bytes. The listed smoke cases pass unchanged | O-01 | pending | medium |
| O-07 | CLAUDE.md's lint bullet becomes one sentence that names the lint command and `references/lint-contracts.md`. Every `check_*` that `main()` calls is numbered in the module docstring. The reference lists every number. A new lint check fails when the reference misses a docstring number, or when the docstring misses a called check. Review-only for evals: no agent behaviour changes | Lint exits 0, and exits 1 on a mutant reference missing one number and on a mutant docstring missing a called check. CLAUDE.md's bullet is one sentence | O-05, O-06 | pending | low |

Status ∈ `pending | in-progress | delivered | dropped`. Risk ∈ `high | medium | low`. Dependencies are outcome IDs, comma-separated, or `—`.

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| Change 1 (split the loop skill: core = arguments, tick algorithm, Result block) | Split the loop skill | O-01, O-02, O-03, O-04, O-05 |
| Change 1 (named sections: tick-start reconciliation when in flight, GitHub source, REST fallbacks) | The three sections the input names | O-03, O-04, O-01 |
| Change 2 (one-page agent checklists) | Agent checklists | O-06 |
| Change 3 (one-sentence lint bullet, contract list in a reference) | CLAUDE.md bullet | O-07 |
| SC-1 | Core ≤ half of 1.5.0, with lint ceiling | O-01 (ratchet), O-02–O-04 (tighten), O-05 (≤ 63,358) |
| SC-2 | Trigger pin per moved section | O-01 (check), O-02, O-03, O-04, O-05 (rows) |
| SC-3 | No eval broken or weakened | every outcome (smoke run per Delivery Record); O-03 adds a case |
| SC-4 | One-sentence bullet + lint-contracts reference check | O-07 |
| SC-5 | README maps moved sections | O-01 (table and check), O-02–O-05 (rows) |
| SC-6 | One-page checklist loaded by default | O-06 |
| NFR-1 – NFR-3 | Size, eval cost, eval budget | O-01 – O-05 |
| NFR-4 | Checklist ≤ 5,000 bytes | O-06 |
| Constraint: lint pins moved, never dropped | — | O-01, O-02, O-03, O-04, O-05 |
| Constraint: CLAUDE.md outcome after the splits | — | O-07 (depends on O-05, O-06) |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-17 | O-01 | A-2 holds for Remote operations: with the stub and trigger sentence, `backlog-remote-mode-routing` and `backlog-endpoint-keys` passed 3/3 runs each and `backlog-reconstructs-from-pr-block` 1/1, unchanged. A-6 holds only partly: each positional check needed a per-assertion file split, and pins that span core and reference (table rows, link anchors) must keep both sides; check 5 now validates cross-file `.md` anchors. The three cases cost $0.31–$0.36 per run before O-01 (above NFR-2's ~$0.30) and $0.33–$0.37 after. Lint self-tests should mutate a fixture, not the real tree. The O-01 row's "`remote.mode` is not `gh`" means "not `auto`". Ceiling now 117,821 bytes | A-2 → validated for O-01's section; A-6 → partly validated (expect per-assertion splits in O-02); NFR-2 threshold vs. measured baseline: refine recommended |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Framing batch: restatement, assumptions, classification, constraints, success criteria, glossary, NFRs, non-goals | As written in sections 1–2. Input classification: changes 1–3 = functional requirements; "core keeps arguments, tick algorithm, Result block" = constraint (hard); "`references/` files" = pre-made design decision (accepted, R-1); success criteria 1–5 = NFR / deliverables (SC-1 – SC-5); README mapping = deliverable; triage-review statements = hard constraints | self-decided | No advisor configured. Each sub-item is backed by evidence in section 1.3 |
| D-2 | 1 | Contradiction: the three named sections (≈ 19 KB) cannot reach SC-1 (≈ 63 KB to move) | The named list is read as examples of "what a tick reads only sometimes". The Quality gate and other sometimes-read sections also move. SC-1 is the binding criterion | self-decided | Byte sizes measured at `v1.5.0` (A-4). Recorded as open question Q-1 |
| D-3 | 1 | SC-1 metric: bytes or lines | UTF-8 bytes. Target ⌊126,717 / 2⌋ = 63,358 | self-decided | Line lengths vary from 50 to 900+ bytes, so bytes track context cost. Open question Q-2 |
| D-4 | 1 | SC-4 "every numbered check" while the docstring leaves six contracts unnumbered | Number every `check_*` called by `main()` in the docstring (O-07), then compare the reference with the docstring | from-evidence | `scripts/lint_plugin.py` docstring versus `main()` (A-5). Satisfies the triage ordering constraint |
| D-5 | 2 | Decision Area classification | Runway: core layout (R-1), pointer mechanism (R-2), lint pin structure (R-3), size metric (R-4), lint-contract source (R-5), checklist pattern (R-6). Deferred: listed under section 3. N/A: API shape, error model, concurrency, persistence, security (markdown plugin) | self-decided | No advisor configured |
| D-6 | 2 | R-1 file location and granularity | One file per section, `references/backlog-<topic>.md` | self-decided | See R-1 |
| D-7 | 2 | R-2 pointer mechanism | Stub heading + trigger sentence; eval prompts unchanged | self-decided | See R-2. Keeps pre-existing cases byte-identical, so SC-3 needs no weakening |
| D-8 | 2 | R-3 lint pin structure | Retarget module constants with all assertions kept, plus a registry-driven on-demand check | self-decided | See R-3 |
| D-9 | 2 | R-4 metric and ratchet | `CORE_CEILING_BYTES`, set at the post-O-01 size and lowered by each moving outcome to ≤ 63,358 | from-input | Triage constraint (ratchet) and SC-1 |
| D-10 | 3 | Smoke coverage for sections with none (GitHub source, Emission points, Pacing) | Declared review-only, pinned by lint checks 9 and 15 (GitHub source, Emission points) and the on-demand check (all). In-flight reconciliation gets a new no-Bash case instead (O-03), because it decides whether work is salvaged or abandoned | self-decided | Allowed by the triage constraint. New cases for rarely used paths add eval cost while the lint pins already hold their text |
| D-11 | 3 | Walking skeleton choice | REST fallbacks (O-01): it has smoke cases that name the section, a position-based pin (REST-mode paragraph) and three retargeted checks, at moderate size | self-decided | Falsifies A-2 and A-6 cheaply. Quality gate is riskier and larger, so it goes in O-02. GitHub source has no smoke case and cannot falsify A-2 |
| D-12 | 3 | Read-the-reference graders | Not added to pre-existing cases. A `tool_used` Read grader in a new case is gated only after ≥ 3 green runs; otherwise the case or grader is `manual` | from-input | Triage constraint, P150-scan D-8 |
| D-13 | 3 | Eval budget changes | None decided. No outcome may raise `max_turns`, widen `allowed_tools` or go over ~$0.30. A failure becomes a refine-mode decision, not a silent loosening | from-input | Triage constraint |
| D-14 | 3 | Backlog ordering | O-01 skeleton; O-02 gate (highest remaining risk: `max_turns: 12` case); O-03 in-flight (new case); O-04 review-only moves; O-05 reach the target; O-06 checklists; O-07 CLAUDE.md last | self-decided | Risk-then-value; the triage ordering constraint for O-07 |
| D-15 | deliver/O-01 | Gate 1: approve the O-01 card (outcomes/O-01-rest-fallbacks.md)? | Approved as written: 6 ACs (AC-2–AC-4 failure paths), 3 steps; the trigger fires on `remote.mode` other than `auto` (the map row's "not `gh`" read as "not `auto`", card J-2), on either endpoint key, and on any failed Primary command; six link-bearing phrase pins are link-rewritten only (J-4); evidence outputs must not contain absolute paths | self-decided | No advisor configured. Checked: criteria observable (lint output, scripts, eval graders); failure paths present; steps are vertical (each ends with lint green); no runway contradiction (R-1–R-4 cited); scope excludes O-02–O-07 work |
| D-16 | deliver/O-01 | Gate 2: backlog changes from O-01's learnings? | None. O-02–O-07 stay as they are; O-02's card should plan per-assertion file splits (A-6 partial) and keep pins on both sides of a split. The NFR-2 threshold (~$0.30) is below the pre-O-01 cost of the three REST cases ($0.31–$0.36): recommended for `agentic-odd-map` refine, not changed here | self-decided | No advisor configured. No learning makes an outcome unnecessary, adds one, or changes an order or dependency |
| D-17 | deliver/O-01 (gate fix pass) | Gate fix: AC-6 requires each eval run to cost ≤ ~$0.30 (NFR-2), but the three REST cases measured $0.33–$0.37 per run. Accept the overrun? | Accepted: the measured per-run cost of `backlog-remote-mode-routing`, `backlog-endpoint-keys` and `backlog-reconstructs-from-pr-block` is a pre-existing overrun of NFR-2. Before O-01 they already cost $0.31–$0.36 per run (D-16), and `specs/loop-state-in-pr/spec.md` D-24 (merged in PR #33) already accepts $0.31–$0.38 for `backlog-reconstructs-from-pr-block`. O-01 adds about $0.01–$0.02 per run (one more file read). No case is edited; `max_turns` and `allowed_tools` stay unchanged. Later outcomes record their measured costs against this row. Restating the NFR-2 threshold stays a refine recommendation (D-16) | from-evidence | `outcomes/evidence/eval-green.txt` (measured $0.33–$0.37 per run) and D-16 (pre-O-01 cost $0.31–$0.36) |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | Is moving the Quality gate (and Failure handling and Pacing) acceptable, although the input named only three sections? | Yes. SC-1 cannot be met otherwise (D-2) | O-02 and O-05 would be dropped, and SC-1 restated (refine) |
| Q-2 | Is "half its 1.5.0 size" measured in bytes? | Bytes, ceiling 63,358 (D-3) | The ceiling would be 425 lines. The ratchet constant changes, and the section choice in O-05 may change |
| Q-3 | Are GitHub source, Emission points and Pacing acceptable as review-only (no smoke case)? | Yes (D-10) | O-04 / O-05 each gain one new no-Bash case |
