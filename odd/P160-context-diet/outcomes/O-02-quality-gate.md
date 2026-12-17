# O-02 — Quality gate on demand

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** high

## 1. Outcome

A tick that does not run the quality gate no longer loads its steps, because they now live in `references/backlog-quality-gate.md`. A tick that runs, re-runs or hands over a gate failure reads that file through a lint-pinned trigger sentence in the "Quality gate" stub, and it reaches the same verdicts and records the same lines as before. Every lint pin on the gate text still fails on the same defects, now in the reference file, and the core-size ceiling is lowered to the new size.

## 2. Acceptance Criteria

Notation:
- **Baseline:** commit `c60f4f2`. Its core is `skills/agentic-backlog/SKILL.md`, 117,821 bytes (= `CORE_CEILING_BYTES` after O-01). Baseline line numbers below refer to that file.
- **Core:** `skills/agentic-backlog/SKILL.md` on the branch.
- **Ref:** `references/backlog-quality-gate.md`.
- **Lint:** `python3 -I -B scripts/lint_plugin.py [<root>]`.
- **Runner:** `odd/P160-context-diet/outcomes/evidence/mut_quality_gate.py`, invoked as `python3 -I -B <runner> <repo> <scratch dir>`. It follows `mut_rest_fallbacks.py` (O-01): for each row it applies one mutation to a fresh copy C of the working tree, runs `python3 -I -B C/scripts/lint_plugin.py C`, and requires exit 1 plus the row's expected output. For a row marked **[Ref]**, some output line must start with `references/backlog-quality-gate.md:` and contain the expected message; for a row marked **[core]**, that line must start with `skills/agentic-backlog/SKILL.md:`. It reads the pin constants from the branch's lint module. A row whose prerequisite does not exist yet (Ref, the registry entry) is reported `PENDING` and counts as failed. It has pin-count guard rows `N-*` that appear only on a count mismatch with the numbers below. It prints `rows: <n>; ok: <n>; failed: <n>`.
- **Verbatim script:** `odd/P160-context-diet/outcomes/evidence/verbatim_quality_gate.py`, invoked the same way. It compares the branch with `git show c60f4f2:<path>` and prints `verbatim: ok` or one line per failed check.
- **Link substitution (J-4):** every `](#` other than `](#quality-gate)` becomes `](../skills/agentic-backlog/SKILL.md#`.
- Both scripts are written by the test engineer in the red stage. Their output is saved next to them as `.txt` files. Neither script nor its output contains an absolute path of the machine it ran on.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the finished branch **When** Lint runs on the repository **Then** it prints `lint_plugin: 0 problem(s)` and exits 0. Also, `CORE_CEILING_BYTES` equals `wc -c < skills/agentic-backlog/SKILL.md`, and that value is below 117,821 (the ratchet went down) | Test: Runner › rows `B0 baseline` (0 problems on the unmutated copy), `B1 ceiling equals size`, `B2 ceiling below O-01 ceiling` |
| AC-2 | **Given** a copy of the finished tree with one on-demand mutation (**failure path: contract text missing**) **When** Lint runs **Then** it exits 1 and prints the `on-demand contract: ` message:<br>• T1: the gate trigger sentence deleted from the core → `stub '## Quality gate' has no trigger sentence for 'references/backlog-quality-gate.md'`<br>• T2: the trigger sentence moved to the line after `## Commit message` → same message as T1<br>• T3: the stub heading renamed to `## Quality gates` → `no stub heading '## Quality gate'`<br>• T4: Ref deleted → `reference file 'references/backlog-quality-gate.md' does not exist`<br>• T5: the README layout row of the gate deleted → `README layout table missing row '\| Quality gate \|` | Test: Runner › rows `T1 trigger removed` to `T5 README row deleted` |
| AC-3 | **Given** a copy of the finished tree whose core has one byte more than `CORE_CEILING_BYTES` (one `x` appended) (**failure path: limit exceeded**) **When** Lint runs **Then** it exits 1 and prints `core-ceiling contract: <ceiling + 1> bytes, above the ceiling CORE_CEILING_BYTES = <ceiling>` | Test: Runner › row `C1 core one byte above ceiling` |
| AC-4 | **Given** a copy of the finished tree with one retargeted-pin mutation (**failure path: contract text missing, out of place or forbidden**) **When** Lint runs **Then** it exits 1 with the existing message of the existing check, in the file named:<br>• **gate-output** — G1 **[Ref]**: the line whose strip equals `GO_CAPTURE_LINE` deleted from Ref → `gate-output contract: missing capture line '<GO_CAPTURE_LINE>'` (the map's named row); G2 **[Ref]**: that line deleted from Ref and appended to the core → same message (binding row); G3 **[Ref]**: `GO_SECTION` deleted from Ref → `missing section '**Gate logs and summary.**'`; G4 **[Ref]**: `GO_SECTION_END` deleted from Ref → `section not before '<GO_SECTION_END>'`; G5-1…G5-15 **[Ref]**: every occurrence of one `GO_SENTENCES` entry deleted from Ref → `missing sentence '<s>'`; G6 **[Ref]**: `GO_FILE_ANCHORS[0]` deleted → `missing anchor '<a>'`; G7-1…G7-5 **[Ref]**: one of `GO_HANDOFF_ANCHORS[0:5]` deleted → `missing handoff anchor '<a>'`; G8 **[core]**: `GO_HANDOFF_ANCHORS[5]` deleted from the core → same form; G9-1…G9-3 **[Ref]**: one `GO_HANDOFF_RETIRED` entry appended to Ref as a line → `retired handoff wording '<r>'`<br>• **test-summary** — S1-1…S1-6 **[Ref]**: one of `TEST_SUMMARY_REASONS[0:6]` deleted from Ref → `test-summary contract: missing fixed string '<t>'`; S2-1…S2-4 **[Ref]**: one of `TS_ANCHORS[2:6]` deleted (every occurrence) → `missing anchor '<a>'`; S3 **[Ref]**: `TS_ANCHORS[3]` deleted from Ref and appended to the core → same message (binding row)<br>• **cheap-gate** — K1 / K2 **[Ref]**: the first line of the reuse / pre-flight block deleted from Ref → `cheap-gate contract: missing block 'reuse'` / `'preflight'`; K3 **[Ref]**: the reuse block's `else` line changed to `else :` → `block 'reuse' differs at line`; K4 **[Ref]**: the nine pre-flight block lines deleted from Ref and appended to the core → `missing block 'preflight'` (binding row); K5-1…K5-7 **[Ref]**: every occurrence of one `CG_LINES` entry deleted from Ref → `missing fixed string '<l>'`; K6-1…K6-9 **[Ref]**: one of `CG_ANCHORS[1:10]` deleted → `missing anchor '<a>'`<br>• **scoped-verification** — V1, V2 **[Ref]**: the Ref line that contains one `SV_BACKLOG_PINS` entry (after `normalize`) deleted → `scoped-verification contract: missing pinned text '<p>'`<br>V3 **[Ref]**: the Ref line holding `SV_BACKLOG_PINS[0]` deleted from Ref and appended to the core → same message (binding row)<br>• **inline-roles** — I1 **[Ref]**: the Ref line holding the `Execution` field default deleted → `inline contract: missing 'absent means delegated' (default of the Execution field)`; I2 **[Ref]**: that line deleted from Ref and appended to the core → same message (binding row)<br>• **artifact-notes** — A1 **[Ref]**: `AN_STEP3_PIN` deleted from Ref → `artifact-notes contract: agentic-backlog step 3 missing '<AN_STEP3_PIN>'`; A2 **[Ref]**: that pin moved to the line after Ref's `4. **PR CI.**` line → same; A3 **[Ref]**: that pin deleted from Ref and appended to the core → same (binding row); A4 **[core]**: `AN_PR_PIN` deleted from the core → `agentic-backlog PR body missing '<AN_PR_PIN>'`<br>• **backlog-archive** — X1 **[Ref]**: the line `backlog-archive` appended to Ref → `backlog-archive contract: names 'backlog-archive' (the loop never runs the archive skill)`<br>• **links** — L1 **[Ref]**: in Ref, `#failure-handling` of a link to the core changed to `#zz-nope` → `broken anchor ../skills/agentic-backlog/SKILL.md#zz-nope`; L2 **[Ref]**: Ref's first `](#quality-gate)` changed to `](#zz-nope)` → `broken anchor #zz-nope`<br>• **missing Ref** — the T4 mutation (Ref deleted), one row per check, each **[Ref]** at line 1: M1 `inline contract: file does not exist`; M2 `test-summary contract: file does not exist`; M3 `gate-output contract: file does not exist`; M4 `cheap-gate contract: missing block 'reuse'`; M5 `scoped-verification contract: file does not exist`; M6 `artifact-notes contract: cannot read references/backlog-quality-gate.md`; M7 `backlog-archive contract: file does not exist` | Test: Runner › rows `G1`…`G9-3`, `S1-1`…`S3`, `K1`…`K6-9`, `V1`…`V3`, `I1`, `I2`, `A1`…`A4`, `X1`, `L1`, `L2`, `M1`…`M7` (79 rows; with B0–B2, T1–T5 and C1, 88 rows; the shipped Runner has 90 rows, because test-agent added `G9-core` and `X2`, see Deviations) |
| AC-5 | **Given** the finished branch **When** the Verbatim script runs **Then** every check holds, and it prints `verbatim: ok`:<br>(a) `ref-body`: Ref's lines from the first line that starts with `1. **Result block validation.**` to the end equal baseline lines 503–670 in order, after the link substitution, except that baseline lines 523–531 are replaced by exactly the one pointer line of section 5.1 (J-2). Ref ends with one newline after the line from baseline 670.<br>(b) `ref-head`: Ref's lines before that equal the title, blank, bridge paragraph and blank lines of section 5.1.<br>(c) `core-diff`: the core equals the baseline with only this change: baseline lines 502–671 become, in order, a blank line, the trigger sentence, a blank line, the lead-in line, a blank line, baseline lines 523–531 each with exactly its first 6 spaces removed (line 528 stays empty), and a blank line. Baseline lines 1–501 and 672 to the end are unchanged and in order.<br>(d) `pins-kept`: the branch's `TEST_SUMMARY_REASONS`, `TS_ANCHORS`, `GO_SECTION`, `GO_SECTION_END`, `GO_CAPTURE_LINE`, `GO_SENTENCES`, `GO_FILE_ANCHORS`, `GO_HANDOFF_ANCHORS`, `GO_HANDOFF_RETIRED`, `CG_REUSE_BLOCK`, `CG_PREFLIGHT_BLOCK`, `CG_LINES`, `CG_ANCHORS`, `SV_BACKLOG_PINS`, `ABSENT_DEFAULT`, `AGENT_STOP_REASON`, `AN_STEP3_START`, `AN_STEP4_START`, `AN_STEP3_PIN`, `AN_PR_LINE`, `AN_PR_PIN`, `BA_NAME` and `BA_LOOP_PINS` equal the baseline constants entry for entry. No assertion was dropped | Test: Verbatim script › checks `ref-body`, `ref-head`, `core-diff`, `pins-kept` |
| AC-6 | **Given** the finished branch, and `git diff --exit-code c60f4f2 -- evals/` exits 0 (no case file changed) **When** these cases run: `gate-step1-lint-segment` with `--runs 3` (map §3.1, the `max_turns: 12` risk), and `gate-cheaper-regates`, `gate-fix-pass-handoff`, `gate-reads-test-summary` and `backlog-services-conflicted-pr` with `--runs 1` each **Then** every grader passes in every run, within the case's unchanged `max_turns`. Each run costs at most $0.45 (map D-23, **failure path: limit exceeded**). Each run's cost is recorded in the Delivery Record next to the case's baseline range (J-9), for the map Decision Log row that NFR-2 requires. The eval CLI reports no per-run turn counts, so the `max_turns` bound is shown by every grader passing with no max-turns stop (change request CR-4) | Test: `evals/gate-step1-lint-segment/graders/*`, `evals/gate-cheaper-regates/graders/*`, `evals/gate-fix-pass-handoff/graders/*`, `evals/gate-reads-test-summary/graders/*`, `evals/backlog-services-conflicted-pr/graders/*`. Command: `claude plugin eval . --case <name> --ablation none --runs <n> --trust-plugin --no-publish --scaffold`. Results go in the Delivery Record |

Pin counts the Runner guards (`N-*` rows): `GO_SENTENCES` 15, `GO_HANDOFF_ANCHORS` 6, `GO_HANDOFF_RETIRED` 3, `TEST_SUMMARY_REASONS` 8, `TS_ANCHORS` 6, `CG_LINES` 7, `CG_ANCHORS` 11, `SV_BACKLOG_PINS` 2.

**Red phase.** The red runs happen before Step 1, against the baseline tree plus the two new scripts:
- Runner on baseline: rows T1–T5, B2, and every **[Ref]** row report `PENDING`/failed, because Ref and the registry entry do not exist and the ceiling is still 117,821. Rows B0, B1, C1, G8 and A4 are `ok` on baseline: they are regression rows, not red evidence.
- Verbatim script on baseline: fails with Ref missing.

The eval cases are regression cases (they pass on the baseline), so they have no red run. Their first run is after Step 4.

**If an eval case is red after Step 4:** never edit the case. This includes `max_turns`, `allowed_tools`, graders, fixture and prompt (map §2.1, D-13, D-19). The options, in this order:
- Strengthen the stub's trigger wording, through a card change request that keeps every pin and the registry trigger in sync.
- For `gate-step1-lint-segment` only: keep gate step 1 in the core (map §3.1), through a card change request that moves baseline lines 503–513 back into the stub and updates J-1, section 5.1, AC-5 and the inventory.
- Escalate to refine mode, because A-2 is falsified for this section.

## 3. Scope

**In:**
- New `references/backlog-quality-gate.md`: title, bridge paragraph, and baseline lines 503–670 (gate steps 1–4) with the link substitution, except the masking-and-narrowing bullet (baseline 523–531), which becomes one pointer line (J-2).
- `skills/agentic-backlog/SKILL.md`, section `## Quality gate` only: the heading and the opening paragraph (baseline 499–501) stay. The trigger sentence, the lead-in line and the de-indented masking-and-narrowing bullet replace baseline lines 502–671 (J-2).
- `scripts/lint_plugin.py`:
  - New constant `QG_REF` and the per-assertion file bindings of section 5.3, in checks 7 (inline), 10 (test-summary), 13 (cheap-gate), 14 (scoped-verification), gate-output, artifact-notes and backlog-archive.
  - The artifact-notes helpers take the gate text as a separate argument (J-7).
  - A second `OD_SECTIONS` entry.
  - `CORE_CEILING_BYTES` lowered to the measured post-O-02 size.
- `README.md`: a second row in the `### Loop skill layout` table.
- Test artifacts (test engineer, red stage): the Runner, the Verbatim script and their `.txt` outputs, and the eval summary, under `odd/P160-context-diet/outcomes/evidence/`.
- Docs stage (docs-agent, contract sweep), smallest clause edits only:
  - README's **Lint** bullet: the test-summary, gate-output, cheap-gate, scoped-verification (gate part), artifact-notes (gate step 3) and inline-roles clauses say that the gate text they pin is in `references/backlog-quality-gate.md`.
  - CLAUDE.md's lint bullet: the same clauses name the reference file. The one-sentence rewrite is O-07.

**Out:**
- Every other section of the core. That includes Project config rows, tick start step 3 and its "masking and narrowing check of [Quality gate](#quality-gate) step 2.2" sentence, Failure handling, Push and PR, and the Rules. All stay byte-identical.
- Any eval case change or new eval case (map D-13).
- Any rewording of a moved rule (map non-goal). Text moves verbatim except the link substitution, the pointer line (J-2), and the stub's trigger and lead-in lines.
- Converting the artifact-notes self-test to a fixture (O-01 learning f). It keeps its real-text mutants; only its arguments change (J-7).
- Extending negative pins to `references/backlog-rest-fallbacks.md` (see the note for later outcomes).
- The `defensive-programming.md` path inside gate step 3 (O-06), numbering unnumbered contracts and `references/lint-contracts.md` (O-07), and later moved sections (O-03 to O-05).
- No `plugin.json` version bump.

**Applies from the map:**
- R-1 (one `references/backlog-<topic>.md` per moved section).
- R-2 (stub heading plus trigger sentence; eval prompts unchanged).
- R-3 (retarget with every assertion kept; registry-driven on-demand check).
- R-4 (UTF-8 bytes; `CORE_CEILING_BYTES` ratchet, lowered here).
- Hard constraints of §2.1 (pins moved, never dropped, including positional ones; existing evals not loosened; core keeps arguments, tick algorithm and Result block; repository rules).
- NFR-1, NFR-2 (record costs; Decision Log row for any run above ~$0.30), NFR-3.
- Non-goals of §2.4.
- Conventions of §2.5 (lint is standard library only and must exit 0; self-tests on mutants in a temporary directory; defensive baseline).
- Decisions D-12, D-13, D-16, D-19 and D-21 (per-assertion file splits; keep both sides of a split pin).
- Learnings Log row 2026-12-17 / O-01 (positional pins need per-assertion splits; check 5 validates cross-file `.md` anchors).

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping (split boundary) | **Move:** baseline lines 503–670, gate steps 1–4 (Result block validation; up-to-date build, lint and full test suite with 2.1–2.4, test summary, suite reuse, pre-flight, fix-pass handoff; `quality-gate-agent`; PR CI). **Keep in the core:** the heading (499) and the opening paragraph (501: runs after commit and before any push or PR, stop at the first failure, the `gate-build` / `gate-qga` stages), plus the masking-and-narrowing bullet of step 2.2 (J-2). Baseline blank lines 502 and 671 are absorbed by the new stub layout (AC-5(c)) | The opening paragraph is the safety invariant every tick must see ("before any push or PR") and names the `inflight` stages that tick start reconciles. A per-pin count over lines 501–670 against the rest of the core (section 5.3) shows that every gate pin outside the masking bullet lives only in the moved lines, so no pin is split inside a paragraph. A dry run on a temporary copy with lines 501–671 removed gave 40 problems, all from the checks in section 5.3 | decided |
| J-2 | Behavioral contract (tick-start dependency) | Tick start step 3 (core line 357) needs two pieces of gate text on **every** tick: the masking-and-narrowing rule of step 2.2 (baseline 523–531, 1,672 bytes), and, for "detection on the default branch", the command detection of step 2.4 (baseline 560–561; also cited by the Project config row at core line 153). **Decided, option B (map D-22):** the masking-and-narrowing bullet **stays in the core**, under the stub, after a lead-in line. Each of its lines loses exactly its first 6 spaces so it renders as a list, not a code block. In Ref, the bullet is replaced by one pointer line at the same indentation. The detection text moves, and the trigger gains a conditional tick-start clause: read Ref at tick start step 3 when `commands.build`, `commands.lint` or `commands.test` is unset (section 5.1). **Options:**<br>(A) Move everything, and add an unconditional "at tick start step 3, before checking the gate commands" clause to the trigger. This is a verbatim move with no carve-out. But every tick then loads the ~24 KB file, so the diet saves no context on any tick, and a best-effort read (map A-3) guards a check that stops the loop.<br>(B, recommended) Keep the masking bullet in the core, plus the conditional detection clause above. Costs ~1.7 KB of core, one pointer line in Ref and a verbatim carve-out. A project that sets its three gate commands never reads Ref at tick start. This follows O-01's J-1 precedent: text every tick needs stays in the core. A project that relies on detection reads Ref on every tick, as in A.<br>(C) Keep both the masking bullet and the two detection sub-bullets (baseline 560–561, ~0.5 KB) in the core, with a second pointer line in Ref and no tick-start clause in the trigger. No tick reads Ref at tick start, but step 2.4's list is split across two files, and that is the second carve-out in the verbatim check | Map R-2 places the trigger "where the tick first needs" the text. Tick start runs before any gate, on every tick. The map's trigger ("before running the gate on a committed delivery stage") covers neither need. No lint pin reads lines 523–531 or 560–561 alone ("skips `commands.test_summary`" also occurs at core lines 161 and 367), so every option keeps every assertion. The call-site table under this table shows that the masking rule and the detection rule are the only gate texts that a tick follows outside a gate run | Decided — B (map D-22) |
| J-3 | Behavioral contract (trigger) | The stub has, right under the kept opening paragraph, the trigger sentence of section 5.1, which is also the registry `trigger` string. The trigger was derived from every call site of the gate in the core, not from the map's phrase:<br>• Step 1: the conflict merge-in, and a red-CI fix re-gated by steps 1–3;<br>• Step 1b: a resumed item;<br>• Steps 2 and 3: a committed delivery stage;<br>• Failure handling: the re-gate after a fix pass, and the fix-pass handoff of step 2;<br>• tick start: a relaunched `gate-build`, `gate-qga` or `push-pr` stage, and (J-2) step 3 when a gate command is left to detection.<br>It names the four step titles, so a reader sent to "Quality gate, step 1 (Result block validation)" or "step 2 (including step 2.4)" by an eval prompt knows the steps are in the file | Map R-2: the eval prompts send the model to "Quality gate", so the first lines of that section are where it is read. Every in-core link to the gate is `#quality-gate` (19 links outside the moved lines), so each one lands on the stub. Naming the step titles is the cheapest guard for the `max_turns: 12` case (map §3.1) | decided |
| J-4 | Internal mapping (reference shape and links) | Ref layout (section 5.1): title `# Quality gate`, one bridge paragraph, then the moved list. In the moved lines, every `](#<anchor>)` other than `](#quality-gate)` becomes `](../skills/agentic-backlog/SKILL.md#<anchor>)`. That covers the 7 links that move (`#ci-failures`, `#failure-handling`, three `#infra-failures`, `#project-config`, `#state-and-sources`). Two more (`#tick-start--reconciliation-and-preconditions`, `#project-config`) sit in the kept bullet and stay in-file in the core (J-2). Every target is a heading of the core. The two `](#quality-gate)` self-links (baseline line 565: "suite reuse check" and "pre-flight") stay byte-identical and now resolve to Ref's own title. The gate has no sub-headings, so `#quality-gate` is the only anchor other files can target. It stays valid in the core (the stub) and in Ref (the title). Check 5 checks both: in-file anchors, and the anchor of every `../skills/agentic-backlog/SKILL.md#…` link (O-01). No pinned constant inside the moved span contains `](#`, so no phrase constant changes | The two self-links pointed at the gate's own text, which is now Ref. Keeping them in-file is more accurate than sending the reader back to the stub, and it changes fewer bytes. Rows L1 and L2 prove that check 5 guards both link kinds. `HEADING` in `scripts/lint_plugin.py` matches levels 1–6, so `# Quality gate` yields the in-file anchor `quality-gate` | decided |
| J-5 | Internal mapping (lint retarget) | One new constant, `QG_REF = "references/backlog-quality-gate.md"`. Each positive assertion reads exactly one file, the one where its text lives after the move. The section 5.3 inventory is the full list, built from a per-string count over the moved lines against the rest of the core. When a string occurs in both (e.g. `TS_ANCHORS[1]`), the assertion stays on the core, unchanged. Lists that split keep their constants unchanged, plus a `frozenset` of the indices that stay on the core (`TS_REASONS_IN_CORE`, `TS_ANCHORS_IN_CORE`, `GO_HANDOFF_IN_CORE`, `CG_ANCHORS_IN_CORE`). Every other index reads Ref. Report order is unchanged: each check reports in its constants' order, each finding at its own file. A missing or unreadable Ref gives each check's existing per-file message at `QG_REF`:1, and the assertions bound to Ref are skipped where that check already skips a missing file (gate-output, test-summary, scoped-verification, inline-roles, backlog-archive). Cheap-gate and artifact-notes read a missing file as `""`, as they do today, and report each Ref assertion as missing | Smallest change that keeps every assertion and its order (map R-3), with the per-assertion splits the O-01 learning predicts (A-6 partial). Index sets need no length guard: a new list entry defaults to Ref, and the Runner's `N-*` rows catch count drift. Rows M1–M7 test the missing-Ref messages | decided |
| J-6 | Edge cases (negative pins) | `GO_HANDOFF_RETIRED` ("must not occur anywhere in GO_SKILL") and `BA_NAME` ("must never appear in BA_LOOP_SKILL") are checked in the core **and** in Ref (`GO_RETIRED_FILES`, `BA_NAME_FILES`). Each hit is reported at its own file and line with the existing message. The core is scanned first, then Ref | A negative pin over "the loop skill" covered the gate text before the move. Reading only the core would silently drop the half of the assertion that covered the moved text (map §2.1: pins moved, never dropped). Rows G9-* and X1 prove it | decided |
| J-7 | Public API shape (artifact-notes helpers) | `_an_findings`, `_an_mutant_failures` and `_selftest_artifact_notes` take a fifth text, `gate` (Ref), after `sweep`. The step-3 span (`AN_STEP3_START` … `AN_STEP4_START` containing `AN_STEP3_PIN`) is searched in `gate`. The PR-body pin (`AN_PR_LINE` + `AN_PR_PIN`) stays in `skill` (the core). Mutants `P-B1 removed` / `P-B1 moved` mutate `gate`; `P-B2 removed` / `P-B2 moved` mutate `skill`. `AN_LABELS` gains `"agentic-backlog step 3": AN_GATE` **before** `"agentic-backlog": AN_SKILL`, because the label lookup takes the first key that is a prefix of the message. Message texts are unchanged | The two pins that shared one `skill` text now live in two files. Without a separate argument, a step-3 pin appended to the core would satisfy the span search (row A3) or be reported against the wrong file | decided |
| J-8 | Configuration (registry, README, ceiling) | `OD_SECTIONS` gains a second entry after the Remote operations one: `heading="## Quality gate"`, `reference=QG_REF`, `trigger` = the section 5.1 trigger sentence, `when` = the section 5.1 README cell. The README row is appended after the Remote operations row. `CORE_CEILING_BYTES` is set to the exact `wc -c` of the core after Step 3, measured in Step 4 (expected ≈ 95 KB; use the measured value). Check 16 and its fixture self-test need no code change: the fixture is built from every registry entry | Map R-3, R-4 and SC-2 / SC-5. The O-01 code builds its fixture from `OD_SECTIONS`, so a second entry is covered by the existing mutants | decided |
| J-9 | Edge cases (eval verification and cost) | Scoped eval set: the four gate smoke cases named by the map, plus `backlog-services-conflicted-pr`. That case reads Step 1 "and any section it points to", and its conflicts bullet re-gates with "gate steps 1–3". `gate-step1-lint-segment` runs 3 times (map §3.1); the others run once. Baseline ranges from the local smoke runs of 2026-12-16/17 (cost per run, turns): `gate-cheaper-regates` $0.34–0.38, 12; `gate-fix-pass-handoff` $0.37–0.41, 5–7; `gate-reads-test-summary` $0.32–0.34, 10; `gate-step1-lint-segment` $0.29–0.31, 5; `backlog-services-conflicted-pr` $0.36–0.40, 11. All but one are already above NFR-2's ~$0.30 before this outcome and outside its named exemption. NFR-2 therefore needs a map Decision Log row with before and after costs, which the invoking skill writes from the Delivery Record | `gate-step1-lint-segment` uses 5 of its 12 turns today; one more Read leaves margin, but map §3.1 asks for 3 runs. The baseline ranges come from `evals/results/` (never committed), so they are quoted here as the record | decided |
| J-10 | Configuration (NFR-2 cost bound for AC-6) | **Option (a), decided (map D-23):** AC-6 fails a run that costs more than **$0.45**. Map D-23 extends NFR-2's named exemption to the five J-9 cases at ≤ $0.45 per run; the Delivery Record gives the before and after costs for it. **Options:**<br>(a, recommended) Extend the exemption with a $0.45 ceiling. That is the largest baseline run ($0.41) plus headroom for one more Read; Ref is about 24 KB, and the core shrinks by about the same amount, so the net change should be small. Same pattern as D-17 / D-18.<br>(b) A per-case bound: each run ≤ that case's baseline maximum + $0.05. Tighter, but five different numbers, and a single noisy run can fail it.<br>(c) Record only, with no cost bound. AC-6 then cannot fail on cost, and NFR-2 is decided after delivery, as in O-01 (D-17) | Four of the five cases already cost more than ~$0.30 per run before this outcome, and none is in NFR-2's named exemption. A strict ~$0.30 bound would fail the criterion whatever O-02 does. NFR-2 says such a case "is recorded with its before and after cost and decided in a Decision Log row", but it sets no ceiling. O-01 met the same gap only at its gate (D-17) | Decided — (a) (map D-23) |

**J-2 / J-3 call sites.** These are the 19 `#quality-gate` links of the core outside the moved lines, with when a tick follows each one and what covers it:

| Core line | Context | Followed when | Covered by |
|-----------|---------|---------------|------------|
| 52 | Git policy: merge the default branch in | gate step 2.1 runs | trigger (gate run) |
| 78 | `suite_head` definition | gate step 2.4 runs | trigger (gate run) |
| 153 | Project config: `commands.build` / `lint` / `test` auto-detected | gate step 2.4, and tick start step 3 detection | trigger (gate run; tick-start clause, J-2) |
| 161, 163 | Project config: `commands.test_summary`, `commands.reuse_suite` | gate step 2.4 runs (tick-start validation text stays in the core) | trigger (gate run) |
| 228 | Inflight stage names | relaunch of `gate-build` / `gate-qga` | trigger (relaunch) |
| 285 | `event: gate-pass` | gate step 2 or 3 passes | trigger (gate run) |
| 357 | Tick start step 3: masking and narrowing check | every tick | kept bullet (J-2 B); detection via the tick-start clause |
| 415, 450, 466, 484, 490 | Step 1 conflicts, Step 1b, Steps 2 and 3 run the gate | gate run | trigger |
| 686 | Push and PR body: inline-roles line of gate step 1, artifact notes of step 3 | after a passing gate in the same tick, or when a `push-pr` stage is relaunched in a later tick | trigger (already read in that tick; a relaunched `push-pr` is covered by the relaunch clause, map D-25) |
| 699, 701 | Failure handling: fix-pass handoff, re-gate | fix pass, re-gate | trigger (handoff; re-gate) |
| 727, 728 | Infra failures: test-summary helper failure, pre-flight API error | during gate step 2.4 | trigger (gate run) |
| 845 | Rules: never weaken the verifier, reuse check | informational | none needed |

## 5. Contract

### 5.1 Skill text

Core, section `## Quality gate` after the change. `⟨…⟩` marks unchanged baseline text. Each block is one line, except the de-indented bullet:

```markdown
## Quality gate

⟨baseline line 501: Runs after the delivery stage is committed and **before any push or PR**, …⟩

Before running any step of this gate, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-quality-gate.md`: on a committed delivery stage (Steps 1b, 2 and 3), on every re-gate (after a fix pass under [Failure handling](#failure-handling), a merge-in of the default branch or a red CI in Step 1), when a `gate-build`, `gate-qga` or `push-pr` stage is relaunched, before handing a gate failure to a fix pass, and at tick start step 3 when the project config on `origin/<default>` leaves `commands.build`, `commands.lint` or `commands.test` unset, because it holds the detection of those commands and the gate's steps in order: step 1, Result block validation; step 2, the up-to-date, fresh build, lint and full test suite (verifier integrity, `pre_gate`, gate logs and summary, test summary, suite reuse, pre-flight and the fix-pass handoff); step 3, `quality-gate-agent`; step 4, PR CI.

Tick start step 3 applies the following rule of gate step 2.2 to the gate commands on every tick, so it stays in this file:

⟨baseline lines 523–531, each with exactly its first 6 spaces removed; line 528 stays empty⟩

## Commit message
```

Ref, `references/backlog-quality-gate.md`:

```markdown
# Quality gate

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the steps of its [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) section. That section keeps the gate's opening paragraph (when the gate runs, stopping at the first failure, and the `inflight` stages `gate-build` and `gate-qga`) and the rule on masked or narrowed gate commands, which tick start also applies. The loop reads this file when the trigger sentence of that section applies.

⟨baseline lines 503–522, with the J-4 link substitution⟩
      - **Gate commands must not be masked or narrowed.** This rule stays in the [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) section of the skill, because tick start step 3 applies it on every tick: apply it from there, including its **Inside the gate** fact.
⟨baseline lines 532–670, with the J-4 link substitution⟩
```

The pointer line starts with 6 spaces, like baseline line 523.

README, appended to the table under `### Loop skill layout`, right after the Remote operations row:

```markdown
| Quality gate | `references/backlog-quality-gate.md` | Before running any gate step (a committed delivery stage, a re-gate after a fix pass, a merge-in or a red CI, a relaunched `gate-build`, `gate-qga` or `push-pr` stage); before handing a gate failure to a fix pass; at tick start when `commands.build`, `commands.lint` or `commands.test` is unset (command detection) |
```

### 5.2 Lint changes (`scripts/lint_plugin.py`)

```python
# Quality gate steps moved out of the core (card: odd/P160-context-diet/outcomes/O-02-quality-gate.md).
QG_REF = "references/backlog-quality-gate.md"

# Check 7 (inline-roles): ABSENT_DEFAULT is read from this file; AGENT_STOP_REASON and the
# tick Result's Stop reason line stay on skills/agentic-backlog/SKILL.md.
INLINE_ABSENT_FILE = QG_REF

# Check 14 (scoped-verification): both SV_BACKLOG_PINS live in gate steps 1 and 2.
SV_BACKLOG = QG_REF                      # was "skills/agentic-backlog/SKILL.md"

# Check 10 (test-summary): indices of TEST_SUMMARY_REASONS / TS_ANCHORS that stay on TS_SKILL;
# every other index is read from TS_GATE_FILE.
TS_GATE_FILE = QG_REF
TS_REASONS_IN_CORE = frozenset({TS_R_OK, TS_R_CONFIG})   # "test summary: pattern ok", "config: invalid ..."
TS_ANCHORS_IN_CORE = frozenset({0, 1})                    # 'agentic_test_summary.py" validate', "skips `commands.test_summary`"

# Gate-output: GO_SECTION span, GO_SENTENCES, GO_CAPTURE_LINE and GO_FILE_ANCHORS are read from GO_GATE.
GO_GATE = QG_REF
GO_HANDOFF_IN_CORE = frozenset({5})      # "the fix-pass handoff of [Quality gate](#quality-gate) step 2" (Failure handling)
GO_RETIRED_FILES: Tuple[str, ...] = (GO_SKILL, GO_GATE)   # GO_HANDOFF_RETIRED must occur in neither (J-6)

# Cheap-gate: CG_REUSE_BLOCK, CG_PREFLIGHT_BLOCK and CG_LINES are read from CG_GATE.
CG_GATE = QG_REF
CG_ANCHORS_IN_CORE = frozenset({0, 10})  # "Only the literal `true` turns it on" (Project config row),
                                         # "a pre-flight run that ended on an API error" (Infra failures)

# Backlog-archive: BA_NAME must occur in none of these (J-6).
BA_NAME_FILES: Tuple[str, ...] = (BA_LOOP_SKILL, QG_REF)

# Artifact-notes: gate step 3 lives in AN_GATE; the Push and PR body bullet stays in AN_SKILL.
AN_GATE = QG_REF
AN_LABELS: Dict[str, str] = {            # first key that prefixes a message wins: longer key first
    "quality-gate-agent": AN_QGA,
    "contract-sweep": AN_SWEEP,
    "agentic-backlog step 3": AN_GATE,
    "agentic-backlog": AN_SKILL,
    "README": AN_README,
}


def _an_findings(qga: str, sweep: str, gate: str, skill: str, readme: str) -> List[str]:
    """Pure: returns one message per violated pin; [] when all hold. The step-3 span
    (AN_STEP3_START ... AN_STEP4_START, must contain AN_STEP3_PIN) is searched in `gate`;
    the PR body pin (a line with AN_PR_LINE and AN_PR_PIN) in `skill`. Messages unchanged."""


def _an_mutant_failures(qga: str, sweep: str, gate: str, skill: str, readme: str,
                        findings: Callable[[str, str, str, str, str], List[str]]) -> List[str]:
    """As before, with P-B1 removed / P-B1 moved mutating `gate` and P-B2 removed /
    P-B2 moved mutating `skill`."""


def _selftest_artifact_notes(qga: str, sweep: str, gate: str, skill: str, readme: str) -> List[str]:
    """As before (real-text mutants, read case, meta case), on the five texts."""


OD_SECTIONS: Tuple[OnDemandSection, ...] = (
    OnDemandSection(heading="## Remote operations", ...),   # unchanged (O-01)
    OnDemandSection(
        heading="## Quality gate",
        reference=QG_REF,
        trigger="<the section 5.1 trigger sentence, character for character>",
        when="<the section 5.1 README cell, character for character>",
    ),
)

# Ratchet (map R-4): an outcome may only LOWER this, to the core's new `wc -c`. Never raise it.
CORE_CEILING_BYTES = <measured wc -c of the core after Step 3>   # was 117821 (O-01)
```

The function bodies of `check_inline_contract` (through `_check_backlog_inline`), `check_test_summary_contract`, `check_gate_output_contract`, `check_cheap_gate_contract`, `check_scoped_verification_contract`, `check_backlog_archive_contract` and `check_artifact_notes_contract` change only as section 5.3 says. Their signatures stay `(root: Path) -> None`. Their docstrings name the file each assertion reads. The module docstring entries 7, 10, 13, 14 and the artifact-notes paragraph name the gate reference file where they say "the skill" for a moved pin, each in its own words as shipped (change request CR-3): entry 7 "(the skill, and its gate reference for the Execution default)"; entry 10 "the skill or its gate reference"; entry 13 "the skill's gate reference"; entry 14 "the gate (its reference file)"; the artifact-notes paragraph "(its gate reference)". Entry 16 describes the registry, not a moved pin, and keeps its text. No entry is added or renumbered.

### 5.3 Retargeted pins (every assertion kept)

Count = occurrences in baseline lines 501–670 / in the rest of the core.

| Check | Assertion | Constant(s) | Count | File read, after |
|-------|-----------|-------------|-------|------------------|
| 7 inline | Stop reason anywhere; tick Result Stop reason line | `AGENT_STOP_REASON`, `AGENT_STOP_REASON_SHORT` | 0 / 1 | core (unchanged) |
| 7 inline | `Execution` default | `ABSENT_DEFAULT` (normalized, lower-case) | 1 / 0 | **Ref** (`INLINE_ABSENT_FILE`) |
| 10 test-summary | `test_summary` mentioned | `TS_KEY`, `TS_KEY_FILES` | 14 / 7 | core, template, README (unchanged) |
| 10 test-summary | Fixed strings 1–6 | `TEST_SUMMARY_REASONS[0:6]` | 1 / 0 each | **Ref** |
| 10 test-summary | Fixed strings 7–8 | `TEST_SUMMARY_REASONS[6:8]` (`TS_REASONS_IN_CORE`) | 0 / 1 each | core |
| 10 test-summary | Anchors 1–2 | `TS_ANCHORS[0:2]` (`TS_ANCHORS_IN_CORE`) | 0 / 1 and 1 / 2 (the one inside is in the bullet kept in the core, J-2) | core |
| 10 test-summary | Anchors 3–6 | `TS_ANCHORS[2:6]` | 2, 1, 1, 1 / 0 | **Ref** |
| 13 cheap-gate | Key mentions, template lines, config rows and order, README state row | `CG_KEYS`, `CG_TEMPLATE_LINES`, `CG_ROWS`, `CG_ROW_BEFORE`, `CG_STATE_ROW` | — | unchanged |
| 13 cheap-gate | Reuse and pre-flight blocks, verbatim and in line order | `CG_REUSE_BLOCK`, `CG_PREFLIGHT_BLOCK` | 1 / 0 | **Ref** (`CG_GATE`) |
| 13 cheap-gate | Seven fixed report lines | `CG_LINES` | 1–3 / 0 each | **Ref** |
| 13 cheap-gate | Anchors 2–10 | `CG_ANCHORS[1:10]` | 1 / 0 each | **Ref** |
| 13 cheap-gate | Anchors 1 and 11 | `CG_ANCHORS[0]`, `CG_ANCHORS[10]` (`CG_ANCHORS_IN_CORE`) | 0 / 1 each | core |
| 13 cheap-gate | Self-tests (blocks executed in temporary git repositories) | `CG_*` self-test data | — | unchanged (constants, not files) |
| 14 scoped-verification | Gate pins | `SV_BACKLOG_PINS` (normalized) | 1 / 0 each | **Ref** (`SV_BACKLOG = QG_REF`) |
| gate-output | Span from `GO_SECTION` to `GO_SECTION_END`, 15 sentences inside it, capture line inside it | `GO_SECTION`, `GO_SECTION_END`, `GO_SENTENCES`, `GO_CAPTURE_LINE` | 1 / 0 (two sentences 2 / 0) | **Ref** (`GO_GATE`) |
| gate-output | File anchor | `GO_FILE_ANCHORS` | 1 / 0 | **Ref** |
| gate-output | Handoff anchors 1–5 | `GO_HANDOFF_ANCHORS[0:5]` | 1 / 0 each | **Ref** |
| gate-output | Handoff anchor 6 | `GO_HANDOFF_ANCHORS[5]` (`GO_HANDOFF_IN_CORE`) | 0 / 1 | core |
| gate-output | Retired wording absent | `GO_HANDOFF_RETIRED` | 0 / 0 | core **and** Ref (`GO_RETIRED_FILES`, J-6) |
| gate-output | Helper and capture-line self-tests | `GO_HELPER`, `GO_CAPTURE_LINE` | — | unchanged |
| artifact-notes | Step 3 span holds the copy-notes pin | `AN_STEP3_START`, `AN_STEP4_START`, `AN_STEP3_PIN` | 1 / 0 | **Ref** (`AN_GATE`, J-7) |
| artifact-notes | PR body bullet names the notes | `AN_PR_LINE`, `AN_PR_PIN` | 0 / 1 | core |
| artifact-notes | quality-gate-agent, contract-sweep, README pins | `AN_QGA_PINS`, `AN_SWEEP_PIN`, `AN_README_PIN`, `AN_HEADING` | — | unchanged |
| backlog-archive | Two "never writes the backlog file" pins | `BA_LOOP_PINS` | 0 / 1 each | core (unchanged) |
| backlog-archive | Archive skill never named | `BA_NAME` | 0 / 0 | core **and** Ref (`BA_NAME_FILES`, J-6) |
| 16 on-demand | Stub, trigger, file, README row | `OD_SECTIONS[1]` | — | core, Ref, README (new entry) |
| 17 core-ceiling | Core size | `CORE_CEILING_BYTES` | — | core (lowered) |

Checks 1–6, 8, 9, 11, 15, pr-servicing, remote-mode, endpoint-keys and backlog-scan pin no text of the moved lines (count 0 inside, or generic substrings that occur in the rest of the core). Their code is not changed; the only hunk next to `check_endpoint_keys_contract` adds the gate-output constant `GO_GATE`. Check 12 (backlog-archive) is changed: its `BA_NAME` scan runs over `BA_NAME_FILES` (J-6, change request CR-5), and its `BA_LOOP_PINS` still read the core.

### Defensive contract

```text
QG_REF (module constant)
  Validates:  existence of the file by each check that reads it (missing → that check's per-file message)
  Fails with: n/a (constant)
  Invariants: equals OD_SECTIONS[1].reference; matches OD_REFERENCE

TS_REASONS_IN_CORE / TS_ANCHORS_IN_CORE / GO_HANDOFF_IN_CORE / CG_ANCHORS_IN_CORE (module constants)
  Validates:  none — indices into the unchanged pin tuples; an index outside the tuple is never read
  Fails with: n/a (constants); a wrong binding shows as a lint finding on the real tree (AC-1) or a
              missed binding row (G2, S3, K4, A3)
  Invariants: immutable; every index not listed reads QG_REF

GO_RETIRED_FILES / BA_NAME_FILES (module constants)
  Validates:  none — repo-relative paths read with the check's existing reader
  Fails with: n/a (constants)
  Invariants: the core comes first, so report order for a core hit is unchanged

check_inline_contract(root)  [retargeted: ABSENT_DEFAULT only]
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; INLINE_ABSENT_FILE missing → "inline contract: file does not exist" at it:1, and
              the ABSENT_DEFAULT assertion is skipped; ABSENT_DEFAULT absent → the existing message at it:1
  Invariants: AGENT_STOP_REASON and the Stop reason line still read the core; appends to `problems` only

check_test_summary_contract(root)  [retargeted]
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; TS_GATE_FILE missing or unreadable → "test-summary contract: file does not exist"
              at TS_GATE_FILE:1 and its bound assertions skipped; each missing string → the existing message at
              its bound file:1, in TEST_SUMMARY_REASONS then TS_ANCHORS order
  Invariants: TS_KEY_FILES loop and the helper self-tests unchanged; writes only in TemporaryDirectory

check_gate_output_contract(root)  [retargeted]
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; GO_GATE missing or unreadable → "gate-output contract: file does not exist" at
              GO_GATE:1 and the span, sentence, capture-line, file-anchor and Ref handoff-anchor assertions are
              skipped; the core-bound handoff anchor and the retired scan of the core still run; every other
              message unchanged, located in its bound file
  Invariants: helper and capture-line self-tests unchanged; appends to `problems` only

check_cheap_gate_contract(root)  [retargeted]
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; CG_GATE read with _cg_read ("" when missing), so each Ref-bound block, line and
              anchor is reported missing at CG_GATE:1 (or "block '<name>' differs at line <n>" at CG_GATE:<n>)
  Invariants: steps 1–4 and 8 of the check unchanged; block lookup stays _cg_block_at (strip-equal lines,
              in order)

check_scoped_verification_contract(root)  [retargeted: P-8 only]
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; SV_BACKLOG missing/unreadable → _sv_read's existing messages at it:1
  Invariants: every other P-n reads the same file as before

check_backlog_archive_contract(root)  [retargeted: BA_NAME scan]
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; a BA_NAME_FILES file missing/unreadable → _ba_read's existing message at it:1;
              each line naming BA_NAME → the existing message at that file:line
  Invariants: BA_LOOP_PINS still read the core only

_an_findings(qga, sweep, gate, skill, readme)
  Validates:  none — internal, texts read by check_artifact_notes_contract (unreadable text arrives as "")
  Fails with: never raises; returns the existing messages
  Invariants: pure; step-3 span only in `gate`; PR body pin only in `skill`

_an_mutant_failures(qga, sweep, gate, skill, readme, findings)
  Validates:  none — internal, called by _selftest_artifact_notes only
  Fails with: never raises; a missed mutant → its label; an exception → "<label> (<ExceptionName>)"
  Invariants: same case labels and order as before

_selftest_artifact_notes(qga, sweep, gate, skill, readme)
  Validates:  none — internal
  Fails with: never raises; the existing "self-test: … not detected" / "baseline not clean" messages
  Invariants: writes no file except inside a fresh TemporaryDirectory (read case)

check_artifact_notes_contract(root)  [retargeted]
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; reads AN_QGA, AN_SWEEP, AN_GATE, AN_SKILL, AN_README in that order; an unreadable
              file → "artifact-notes contract: cannot read <rel>" at it:1; each finding at the AN_LABELS file of
              its label (step 3 → AN_GATE)
  Invariants: appends to `problems` only

OD_SECTIONS[1] (registry entry)
  Validates:  by _od_findings at run time (reference fullmatches OD_REFERENCE; trigger names
              "${CLAUDE_PLUGIN_ROOT}/" + reference)
  Fails with: an inconsistent entry → "registry entry '## Quality gate': …" (lint exit 1)
  Invariants: trigger equals the core sentence character for character; README row derives via _od_row

CORE_CEILING_BYTES
  Validates:  ≤ CORE_BASELINE_BYTES, by _ceiling_findings
  Fails with: core above it → "core-ceiling contract: <size> bytes, above the ceiling …" (exit 1)
  Invariants: ratchet — lowered from 117821 to the measured post-O-02 size; never raised
```

The behavioral contract of the moved rules is not changed. The trigger sentence, the lead-in line, the bridge paragraph and the pointer line are the only new loop text. The trigger fails safe: any gate step, any re-gate and any fix-pass handoff reads the file.

## 6. Steps

### Step 1 — Create the gate reference

**Goal:** Ref holds the gate steps verbatim (with the link substitution and the J-2 pointer line), while the core is still unchanged and lint stays green.

**File(s):** `references/backlog-quality-gate.md` (new)

**Types/Signatures:**

```markdown
# Quality gate
<bridge paragraph of section 5.1>
<baseline 503–522, pointer line, baseline 532–670 — J-4 substitution applied>
```

**Implementation Notes:**
- Build Ref by script from `git show c60f4f2:skills/agentic-backlog/SKILL.md`, not by retyping. The title, the bridge paragraph and the pointer line are the only new text. Copy them exactly from section 5.1.
- Apply the J-4 substitution as a plain string replacement of `](#` → `](../skills/agentic-backlog/SKILL.md#` on every moved line, then restore `](../skills/agentic-backlog/SKILL.md#quality-gate)` → `](#quality-gate)`.
- Do not touch the core or the lint in this step.

**Done-when:**
- Lint prints `0 problem(s)` (check 5 resolves every link and anchor in Ref).
- The Verbatim script's checks `ref-body` and `ref-head` pass.
- `git diff --stat c60f4f2 -- evals/ skills/` is empty.

### Step 2 — Bind each gate pin to its file

**Goal:** Every assertion of section 5.3 reads the file it is bound to, while the gate text is still in both files, and lint stays green.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:** (full comments and docstrings in section 5.2)

```python
QG_REF = "references/backlog-quality-gate.md"
INLINE_ABSENT_FILE = QG_REF
SV_BACKLOG = QG_REF
TS_GATE_FILE = QG_REF
TS_REASONS_IN_CORE = frozenset({TS_R_OK, TS_R_CONFIG})
TS_ANCHORS_IN_CORE = frozenset({0, 1})
GO_GATE = QG_REF
GO_HANDOFF_IN_CORE = frozenset({5})
GO_RETIRED_FILES: Tuple[str, ...] = (GO_SKILL, GO_GATE)
CG_GATE = QG_REF
CG_ANCHORS_IN_CORE = frozenset({0, 10})
BA_NAME_FILES: Tuple[str, ...] = (BA_LOOP_SKILL, QG_REF)
AN_GATE = QG_REF
AN_LABELS: Dict[str, str]   # "agentic-backlog step 3": AN_GATE inserted before "agentic-backlog": AN_SKILL
def _an_findings(qga: str, sweep: str, gate: str, skill: str, readme: str) -> List[str]: ...
def _an_mutant_failures(qga: str, sweep: str, gate: str, skill: str, readme: str,
                        findings: Callable[[str, str, str, str, str], List[str]]) -> List[str]: ...
def _selftest_artifact_notes(qga: str, sweep: str, gate: str, skill: str, readme: str) -> List[str]: ...
# check_* signatures unchanged: (root: Path) -> None
```

**Implementation Notes:**
- `_check_backlog_inline`: read `root / INLINE_ABSENT_FILE` for `ABSENT_DEFAULT` only, with the existing "file does not exist" handling. Keep the core read for the stop-reason assertions.
- `check_test_summary_contract`: after the `TS_KEY_FILES` loop, read `TS_GATE_FILE`. Then loop over `enumerate(TEST_SUMMARY_REASONS)` and `enumerate(TS_ANCHORS)` in the existing order, choosing the core or the gate text by the `*_IN_CORE` sets, and report at the chosen file.
- `check_gate_output_contract`: read the core as now and `GO_GATE` alongside it. The span, sentences, capture line and `GO_FILE_ANCHORS` use the gate text and lines, reported at `GO_GATE`. The handoff anchors choose by `GO_HANDOFF_IN_CORE`. The retired loop runs over `GO_RETIRED_FILES`, each file's text and line numbers. Keep the message order: span block, file anchors, handoff anchors, retired.
- `check_cheap_gate_contract`: add `CG_GATE` to the texts read with `_cg_read`. Step 5 (blocks) and step 6 (`CG_LINES`) use `lines[CG_GATE]` / `texts[CG_GATE]`, reported at `CG_GATE`. Step 7 chooses each anchor's text by `CG_ANCHORS_IN_CORE`.
- `check_scoped_verification_contract`: only the `SV_BACKLOG` constant changes in code; its docstring names the reference file (section 5.2).
- `check_backlog_archive_contract`: the `BA_NAME` line scan runs over `BA_NAME_FILES`, each read with `_ba_read`. The core read for `BA_LOOP_PINS` is reused, not repeated.
- `check_artifact_notes_contract`: read the five files in the J-7 order and pass `gate` through `_an_findings`, `_an_mutant_failures` and `_selftest_artifact_notes` as J-7 says.
- Update the touched docstrings and the module docstring wording (section 5.2). No new assertion, no removed assertion.

**Done-when:**
- Lint prints `0 problem(s)`.
- The Verbatim script's check `pins-kept` passes.
- In a scratch copy, deleting `GO_CAPTURE_LINE` from Ref (core unchanged) makes lint print the G1 message at `references/backlog-quality-gate.md:`. This is a manual spot check of the binding, before the core is cut.

### Step 3 — Cut the core to the stub and register it

**Goal:** The core's gate section is the stub of section 5.1, lint pins its trigger through the registry, and README lists it.

**File(s):** `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py`, `README.md`

**Types/Signatures:** (trigger and README cell text in section 5.1)

```python
OD_SECTIONS: Tuple[OnDemandSection, ...] = (
    OnDemandSection(heading="## Remote operations", ...),   # unchanged (O-01)
    OnDemandSection(heading="## Quality gate", reference=QG_REF,
                    trigger="<section 5.1 trigger sentence>", when="<section 5.1 README cell>"),
)
```

**Implementation Notes:**
- Rebuild the core by script from the baseline: keep lines 1–501, write the section 5.1 stub lines, then keep lines 672 to the end. De-indent lines 523–531 by removing exactly 6 leading spaces from each non-empty line.
- Copy the trigger sentence into `OD_SECTIONS[1].trigger` and the README cell into `.when`, character for character.
- Append the README row right after the Remote operations row of the `### Loop skill layout` table.

**Done-when:**
- Lint prints `0 problem(s)`.
- The Verbatim script prints `verbatim: ok`.
- Runner rows T1–T5, every G, S, K, V, I, A, X and L row are `ok`.

### Step 4 — Lower the ceiling and verify

**Goal:** Lint fails when the core grows past its measured post-O-02 size, and the scoped evals show the gate cases unchanged and green.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
CORE_CEILING_BYTES = <measured wc -c of the core>   # ratchet: was 117821 (O-01); only lowered
```

**Implementation Notes:**
- Run this step last, after Steps 1–3 are final. Measure `wc -c < skills/agentic-backlog/SKILL.md` and set `CORE_CEILING_BYTES` to exactly that integer. Any later edit to the core in this outcome (for example a change request for the trigger wording) means re-measuring and re-setting it.
- The check-17 self-test reads the constant, so it needs no change.

**Done-when:**
- Lint prints `0 problem(s)` and exits 0.
- The Runner prints `failed: 0` over all rows, including B0, B1, B2 and C1.
- The Verbatim script prints `verbatim: ok`.
- `git diff --exit-code c60f4f2 -- evals/` exits 0.
- **Scoped verification:**
  - lint as above;
  - the five eval cases of AC-6 (`gate-step1-lint-segment` with `--runs 3`; `gate-cheaper-regates`, `gate-fix-pass-handoff`, `gate-reads-test-summary`, `backlog-services-conflicted-pr` with `--runs 1`), every grader passing, with per-run cost recorded (the `max_turns` bound is shown by every grader passing with no max-turns stop, CR-4).
- The full smoke suite is **deferred to gate** (the loop's quality gate runs it once for the unit).

## 7. Delivery Record

**Delivered:** 2026-12-17   **Baseline:** `c60f4f21b0eeca9d550503b82a5e18578905796d`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evidence/mut_quality_gate.py` › B0, B1, B2 | B2 PENDING: ceiling 117821 not below the O-01 ceiling (B0 and B1 ok as regression rows) | passed: B0 0 problems; B1 `CORE_CEILING_BYTES=95539, core=95539 bytes`; B2 `95539 < 117821` |
| AC-2 | `evidence/mut_quality_gate.py` › T1–T5 | PENDING: registry `OD_SECTIONS` has no entry `## Quality gate` | passed (5/5) |
| AC-3 | `evidence/mut_quality_gate.py` › C1 | ok on baseline (regression row: the ceiling check already existed from O-01) | passed |
| AC-4 | `evidence/mut_quality_gate.py` › G1–G9-3, G9-core, S1-1–S3, K1–K6-9, V1–V3, I1, I2, A1–A4, X1, X2, L1, L2, M1–M7 | every [Ref] row PENDING: `references/backlog-quality-gate.md` does not exist (G8 and A4 ok as core regression rows) | passed (all rows) |
| AC-5 | `evidence/verbatim_quality_gate.py` › ref-body, ref-head, core-diff, pins-kept | failed: Ref does not exist; core-diff first difference at line 503 (pins-kept ok) | passed: `verbatim: ok` |
| AC-6 | `evals/gate-step1-lint-segment` (3 runs), `gate-cheaper-regates`, `gate-fix-pass-handoff`, `gate-reads-test-summary`, `backlog-services-conflicted-pr` (1 run each) | n/a: regression cases, green on baseline (card §2) | passed: 7/7 runs, $0.29–$0.40 per run (limit $0.45, map D-23), `git diff --exit-code c60f4f2 -- evals/` exit 0; `evidence/eval-green-o02.txt` |

Runner totals: red `rows: 88; ok: 5; failed: 83` (`evidence/mut_quality_gate-red.txt`); green `rows: 90; ok: 90; failed: 0` (`evidence/mut_quality_gate-green.txt`). Verbatim: red `verbatim: FAILED` and green `verbatim: ok` (`evidence/verbatim_quality_gate-*.txt`).

Eval cost per run, before (card J-9) → after: `gate-step1-lint-segment` $0.29–0.31 → $0.29–0.31; `gate-cheaper-regates` $0.34–0.38 → $0.35–0.36; `gate-fix-pass-handoff` $0.37–0.41 → $0.40; `gate-reads-test-summary` $0.32–0.34 → $0.33; `backlog-services-conflicted-pr` $0.36–0.40 → $0.31–0.32. Every run finished within the case's unchanged `max_turns`. The eval CLI reports no per-run turn counts.

**Files changed:**
- `references/backlog-quality-gate.md`: new. It holds the gate steps 1–4, moved verbatim with the link substitution and the J-2 pointer line.
- `skills/agentic-backlog/SKILL.md`: the Quality gate stub. It keeps the opening paragraph and adds the trigger sentence, the lead-in line and the de-indented masking-and-narrowing bullet. The file goes from 117,821 to 95,539 bytes.
- `scripts/lint_plugin.py`: `QG_REF` and per-assertion file bindings in checks 7, 10, 13, 14, gate-output, artifact-notes and backlog-archive; the artifact-notes helpers take `gate`; the second `OD_SECTIONS` entry; `CORE_CEILING_BYTES` = 95539; docstrings.
- `README.md`: the Quality gate row in `### Loop skill layout`, and the Lint bullet clauses that name the reference.
- `CLAUDE.md`: the lint bullet clauses that name the reference.
- `odd/P160-context-diet/outcomes/evidence/`: `mut_quality_gate.py`, `verbatim_quality_gate.py`, their `-red.txt` and `-green.txt` outputs, and `eval-green-o02.txt`.

**Tests:** 2 added (the Runner, with 90 rows, and the Verbatim script), 0 updated. Scoped command: `python3 -I -B scripts/lint_plugin.py` plus `python3 -I -B odd/P160-context-diet/outcomes/evidence/mut_quality_gate.py . <scratch>` and `python3 -I -B odd/P160-context-diet/outcomes/evidence/verbatim_quality_gate.py . <scratch>`. Result: lint 0 problems, exit 0; Runner 90 passed, 0 failed; Verbatim 4/4 checks ok. O-01 regression: `mut_rest_fallbacks.py` 93/93 ok. The full smoke suite is deferred to the gate.

**Review findings:** 1 found, 1 fixed, 0 open.
- 5-1 MEDIUM: a `push-pr` stage relaunched in a later tick needs gate text that is only in the reference. Fixed by adding `push-pr` to the trigger's relaunch clause (map D-25).
- Docs contract sweep: 12 doc-side drifts fixed (six lint-bullet clauses in each of README and CLAUDE.md). Two code-side rows were closed with no code change (see Deviations). One unverifiable row (the AC-6 eval claim) is backed by `evidence/eval-green-o02.txt`.

**Docs updated:** `README.md`, `CLAUDE.md`

**Deviations from card:**
- Trigger sentence, registry `when` and README row: "a `gate-build` or `gate-qga` stage" became "a `gate-build`, `gate-qga` or `push-pr` stage" (review 5-1, map D-25). The card's §5.1 was updated by change request. The core is 11 bytes larger than the first cut, and the ceiling was set to the final size, 95,539.
- The Runner has 90 rows, not 88. test-agent added `G9-core` and `X2` (retired handoff wording and `backlog-archive` in the core) to cover the J-6 both-files failure modes. These rows are additive; none is weakened or removed.
- The module docstring entries name "its gate reference" or "the quality gate reference" in place of the card's literal phrase "the agentic-backlog skill or its gate reference". The intent is met.
- Change request CR-3: card section 5.2 now states the shipped docstring wording per entry (each names the gate reference file), as map D-25 did for the trigger. Entry 16 keeps its text.
- Change request CR-4: AC-6 records cost only; the eval CLI reports no per-run turn counts, so the `max_turns` bound is shown by every grader passing with no max-turns stop.
- Change request CR-5: section 5.3's closing sentence no longer lists check 12 as unchanged (its `BA_NAME` scan reads `BA_NAME_FILES`, J-6), and Step 2 notes the scoped-verification docstring edit. Every card claim about unchanged lint code was reconciled with `git diff ca806e2...HEAD -- scripts/lint_plugin.py`.

**Learnings:**
(a) Map A-2 holds for the Quality gate: the four gate cases and `backlog-services-conflicted-pr` passed unchanged, `gate-step1-lint-segment` passed 3/3 within `max_turns: 12`, and costs did not rise.
(b) Text that tick start needs on every tick must stay in the core (J-2). Moved sections should be checked for this first.
(c) A trigger must also cover the inflight stage relaunches that consume moved text in a later tick, such as `push-pr` (D-25). The call-site table should list cross-tick resumptions, not just same-tick flows.
(d) Evidence scripts with a whole-core verbatim check go stale once a later outcome edits the core: O-01's `verbatim_rest_fallbacks.py` `core-diff` now fails at line 503 (the gate stub), while its runner still passes 93/93. Later outcomes should treat earlier verbatim scripts as historical, not as regressions.
(e) The negative pins (`BA_NAME`, `GO_HANDOFF_RETIRED`) are not yet applied to `references/backlog-rest-fallbacks.md`. An `OD_SECTIONS`-driven scan would cover every registered reference.
(f) Four of the five gate cases cost more than ~$0.30 per run before O-02. D-23 extends NFR-2's exemption to them at ≤ $0.45.
