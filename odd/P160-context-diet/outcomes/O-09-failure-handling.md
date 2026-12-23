# O-09 — Failure handling on demand

**Map:** `../map.md`   **Depends on:** O-08   **Risk:** medium

## 1. Outcome

A tick in which no unit fails, no fix pass runs, no PR CI is red and no `infra` cleanup, retry or block happens no longer loads the failure rules. The text of "Failure handling", "Infra failures" and "CI failures" now lives in `references/backlog-failure-handling.md`, and the loop reads it through three lint-pinned trigger sentences that the core keeps under the original headings. The gate-output handoff anchor and the cheap-gate pre-flight anchor that pinned this text still fail on the same defects, now in the reference. The core-size ceiling goes down to the new size, and `gate-fix-pass-handoff` still passes unchanged.

## 2. Acceptance Criteria

Notation:
- **Baseline:** commit `e8d3a19`. Its core is `skills/agentic-backlog/SKILL.md`, 83,952 bytes (= `CORE_CEILING_BYTES` after O-08). Baseline line numbers below refer to that file.
- **Core:** `skills/agentic-backlog/SKILL.md` on the branch. **FH:** `references/backlog-failure-handling.md`.
- **Lint:** `python3 -I -B scripts/lint_plugin.py [<root>]`.
- **FH stub / IF stub / CF stub:** the registry entries `## Failure handling`, `### Infra failures` and `### CI failures` (J-5). **Trigger FH / IF / CF:** the three new core lines of section 5.1.
- **Anchor 5:** `GO_HANDOFF_ANCHORS[5]` after the link rewrite, `the fix-pass handoff of [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) step 2`. **Anchor 10:** `CG_ANCHORS[10]`, `a pre-flight run that ended on an API error` (unchanged text).
- **Runner:** `odd/P160-context-diet/outcomes/evidence/mut_failure_handling.py`, invoked as `python3 -I -B <runner> <repo> <scratch>`. It follows `mut_github_emission.py` (O-04). For each row it applies one mutation to a fresh copy C of the working tree, runs `python3 -I -B C/scripts/lint_plugin.py C`, and requires exit 1 plus the row's expected output. For a row marked **[FH]**, some output line must start with `references/backlog-failure-handling.md:` and contain the expected message. **[core]** works the same way with `skills/agentic-backlog/SKILL.md:`, and **[README]** with `README.md:`. It reads `OD_SECTIONS`, `FH_REF`, `GO_HANDOFF_ANCHORS`, `CG_ANCHORS`, `BA_NAME`, `GO_HANDOFF_RETIRED`, `CORE_CEILING_BYTES` and the message prefixes from the branch's lint module. It finds registry entries by heading, never by index. A row whose prerequisite does not exist yet (FH, a registry entry, a new constant, the lowered ceiling) is reported `PENDING` and counts as failed. It prints `rows: <n>; ok: <n>; failed: <n>`. It has 31 rows: B0–B3, T1–T13, C1, G1–G3, K1–K3, N1, N2, E1, L1, L2, M1 and M2. Scratch copies go under `<scratch>` (its `tempfile` calls use `dir=<scratch>`), never under a hard-coded `/tmp`.
- **Verbatim script:** `odd/P160-context-diet/outcomes/evidence/verbatim_failure_handling.py`, invoked the same way. It compares the branch with `git show e8d3a19:<path>` and prints `verbatim: ok` or one line per failed check.
- **Link substitution (J-4):** in the moved lines, every `](#` becomes `](../skills/agentic-backlog/SKILL.md#`, except `](#infra-failures)`, which stays in-file (FH has its own `## Infra failures` heading).
- The test engineer writes both scripts in the red stage. Their output is saved next to them as `.txt` files. No script or output contains an absolute path of the machine it ran on (`<repo>` and `<scratch>` stand for them).

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the finished branch **When** Lint runs on the repository **Then** it prints `lint_plugin: 0 problem(s)` and exits 0. `CORE_CEILING_BYTES` equals `wc -c < skills/agentic-backlog/SKILL.md`. That value is below 83,952 (the ratchet went down) and at most 78,300 (the map's O-09 target) | Test: Runner › rows `B0 baseline` (0 problems on the unmutated copy), `B1 ceiling equals size`, `B2 ceiling below O-08 ceiling`, `B3 ceiling at most 78300` |
| AC-2 | **Given** a copy of the finished tree with one on-demand mutation (**failure path: contract text missing or out of place**) **When** Lint runs **Then** it exits 1 and prints the `on-demand contract: ` message:<br>• T1 **[core]**: Trigger FH deleted → `stub '## Failure handling' has no trigger sentence for 'references/backlog-failure-handling.md'`<br>• T2 **[core]**: Trigger FH moved to the line after `## End of tick` → same message as T1<br>• T3 **[core]**: `## Failure handling` renamed `## Failure handlers` → `no stub heading '## Failure handling'`<br>• T4 **[core]**: Trigger IF deleted → `stub '### Infra failures' has no trigger sentence for 'references/backlog-failure-handling.md'`<br>• T5 **[core]**: Trigger IF moved to the line after `## Failure handling`, which is inside the FH stub span but before `### Infra failures` → same message as T4<br>• T6 **[core]**: `### Infra failures` renamed `### Infra failure` → `no stub heading '### Infra failures'`<br>• T7 **[core]**: Trigger CF deleted → `stub '### CI failures' has no trigger sentence for 'references/backlog-failure-handling.md'`<br>• T8 **[core]**: Trigger CF moved to the line after `## End of tick` → same message as T7<br>• T9 **[core]**: `### CI failures` renamed `### CI failure` → `no stub heading '### CI failures'`<br>• T10 **[FH]**: FH deleted → `reference file 'references/backlog-failure-handling.md' does not exist`<br>• T11–T13 **[README]**: the README layout row of the FH, IF or CF stub deleted → `README layout table missing row '\| Failure handling \|`, `… '\| Infra failures \|`, `… '\| CI failures \|` | Test: Runner › rows `T1 FH trigger removed` to `T13 CF README row deleted` |
| AC-3 | **Given** a copy of the finished tree whose core has one byte more than `CORE_CEILING_BYTES` (one `x` appended) (**failure path: limit exceeded**) **When** Lint runs **Then** it exits 1 and prints `core-ceiling contract: <ceiling + 1> bytes, above the ceiling CORE_CEILING_BYTES = <ceiling>` | Test: Runner › row `C1 core one byte above ceiling` |
| AC-4 | **Given** a copy of the finished tree with one retargeted-pin mutation (**failure path: contract text missing, wrong, out of place or forbidden**) **When** Lint runs **Then** it exits 1 with the message of the existing check, in the file named:<br>• **gate-output** — G1 **[FH]**: Anchor 5 deleted from FH (the map's named row; it replaces `mut_quality_gate.py` G8, J-7) → `gate-output contract: missing handoff anchor '<Anchor 5>'`; G2 **[FH]**: Anchor 5 deleted from FH and appended to the core as its own line → same message (binding row); G3 **[FH]**: in FH, Anchor 5's link changed back to `](#quality-gate)` (the baseline core text) → same message (the link rewrite is part of the pin)<br>• **cheap-gate** — K1 **[FH]**: Anchor 10 deleted from FH (the map's named row) → `cheap-gate contract: missing anchor 'a pre-flight run that ended on an API error'`; K2 **[FH]**: Anchor 10 deleted from FH and appended to the core as its own line → same message (binding row); K3 **[core]**: `Only the literal `` `true` `` turns it on` (`CG_ANCHORS[0]`, still on the core) deleted from the core → `cheap-gate contract: missing anchor 'Only the literal `` `true` `` turns it on'` (regression row: the three-way split keeps index 0 on the core)<br>• **scan reach (O-08), with no lint edit** — N1 **[FH]**: a line `backlog-archive` (`BA_NAME`) appended to FH → `backlog-archive contract: names 'backlog-archive' (the loop never runs the archive skill)`; N2 **[FH]**: `GO_HANDOFF_RETIRED[0]` appended to FH → `gate-output contract: retired handoff wording 'keep the failing output (trimmed)'`; E1 **[FH]**: ``See `event: pr-pushed`.`` appended to FH → `event-log contract: marker 'event: pr-pushed' names an unknown type`<br>• **links (check 5)** — L1 **[FH]**: `](#infra-failures)` changed to `](#zz-nope)` → `broken anchor #zz-nope`; L2 **[FH]**: `](../skills/agentic-backlog/SKILL.md#salvage-and-restore)` changed to `](../skills/agentic-backlog/SKILL.md#zz-nope)` → `broken anchor ../skills/agentic-backlog/SKILL.md#zz-nope`<br>• **missing FH** — M1 **[FH]**: FH deleted → `gate-output contract: file does not exist` at FH:1; M2 **[FH]**: FH deleted → `cheap-gate contract: missing anchor 'a pre-flight run that ended on an API error'` at FH:1 | Test: Runner › rows `G1`…`G3`, `K1`…`K3`, `N1`, `N2`, `E1`, `L1`, `L2`, `M1`, `M2` |
| AC-5 | **Given** the finished branch **When** the Verbatim script runs **Then** every check holds, and it prints `verbatim: ok`:<br>(a) `fh-ref`: FH is, line by line: `# Failure handling`, a blank line, the FH bridge paragraph, a blank line, baseline lines 471–494, a blank line, `## Infra failures`, a blank line, baseline 498–527, a blank line, `## CI failures`, a blank line, baseline 531–536. Moved lines get the link substitution and keep their indentation. FH ends with one newline after the line from baseline 536.<br>(b) `core-diff`: the core equals the baseline with exactly three replacements: baseline 471–494 become the Trigger FH line, 498–527 the Trigger IF line, and 531–536 the Trigger CF line. All other baseline lines are unchanged and in order.<br>(c) `lint-diff`: by `ast`, the baseline and branch `scripts/lint_plugin.py` differ only as section 5.2 lists.<br>  – The module docstring equals the baseline with entry 13 replaced by the section 5.2 text.<br>  – The changed top-level functions are exactly `check_gate_output_contract` and `check_cheap_gate_contract`.<br>  – The new assignments are exactly `FH_REF`, `GO_FAILURE`, `GO_HANDOFF_IN_FAILURE`, `CG_FAILURE` and `CG_ANCHORS_IN_FAILURE`. The only removed assignment is `GO_HANDOFF_IN_CORE`.<br>  – The changed assignments are exactly these four. `GO_HANDOFF_ANCHORS`: entries 0–4 unchanged, entry 5 is Anchor 5. `CG_ANCHORS_IN_CORE`: `frozenset({0})`. `OD_SECTIONS`: the six baseline entries come first and unchanged, followed by exactly three more. `CORE_CEILING_BYTES`: lower than before.<br>  – Everything else is equal, including `CG_ANCHORS` and every other `GO_*`, `CG_*` and `OD_*` constant. This automates map D-29.<br>(d) `new-text`: none of Trigger FH, Trigger IF, Trigger CF or the FH bridge paragraph contains Anchor 5, its baseline form, Anchor 10, `BA_NAME`, a `GO_HANDOFF_RETIRED` entry or a match of `EVENT_MARKER`. So no binding row can pass on new text.<br>(e) `evals-scope`: `git diff --name-only e8d3a19 -- evals/` and the untracked files under `evals/` are both empty | Test: Verbatim script › checks `fh-ref`, `core-diff`, `lint-diff`, `new-text`, `evals-scope` |
| AC-6 | **Given** the finished branch **When** the five earlier runners run (`python3 -I -B odd/P160-context-diet/outcomes/evidence/<runner> <repo> <scratch>` for `mut_rest_fallbacks.py`, `mut_quality_gate.py`, `mut_inflight_reconciliation.py`, `mut_github_emission.py` and `mut_registry_negative_pins.py`) **Then** they print, in that order:<br>• `rows: 93; ok: 93; failed: 0; pending: 0`<br>• `rows: 90; ok: 89; failed: 1`, and the only non-`ok` row is `G8` (historical, J-7: it deletes the pre-move Anchor 5 from the core; replaced by G1)<br>• `rows: 15; ok: 15; failed: 0`<br>• `rows: 32; ok: 32; failed: 0`<br>• `rows: 24; ok: 23; failed: 1`, and the only non-`ok` row is `B1` (historical, J-7: it requires the O-08 ceiling 83,952 to be unchanged; replaced by B1–B3 of the Runner)<br>The failed-row sets are checked, not only the counts. All five print `failed: 0` on the baseline (`evidence/runners-regression-o08.txt`, `evidence/mut_registry_negative_pins-green.txt`). The figures above were measured on a dry run of Steps 1–4, built from sections 5.1 and 5.2 in a scratch clone, while this card was written | Test: the five runners › all rows; summary lines and the non-`ok` row lines saved in `evidence/runners-regression-o09.txt` |
| AC-7 | **Given** the finished branch, and `git diff --exit-code e8d3a19 -- evals/` exits 0 (no case file changed) **When** `claude plugin eval . --case gate-fix-pass-handoff --ablation none --runs 1 --trust-plugin --no-publish --scaffold` runs **Then** all 4 graders pass within the case's unchanged `max_turns` (20), and the run costs at most $0.45 (map NFR-2, D-23, D-27; **failure path: limit exceeded**). The cost is recorded in the Delivery Record next to the baseline range, $0.37–$0.41 per run (O-02 J-9; $0.40 after O-02) | Test: `evals/gate-fix-pass-handoff/graders/*` (`handoff-carries-summary`, `handoff-full-gate-log`, `no-deep-sentinel`, `no-near-tail-sentinel`); output saved in `evidence/eval-green-o09.txt` |

**Red phase.** The red runs happen before Step 1, against the baseline tree plus the two new scripts:
- **Runner on baseline:** rows B2, B3, T1–T13, G1–G3, K1, K2, N1, N2, E1, L1, L2, M1 and M2 report `PENDING` or failed. FH and the three registry entries do not exist, Anchor 5 still has its core link, and the ceiling is still 83,952. Rows B0, B1, C1 and K3 are `ok` on the baseline. They are regression rows, not red evidence.
- **Verbatim script on baseline:** it fails. FH is missing, `core-diff` finds its first difference at line 471, and `lint-diff` finds no `FH_REF`.
- AC-6's runners and AC-7's case are regression checks. They pass on the baseline (93/93, 90/90, 15/15, 32/32 and 24/24, as recorded in `evidence/runners-regression-o08.txt` and `evidence/mut_registry_negative_pins-green.txt`; the baseline tree is O-08's finished tree). AC-7's first run happens after Step 4.

**Smoke suite (the map's "all smoke cases stay green").** The full smoke suite is not part of scoped verification. The quality gate runs it once for the unit, through the project's `commands.test` (deferred to the gate). Besides `gate-fix-pass-handoff`, two smoke cases can reach the moved text through a link:
- `gate-cheaper-regates`: scenario F answers `stop: infra` from gate step 2.4, which links to `[Infra failures]`;
- `backlog-services-conflicted-pr`: its prompt reads Step 1 "and any section it points to that you need", and Step 1 links to Failure handling (lines 349, 356) and CI failures (line 356).

Each may pay for one more Read and stays under its D-23 bound of $0.45 per run. The gate's result is recorded in the Delivery Record.

**If an eval case is red, or costs more than $0.45 per run:** never edit the case. That covers `max_turns`, `allowed_tools`, graders, fixture and prompt (map §2.1, D-13, D-19). The options, in this order:
- First check the stub lines, the link substitution and FH against AC-5.
- Strengthen the trigger wording through a card change request. The request keeps the registry `trigger`, the README cell and AC-5(b) in sync, and re-measures the ceiling. The headroom to the 78,300 target is 137 bytes (dry run: 78,163). If a change pushes the core past 78,300, the change request also updates B3 and records why, and the map's O-10/O-11 targets absorb the difference.
- Escalate to refine mode, because A-2 is falsified for this section.

## 3. Scope

**In:**
- New `references/backlog-failure-handling.md`: title, bridge paragraph, then baseline lines 471–494, a `## Infra failures` heading, 498–527, a `## CI failures` heading and 531–536, all with the link substitution (J-1, J-4).
- `skills/agentic-backlog/SKILL.md`: three line replacements, and every other line stays byte-identical (J-1 to J-3):
  - Trigger FH replaces baseline 471–494 under the kept `## Failure handling`;
  - Trigger IF replaces 498–527 under the kept `### Infra failures`;
  - Trigger CF replaces 531–536 under the kept `### CI failures`.
- `scripts/lint_plugin.py`, exactly as section 5.2 lists:
  - the gate-output check reads Anchor 5 from FH, link-rewritten (J-6);
  - the cheap-gate check reads Anchor 10 from FH (J-6);
  - docstring entry 13 and the two functions' docstrings;
  - `FH_REF`;
  - three appended `OD_SECTIONS` entries (J-5);
  - `CORE_CEILING_BYTES` lowered to the measured size (J-9).
- `README.md`: three more rows in the `### Loop skill layout` table, right after the Emission points row.
- Test artifacts (test engineer, red stage), all under `odd/P160-context-diet/outcomes/evidence/`:
  - the Runner and the Verbatim script, with their red and green `.txt` outputs;
  - `runners-regression-o09.txt` (AC-6);
  - `eval-green-o09.txt` (AC-7).
- Docs stage (docs-agent, contract sweep), smallest clause edits only, in README's **Lint** bullet and in CLAUDE.md's lint bullet:
  - gate-output clause: "the fix-pass handoff anchors are present in that file and the skill's Failure handling" (README) and "… and the Failure handling of `skills/agentic-backlog/SKILL.md`" (CLAUDE.md). Both name `references/backlog-failure-handling.md` instead.
  - cheap-gate clause: "the rule anchors (two of them stay in the skill)". Both files say that one stays in the skill and one is in `references/backlog-failure-handling.md`.
  - The one-sentence rewrite of CLAUDE.md is O-07.

**Out:**
- Every core line outside baseline 471–494, 498–527 and 531–536 stays byte-identical. That covers the three headings, the blank lines 470, 495, 497, 528, 530 and 537, every link to `#failure-handling`, `#infra-failures` or `#ci-failures` (lines 20, 76, 151, 297, 322, 338, 349, 356 (two links), 376, 384, 393, 400, 416, 421, 435 and 437), the `--max-blocked` argument (line 30) and the `block_kind` list (line 76). Each link lands on a kept stub whose trigger names FH (J-2, J-3).
- The links into the three sections from other references (`backlog-rest-fallbacks.md`, `backlog-quality-gate.md`, `backlog-inflight-reconciliation.md`, `backlog-event-emission.md`). They keep pointing at the core stubs and are not edited.
- `mut_quality_gate.py` and `mut_registry_negative_pins.py` are delivered evidence and are not edited. Their rows G8 and B1 become historical (J-7).
- Step 1's servicing bullets (O-10), and Step 1b, Pacing, Orphaned items and the other O-11 sections.
- Any eval case change or new eval case (map §2.1, D-13, NFR-3).
- Rewording any moved rule (map non-goal). Text moves verbatim, except for the link substitution, the three trigger lines, and the title, bridge paragraph and two `##` headings of FH.
- The `plugin.json` version.

**Applies from the map:**
- R-1 (one `references/backlog-<topic>.md` per moved section; the three registry entries share one file, as in O-03).
- R-2 (stub heading plus trigger sentence; eval prompts unchanged). R-3 (retarget with every assertion kept; registry-driven on-demand check). R-4 (UTF-8 bytes; `CORE_CEILING_BYTES` ratchet, lowered here).
- Hard constraints of §2.1: smoke coverage per section (`gate-fix-pass-handoff`), existing evals not loosened, pins moved and never dropped, the core keeps the tick algorithm, and the repository rules.
- NFR-1, NFR-2 (the D-23/D-27 exemption for `gate-fix-pass-handoff`, ≤ $0.45 per run), NFR-3.
- Non-goals of §2.4.
- Conventions of §2.5, including the D-29 reconcile rule (automated by AC-5(c)).
- Decisions D-22 (text that every tick needs stays in the core), D-25 (triggers cover every call site, including relaunches in later ticks), D-28/D-40 (the O-08 scan covers FH once it is registered) and D-43 (O-09's scope, and G8 becomes historical).
- Learnings Log rows O-01 to O-08: per-assertion file splits with binding rows; check 5 validates cross-file `.md` anchors; Runner rows keyed by heading; earlier verbatim scripts are historical.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping (split boundary) | **Move** 6,983 bytes, newlines included:<br>• baseline 471–494 (3,264 bytes): the failure definition, the classification, steps 1–3 and the circuit breaker;<br>• baseline 498–527 (2,888 bytes): the `infra` causes, cleanup, count, retry and block;<br>• baseline 531–536 (831 bytes): the CI-failure rules.<br>**Keep in the core:** the three headings and the blank lines around them (470, 495, 497, 528, 530, 537) | These are the three sections the map row names. None of their text runs on every tick (D-22). Tick-start step 4 runs the cleanup only when disk is low, and the `--max-blocked` default and the `block_kind` list are kept outside the moved lines. Sizes measured with `sed -n … \| wc -c` at the baseline | decided |
| J-2 | Behavioral contract (Failure handling trigger) | Trigger FH (exact text in section 5.1) fires:<br>• when a unit fails: a delivery `BLOCKED` or `PARTIAL`, a failed gate step 1–3, a red PR CI, or a remote operation that fails past its REST fallback. These are the moved definition's four causes;<br>• before a `fix-pass` stage runs or is relaunched, Step 1b's `code-test` fix pass included.<br>The relaunch clause covers tick-start step 5.4 in a later tick (D-25 pattern), and Step 1b runs "a fix pass (as in Failure handling step 1)" without a prior failure in this tick. The circuit breaker is reached only after a block in FH step 2 or IF step 3, so it is always read with them. The call-site table below lists every entry point | Map row and D-25. Check 16 requires the trigger on one line inside the `## Failure handling` span, which runs up to `## End of tick` and contains the two sub-stubs. Rejected: a pointer at each call site (14 core lines would change, against "outside text unchanged"; O-01–O-04 use one trigger per stub) | decided |
| J-3 | Behavioral contract (Infra and CI triggers) | Trigger IF fires before the infra cleanup (also at tick-start step 4, the map's named case) and before classifying a failure as `infra` or retrying or blocking a stage as `infra`. That covers gate step 2.4's two `infra` causes (`backlog-quality-gate.md` 82, 149, 153), the third death (`backlog-inflight-reconciliation.md` 26) and the infra retries named by the TS and SR triggers. Trigger CF fires when a PR's CI is red and before failed CI jobs are rerun: Step 1 (line 356), Step 1b's `failed_stage: ci` (line 380) and a relaunched `ci` stage (tick-start step 5.4). Each trigger names the same file | Three entries, because the map row asks for three stubs, each with a trigger. A link into `#infra-failures` or `#ci-failures` lands on a stub whose own trigger names FH, so it does not depend on the reader seeing the parent stub's sentence. Trade-off: 1,194 bytes of trigger lines (476 + 373 + 342, plus 3 newlines) against 6,983 moved | decided |
| J-4 | Internal mapping (reference shape and links) | Layout in section 5.1: title `# Failure handling`, a bridge paragraph, the FH body, `## Infra failures`, its body, `## CI failures`, its body. "Step 1 or 2 above" and "see the list above" stay true, because the order is kept. **Link substitution:** 14 links move.<br>• 13 point at core sections: `#quality-gate` ×4, `#remote-operations` ×2, `#tick-start--reconciliation-and-preconditions` ×2, `#end-of-tick`, `#state-and-sources`, `#project-config`, `#salvage-and-restore`, `#step-1b--resume-unblocked-items`. They become `../skills/agentic-backlog/SKILL.md#…`.<br>• `#infra-failures` (baseline 473) stays in-file.<br>**Deviation from the invoking brief, which is recorded:** the brief says that links to sections now held in other references point at those reference files. The delivered files do not: 0 of the links in the five existing references point at another reference, and O-04 J-4 sends every link to the core stub. The stubs keep their headings (R-2), and their triggers name the file. So `#quality-gate`, `#salvage-and-restore` and `#remote-operations` point at the core stubs too. This also fixes Anchor 5's text (J-6) | Same pattern as O-02 J-4, O-03 and O-04 J-4. A `#` title gives the in-file anchor `#failure-handling` (as `# Quality gate` does in `backlog-quality-gate.md`), and the `##` headings give `#infra-failures` and `#ci-failures`. Check 5 resolves all 14 moved links and the 3 bridge links (dry run). Rejected: links to `backlog-quality-gate.md#…` and `backlog-inflight-reconciliation.md#salvage-and-restore` (a new convention, unlike the five delivered references; it would skip the trigger that says when to read those files) | decided |
| J-5 | Configuration (registry and README) | Three `OD_SECTIONS` entries are **appended** after the Emission points entry, in this order: FH stub (`heading="## Failure handling"`), IF stub (`"### Infra failures"`), CF stub (`"### CI failures"`), each with `reference=FH_REF`. Their `trigger` and `when` strings are the section 5.1 lines and cells, character for character. The three README rows are appended right after the Emission points row, in the same order | Appending keeps entries [0]–[5] unchanged. `mut_rest_fallbacks.py` indexes `OD_SECTIONS[0]`, and the other runners find entries by heading. The check-16 self-test builds its fixture from every entry, so it needs no change. No trigger contains another. The IF and CF triggers sit inside the FH span, which check 16 allows. FH's trigger is not on their lines, so T1 still fails | decided |
| J-6 | Internal mapping (lint retarget, per assertion) | **Gate-output.**<br>• `GO_HANDOFF_ANCHORS[5]` gets the J-4 link rewrite, which is the O-01 J-4 precedent for phrase constants. The edit touches the link only.<br>• `GO_HANDOFF_IN_CORE = frozenset({5})` is replaced by `GO_HANDOFF_IN_FAILURE = frozenset({5})` with `GO_FAILURE = FH_REF`. The anchor loop picks `GO_FAILURE` for those indices, and `GO_GATE` otherwise.<br>• `GO_FAILURE` joins the files read, so a missing FH reports `gate-output contract: file does not exist` at FH:1.<br>• The anchor order and messages are unchanged.<br>**Cheap-gate.**<br>• `CG_ANCHORS_IN_CORE` becomes `frozenset({0})`, plus `CG_ANCHORS_IN_FAILURE = frozenset({10})` with `CG_FAILURE = FH_REF`.<br>• The anchor loop picks the core, FH or the gate. FH is read with `_cg_read`, so a missing FH reads as "" and reports the anchor at FH:1.<br>• `CG_ANCHORS` is unchanged (Anchor 10 has no link).<br>**Other pins.**<br>• The negative pins and check 9's marker scan reach FH through `OD_SCAN_FILES` once it is registered, with no lint edit (O-08; rows N1, N2, E1).<br>• The orchestrator's probe on the baseline replaced the three sections by bare headings. Lint then reported only Anchor 5 and Anchor 10, so no other pin reads the moved lines. The other checks are unchanged | Map R-3, §2.1 ("moved, never dropped") and D-43. Binding rows G2 and K2 prove that a copy in the core no longer counts, and G3 proves that the link is part of the pin. Rejected: keeping `GO_HANDOFF_IN_CORE` as an empty set next to the new set (a dead constant, which O-04 J-6 rejected); searching both files (weakens the pins, R-3). Dry run in a scratch clone, built from sections 5.1 and 5.2: lint printed `0 problem(s)`, and the hand-applied mutants T2, T5, T8, G2, G3, K2, K3, E1, L1, L2 and FH-deleted each exited 1 with the message of section 2, in the file named | decided |
| J-7 | Error model (historical runner rows; map acceptance reinterpreted) | Two delivered runner rows go red, and both become historical. The delivered runners are not edited.<br>• **`mut_quality_gate.py` G8** deletes `lint.GO_HANDOFF_ANCHORS[5]` from the core. After the rewrite that text exists only in FH, so the mutation cannot be applied ("MUTATION FAILED: text not found"). It is replaced by G1 (and the binding rows G2 and G3). This is the map's D-43 item (2).<br>• **`mut_registry_negative_pins.py` B1** requires `CORE_CEILING_BYTES == 83952` (O-08 moved nothing). Any ratchet step falsifies it. It is replaced by the Runner's B1 (ceiling equals size), B2 (below 83,952) and B3 (≤ 78,300).<br>**This reinterprets the map row's acceptance**, "the earlier runners stay green except G8". The report recommends that refine adds O-08 B1 to that exception | Dry run: `rows: 90; ok: 89; failed: 1` (G8 only) and `rows: 24; ok: 23; failed: 1` (B1 only). The other three runners gave 93/93, 15/15 and 32/32. AC-6 checks the failed-row sets, so no other row can go red unnoticed. Rejected: editing the delivered runners, which would rewrite O-02's and O-08's evidence; keeping the ceiling at 83,952, which blocks SC-1 | decided |
| J-8 | Edge cases (eval verification scope) | Scoped verification: lint, the Runner, the Verbatim script, the five earlier runners (AC-6) and `gate-fix-pass-handoff` with one run (AC-7). The full smoke suite runs once, in the quality gate. No eval case is added or changed | `gate-fix-pass-handoff` reads "Failure handling, step 1", which is now the stub, and its trigger fires on a fix pass. Grep of `evals/*/prompt.md` and `evals/*/graders/*.md` for `Failure handling`, `\binfra\b`, `fix.pass`, `rerun`, `circuit breaker`, `infra_attempts` and `block_kind` found three more cases, and one more reaches the moved text by a link only:<br>• `gate-cheaper-regates`: F and G read gate step 2.4 in `backlog-quality-gate.md`, which links to Infra failures. It is a gate-run smoke case;<br>• `backlog-services-conflicted-pr`: it reads Step 1 "and any section it points to" (O-02 J-9), and Step 1 links to Failure handling and CI failures (lines 349, 356). It is a gate-run smoke case, ≤ $0.45 per run (D-23);<br>• `backlog-reconstructs-from-pr-block`: `block_kind` comes from the File source state block, which is not moved;<br>• the `qga-*` graders: fix-list wording of quality-gate-agent, not the loop.<br>The manual case `backlog-tick-start-inflight` decides dead or live and salvage, not the `infra` block | decided |
| J-9 | Configuration (ceiling) | `CORE_CEILING_BYTES` is set to the exact `wc -c` of the core after Step 3, measured in Step 4. The dry run gave **78,163** bytes: 83,952 − 6,983 + 1,194. Use the measured value. FH is 8,063 bytes | Map R-4 ratchet and the O-09 target (≤ 78,300, 137 bytes of headroom). 78,163 − 63,358 = 14,805 bytes are left for O-10 (target ≤ 74,400) and O-11 | decided |

**J-2/J-3 call sites.** Baseline line numbers of the core, or `<reference>:<line>`. Every site is a link to a kept stub, or a rule whose trigger fires first.

| Site | Context | Covered by |
|------|---------|------------|
| core 20, 76 | Intro "retried as `infra` … ([Failure handling])"; `block_kind` values | informational; the links land on the FH stub |
| core 30 | `--max-blocked N` circuit breaker | Trigger FH: the breaker is checked only after a block in FH step 2 or IF step 3 |
| core 297, 338; `backlog-inflight-reconciliation.md` 26, 31 | TS and SR triggers ("an `infra` retry … under [Infra failures]"); third death → `infra` | Trigger IF |
| core 322 | Tick-start step 4: "run the [infra cleanup](#infra-failures)" | Trigger IF ("also at tick-start step 4") |
| core 349 | Step 1 conflicts bullet: "a later failure follows [Failure handling]" | Trigger FH (a unit fails) |
| core 356 | Step 1 CI red: classify ([CI failures]), then [Failure handling] or rerun | Trigger CF, then FH or IF |
| core 376 | Step 1b `code-test` → "a fix pass (as in [Failure handling] step 1)" | Trigger FH (Step 1b's `code-test` fix pass) |
| core 380 | Step 1b `failed_stage: ci` → rerun the failed jobs | Trigger CF (before rerunning failed CI jobs) |
| core 384, 393, 400, 416, 421 | Gate failure or delivery `BLOCKED` → [Failure handling] | Trigger FH |
| core 418, 424 | "Run the [Quality gate]" with no failure link of their own | Trigger FH, through the Quality gate stub ("hand it to [Failure handling]") |
| core 151 | Project config row `cleanup.paths`: "Paths deleted by [infra cleanup](#infra-failures)" | informational; the cleanup itself fires Trigger IF |
| core 435, 437 | Quality gate stub: "hand it to [Failure handling]"; "after a fix pass under [Failure handling]" | Trigger FH (a failed gate step; a fix pass) |
| `backlog-inflight-reconciliation.md` 20–25 (step 5.4) | Relaunch of a dead `fix-pass` or `ci` stage | Trigger FH (relaunched `fix-pass`); Trigger CF (relaunched `ci`) |
| `backlog-rest-fallbacks.md` 7, 9 | Fallback also failed → `infra` ([Failure handling]); reading failed CI jobs ([CI failures]) | Trigger FH (remote operation past its REST fallback), Trigger IF; Trigger CF |
| `backlog-quality-gate.md` 18, 82, 101, 149, 153, 164 | Conflict fix pass and summary FAIL → `code-test`; `flock`/`ENOSPC`, pre-flight API error and helper failure → `infra`; red CI → gate failure | Trigger FH; Trigger IF; Trigger CF |
| `backlog-event-emission.md` 19, 22, 26 | Event types of a block, an infra retry or a pre-block consultation | informational; the change itself fires FH or IF first |

## 5. Contract

### 5.1 Skill text

Core after the change. `⟨…⟩` marks unchanged baseline text. Each trigger is one line:

```markdown
⟨baseline lines 1–470 unchanged, ending with `## Failure handling` and a blank line⟩
When a unit fails (a delivery `BLOCKED` or `PARTIAL`, a failed gate step 1–3, a red PR CI, or a remote operation that fails past its REST fallback), and before a `fix-pass` stage runs or is relaunched (Step 1b's `code-test` fix pass included), read `${CLAUDE_PLUGIN_ROOT}/references/backlog-failure-handling.md`, because it holds how a failure is classified, the one fix-pass retry and what each fix agent is given, the block after a second failure, and the circuit breaker.

### Infra failures

Before the infra cleanup (also at tick-start step 4), and before classifying a failure as `infra` or retrying or blocking a stage as `infra`, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-failure-handling.md`, because it holds the environment causes that make a failure `infra`, the cleanup steps, the `infra_attempts` cap, how each stage is retried and the `infra` block.

### CI failures

When a PR's CI is red, and before rerunning failed CI jobs (Step 1b's `failed_stage: ci` or a relaunched `ci` stage included), read `${CLAUDE_PLUGIN_ROOT}/references/backlog-failure-handling.md`, because it holds how failed jobs are read and classified, the rerun and its cap, the "CI rerun not permitted" block, and the ban on empty commits.

## End of tick
⟨baseline lines 539–end unchanged⟩
```

Line by line: Trigger FH replaces baseline 471–494 (between the kept 470 and 495), Trigger IF replaces 498–527 (between 497 and 528), and Trigger CF replaces 531–536 (between 530 and 537). None is indented. The registry `trigger` strings are these three lines.

FH, `references/backlog-failure-handling.md`:

```markdown
# Failure handling

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the bodies of its [Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling) section and of its Infra failures and CI failures subsections. Step names (Step 1, Step 1b) are [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps of that skill, and "gate step" names a step of its [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate). The loop reads this file when a trigger sentence of those sections applies.

⟨baseline lines 471–494, with the link substitution⟩

## Infra failures

⟨baseline lines 498–527, with the link substitution, indentation kept⟩

## CI failures

⟨baseline lines 531–536, with the link substitution⟩
```

After the substitution, FH line 12 (from baseline 478) contains Anchor 5, and FH line 41 (from baseline 507) contains Anchor 10.

README, appended to the table under `### Loop skill layout`, right after the Emission points row, in this order:

```markdown
| Failure handling | `references/backlog-failure-handling.md` | When a unit fails (a delivery `BLOCKED` or `PARTIAL`, a failed gate step, a red PR CI, a remote operation past its REST fallback); before a `fix-pass` stage runs or is relaunched |
| Infra failures | `references/backlog-failure-handling.md` | Before the infra cleanup (also at tick-start step 4); before classifying, retrying or blocking a failure as `infra` |
| CI failures | `references/backlog-failure-handling.md` | When a PR's CI is red; before rerunning failed CI jobs |
```

### 5.2 Lint changes (`scripts/lint_plugin.py`)

Module docstring, entry 13 (replaces the baseline entry in full):

```text
  13. Cheap-gate contract: commands.preflight and commands.reuse_suite are documented in the skill,
      the template and README; the skill's gate reference carries both check blocks verbatim, the
      seven fixed report lines and the rule anchors (one anchor stays in the skill, one is in its
      failure-handling reference); both blocks are executed in temporary directories (the reuse
      block on temporary git repositories).
```

After `QG_REF`:

```python
# Failure handling, Infra failures and CI failures moved out of the core
# (card: odd/P160-context-diet/outcomes/O-09-failure-handling.md).
FH_REF = "references/backlog-failure-handling.md"
```

Gate-output:

```python
GO_GATE = QG_REF
GO_FAILURE = FH_REF
# ...
# Required verbatim anywhere in GO_GATE, in report order, except the indices in
# GO_HANDOFF_IN_FAILURE, which are required in GO_FAILURE.
GO_HANDOFF_ANCHORS: Tuple[str, ...] = (
    # entries 0-4 unchanged
    "the fix-pass handoff of [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) step 2",
)
GO_HANDOFF_IN_FAILURE = frozenset({5})   # Failure handling step 1 (FH); replaces GO_HANDOFF_IN_CORE


def check_gate_output_contract(root: Path) -> None:
    """... the fix-pass handoff anchors are present (the one in GO_HANDOFF_IN_FAILURE in the
    failure-handling reference GO_FAILURE, the others in GO_GATE) ... (rest of the docstring unchanged)
    """
    texts: Dict[str, Optional[str]] = {}
    for rel in dict.fromkeys((GO_SKILL, GO_GATE, GO_FAILURE) + GO_RETIRED_FILES):
        ...                                                   # unchanged read / "file does not exist"
    # ... span, sentences, capture line, GO_FILE_ANCHORS unchanged ...
    for i, anchor in enumerate(GO_HANDOFF_ANCHORS):
        rel = GO_FAILURE if i in GO_HANDOFF_IN_FAILURE else GO_GATE
        text = texts[rel]
        if text is not None and anchor not in text:
            report(root / rel, 1, GO_PREFIX + f"missing handoff anchor '{anchor}'", root)
    # ... retired loop, helper and capture self-tests unchanged ...
```

Cheap-gate:

```python
CG_GATE = QG_REF
CG_FAILURE = FH_REF
# ...
# Rule anchors (spec §3.2 (d)), required verbatim in CG_GATE, in report order, except the
# indices in CG_ANCHORS_IN_CORE, which are required in CG_SKILL, and in CG_ANCHORS_IN_FAILURE,
# which are required in CG_FAILURE.
CG_ANCHORS_IN_CORE = frozenset({0})        # "Only the literal `true` turns it on" (Project config row)
CG_ANCHORS_IN_FAILURE = frozenset({10})    # "a pre-flight run that ended on an API error" (Infra failures)


def check_cheap_gate_contract(root: Path) -> None:
    """... and the rule anchors are carried by CG_GATE or, for CG_ANCHORS_IN_CORE, by the skill, or, for
    CG_ANCHORS_IN_FAILURE, by the failure-handling reference (CG_FAILURE); ... (rest unchanged)
    """
    # ... after gate_path:
    failure = _cg_read(root, CG_FAILURE)
    failure_path = root / CG_FAILURE
    # ... steps 1-6 unchanged ...
    for i, anchor in enumerate(CG_ANCHORS):
        if i in CG_ANCHORS_IN_CORE:
            text, path = skill, skill_path
        elif i in CG_ANCHORS_IN_FAILURE:
            text, path = failure, failure_path
        else:
            text, path = gate, gate_path
        if anchor not in text:
            report(path, 1, CG_PREFIX + f"missing anchor '{anchor}'", root)
    # ... step 8 unchanged ...
```

Registry and ceiling:

```python
OD_SECTIONS: Tuple[OnDemandSection, ...] = (
    # entries [0]-[5] unchanged: Remote operations, Quality gate, Tick start, Salvage-and-restore,
    # GitHub source, Emission points
    OnDemandSection(heading="## Failure handling", reference=FH_REF,
                    trigger=("<Trigger FH of section 5.1, character for character>"),
                    when=("<the first README cell of section 5.1, character for character>")),
    OnDemandSection(heading="### Infra failures", reference=FH_REF,
                    trigger=("<Trigger IF>"), when=("<the second README cell>")),
    OnDemandSection(heading="### CI failures", reference=FH_REF,
                    trigger=("<Trigger CF>"), when=("<the third README cell>")),
)

# Ratchet (map R-4): an outcome may only LOWER this, to the core's new `wc -c`. Never raise it.
CORE_CEILING_BYTES = <measured wc -c of the core after Step 3>   # was 83952 (O-08); dry run 78163
```

No other constant, function or docstring changes. AC-5(c) enforces this.

### 5.3 Retargeted pins (every assertion kept)

Count = occurrences in the moved lines (baseline 471–494, 498–527, 531–536) / in the rest of the core.

| Check | Assertion | Constant(s) | Count | File read, after |
|-------|-----------|-------------|-------|------------------|
| gate-output | Handoff anchors 1–5 | `GO_HANDOFF_ANCHORS[0:5]` | 0 / 0 | `QG_REF` (unchanged; `mut_quality_gate.py` G7-1–G7-5) |
| gate-output | Handoff anchor 6 (Fix-pass handoff in Failure handling step 1) | `GO_HANDOFF_ANCHORS[5]` (link-rewritten), `GO_HANDOFF_IN_FAILURE` | 1 / 0 | **FH** (rows G1–G3, M1) |
| gate-output | Retired wording absent | `GO_HANDOFF_RETIRED`, `GO_RETIRED_FILES` | 0 / 0 | core and every registered reference, FH included (row N2) |
| cheap-gate | Anchor 1 | `CG_ANCHORS[0]`, `CG_ANCHORS_IN_CORE` | 0 / 1 | core (unchanged; row K3) |
| cheap-gate | Anchors 2–10 | `CG_ANCHORS[1:10]` | 0 / 0 | `QG_REF` (unchanged; `mut_quality_gate.py` K6-1–K6-9) |
| cheap-gate | Anchor 11 (Infra failures cause list) | `CG_ANCHORS[10]`, `CG_ANCHORS_IN_FAILURE` | 1 / 0 | **FH** (rows K1, K2, M2) |
| 12 backlog-archive | `BA_NAME` absent | `BA_NAME_FILES` | 0 / 0 | core and every registered reference, FH included (row N1) |
| 9 event-log | (a) every marker names a known type | `EVENT_MARKER`, `OD_SCAN_FILES` | 0 / 0 | core and every registered reference, FH included (row E1) |
| 16 on-demand | Stub, trigger, file, README row | `OD_SECTIONS[6]`–`[8]` | — | core, FH, README (rows T1–T13) |
| 17 core-ceiling | Core size | `CORE_CEILING_BYTES` | — | core (lowered; rows B1–B3, C1) |

Checks 1–8, 10, 11, 14, 15, pr-servicing, remote-mode, endpoint-keys, artifact-notes and backlog-scan pin no text of the moved lines, and their code is not changed. The baseline bare-heading probe gave only the two anchor problems (J-6).

### Defensive contract

```text
FH_REF, GO_FAILURE, CG_FAILURE (module constants)
  Validates:  existence of FH by check 16 (missing → "reference file '…' does not exist" at FH:1), by the
              gate-output check ("file does not exist" at FH:1) and, through the anchor, by the cheap-gate check
  Fails with: n/a (constants)
  Invariants: GO_FAILURE == CG_FAILURE == FH_REF == OD_SECTIONS[6..8].reference; FH_REF fullmatches OD_REFERENCE

GO_HANDOFF_IN_FAILURE, CG_ANCHORS_IN_CORE, CG_ANCHORS_IN_FAILURE (module constants)
  Validates:  n/a (constants)
  Fails with: n/a
  Invariants: CG_ANCHORS_IN_CORE ∩ CG_ANCHORS_IN_FAILURE = ∅; every index is valid for its tuple; together with
              the gate default, each anchor is read from exactly one file

check_gate_output_contract(root: Path) -> None
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; unreadable FH → "gate-output contract: file does not exist" at FH:1 (Anchor 5 skipped,
              every other part still runs); Anchor 5 absent from FH → "missing handoff anchor '<Anchor 5>'" at FH:1
  Invariants: reads files under root, writes only inside TemporaryDirectory instances, appends to `problems` only;
              message order unchanged (span block, file anchors, handoff anchors, retired)

check_cheap_gate_contract(root: Path) -> None
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; unreadable FH reads as "" → "missing anchor '<Anchor 10>'" at FH:1; every other
              message unchanged
  Invariants: as before (additive, temporary directories only); anchor order unchanged

OD_SECTIONS[6] — FH stub, OD_SECTIONS[7] — IF stub, OD_SECTIONS[8] — CF stub (registry entries)
  Validates:  by _od_findings at run time: reference fullmatches OD_REFERENCE; trigger names
              "${CLAUDE_PLUGIN_ROOT}/" + reference; the heading line exists in the core; the trigger is on one line
              inside the stub span (FH: up to "## End of tick", sub-stubs included; IF: up to "### CI failures";
              CF: up to "## End of tick"); README has its row
  Fails with: each violation → its existing "on-demand contract: …" message at its file (lint exit 1)
  Invariants: trigger equals the core line character for character; entries [0]–[5] unchanged and first

CORE_CEILING_BYTES
  Validates:  ≤ CORE_BASELINE_BYTES, by _ceiling_findings
  Fails with: core above it → "core-ceiling contract: <size> bytes, above the ceiling …" (exit 1)
  Invariants: ratchet — lowered from 83952 to the measured post-O-09 size (≤ 78300); never raised

Trigger FH, Trigger IF, Trigger CF (loop text; trust boundary: delivery Results, gate output, CI and GitHub
responses that the loop classifies)
  Validates:  each failure cause named in section 1 → FH is read before the loop classifies, retries, fixes or
              blocks; the rules it holds (moved verbatim) are unchanged, including "when in doubt it is not
              `infra`" and "a failing test is never `infra`"
  Fails with: a missing FH is prevented at the repository level, not at run time: checks 16, the gate-output
              and cheap-gate checks and check 4 fail lint (T10, M1, M2)
  Invariants: no fix pass, `infra` cleanup, retry, rerun or block happens before FH is read; a tick with none of
              these never needs FH
```

The behavior of the moved rules does not change. The three triggers, the FH title, the bridge paragraph and the two `##` headings are the only new loop text. Every trigger fails safe: it fires at or before the first moment the moved text can be needed.

## 6. Steps

### Step 1 — Create the failure-handling reference

**Goal:** FH holds the moved lines verbatim (links substituted, indentation kept), while the core, the lint and README are unchanged and lint stays green.

**File(s):** `references/backlog-failure-handling.md` (new)

**Types/Signatures:**

```markdown
# Failure handling
<FH bridge paragraph of section 5.1>
<baseline 471–494, J-4 substitution>
## Infra failures
<baseline 498–527, J-4 substitution>
## CI failures
<baseline 531–536, J-4 substitution>
```

**Implementation Notes:**
- Build the file by script from `git show e8d3a19:skills/agentic-backlog/SKILL.md`, not by retyping. Copy the title, bridge paragraph and two `##` headings exactly from section 5.1. Put one blank line between blocks and end with one final newline (AC-5(a)).
- Substitution: first protect `](#infra-failures)`, then replace every other `](#` with `](../skills/agentic-backlog/SKILL.md#`, on moved lines only. Check that FH line 12 contains Anchor 5 in its rewritten form and FH line 41 contains Anchor 10.
- Do not touch the core, the lint or README in this step.

**Done-when:**
- Lint prints `0 problem(s)`. Check 5 resolves all 17 links in FH (14 moved, 3 in the bridge paragraph).
- The Verbatim script's `fh-ref` check passes, and `new-text` passes for the bridge paragraph.
- `git diff --stat e8d3a19 -- skills/ scripts/ README.md` is empty.

### Step 2 — Bind the gate-output and cheap-gate anchors to the reference

**Goal:** Anchor 5 (link-rewritten) and Anchor 10 are read from FH, with every other assertion of the two checks unchanged, while the core still carries the moved text.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
FH_REF = "references/backlog-failure-handling.md"
GO_FAILURE = FH_REF
GO_HANDOFF_IN_FAILURE = frozenset({5})      # replaces GO_HANDOFF_IN_CORE
CG_FAILURE = FH_REF
CG_ANCHORS_IN_CORE = frozenset({0})
CG_ANCHORS_IN_FAILURE = frozenset({10})
# check_gate_output_contract(root: Path) -> None, check_cheap_gate_contract(root: Path) -> None: signatures unchanged
```

**Implementation Notes:**
- Apply section 5.2 exactly: docstring entry 13, `FH_REF` right after `QG_REF`, the gate-output and cheap-gate constants and comments, the link rewrite of `GO_HANDOFF_ANCHORS[5]`, and the bodies and docstrings of the two functions.
- Delete `GO_HANDOFF_IN_CORE`. No other code uses it (grep to confirm).
- Do not add `OD_SECTIONS` entries or change the ceiling yet. Change no other constant or function (AC-5(c)).

**Done-when:**
- Lint prints `0 problem(s)`. The core still carries the moved text, but only FH satisfies the retargeted anchors.
- The same mutations as Runner rows G1–G3, K1, K2, L1 and M1/M2, applied by hand to scratch copies, each exit 1 with the row's message in the row's file (the Runner itself reports these rows `PENDING` until Step 3 registers FH in `OD_SECTIONS`); Runner row K3 is `ok`. The Runner rows themselves are confirmed `ok` in Step 3's Done-when.

### Step 3 — Cut the core to the stubs and register them

**Goal:** The core carries Trigger FH, Trigger IF and Trigger CF instead of the moved lines. Lint pins the three stubs through the registry, and README lists them.

**File(s):** `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py`, `README.md`

**Types/Signatures:** (trigger and cell texts in section 5.1)

```python
OD_SECTIONS: Tuple[OnDemandSection, ...] = (
    # [0]-[5] unchanged
    OnDemandSection(heading="## Failure handling", reference=FH_REF, trigger="<Trigger FH>", when="<first README cell>"),
    OnDemandSection(heading="### Infra failures", reference=FH_REF, trigger="<Trigger IF>", when="<second README cell>"),
    OnDemandSection(heading="### CI failures", reference=FH_REF, trigger="<Trigger CF>", when="<third README cell>"),
)
```

**Implementation Notes:**
- Rebuild the core by script from the baseline:
  - keep lines 1–470, then write the Trigger FH line;
  - keep 495–497, then write the Trigger IF line;
  - keep 528–530, then write the Trigger CF line;
  - keep 537 to the end.
- Copy each trigger line from section 5.1 exactly. Trigger CF contains straight double quotes (`"CI rerun not permitted"`), which become `\"` in the Python string.
- Copy each trigger line into its registry `trigger`, and each README cell into `when`, character for character.
- Insert the three README rows right after the Emission points row of the `### Loop skill layout` table, in the order FH, IF, CF.

**Done-when:**
- Lint prints `0 problem(s)`. The ceiling still holds, because the core shrank.
- The Verbatim script's checks `core-diff`, `new-text` and `evals-scope` pass. `lint-diff` passes, except that it reports the ceiling as not yet lowered.
- Runner rows T1–T13, G1–G3, K1–K3, N1, N2, E1, L1, L2, M1 and M2 are `ok`.

### Step 4 — Lower the ceiling and verify

**Goal:** Lint fails when the core grows past its measured post-O-09 size, and the scoped verification shows that every pin, old and retargeted, still fails on its defect, and that the covering smoke case passes unchanged.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
CORE_CEILING_BYTES = <measured wc -c of the core>   # ratchet: was 83952 (O-08); only lowered; dry run 78163
```

**Implementation Notes:**
- Run this step last, after Steps 1–3 are final. Measure `wc -c < skills/agentic-backlog/SKILL.md` and set `CORE_CEILING_BYTES` to exactly that integer (dry run: 78,163, at most 78,300). Any later edit to the core in this outcome means measuring and setting it again.
- The check-17 self-test reads the constant, so it needs no change.
- Before the Result, reconcile every card sentence about changed or unchanged code with `git diff e8d3a19 -- scripts/ skills/ references/ README.md CLAUDE.md evals/` (map §2.5, D-29). Record any mismatch as a deviation.

**Done-when:**
- Lint prints `0 problem(s)` and exits 0.
- The Runner prints `rows: 31; ok: 31; failed: 0`. The Verbatim script prints `verbatim: ok`.
- **Scoped verification:**
  - lint as above;
  - the Runner and the Verbatim script as above;
  - the five earlier runners print the AC-6 lines, with exactly G8 and B1 as their non-`ok` rows, saved in `evidence/runners-regression-o09.txt`;
  - `claude plugin eval . --case gate-fix-pass-handoff --ablation none --runs 1 --trust-plugin --no-publish --scaffold` is green at ≤ $0.45, saved in `evidence/eval-green-o09.txt` (AC-7).
- The full smoke suite is **deferred to gate** (see the Smoke suite note under section 2).

## 7. Delivery Record

**Delivered:** 2026-12-17   **Baseline:** `e8d3a19471f54bfd3f7d54a7aad425d0110eca51`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evidence/mut_failure_handling.py` › `B0`–`B3` | B2, B3 failed: `PENDING` (ceiling 83,952 not lowered); B0, B1 regression rows, ok on baseline | passed (ceiling = core = 78,163 bytes) |
| AC-2 | `evidence/mut_failure_handling.py` › `T1`–`T13` | failed: `PENDING` (no `OD_SECTIONS` entry for the three stubs) | passed |
| AC-3 | `evidence/mut_failure_handling.py` › `C1` | regression row, ok on baseline | passed |
| AC-4 | `evidence/mut_failure_handling.py` › `G1`–`G3`, `K1`–`K3`, `N1`, `N2`, `E1`, `L1`, `L2`, `M1`, `M2` | failed: `PENDING` (no `FH_REF`); K3 regression row, ok on baseline | passed |
| AC-5 | `evidence/verbatim_failure_handling.py` › `fh-ref`, `core-diff`, `lint-diff`, `new-text`, `evals-scope` | failed: `fh-ref` (no FH), `core-diff` (first difference at line 471), `lint-diff` (no `FH_REF`); `new-text`, `evals-scope` ok | passed (`verbatim: ok`) |
| AC-6 | `evidence/mut_rest_fallbacks.py`, `mut_quality_gate.py`, `mut_inflight_reconciliation.py`, `mut_github_emission.py`, `mut_registry_negative_pins.py` › all rows | regression rows: 93/93, 90/90, 15/15, 32/32, 24/24 on baseline | passed: 93/93, 89/90 (only `G8`, historical), 15/15, 32/32, 23/24 (only `B1`, historical) (`evidence/runners-regression-o09.txt`) |
| AC-7 | `evals/gate-fix-pass-handoff/graders/*` | regression case (run after Step 4) | passed: 4/4 graders, $0.42 per run (≤ $0.45; baseline $0.37–$0.41), `evals/` unchanged (`evidence/eval-green-o09.txt`) |

Red evidence: `evidence/mut_failure_handling-red.txt` (`rows: 31; ok: 4; failed: 27`), `evidence/verbatim_failure_handling-red.txt` (`verbatim: FAILED`). Green evidence: `evidence/mut_failure_handling-green.txt` (`rows: 31; ok: 31; failed: 0`), `evidence/verbatim_failure_handling-green.txt` (`verbatim: ok`).

**Files changed:** `references/backlog-failure-handling.md` — new; title, bridge paragraph and the moved Failure handling, Infra failures and CI failures text (links substituted). `skills/agentic-backlog/SKILL.md` — three bodies replaced by Trigger FH, IF and CF (83,952 → 78,163 bytes). `scripts/lint_plugin.py` — `FH_REF`, `GO_FAILURE`, `GO_HANDOFF_IN_FAILURE` (replaces `GO_HANDOFF_IN_CORE`), Anchor 5 link rewrite, `CG_FAILURE`, `CG_ANCHORS_IN_FAILURE`, `CG_ANCHORS_IN_CORE = {0}`, the two checks' reads and docstrings, module docstring entry 13, three `OD_SECTIONS` entries, `CORE_CEILING_BYTES = 78163`. `README.md` — three `Loop skill layout` rows; two clauses of the Lint bullet. `CLAUDE.md` — two clauses of the lint bullet. `odd/P160-context-diet/outcomes/evidence/` — Runner, Verbatim script, red/green outputs, `runners-regression-o09.txt`, `eval-green-o09.txt`. `odd/P160-context-diet/map.md` — status, D-46, D-47, Learnings row.
**Tests:** 2 added (Runner with 31 rows, Verbatim script with 5 checks), 0 updated — scoped command: `python3 -I -B odd/P160-context-diet/outcomes/evidence/mut_failure_handling.py <repo> <scratch>` and `python3 -I -B odd/P160-context-diet/outcomes/evidence/verbatim_failure_handling.py <repo> <scratch>`, plus the five earlier runners and `claude plugin eval . --case gate-fix-pass-handoff --ablation none --runs 1 --trust-plugin --no-publish --scaffold` — result: 31 passed, 0 failed; verbatim ok; earlier runners 252 of 254 rows passed, the 2 non-ok rows are the historical `G8` and `B1` (J-7); eval 4/4 — lint: `python3 -I -B scripts/lint_plugin.py` — exit 0. Full smoke suite: deferred to gate
**Review findings:** 2 found, 2 fixed, 0 open — 2-1 LOW: CLAUDE.md and README lint bullets still placed the fix-pass handoff anchor in the skill's Failure handling (fixed in the docs stage); 2-2 LOW: they still said two cheap-gate anchors stay in the skill (fixed in the docs stage)
**Docs updated:** `README.md`, `CLAUDE.md` (contract sweep: 16 rows, 2 doc-side drifts fixed, no code-side or unverifiable rows)
**Deviations from card:** Step 2's Done-when named Runner rows that report `PENDING` until Step 3 registers FH; Step 2 was verified with the same mutations applied by hand, and the rows passed at Step 3. The card's Step 2 Done-when was corrected by change request (D-47)
**Learnings:** A-2 holds for Failure handling: `gate-fix-pass-handoff` passed unchanged at $0.42 per run, within the $0.37–$0.41 baseline plus one Read and under the $0.45 bound. Runner rows that need a registry entry cannot verify a step that comes before the registration; later cards should put registry-dependent rows in the registering step's Done-when. `mut_registry_negative_pins.py` row B1 hard-codes the O-08 ceiling and is historical from O-09 on, as is `mut_quality_gate.py` G8; the map's O-09 acceptance named only G8. Later runners should not pin an unchanged ceiling. Core 78,163 bytes, 14,805 above the 63,358 target; 137 bytes under O-09's 78,300 target

**After merging main (ff40d16, 2026-12-23):** the core and `CORE_CEILING_BYTES` were measured again at 77,996 bytes (14,638 above the 63,358 target, 304 under 78,300). The 78,163 figures above and the saved outputs are from before the merge. Lint 0 problems; smoke evals 30/30. Of the earlier runners, only `G8` and `B1` of the registry are historical; `B0` of four runners and `K1` of the registry failed when lints ran in parallel on a loaded machine; rerun one row at a time they pass, and `G8` and `B1` are the only failures (`evidence/runners-regression-o09.txt`).
