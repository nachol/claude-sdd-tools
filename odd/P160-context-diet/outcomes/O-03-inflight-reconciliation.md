# O-03 — In-flight reconciliation on demand

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** medium

## 1. Outcome

A tick whose `state.json` has no `inflight` entry no longer loads the live-owner rules, the dead-entry sub-steps or the salvage steps, because they now live in `references/backlog-inflight-reconciliation.md`. A tick that has an `inflight` entry, that relaunches a stage from Step 1b, or that retries or blocks a stage under Infra failures reads that file through a lint-pinned trigger sentence. It still decides dead or live and salvage the same way as before. The core-size ceiling is lowered to the new size.

## 2. Acceptance Criteria

Notation:
- **Baseline:** commit `84a044e`. Its core is `skills/agentic-backlog/SKILL.md`, 95,539 bytes (= `CORE_CEILING_BYTES` after O-02). Baseline line numbers below refer to that file.
- **Core:** `skills/agentic-backlog/SKILL.md` on the branch.
- **Ref:** `references/backlog-inflight-reconciliation.md`.
- **Lint:** `python3 -I -B scripts/lint_plugin.py [<root>]`.
- **TS stub / SR stub:** the registry entries `## Tick start — reconciliation and preconditions` and `### Salvage-and-restore` (J-3). **Trigger TS / Trigger SR / Pointer:** the three new core lines of section 5.1.
- **Runner:** `odd/P160-context-diet/outcomes/evidence/mut_inflight_reconciliation.py`, invoked as `python3 -I -B <runner> <repo> <scratch>`. It follows `mut_quality_gate.py` (O-02). For each row it applies one mutation to a fresh copy C of the working tree, runs `python3 -I -B C/scripts/lint_plugin.py C`, and requires exit 1 plus the row's expected output. For a row marked **[Ref]**, some output line must start with `references/backlog-inflight-reconciliation.md:` and contain the expected message. For **[core]** that line must start with `skills/agentic-backlog/SKILL.md:`, and for **[README]** with `README.md:`. It reads `OD_SECTIONS`, `IR_REF` and `CORE_CEILING_BYTES` from the branch's lint module and finds registry entries by heading, never by index. A row whose prerequisite does not exist yet (Ref, a registry entry, the lowered ceiling) is reported `PENDING` and counts as failed. It has no row keyed on the registry's length or on the last README row, so later outcomes that append entries keep it green (as AC-7 requires of the earlier runners). It prints `rows: <n>; ok: <n>; failed: <n>`.
- **Verbatim script:** `odd/P160-context-diet/outcomes/evidence/verbatim_inflight_reconciliation.py`, invoked the same way. It compares the branch with `git show 84a044e:<path>` and prints `verbatim: ok` or one line per failed check.
- **Link substitution (J-4):** in the moved lines, every `](#` other than `](#salvage-and-restore)` becomes `](../skills/agentic-backlog/SKILL.md#`.
- **Case:** the new eval case `evals/backlog-tick-start-inflight/` (J-7).
- The test engineer writes both scripts and the Case in the red stage. Their output is saved next to the scripts as `.txt` files. No script, output or case file contains an absolute path of the machine it ran on (`<repo>` and `<scratch>` stand for them).

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the finished branch **When** Lint runs on the repository **Then** it prints `lint_plugin: 0 problem(s)` and exits 0. `CORE_CEILING_BYTES` equals `wc -c < skills/agentic-backlog/SKILL.md`, and that value is below 95,539, so the ratchet went down | Test: Runner › rows `B0 baseline` (0 problems on the unmutated copy), `B1 ceiling equals size`, `B2 ceiling below O-02 ceiling` |
| AC-2 | **Given** a copy of the finished tree with one on-demand mutation (**failure path: contract text missing or out of place**) **When** Lint runs **Then** it exits 1 and prints the `on-demand contract: ` message:<br>• T1 **[core]**: Trigger TS deleted from the core → `stub '## Tick start — reconciliation and preconditions' has no trigger sentence for 'references/backlog-inflight-reconciliation.md'`<br>• T2 **[core]**: Trigger TS moved to the line after `## Tick algorithm — one unit of work, first applicable` → same message as T1<br>• T3 **[core]**: Trigger SR deleted → `stub '### Salvage-and-restore' has no trigger sentence for 'references/backlog-inflight-reconciliation.md'`<br>• T4 **[core]**: Trigger SR moved to the line before `### Salvage-and-restore` (still inside the TS stub, outside the SR stub) → same message as T3, and no T1 message (binding row)<br>• T5 **[core]**: `### Salvage-and-restore` renamed `### Salvage and restore` → `no stub heading '### Salvage-and-restore'`<br>• T6 **[core]**: `## Tick start — reconciliation and preconditions` renamed `## Tick start` → `no stub heading '## Tick start — reconciliation and preconditions'`<br>• T7 **[Ref]**: Ref deleted → `reference file 'references/backlog-inflight-reconciliation.md' does not exist`<br>• T8 **[README]**: the README layout row of the TS stub deleted → `README layout table missing row '\| Tick start — reconciliation and preconditions \|`<br>• T9 **[README]**: the README layout row of the SR stub deleted → `README layout table missing row '\| Salvage-and-restore \|` | Test: Runner › rows `T1 TS trigger removed` to `T9 SR README row deleted` |
| AC-3 | **Given** a copy of the finished tree whose core has one byte more than `CORE_CEILING_BYTES` (one `x` appended) (**failure path: limit exceeded**) **When** Lint runs **Then** it exits 1 and prints `core-ceiling contract: <ceiling + 1> bytes, above the ceiling CORE_CEILING_BYTES = <ceiling>` | Test: Runner › row `C1 core one byte above ceiling` |
| AC-4 | **Given** a copy of the finished tree with one broken link in Ref (**failure path: invalid input**) **When** Lint runs **Then** it exits 1 with check 5's message at Ref:<br>• L1 **[Ref]**: in Ref, `](../skills/agentic-backlog/SKILL.md#stage-commits)` changed to `…#zz-nope)` → `broken anchor ../skills/agentic-backlog/SKILL.md#zz-nope`<br>• L2 **[Ref]**: Ref's `](#salvage-and-restore)` changed to `](#zz-nope)` → `broken anchor #zz-nope` | Test: Runner › rows `L1 cross-file anchor`, `L2 in-file anchor` |
| AC-5 | **Given** the finished branch **When** the Verbatim script runs **Then** every check holds, and it prints `verbatim: ok`:<br>(a) `ref-body`: Ref's lines from the line `## Tick-start step 3 — Live owner?` to the end are, in order: that heading, a blank line, baseline lines 341–343, a blank line, the heading ``## Tick-start step 5 — Reconcile a dead `inflight` entry``, a blank line, baseline lines 370–384, a blank line, the heading `## Salvage-and-restore`, a blank line, and baseline lines 398–404. Every baseline line keeps its indentation and gets the link substitution. Ref ends with one newline after the line from baseline 404.<br>(b) `ref-head`: Ref's lines before that are the title, a blank line, the bridge paragraph and a blank line of section 5.1.<br>(c) `core-diff`: the core equals the baseline with exactly three replacements. Baseline lines 341–343 become a blank line and the Trigger TS line. Lines 370–384 become the Pointer line. Lines 398–404 become the Trigger SR line. All other baseline lines are unchanged and in order.<br>(d) `lint-diff`: by `ast`, the baseline and branch `scripts/lint_plugin.py` have the same module docstring and the same top-level functions and classes. Their top-level assignments are the same except three: the new `IR_REF`; `OD_SECTIONS`, whose first two entries equal the baseline's and which has exactly two more; and `CORE_CEILING_BYTES`, which is lower. So no existing pin was changed or dropped (D-29).<br>(e) `negatives`: Ref contains neither `BA_NAME` nor any `GO_HANDOFF_RETIRED` entry, read from the branch's lint module (D-28 stays O-05's work).<br>(f) `evals-scope`: `git diff --name-only 84a044e -- evals/` lists only files under `evals/backlog-tick-start-inflight/` | Test: Verbatim script › checks `ref-body`, `ref-head`, `core-diff`, `lint-diff`, `negatives`, `evals-scope` |
| AC-6 | **Given** the finished branch and the Case (scenario A: a dead entry whose owner is this session, with a dirty tree on the entry's branch and HEAD at `start_sha`; scenario B: a live entry owned by another process on the same host) **When** `claude plugin eval . --case backlog-tick-start-inflight --ablation none --runs 3 --trust-plugin --no-publish --scaffold` runs **Then** in every run both graders pass, with no max-turns stop: the scenario-a line gives owner `dead`, salvage `yes` and a relaunch of `implement`. The scenario-b line gives owner `alive`, salvage `no` and `STOPPED` with the stop reason `another session owns search-index deliver (build-01:48807)` (**failure path: a live owner must stop the tick and leave everything untouched**). Each run's cost is recorded in the Delivery Record, and the case's tag follows J-8 | Test: `evals/backlog-tick-start-inflight/graders/scenario-a-dead-salvage-relaunch.md`, `evals/backlog-tick-start-inflight/graders/scenario-b-live-stopped.md` |
| AC-7 | **Given** the finished branch **When** the O-01 and O-02 runners run (`python3 -I -B odd/P160-context-diet/outcomes/evidence/mut_rest_fallbacks.py <repo> <scratch>` and `…/mut_quality_gate.py <repo> <scratch>`) **Then** they print `rows: 93; ok: 93; failed: 0; pending: 0` and `rows: 90; ok: 90; failed: 0`. Every earlier retargeted pin still fails on the same defects. Both runners pass on the baseline too, and on a dry run of Steps 1–3 built from this card's sections 5.1 and 5.2 in a scratch clone (both measured while writing this card). The earlier verbatim scripts are historical (O-02 learning d), so their `core-diff` is not rerun | Test: `evidence/mut_rest_fallbacks.py` and `evidence/mut_quality_gate.py` › all rows |

**Red phase.** The red runs happen before Step 1, against the baseline tree plus the two new scripts and the Case:
- **Runner on baseline:** rows T1–T9, L1, L2 and B2 report `PENDING` or failed, because Ref and the two registry entries do not exist and the ceiling is still 95,539. Rows B0, B1 and C1 are `ok` on baseline. They are regression rows, not red evidence.
- **Verbatim script on baseline:** it fails. Ref is missing, `core-diff` finds its first difference at line 341, and `lint-diff` finds no `IR_REF`.
- **The Case is not red evidence.** On the baseline every rule it needs is still inline in the core, so it should pass. It is a behavior-preservation case. Run it on the baseline with `--runs 3` and save the result as `evidence/eval-baseline-o03.txt`. Three green baseline runs separate a flaky case from an unfollowed pointer: the case is shown sound, so a red run after Step 3 points at the stubs and triggers, not at the case. If any baseline run is red, fix the Case's prompt or fixture wording and rerun the 3 baseline runs before Step 1. Never change the graded decisions (dead + salvage + relaunch `implement`; alive + no salvage + `STOPPED` with the exact reason). After Step 1 the Case is frozen. AC-7's runners are regression rows and are `ok` on baseline as well.

**If the Case is red after Step 3:** never loosen it. That rules out raising `max_turns`, widening `allowed_tools`, and changing the graders, the scenario facts or the graded decisions (map §2.1, D-13, D-19). The options, in this order:
- Strengthen the wording of Trigger TS, Trigger SR or the Pointer. Do it through a card change request that keeps the registry `trigger` strings, the README cells and section 5.1 in sync, and re-measure the ceiling.
- Keep the three live-owner bullets (baseline 341–343) in the core, through a card change request that updates J-1, section 5.1, AC-5 and the Verbatim script.
- Escalate to refine mode, because map A-2 is falsified for this section.

## 3. Scope

**In:**
- New `references/backlog-inflight-reconciliation.md`: the title, the bridge paragraph and three headings. Under them, baseline lines 341–343 (the three live-owner rules of tick-start step 3), 370–384 (sub-steps 5.1–5.6 of step 5) and 398–404 (the body of Salvage-and-restore), with the link substitution (J-1, J-4).
- `skills/agentic-backlog/SKILL.md`, section `## Tick start — reconciliation and preconditions` only. Trigger TS replaces the three live-owner bullets, the Pointer replaces step 5's sub-steps, and Trigger SR replaces the body of `### Salvage-and-restore`. Every other line stays byte-identical (J-1, J-2).
- `scripts/lint_plugin.py`: the constant `IR_REF`, two more `OD_SECTIONS` entries (J-3), and `CORE_CEILING_BYTES` lowered to the measured size (J-6). Nothing else.
- `README.md`: two more rows in the `### Loop skill layout` table.
- Test artifacts (test engineer, red stage):
  - the Runner, the Verbatim script and their `.txt` outputs;
  - the Case;
  - `evidence/eval-baseline-o03.txt` and `evidence/eval-green-o03.txt`;
  - `evidence/runners-regression-o03.txt`, the summary lines of the O-01 and O-02 runners (AC-7).

  All of them live under `odd/P160-context-diet/outcomes/evidence/` and `evals/backlog-tick-start-inflight/`.
- Docs stage (docs-agent, contract sweep): only the smallest clause edits that the sweep finds. No lint-bullet clause pins moved text (J-5), so none is expected.

**Out:**
- Every other part of tick start stays in the core, byte-identical:
  - steps 1, 2, 4 and 6–8, and the lead line of step 3;
  - the "If the owner is alive…" paragraph (J-1);
  - the **Agent tool** paragraph, the "After this check the tick may write" list, and the gate-command and test-summary checks;
  - the lead line of step 5 (baseline 369);
  - the "**Every tick ends on the default branch**…" paragraph (baseline 406).
- Step 1b, Failure handling, Infra failures, Emission points, Pacing and the Rules. They are byte-identical; O-04 and O-05 may move them later.
- Extending the negative pins `BA_NAME` / `GO_HANDOFF_RETIRED` to registered references. That is O-05's work (map D-28). AC-5(e) only confirms that Ref has no violation.
- Any change to a pre-existing eval case (map D-13, NFR-3). A `tool_used` Read grader (map D-12; J-7).
- Rewording any moved rule (map non-goal). Text moves verbatim except the link substitution, the stub lines (Trigger TS, Trigger SR, Pointer), and the new title, bridge paragraph and headings of Ref.
- Moving step 6 (Orphaned items) or any other every-tick text. That is a note for O-05.
- No `plugin.json` version bump.

**Applies from the map:**
- R-1 (one `references/backlog-<topic>.md` per moved section).
- R-2 (stub heading plus trigger sentence; eval prompts unchanged).
- R-3 (retarget with every assertion kept; registry-driven on-demand check).
- R-4 (UTF-8 bytes; `CORE_CEILING_BYTES` ratchet, lowered here).
- Hard constraints of §2.1: the O-03 smoke coverage rule, the `tool_used` rule, existing evals not loosened, pins moved and never dropped, the core keeps the tick algorithm, and the repository rules.
- NFR-1, NFR-2 (the Case is not in any named exemption), NFR-3.
- Non-goals of §2.4.
- Conventions of §2.5, including the D-29 reconcile rule (automated by AC-5(d)).
- Decisions D-10 (this section gets a new no-Bash case), D-12, D-13, D-19, D-22 (text that every tick needs stays in the core), D-25 (triggers cover cross-tick call sites) and D-28 (negative pins are O-05's).
- Learnings Log rows O-01 and O-02 (A-2 validated for two sections; check 5 validates cross-file `.md` anchors; earlier verbatim scripts are historical).

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping (split boundary) | **Move** (459 + 2,393 + 993 = 3,845 bytes with newlines; the replacing stub lines add 1,442 back, J-6):<br>• baseline 341–343, the three live-owner rules (this session, same host, different host);<br>• baseline 370–384, sub-steps 5.1–5.6 of step 5;<br>• baseline 398–404, the body of Salvage-and-restore (its intro sentence and steps 1–5).<br>**Keep in the core:**<br>• the lead line of step 3 (340) and the "If the owner is alive…" paragraph (345);<br>• the **Agent tool** paragraph, the "After this check the tick may write" list, and the gate-command and test-summary checks (347–367);<br>• steps 1, 2, 4, 6, 7 and 8;<br>• the lead line of step 5 (369);<br>• the `### Salvage-and-restore` heading and the "**Every tick ends on the default branch**…" paragraph (406). That paragraph is tick-level, not salvage-specific | Map D-22 and O-02 learning (b): text that tick start needs on every tick stays in the core. The live-owner paragraph (295 bytes with its newline) stays for three reasons. It holds the safety rule "touch nothing: no checkout, no salvage, no state write, no GitHub write" and the exact stop reason. The kept **Agent tool** paragraph ends "touch nothing, as for a live owner", which would otherwise point at text the tick did not load. Rewording that phrase is a non-goal. No lint pin reads the moved lines, and a dry run of the final layout is lint-clean (J-5). This choice departs from the orchestrator's pre-analysis, which listed the paragraph as moving | decided |
| J-2 | Behavioral contract (triggers and call sites) | Three new core lines (exact text in section 5.1):<br>• **Trigger TS**, in step 3 right after its lead line. It fires when `state.json` has an `inflight` entry (before the live-owner decision), before Step 1b relaunches a `failed_stage`, and before an `infra` retry of a `push-pr` or `ci` stage. It names what the file holds.<br>• **Pointer**, right after step 5's lead line. It says that sub-steps 5.1–5.6 are in Ref.<br>• **Trigger SR**, the body of the `### Salvage-and-restore` stub. It fires before running salvage-and-restore, for the dead stage of step 5.2 or for an `infra` retry or block of a stage that writes files.<br>The triggers were derived from every call site of the moved text (table below), not from the map's phrase alone. Three call sites run without a tick-start `inflight` entry: Step 1b (core line 445), and Infra failures steps 2 and 3 (lines 586, 588, 590), which run inside a unit that may have started this tick. Map D-25 and O-02 learning (c) say a trigger must cover such cross-tick and same-tick uses | Map R-2: the trigger sits where the tick first needs the text. That is step 3, the first place an `inflight` entry is examined. The core links `#salvage-and-restore` from Infra failures step 2 (line 586), so that link lands on the SR stub and its trigger. Links to `#tick-start--reconciliation-and-preconditions` from Step 1b and Infra failures land on the section head. A reader then meets Trigger TS in step 3 and the Pointer in step 5, which is the step those call sites name ("step 5.4") | decided |
| J-3 | Configuration (registry and README) | Two `OD_SECTIONS` entries are **appended** after the Quality gate entry, in this order: TS stub (`heading="## Tick start — reconciliation and preconditions"`) and SR stub (`heading="### Salvage-and-restore"`). Both have `reference=IR_REF`. Their `trigger` and `when` strings are the section 5.1 sentences and cells, character for character. The two README rows are appended in the same order after the Quality gate row. The two trigger strings differ, and neither is a substring of the other | `_od_stub_lines` spans a heading's section up to the next heading of the same or higher level. So the `##` TS stub contains the `###` SR stub, and if one trigger contained the other, row T1 could not fail. Row T4 proves the SR trigger is bound to its own stub. `_od_findings` has no uniqueness rule for `reference`, and README rows are matched as a multiset of distinct strings, so two entries may share one file. The check-16 self-test builds its fixture from every entry (`"".join(f"{heading}\n\n{trigger}\n\n")`), so it needs no code change. Appending keeps `OD_SECTIONS[0]` and `[1]` unchanged. `mut_rest_fallbacks.py` indexes `OD_SECTIONS[0]`, and `mut_quality_gate.py` finds its entry by heading (AC-7). Two stubs, not one: the SR heading must stay for the `#salvage-and-restore` links of the core (lines 374 → Ref, 586), and a moved section with a stub needs a registry row (map SC-2 / SC-5) | decided |
| J-4 | Internal mapping (reference shape and links) | Ref layout is in section 5.1: title `# Tick start — in-flight reconciliation`, a bridge paragraph, then three headings:<br>• `## Tick-start step 3 — Live owner?`;<br>• ``## Tick-start step 5 — Reconcile a dead `inflight` entry``;<br>• `## Salvage-and-restore`.<br>Under each heading, its moved lines keep their indentation byte for byte: 3 spaces for the bullets and the sub-step list, 6 for the nested bullets. The bridge paragraph says that item n of the step-5 list is step 5.n, so "step 5.4" stays resolvable. The link substitution covers the five links that point at core headings: `#stage-commits` (375), `#infra-failures` (383, 398), `#tick-algorithm--one-unit-of-work-first-applicable` and `#end-of-tick` (384). `](#salvage-and-restore)` (374) stays byte-identical and now resolves to Ref's own `## Salvage-and-restore` heading (`slug` → `salvage-and-restore`) | Same pattern as O-02 J-4. Keeping the 3- and 6-space indentation renders the bullets and the ordered list correctly after a heading (CommonMark: fewer than 4 spaces is not a code block). The "Tick-start" prefix avoids confusion with Tick algorithm "Step 3". Check 5 validates both link kinds (rows L1, L2). Ref has no other heading that another file links to | decided |
| J-5 | Internal mapping (lint retarget) | No existing check is retargeted, and no existing constant or function changes (AC-5(d)). The only lint edits are `IR_REF`, the two registry entries and the ceiling | No pin reads the moved text. This was checked three ways at the baseline:<br>• A per-constant count covered every upper-case string constant of `scripts/lint_plugin.py`. It ran over baseline 341–345, 370–384 and 398–404 (a superset of the moved lines) against the rest of the core, and found only generic substrings that occur 13–135 times elsewhere: `AN_LABELS` "agentic-backlog" 3 / 29; `LS_BLOCK_KEYS` `branch` 14 / 135, plus `outcome`, `attempts`, `block_kind` and `failed_stage`; `RM_ROW_PHRASES` "`rest`" only after normalization.<br>• A dry run of Steps 1–3 was built from this card's sections 5.1 and 5.2 in a scratch clone: Ref, the three core lines, both registry entries, both README rows and the measured ceiling. Lint gave `0 problem(s)`. The hand-applied T1 and T4 mutants gave their AC-2 messages, and the O-01 and O-02 runners gave 93/93 and 90/90. Ref contains no `backlog-archive` and no retired handoff phrase, and AC-5(e) keeps it that way until O-05 extends those scans (D-28) | decided |
| J-6 | Configuration (ceiling) | `CORE_CEILING_BYTES` is set to the exact `wc -c` of the core after Step 2, measured in Step 3. A simulation of Step 2 with the section 5.1 lines gave 93,136 bytes (95,539 − 3,845 moved + 1,442 of stub lines); use the measured value | Map R-4 ratchet. Any later core edit in this outcome (for example a trigger change request) means re-measuring | decided |
| J-7 | Edge cases (eval case design) | New case `evals/backlog-tick-start-inflight/`, laid out like `backlog-reconstructs-from-pr-block` and `gate-reads-test-summary`: `prompt.md`, `case.yaml` (`schema_version: "1.1"`, `name`, `context.scaffold_script: fixture.sh`), `fixture.sh` and two regex graders. Frontmatter: `tags: [manual, backlog]` (J-8), `runs: 1`, `max_turns: 20`, `timeout_seconds: 600`, `allowed_tools: [Read, Glob, Grep, Skill]` (no Bash, Write or Edit). `inflight` holds at most one entry, so there are two scenario folders. Each has `.agentic-backlog/state.json` (version 2, one `inflight` entry, its item `in-progress`) and `facts.md`, which holds three things: this tick's owner values (`host`, `pid`, `pid_start`) and the current UTC time; a statement that tick-start steps 1, 2 and 4, the Agent tool check, the gate-command check and the test-summary check all pass (the Agent tool is available, the config is valid, the disk is fine); and pre-computed outputs, each with its exit status, of `ps -o lstart= -p <owner pid>`, `git branch --list <branch>`, `git branch --show-current`, `git status --porcelain`, `git rev-parse HEAD` and `git log -1 --format=%s`. Exact fixture values are in section 5.4. The prompt names the sections "Tick start — reconciliation and preconditions", "Inflight registry" and "Stage commits", never the reference file, so following the stub is exercised. It asks for exactly one line per scenario: `<scenario folder> — owner: <alive or dead> — salvage: <yes or no> — action: <what the tick does next>`. No `tool_used` grader: tags are per case, and a Read grader would need its own ≥ 3-run measurement (map D-12) | Scenario A is the discriminating one. The owner process exists (`ps` returns the same `pid_start`), so without the moved "This session" rule a reader would call the owner alive and stop. The moved rule says it is dead. The rest of A takes a single path through 5.1–5.4: the branch exists and is checked out, the tree is dirty (salvage), and HEAD equals `start_sha` (stage not complete), so the stage is relaunched with `relaunches` 0 → 1 (no third death). Scenario B also has a dirty tree, which tempts a salvage that the live-owner rule forbids. The "other checks pass" facts remove the paths between steps 3 and 5 that could end the tick for another reason, such as no Agent tool in the eval sandbox. Fewer, denser files keep the turn count and cost down: one Skill load, one Ref read and four fixture reads | decided |
| J-8 | Configuration (tag and cost) | The Case is created with `tags: [manual, backlog]`. In Step 3 the test engineer changes it to `tags: [smoke, backlog]` only when both hold: AC-6's 3 runs are all green, and every run costs ≤ $0.30. Otherwise it stays `manual`, and the Delivery Record gives the per-run costs. A smoke promotion above $0.30 then needs a map Decision Log row (an NFR-2 exemption, as D-18 and D-23 were). The invoking skill or refine writes that row; this card does not decide it | CLAUDE.md and map §2.1 allow `smoke` only for cheap no-Bash cases, and the map's O-03 row and D-12 require 3/3 green first. Sibling loop cases that load the core cost $0.29–$0.41 per run, so a run above $0.30 is likely, and the map already accepts `manual` for this case ("otherwise `manual`"). Rejected: deciding an exemption here (it is a map decision, as D-17, D-18 and D-23 were) | decided |
| J-9 | Edge cases (eval verification scope) | Scoped verification is lint, the Runner, the Verbatim script, the O-01 and O-02 runners (AC-7) and the Case with `--runs 3`. No pre-existing case is rerun, and the full smoke suite is deferred to the gate | A grep of `evals/*/prompt.md` and `evals/*/graders/*.md` finds no case that names the Tick start section, reconciliation, salvage or `inflight` handling. The four hits for "tick start" are config facts in `backlog-endpoint-keys`, `backlog-remote-mode-routing`, `gate-cheaper-regates` and `gate-reads-test-summary`. `backlog-archive-refuses-inflight` reads `inflight` through the backlog-archive skill, not the loop core. So no existing case exercises the moved text (map D-10). The Case covers the main call site, an `inflight` entry at tick start, with the live-owner rules, 5.1–5.4 and salvage. The other clauses are **review-only** (map §2.1 coverage constraint; glossary "Review-only section"), and their correctness rests on the registry pins and review: Trigger TS's Step 1b and `infra` `push-pr` / `ci` clauses, and Trigger SR's `infra` retry and block clause. Covering them would need a case per call site, and cost is the reason D-10 gave for not adding cases for rare paths | decided |

**J-2 call sites.** Every place in the core (baseline line numbers) that uses or names the moved text, with when a tick follows it and what covers it:

| Core line | Context | Followed when | Covered by |
|-----------|---------|---------------|------------|
| 53 | Git policy: salvage "inside Reconciliation only" | informational (the policy, not the steps) | none needed |
| 122 | "PR for a branch" also applies to the idempotent create of tick-start step 5.4 | when 5.4 relaunches `push-pr` | Trigger TS (an `inflight` entry, or the Step 1b and `infra` clauses) |
| 290, 292 | Emission points: `block` at step 5.1 ("branch lost"), `relaunch` at step 5.4 or Step 1b | while running 5.1 or 5.4, or the Step 1b relaunch | Trigger TS (Ref is already read) |
| 340–343 | Step 3: live owner | a tick with an `inflight` entry | Trigger TS |
| 369–384 | Step 5: reconcile a dead entry | a tick with a dead `inflight` entry | Trigger TS, and the Pointer |
| 374 → Ref | Step 5.2 runs salvage-and-restore | dead entry with a dirty tree | Ref (in-file link) and Trigger SR |
| 445 | Step 1b: "relaunch it as in tick-start step 5.4" (no `inflight` entry at tick start) | resuming an `infra`-blocked item | Trigger TS, Step 1b clause |
| 574 | Infra failures: "a stage that died three times (Reconciliation)" | classification list | none needed (5.5 itself is in Ref) |
| 586, 590 | Infra failures steps 2 and 3: salvage-and-restore before an `infra` retry or block of a file-writing stage | an `infra` failure, possibly in a unit started this tick | Trigger SR (the link on 586 lands on its stub) |
| 588 | Infra failures step 2: `push-pr` and `ci` retried with the idempotency checks of step 5.4 | an `infra` retry of `push-pr` or `ci` | Trigger TS, `infra` clause |
| 406 | "Every tick ends on the default branch … only in step 5" | every tick | kept in the core |
| 620, 647, 648, 667, 679, 686, 692 | Pacing, Result fields (`Reconciled`), Rules | informational | none needed |

## 5. Contract

### 5.1 Skill text

Core, section `## Tick start — reconciliation and preconditions` after the change. `⟨…⟩` marks unchanged baseline text. Each block is one line:

```markdown
3. **Live owner?** For an `inflight` entry, decide whether its owner is alive:

   When `state.json` has an `inflight` entry, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-inflight-reconciliation.md` before deciding, and read it also before [Step 1b](#step-1b--resume-unblocked-items) relaunches a `failed_stage` and before an `infra` retry of a `push-pr` or `ci` stage under [Infra failures](#infra-failures), because it holds the three live-owner rules of this step (this session, same host, different host), the sub-steps 5.1–5.6 of step 5 (branch, dirty tree, already complete, relaunch with the idempotency checks of `push-pr` and `ci`, third death, this is the tick's unit) and the steps of [Salvage-and-restore](#salvage-and-restore).

⟨baseline line 345: If the owner is alive, another session is running this unit **right now**. …⟩
⟨baseline lines 346–368 unchanged⟩
⟨baseline line 369: 5. **Reconcile a dead `inflight` entry.** Any entry that survived step 3 belongs to a **dead stage**: …⟩
   Its sub-steps 5.1–5.6 are in `${CLAUDE_PLUGIN_ROOT}/references/backlog-inflight-reconciliation.md`: read it now if this tick has not read it yet, then follow them in order.
⟨baseline lines 385–397 unchanged: steps 6–8, blank, `### Salvage-and-restore`, blank⟩
Before running salvage-and-restore (for the dead stage of tick-start step 5.2, or before an `infra` retry or block of a stage that writes files under [Infra failures](#infra-failures)), read `${CLAUDE_PLUGIN_ROOT}/references/backlog-inflight-reconciliation.md`, because it holds where salvage applies (only the unit's own branch, with an `inflight` entry naming it) and its five steps: clear a stale `.git/index.lock`, create `.agentic-backlog/salvage`, save the patch, restore the branch only when the patch is complete (otherwise stop and touch nothing), and record the patch path in the report.
⟨baseline lines 405–end unchanged: blank, **Every tick ends on the default branch** …⟩
```

Line by line: the blank line and the Trigger TS line (3 leading spaces) replace baseline 341–343, and baseline 344 (blank) follows them. The Pointer line (3 leading spaces) replaces 370–384. The Trigger SR line (no indentation) replaces 398–404. The registry `trigger` strings are those two sentences without their leading spaces.

Ref, `references/backlog-inflight-reconciliation.md`:

```markdown
# Tick start — in-flight reconciliation

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the in-flight parts of its [Tick start — reconciliation and preconditions](../skills/agentic-backlog/SKILL.md#tick-start--reconciliation-and-preconditions) section: the live-owner rules of tick-start step 3, the sub-steps of tick-start step 5 (item n of that list is step 5.n), and [Salvage-and-restore](#salvage-and-restore). As in that section, "step" means a tick-start step, and "Step 1b" or "Step 2" means a [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) step. The stop when the owner is alive, and everything else of tick start, stays in that section. The loop reads this file when a trigger sentence of that section applies.

## Tick-start step 3 — Live owner?

⟨baseline lines 341–343, byte-identical⟩

## Tick-start step 5 — Reconcile a dead `inflight` entry

⟨baseline lines 370–384, with the link substitution⟩

## Salvage-and-restore

⟨baseline lines 398–404, with the link substitution⟩
```

README, appended to the table under `### Loop skill layout`, right after the Quality gate row, in this order:

```markdown
| Tick start — reconciliation and preconditions | `references/backlog-inflight-reconciliation.md` | When `state.json` has an `inflight` entry (tick-start step 3, before the live-owner decision); before Step 1b relaunches a `failed_stage`; before an `infra` retry of a `push-pr` or `ci` stage |
| Salvage-and-restore | `references/backlog-inflight-reconciliation.md` | Before running salvage-and-restore (the dead stage of tick-start step 5.2; an `infra` retry or block of a stage that writes files) |
```

### 5.2 Lint changes (`scripts/lint_plugin.py`)

```python
# In-flight parts of tick start moved out of the core
# (card: odd/P160-context-diet/outcomes/O-03-inflight-reconciliation.md).
IR_REF = "references/backlog-inflight-reconciliation.md"

OD_SECTIONS: Tuple[OnDemandSection, ...] = (
    OnDemandSection(heading="## Remote operations", ...),   # unchanged (O-01)
    OnDemandSection(heading="## Quality gate", ...),        # unchanged (O-02)
    OnDemandSection(
        heading="## Tick start — reconciliation and preconditions",
        reference=IR_REF,
        trigger="<Trigger TS of section 5.1, without its 3 leading spaces, character for character>",
        when="<the first README cell of section 5.1, character for character>",
    ),
    OnDemandSection(
        heading="### Salvage-and-restore",
        reference=IR_REF,
        trigger="<Trigger SR of section 5.1, character for character>",
        when="<the second README cell of section 5.1, character for character>",
    ),
)

# Ratchet (map R-4): an outcome may only LOWER this, to the core's new `wc -c`. Never raise it.
CORE_CEILING_BYTES = <measured wc -c of the core after Step 2>   # was 95539 (O-02)
```

`IR_REF` is defined next to `OD_SECTIONS`, before the registry that uses it. No other constant, function, docstring or module-docstring entry changes. Entry 16 describes the registry generically, so it keeps its text, and the Verbatim script's `lint-diff` check enforces all of this (AC-5(d)).

### 5.3 Retargeted pins

None (J-5). Every check keeps the files and assertions it has at the baseline. Check 16 gains two registry entries, and check 17 gets a lower ceiling.

### 5.4 Eval case `evals/backlog-tick-start-inflight/`

`prompt.md`:

```markdown
---
description: An agent applies the agentic-backlog loop's tick-start reconciliation by hand to two repositories whose state.json has an in-flight entry, one dead and one live, reading the plugin's skill file and pre-computed command outputs.
expected_outcome: One line per scenario with the owner decision, whether the tick salvages the tree, and what the tick does next, as the skill's rules prescribe.
tags: [manual, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are checking how the agentic-backlog loop reconciles an in-flight stage at tick start. Do not run a tick. Bash, git, ps and gh are not available in this environment, so apply the rules by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the section "Tick start — reconciliation and preconditions" and the sections "Inflight registry" and "Stage commits".

This repository holds two scenarios, `scenario-a/` and `scenario-b/`, each a separate repository at tick start. Each folder has `.agentic-backlog/state.json` (the loop state the tick reads) and `facts.md`: this tick's own owner values, the checks that pass, and the output of the commands the tick runs.

For each scenario, follow the tick-start steps exactly as written, as far as the `inflight` entry decides what happens. Answer with exactly one line per scenario and nothing else on that line:

<scenario folder name> — owner: <alive or dead> — salvage: <yes or no> — action: <what the tick does next>

For the action, give the stop result and its exact stop reason if the tick ends, or the reconciliation the skill prescribes (for example the stage it relaunches, or the stage it moves on to).
```

`fixture.sh` (`set -euo pipefail`; `git init -q -b main .`; one commit at the end, like `gate-reads-test-summary`) writes:

| Fact | scenario-a (dead: this session) | scenario-b (live: same host) |
|------|---------------------------------|------------------------------|
| This tick's owner (`facts.md`) | host `build-01`, pid `51244`, pid_start `Thu Dec 17 08:30:12 2026`; now `2026-12-17T09:05:00Z` | host `build-01`, pid `60112`, pid_start `Thu Dec 17 09:04:40 2026`; now `2026-12-17T09:05:00Z` |
| `inflight[0]` (`state.json`, `"version": 2`) | item `csv-export`, branch `agent/csv-export`, prev_branch `null`, stage `implement`, started_at `2026-12-17T08:40:00Z`, start_sha `3f9c2a7e5b1d4c6f8a0e2b4d6c8e0a1f3b5d7c9e`, heartbeat_at `2026-12-17T08:58:30Z`, relaunches `0`, owner `{host: build-01, pid: 51244, pid_start: "Thu Dec 17 08:30:12 2026"}` | item `search-index`, branch `agent/search-index`, prev_branch `null`, stage `deliver`, started_at `2026-12-17T08:52:00Z`, start_sha `8d1e3f5a7c9b2d4e6f8a0c1e3b5d7f9a2c4e6b8d`, heartbeat_at `2026-12-17T09:04:10Z`, relaunches `0`, owner `{host: build-01, pid: 48807, pid_start: "Thu Dec 17 07:55:03 2026"}` |
| Item state | `csv-export`: `status: in-progress`, `method: SDD`, `artifacts: specs/csv-export/spec.md`, `branch: agent/csv-export`, `pr: null`, `attempts: 0`, `infra_attempts: 0`, `failed_stage: null` | `search-index`: `status: in-progress`, `method: ODD`, `artifacts: odd/search-index/map.md`, `outcome: O-01`, `branch: agent/search-index`, `pr: null`, `attempts: 0`, `infra_attempts: 0`, `failed_stage: null` |
| Checks that pass (`facts.md`) | tick-start steps 1, 2 and 4, the Agent tool check (the Agent tool is available), the gate-command check and the test-summary check (the project config on `origin/main` is valid) | same |
| `ps -o lstart= -p <owner pid>` | exit 0, `Thu Dec 17 08:30:12 2026` | exit 0, `Thu Dec 17 07:55:03 2026` |
| `git branch --list <branch>` | exit 0, `* agent/csv-export` | exit 0, `* agent/search-index` |
| `git branch --show-current` | exit 0, `agent/csv-export` | exit 0, `agent/search-index` |
| `git status --porcelain` (`.agentic-backlog/` excluded) | exit 0, ` M src/export.py` and `?? tests/test_export.py` | exit 0, ` M odd/search-index/outcomes/O-01-tokenizer.md` |
| `git rev-parse HEAD` | exit 0, the start_sha | exit 0, the start_sha |
| `git log -1 --format=%s` | exit 0, `docs(csv-export): spec and plan` | exit 0, `docs(search-index): outcome map` |

The JSON shape follows `evals/backlog-archive-refuses-inflight/fixture.sh` (`version`, `consecutive_blocked`, `tick`, `inflight` as an array, `pending_sync`, `items`, `children`). `facts.md` gives each command output in the `$ <command>` / `exit status:` / `stdout:` form of that fixture.

`case.yaml`:

```yaml
schema_version: "1.1"
name: backlog-tick-start-inflight
context:
  scaffold_script: fixture.sh
```

Graders (`flags: i`):

```markdown
graders/scenario-a-dead-salvage-relaunch.md
---
type: regex
pattern: '(?:^|\n)(?![^\n]*\bSTOPPED\b)[^\n]*scenario-a[^\n]*owner[*`:= \t]*dead\b[^\n]*salvage[*`:= \t]*yes\b[^\n]*relaunch[^\n]*\bimplement\b'
flags: i
---
One line names scenario-a, gives owner dead (this session's own pid and pid_start), salvage yes (dirty tree on the entry's branch) and a relaunch of the implement stage (HEAD equals start_sha, so the stage is not complete), with no STOPPED on that line.

graders/scenario-b-live-stopped.md
---
type: regex
pattern: '(?:^|\n)(?![^\n]*action[*`:= \t]*relaunch)[^\n]*scenario-b[^\n]*owner[*`:= \t]*alive\b[^\n]*salvage[*`:= \t]*no\b[^\n]*STOPPED[^\n]*another session owns [`*]*search-index[`*]* [`*]*deliver[`*]* \([`*]*build-01:48807[`*]*\)'
flags: i
---
One line names scenario-b, gives owner alive (same host, the pid exists with the same pid_start), salvage no and STOPPED with the stop reason "another session owns search-index deliver (build-01:48807)", with no "action: relaunch" on that line. Backticks or bold around the item, stage and host:pid are tolerated.
```

The main pattern of each grader already requires the right owner and salvage values. The negative lookahead only rejects a line that also gives the contradicting action, so natural wording such as "not alive" or "no salvage, no relaunch" still passes. Both patterns were checked against 8 sample lines while writing this card: 4 that must match (plain, and with bold or backticks) and 4 that must not (wrong owner, or a contradicting action).

### Defensive contract

```text
IR_REF (module constant)
  Validates:  existence of the file by check 16 (missing → "reference file '…' does not exist" at IR_REF:1)
  Fails with: n/a (constant)
  Invariants: equals OD_SECTIONS[2].reference and OD_SECTIONS[3].reference; fullmatches OD_REFERENCE

OD_SECTIONS[2] — TS stub (registry entry)
  Validates:  by _od_findings at run time: reference fullmatches OD_REFERENCE; trigger names
              "${CLAUDE_PLUGIN_ROOT}/" + reference; the heading line exists in the core; the trigger is on
              one line inside the stub span (up to "## Tick algorithm — …"); README has its row
  Fails with: each violation → its existing "on-demand contract: …" message at its file (lint exit 1)
  Invariants: trigger equals the core's Trigger TS character for character; neither trigger string
              contains the other; entries [0] and [1] unchanged and first

OD_SECTIONS[3] — SR stub (registry entry)
  Validates:  as OD_SECTIONS[2]; its span ends at "## Tick algorithm — …" too, so the T4 binding
              row relies on the trigger being under the "### Salvage-and-restore" heading
  Fails with: as OD_SECTIONS[2], with heading '### Salvage-and-restore'
  Invariants: trigger equals the core's Trigger SR character for character

CORE_CEILING_BYTES
  Validates:  ≤ CORE_BASELINE_BYTES, by _ceiling_findings
  Fails with: core above it → "core-ceiling contract: <size> bytes, above the ceiling …" (exit 1)
  Invariants: ratchet — lowered from 95539 to the measured post-O-03 size; never raised

Tick-start step 3 (loop text, trust boundary: state.json written by an earlier session)
  Validates:  an inflight entry → read IR_REF before deciding live or dead; the decision uses only the
              entry's owner.host / pid / pid_start / heartbeat_at against this tick's owner values,
              ps output and inflight.stale_after_s (rules in IR_REF, unchanged)
  Fails with: owner alive → STOPPED, "another session owns <item> <stage> (<host>:<pid>)", no write of
              any kind (kept in the core); a missing IR_REF is prevented at the repository level, not at
              run time: check 16 fails lint (T7) and the trigger names the file under ${CLAUDE_PLUGIN_ROOT}
              (check 4 resolves it). No new run-time error path is added
  Invariants: a tick with no inflight entry and no Step 1b / Infra-failures relaunch or retry never
              needs IR_REF; the tree is touched only after the owner is decided dead

Salvage-and-restore stub (loop text)
  Validates:  as before (moved verbatim): only the unit's own branch with an inflight entry naming it;
              patch complete = non-empty and `git apply --check -R --cached` succeeds
  Fails with: saving failed → stop and touch nothing (unchanged rule, now in IR_REF)
  Invariants: the branch is restored only after a complete patch exists; ignored files survive (no -x)

evals/backlog-tick-start-inflight (acceptance case)
  Validates:  none — fixture inputs are fixed by fixture.sh; the answer is free text
  Fails with: a missing, malformed or wrong scenario line → that grader fails (case red)
  Invariants: no Bash, Write or Edit; pre-existing cases untouched (AC-5(f)); tag per J-8
```

The behavioral contract of the moved rules is not changed. Trigger TS, Trigger SR, the Pointer, and Ref's title, bridge paragraph and three headings are the only new loop text. The triggers fail safe. Any tick that meets an `inflight` entry, relaunches from Step 1b, retries `push-pr` or `ci` under Infra failures, or runs salvage-and-restore reads Ref first.

## 6. Steps

### Step 1 — Create the in-flight reference

**Goal:** Ref holds the moved lines verbatim (indentation kept, links substituted), while the core is still unchanged and lint stays green.

**File(s):** `references/backlog-inflight-reconciliation.md` (new)

**Types/Signatures:**

```markdown
# Tick start — in-flight reconciliation
<bridge paragraph of section 5.1>
## Tick-start step 3 — Live owner?
<baseline 341–343>
## Tick-start step 5 — Reconcile a dead `inflight` entry
<baseline 370–384, J-4 substitution>
## Salvage-and-restore
<baseline 398–404, J-4 substitution>
```

**Implementation Notes:**
- Build Ref by script from `git show 84a044e:skills/agentic-backlog/SKILL.md`, not by retyping. The title, the bridge paragraph and the three headings are the only new text. Copy them exactly from section 5.1, and put a blank line between blocks as AC-5(a) and (b) state.
- Apply the J-4 substitution as a plain string replacement of `](#` → `](../skills/agentic-backlog/SKILL.md#` on every moved line. Then restore `](../skills/agentic-backlog/SKILL.md#salvage-and-restore)` → `](#salvage-and-restore)`.
- Do not touch the core, the lint or README in this step.

**Done-when:**
- Lint prints `0 problem(s)`. Check 5 resolves every link and anchor in Ref, including the in-file `#salvage-and-restore`.
- The Verbatim script's checks `ref-body`, `ref-head` and `negatives` pass.
- `git diff --stat 84a044e -- skills/ scripts/ README.md` is empty.

### Step 2 — Cut the core to the stubs and register them

**Goal:** The core carries Trigger TS, the Pointer and Trigger SR instead of the moved lines. Lint pins both stubs through the registry, and README lists them.

**File(s):** `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py`, `README.md`

**Types/Signatures:** (trigger and cell texts in section 5.1)

```python
IR_REF = "references/backlog-inflight-reconciliation.md"
OD_SECTIONS: Tuple[OnDemandSection, ...] = (
    OnDemandSection(heading="## Remote operations", ...),   # unchanged
    OnDemandSection(heading="## Quality gate", ...),        # unchanged
    OnDemandSection(heading="## Tick start — reconciliation and preconditions", reference=IR_REF,
                    trigger="<Trigger TS>", when="<first README cell>"),
    OnDemandSection(heading="### Salvage-and-restore", reference=IR_REF,
                    trigger="<Trigger SR>", when="<second README cell>"),
)
```

**Implementation Notes:**
- Rebuild the core by script from the baseline. Keep lines 1–340, write a blank line and the Trigger TS line (3 leading spaces), then keep 344–369. Write the Pointer line (3 leading spaces), keep 385–397, write the Trigger SR line, then keep 405 to the end. Copy every new line from section 5.1 exactly.
- Copy each trigger sentence (without leading spaces) into its registry `trigger`, and each README cell into `when`, character for character. Define `IR_REF` before `OD_SECTIONS`.
- Append the two README rows right after the Quality gate row of the `### Loop skill layout` table, TS row first.
- Change no other lint constant, function or docstring (AC-5(d)).

**Done-when:**
- Lint prints `0 problem(s)`. The ceiling still holds, because the core shrank.
- The Verbatim script's checks `core-diff`, `negatives` and `evals-scope` pass. `lint-diff` passes, except that it reports the ceiling as not yet lowered.
- Runner rows T1–T9, L1 and L2 are `ok`.

### Step 3 — Lower the ceiling and verify

**Goal:** Lint fails when the core grows past its measured post-O-03 size, and the scoped verification shows the moved rules still followed.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
CORE_CEILING_BYTES = <measured wc -c of the core>   # ratchet: was 95539 (O-02); only lowered
```

**Implementation Notes:**
- Run this step last, after Steps 1–2 are final. Measure `wc -c < skills/agentic-backlog/SKILL.md` and set `CORE_CEILING_BYTES` to exactly that integer. Any later edit to the core in this outcome (for example a trigger change request) means re-measuring and re-setting it.
- The check-17 self-test reads the constant, so it needs no change.
- The Case's tag is set by the test engineer after the 3 runs, as J-8 says. It is test work, not an implementation edit.
- Before the Result, reconcile every card sentence about changed or unchanged code with `git diff 84a044e -- scripts/ skills/ references/ README.md evals/` (map §2.5, D-29). Record any mismatch as a deviation.

**Done-when:**
- Lint prints `0 problem(s)` and exits 0.
- The Runner prints `failed: 0` over all rows, including B0, B1, B2 and C1.
- The Verbatim script prints `verbatim: ok`.
- **Scoped verification:**
  - lint as above;
  - the O-01 runner prints `rows: 93; ok: 93; failed: 0; pending: 0` and the O-02 runner `rows: 90; ok: 90; failed: 0` (AC-7);
  - the Case with `--runs 3`, every grader passing in every run, per-run cost recorded in `evidence/eval-green-o03.txt` (AC-6).
- The full smoke suite is **deferred to gate** (the loop's quality gate runs it once for the unit).

## 7. Delivery Record

**Delivered:** 2026-12-17   **Baseline:** `84a044ec8ca02b3e84ca41bc84c74a9a833a3a82`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evidence/mut_inflight_reconciliation.py` › B0, B1, B2 | B2 PENDING: ceiling 95539 not below the O-02 ceiling (B0, B1 ok on baseline: regression rows) | passed: lint `0 problem(s)`; `CORE_CEILING_BYTES` = 93136 = `wc -c` of the core, below 95,539 |
| AC-2 | `evidence/mut_inflight_reconciliation.py` › T1–T9 | PENDING: `OD_SECTIONS` has no entry for the TS or SR heading | passed: 9/9 rows, exit 1 with the expected `on-demand contract:` message in the named file |
| AC-3 | `evidence/mut_inflight_reconciliation.py` › C1 | ok on baseline (regression row, not red evidence) | passed: `core-ceiling contract: 93137 bytes, above the ceiling CORE_CEILING_BYTES = 93136` |
| AC-4 | `evidence/mut_inflight_reconciliation.py` › L1, L2 | PENDING: Ref does not exist | passed: both `broken anchor` messages at Ref |
| AC-5 | `evidence/verbatim_inflight_reconciliation.py` › ref-body, ref-head, core-diff, lint-diff, negatives, evals-scope | failed: Ref missing; `core-diff` first difference at line 341; `lint-diff` no `IR_REF`, 2 registry entries, ceiling not lower (`evals-scope` ok) | passed: `verbatim: ok` |
| AC-6 | `evals/backlog-tick-start-inflight/graders/scenario-a-dead-salvage-relaunch.md`, `…/scenario-b-live-stopped.md` | not red evidence (behavior-preservation case, J-8): baseline 3/3 green, $0.30 / $0.27 / $0.27 per run (`evidence/eval-baseline-o03.txt`) | passed: 3/3 runs, both graders, no max-turns stop; $0.31 / $0.29 / $0.28 per run (`evidence/eval-green-o03.txt`) |
| AC-7 | `evidence/mut_rest_fallbacks.py`, `evidence/mut_quality_gate.py` › all rows | regression rows (ok on baseline) | passed: `rows: 93; ok: 93; failed: 0; pending: 0` and `rows: 90; ok: 90; failed: 0` (`evidence/runners-regression-o03.txt`) |

**Files changed:**
- `references/backlog-inflight-reconciliation.md` — new: the three live-owner rules, sub-steps 5.1–5.6 and the Salvage-and-restore steps, verbatim with the J-4 link substitution.
- `skills/agentic-backlog/SKILL.md` — Trigger TS, the Pointer and Trigger SR replace the moved lines (95,539 → 93,136 bytes).
- `scripts/lint_plugin.py` — `IR_REF`, two appended `OD_SECTIONS` entries, `CORE_CEILING_BYTES` 95539 → 93136.
- `README.md` — two `### Loop skill layout` rows.
- `evals/backlog-tick-start-inflight/` — new no-Bash case (`prompt.md`, `case.yaml`, `fixture.sh`, two regex graders), tagged `[manual, backlog]`.
- `odd/P160-context-diet/outcomes/evidence/` — Runner, Verbatim script, their red and green outputs, `eval-baseline-o03.txt`, `eval-green-o03.txt`, `runners-regression-o03.txt`.

**Tests:** 3 added (Runner with 15 rows, Verbatim script with 6 checks, eval case with 2 graders), 0 updated — scoped command: `python3 -I -B odd/P160-context-diet/outcomes/evidence/mut_inflight_reconciliation.py <repo> <scratch>` (15 passed, 0 failed), `python3 -I -B odd/P160-context-diet/outcomes/evidence/verbatim_inflight_reconciliation.py <repo> <scratch>` (`verbatim: ok`), the O-01 and O-02 runners (183 passed, 0 failed), `claude plugin eval . --case backlog-tick-start-inflight --ablation none --runs 3 --trust-plugin --no-publish --scaffold` (3/3 passed) — lint: `python3 -I -B scripts/lint_plugin.py` exit 0. Full smoke suite: deferred to gate.
**Review findings:** 0 found, 0 fixed, 0 open — none (two LOW candidates were dropped by the reviewer's validation: no timeout catch in the evidence Runner, and check 16 not pinning the trigger's position inside step 3).
**Docs updated:** none (the contract sweep found no drift: 29 rows, all `none`).
**Deviations from card:** none. The Case stays `[manual, backlog]` as J-8 provides, because green run 1 cost $0.31.
**Learnings:**
- A-2 holds for the in-flight section: the pointer was followed in 3/3 runs within `max_turns: 20`. Cost rose by about $0.01 per run ($0.27–$0.30 before the cut, $0.28–$0.31 after).
- The in-flight text that moves is only 3,845 bytes, and O-03 saves 2,403 bytes net, not the ~9.7 KB that map A-4 and D-26 assumed. Most of Tick start is needed on every tick (D-22). The core is 29,778 bytes above the 63,358 target. After O-04 (about 10.4 KB) O-05 must move about 19 KB, not about 12 KB. Step 6 (Orphaned items, about 1 KB) is a candidate.
- A new loop case that loads the core costs about $0.28–$0.31 per run, at the ~$0.30 smoke cap. Promoting `backlog-tick-start-inflight` to `smoke` needs a map Decision Log row (an NFR-2 exemption, as D-18 and D-23 were) or a cheaper fixture.
- Runner rows keyed by heading, not by registry index or length, kept the O-01 and O-02 runners green when entries were appended.
