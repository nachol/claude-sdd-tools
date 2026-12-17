# O-04 — GitHub source and emission points on demand

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** medium

## 1. Outcome

A file-source tick no longer loads the GitHub-source rules, and a tick that changes no item no longer loads the 14 event emission points, because their text now lives in `references/backlog-github-source.md` and `references/backlog-event-emission.md`. A tick run with `--source github:<label>` reads the first file at tick start, and a tick reads the second file before its first item-level change that the event log records, each through a lint-pinned trigger sentence. Lint checks 9 and 15 still fail on the same defects, now in the reference files, and the core-size ceiling is lowered to the new size.

## 2. Acceptance Criteria

Notation:
- **Baseline:** commit `54ee393`. Its core is `skills/agentic-backlog/SKILL.md`, 93,136 bytes (= `CORE_CEILING_BYTES` after O-03). Baseline line numbers below refer to that file.
- **Core:** `skills/agentic-backlog/SKILL.md` on the branch.
- **GS:** `references/backlog-github-source.md`. **EE:** `references/backlog-event-emission.md`.
- **Lint:** `python3 -I -B scripts/lint_plugin.py [<root>]`.
- **GS stub / EE stub:** the registry entries `### GitHub source` and `### Emission points` (J-5). **Trigger GS / Trigger EE:** the two new core lines of section 5.1.
- **Runner:** `odd/P160-context-diet/outcomes/evidence/mut_github_emission.py`, invoked as `python3 -I -B <runner> <repo> <scratch>`. It follows `mut_inflight_reconciliation.py` (O-03). For each row it applies one mutation to a fresh copy C of the working tree, runs `python3 -I -B C/scripts/lint_plugin.py C`, and requires exit 1 plus the row's expected output. For a row marked **[GS]**, some output line must start with `references/backlog-github-source.md:` and contain the expected message; **[EE]** likewise with `references/backlog-event-emission.md:`, **[core]** with `skills/agentic-backlog/SKILL.md:`, **[README]** with `README.md:`. It reads `OD_SECTIONS`, `GH_REF`, `EE_REF`, `EVENT_EMISSION_SECTION`, `LS_GITHUB_HEADING` and `CORE_CEILING_BYTES` from the branch's lint module and finds registry entries by heading, never by index. A row whose prerequisite does not exist yet (GS, EE, a registry entry, a new constant, the lowered ceiling) is reported `PENDING` and counts as failed. It has no row keyed on the registry's length or on the last README row. It prints `rows: <n>; ok: <n>; failed: <n>`. It has 32 rows: B0–B2, T1–T10, C1, E1–E10, S1–S6, L1 and L2.
- **Verbatim script:** `odd/P160-context-diet/outcomes/evidence/verbatim_github_emission.py`, invoked the same way. It compares the branch with `git show 54ee393:<path>` and prints `verbatim: ok` or one line per failed check.
- **Link substitution (J-4):** in the moved lines, every `](#` becomes `](../skills/agentic-backlog/SKILL.md#`. No moved link points at a heading of GS or EE, so there is no exception.
- The test engineer writes both scripts in the red stage. Their output is saved next to them as `.txt` files. No script or output contains an absolute path of the machine it ran on (`<repo>` and `<scratch>` stand for them).

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the finished branch **When** Lint runs on the repository **Then** it prints `lint_plugin: 0 problem(s)` and exits 0. `CORE_CEILING_BYTES` equals `wc -c < skills/agentic-backlog/SKILL.md`, and that value is below 93,136, so the ratchet went down | Test: Runner › rows `B0 baseline` (0 problems on the unmutated copy), `B1 ceiling equals size`, `B2 ceiling below O-03 ceiling` |
| AC-2 | **Given** a copy of the finished tree with one on-demand mutation (**failure path: contract text missing or out of place**) **When** Lint runs **Then** it exits 1 and prints the `on-demand contract: ` message:<br>• T1 **[core]**: Trigger GS deleted → `stub '### GitHub source' has no trigger sentence for 'references/backlog-github-source.md'`<br>• T2 **[core]**: Trigger GS moved to the line after `## Project config` → same message as T1<br>• T3 **[core]**: `### GitHub source` renamed `### GitHub issues` → `no stub heading '### GitHub source'`<br>• T4 **[GS]**: GS deleted → `reference file 'references/backlog-github-source.md' does not exist`<br>• T5 **[README]**: the README layout row of the GS stub deleted → `README layout table missing row '\| GitHub source \|`<br>• T6 **[core]**: Trigger EE deleted → `stub '### Emission points' has no trigger sentence for 'references/backlog-event-emission.md'`<br>• T7 **[core]**: Trigger EE moved to the line after `### Unit Results` → same message as T6<br>• T8 **[core]**: `### Emission points` renamed `### Emission point` → `no stub heading '### Emission points'`<br>• T9 **[EE]**: EE deleted → `reference file 'references/backlog-event-emission.md' does not exist`<br>• T10 **[README]**: the README layout row of the EE stub deleted → `README layout table missing row '\| Emission points \|` | Test: Runner › rows `T1 GS trigger removed` to `T10 EE README row deleted` |
| AC-3 | **Given** a copy of the finished tree whose core has one byte more than `CORE_CEILING_BYTES` (one `x` appended) (**failure path: limit exceeded**) **When** Lint runs **Then** it exits 1 and prints `core-ceiling contract: <ceiling + 1> bytes, above the ceiling CORE_CEILING_BYTES = <ceiling>` | Test: Runner › row `C1 core one byte above ceiling` |
| AC-4 | **Given** a copy of the finished tree with one retargeted-pin mutation (**failure path: contract text missing, wrong or out of place**) **When** Lint runs **Then** it exits 1 with the message of the existing check, in the file named:<br>• **event-log (check 9)** — E1 **[EE]**: in EE, `` 7. `event: pr-push` — `` changed to `7. —` (an emission file whose types differ from `scripts/agentic_events.py schema`; the map's named row, read as J-7 says) → `event-log contract: type 'pr-push' has no 'event: pr-push' marker in '## Emission points'`; E2 **[EE]**: `` `event: pr-push` `` changed to `` `event: pr-pushed` `` → `marker 'event: pr-pushed' names an unknown type`; E3 **[EE]**: every `` `advisor-reviewed` `` in EE loses its backticks → `source 'advisor-reviewed' not named in '## Emission points'` (also a binding row: the core keeps `` `advisor-reviewed` `` on line 38); E4 **[EE]**: every `` `manual-step` `` in EE loses its backticks → `reason 'manual-step' not named in '## Emission points'`; E5 **[EE]**: the EE line holding `` `event: pr-push` `` deleted from EE and appended to the core → same message as E1 (binding row); E6 **[core]**: the line ``See `event: pr-pushed`.`` appended to the core → `marker 'event: pr-pushed' names an unknown type` (the core-wide scan is kept); E7 **[EE]**: EE's `## Emission points` renamed `## Emission` → `no '## Emission points' section`; E8 **[core]**: on the core's `Loop-managed fields per item:` line, `` needs-input \| split`) `` changed to `` needs-input`) `` → `statuses differ: skill`; E9 **[core]**: on the core's `"stage":` line, ` \| ci` deleted (the closing quote stays, as in self-test Lc5) → `stages differ: skill`; E10 **[EE]**: EE deleted → `event-log contract: references/backlog-event-emission.md does not exist`<br>• **loop-state (check 15)** — S1 **[GS]**: every `agent:unblocked` in GS changed to `agent:unblock` → `loop-state contract: '## GitHub source' section does not mention 'agent:unblocked'`; S2 **[GS]**: the GS line holding `<!-- agentic-backlog-state ` deleted → `'## GitHub source' section does not mention '<!-- agentic-backlog-state '`; S3 **[GS]**: that line deleted from GS and inserted in the core right after its `### GitHub source` heading line → same message as S2 (binding row); S4 **[GS]**: GS's `## GitHub source` renamed `## GitHub` → `loop-state contract: no '## GitHub source' section`; S5 **[GS]**: GS deleted → `loop-state contract: file does not exist`; S6 **[core]**: inside the core's `### File source` section, every `agent:unblocked` changed to `agent:unblock` → `'### File source' section does not mention 'agent:unblocked'`<br>• **links (check 5)** — L1 **[GS]**: in GS, `#step-1b--resume-unblocked-items` changed to `#zz-nope` → `broken anchor ../skills/agentic-backlog/SKILL.md#zz-nope`; L2 **[EE]**: in EE, `#unit-results` changed to `#zz-nope` → same message | Test: Runner › rows `E1`…`E10`, `S1`…`S6`, `L1`, `L2` |
| AC-5 | **Given** the finished branch **When** the Verbatim script runs **Then** every check holds, and it prints `verbatim: ok`:<br>(a) `gs-ref`: GS is, line by line, the GS title, a blank line, the GS bridge paragraph, a blank line, `## GitHub source`, a blank line, and baseline lines 139–145 with the link substitution. GS ends with one newline after the line from baseline 145.<br>(b) `ee-ref`: EE is, line by line, the EE title, a blank line, the EE bridge paragraph, a blank line, `## Emission points`, a blank line, and baseline lines 278–317 with the link substitution (indentation kept). EE ends with one newline after the line from baseline 317.<br>(c) `core-diff`: the core equals the baseline with exactly two replacements: baseline 139–145 become the Trigger GS line, and baseline 278–317 become the Trigger EE line. All other baseline lines are unchanged and in order.<br>(d) `lint-diff`: by `ast`, the baseline and branch `scripts/lint_plugin.py` differ only as section 5.2 lists. The module docstring equals the baseline with entries 9 and 15 replaced by the section 5.2 text. The changed top-level functions are exactly `_event_log_compare`, `_selftest_compare`, `check_event_log_contract` and `check_loop_state_contract`. The new assignments are exactly `EE_REF`, `EVENT_EMISSION_SECTION`, `EVENT_SELFTEST_EMISSION` and `GH_REF`. The changed assignments are exactly these five. `EVENT_SELFTEST_SKILL` is the section 5.2 value. `EVENT_SELFTEST_MUTANTS` keeps every baseline key with its expected substring, and has exactly the two new keys. `LS_GITHUB_HEADING` is `"## GitHub source"`. `OD_SECTIONS` keeps the four baseline entries first and unchanged, and has exactly two more. `CORE_CEILING_BYTES` is lower. Everything else is equal, including every other `EVENT_*` and `LS_*` pin. This automates map D-29.<br>(e) `new-text`: neither Trigger GS, nor Trigger EE, nor either bridge paragraph contains `LS_MARKER`, `LS_LABEL`, a match of `EVENT_MARKER`, or a backticked value of the Sources or Reasons line of `references/event-log.md`. So no binding row can pass on new text.<br>(f) `negatives`: neither GS nor EE contains `BA_NAME` or any `GO_HANDOFF_RETIRED` entry, read from the branch's lint module (map D-28 stays O-05's work).<br>(g) `evals-scope`: `git diff --name-only 54ee393 -- evals/` and the untracked files under `evals/` are both empty | Test: Verbatim script › checks `gs-ref`, `ee-ref`, `core-diff`, `lint-diff`, `new-text`, `negatives`, `evals-scope` |
| AC-6 | **Given** the finished branch **When** the O-01, O-02 and O-03 runners run (`python3 -I -B odd/P160-context-diet/outcomes/evidence/mut_rest_fallbacks.py <repo> <scratch>`, and likewise `mut_quality_gate.py` and `mut_inflight_reconciliation.py`) **Then** they print `rows: 93; ok: 93; failed: 0; pending: 0`, `rows: 90; ok: 90; failed: 0` and `rows: 15; ok: 15; failed: 0`, so every earlier retargeted pin still fails on the same defects. All three pass on the baseline, and on a dry run of Steps 1–4 built from sections 5.1 and 5.2 in a scratch clone (both measured while writing this card). The earlier verbatim scripts are historical (O-02 learning), so they are not rerun | Test: `evidence/mut_rest_fallbacks.py`, `evidence/mut_quality_gate.py`, `evidence/mut_inflight_reconciliation.py` › all rows |

**Red phase.** The red runs happen before Step 1, against the baseline tree plus the two new scripts:
- **Runner on baseline:** rows T1–T10, B2, E1–E5, E7, E10, S1–S5, L1 and L2 report `PENDING` or failed. GS, EE, the new constants and the two registry entries do not exist, and the ceiling is still 93,136. Rows B0, B1, C1, E6, E8, E9 and S6 are `ok` on baseline. They are regression rows, not red evidence. They show that the assertions that stay on the core keep failing on the same defects.
- **Verbatim script on baseline:** it fails. GS and EE are missing, `core-diff` finds its first difference at line 139, and `lint-diff` finds no `EE_REF`.
- AC-6's runners are regression checks. They pass on the baseline too (measured: 93/93, 90/90 and 15/15).

**Smoke suite (the map's "all smoke cases stay green").** It is not an acceptance criterion of this card, because no case exercises either moved section (J-8) and the test engineer creates no case. The quality gate runs it once for the unit, through the project's `commands.test` (scoped verification defers it to the gate, as in O-03). AC-5(g) shows that no eval file changed. The gate's result is recorded in the Delivery Record.

**If a smoke case is red at the gate:** never edit the case (map §2.1, D-13, D-19). First check the stub lines, the link substitution and the two references against AC-5. A case can only depend on moved text through a section it reads, and J-8 found none. Then escalate to refine mode, because the map's review-only claim (D-10) is falsified.

## 3. Scope

**In:**
- New `references/backlog-github-source.md`: the title, the bridge paragraph and `## GitHub source`, then baseline lines 139–145 with the link substitution (J-1, J-4).
- New `references/backlog-event-emission.md`: the title, the bridge paragraph and `## Emission points`, then baseline lines 278–317 with the link substitution (J-1, J-4).
- `skills/agentic-backlog/SKILL.md`: Trigger GS replaces baseline 139–145 under the kept `### GitHub source` heading. Trigger EE replaces baseline 278–317 under the kept `### Emission points` heading. Every other line stays byte-identical (J-1 to J-3).
- `scripts/lint_plugin.py`, exactly as section 5.2 lists:
  - check 9 reads EE for assertions (b) and (e), and the core and EE for (a) (J-6);
  - check 15 reads GS for its GitHub-source section assertions (J-6);
  - docstring entries 9 and 15;
  - two appended `OD_SECTIONS` entries (J-5);
  - `CORE_CEILING_BYTES` lowered to the measured size (J-9).
- `README.md`: two more rows in the `### Loop skill layout` table.
- Test artifacts (test engineer, red stage): the Runner, the Verbatim script, their red and green `.txt` outputs, and `evidence/runners-regression-o04.txt` with the summary lines of the three earlier runners (AC-6). All of them go under `odd/P160-context-diet/outcomes/evidence/`.
- Docs stage (docs-agent, contract sweep), smallest clause edits only:
  - README's **Lint** bullet: its event-log clause ("every type has one in the skill's `## Event log` section") names the `## Emission points` section of `references/backlog-event-emission.md`. Its loop-state clause ("the agentic-backlog File and GitHub source sections both name …") names the File source section of the skill and the GitHub source section of `references/backlog-github-source.md`.
  - CLAUDE.md's lint bullet: the check 9 clause (`event:` markers) and the check 15 clause ("in both source sections of `skills/agentic-backlog/SKILL.md`") name the same files. The one-sentence rewrite is O-07.

**Out:**
- The rest of `## State and sources` and `## Event log` stays in the core byte-identical: the contract table, the status list on the `Loop-managed fields per item:` line, File source, the Event log intro with the helper command and its rules, `### Unit Results` and `### Logging failures`. O-05 may move Unit Results and Logging failures (map D-34).
- The `"stage":` line of `## Inflight registry` stays in the core. Check 9's status and stage comparisons (c2) keep reading the core (J-7).
- Every GitHub parenthetical in the tick algorithm, such as "(GitHub: `agent:triaged`)", and the Remote-operations rows for issues and labels. They stay in the core byte-identical (J-2).
- `skills/workflow-status/SKILL.md`, whose line 22 names the core as the source of truth for labels. It is not edited, because a reader reaches the GS stub and its trigger names the file. This is a note for later outcomes.
- Extending check 9's marker scan (a) to the earlier references, and the negative pins `BA_NAME` / `GO_HANDOFF_RETIRED` to GS and EE. That is O-05's work (D-28). AC-5(f) only confirms that GS and EE have no violation today.
- Any eval case change or new eval case (map D-10, D-13, NFR-3).
- Rewording any moved rule (map non-goal). Text moves verbatim except the link substitution, the two trigger lines, and the new titles, bridge paragraphs and `##` headings of GS and EE.
- No `plugin.json` version bump.

**Applies from the map:**
- R-1 (one `references/backlog-<topic>.md` per moved section).
- R-2 (stub heading plus trigger sentence; eval prompts unchanged).
- R-3 (retarget with every assertion kept; registry-driven on-demand check).
- R-4 (UTF-8 bytes; `CORE_CEILING_BYTES` ratchet, lowered here).
- Hard constraints of §2.1: the per-section smoke-coverage rule (both sections review-only), existing evals not loosened, pins moved and never dropped, the core keeps the tick algorithm, and the repository rules.
- NFR-1, NFR-3.
- Non-goals of §2.4.
- Conventions of §2.5, including the D-29 reconcile rule (automated by AC-5(d)).
- Decisions D-10 (both sections review-only, pinned by checks 9, 15 and 16), D-13, D-19, D-22 (text that every tick needs stays in the core), D-25 (triggers cover every call site) and D-28 (negative pins are O-05's).
- Learnings Log rows O-01 to O-03: per-assertion file splits with binding rows; check 5 validates cross-file `.md` anchors; Runner rows keyed by heading; earlier verbatim scripts are historical.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping (split boundary) | **Move** 10,349 bytes with newlines:<br>• baseline 139–145 (1,839 bytes), the seven bullets of `### GitHub source`;<br>• baseline 278–317 (8,510 bytes), emission points 1–14 with their sub-bullets and the `needs-human` table.<br>**Keep in the core:**<br>• both headings, and the blank lines 138, 146, 277 and 318;<br>• the whole `## Event log` intro (250–275), including the helper command, "Append **after** the change is persisted", "exactly one status-carrying event" and the `--clip` paragraph that names emission points 13 and 14;<br>• `### Unit Results` and `### Logging failures` (319–332). | The map's O-04 row names exactly these two sections. The Event log intro is needed whenever an event is written, and it holds the rule that every item-level change is logged, which the trigger relies on. Unit Results and Logging failures are left for O-05 (D-34). Moved bytes were measured with `sed -n … \| wc -c` at the baseline | decided |
| J-2 | Behavioral contract (GitHub-source trigger and call sites) | Trigger GS (exact text in section 5.1) is the body of the `### GitHub source` stub. It fires at the start of every tick whose `--source` is `github:<label>`, **before tick-start step 2 reads state**, so no write and no GitHub call happens first. That covers the moved rule "If `gh auth status` fails, end the tick immediately with status `ERROR` and no side effects", and "state lives in labels", which steps 2 and 3 need. The source is fixed for the whole loop (the same arguments are passed back to every `ScheduleWakeup`), so one tick-start trigger covers every call site in the table below, in this tick and in later ticks. A file-source tick never needs GS | Map R-2, D-22 and D-25. Check 16 requires the trigger inside the stub span, which is `### GitHub source` up to `## Project config`, and the whole core is loaded on every tick, so the sentence is seen at tick start. Rejected: a second pointer in tick-start step 2 (adds core bytes and a second line to keep in sync; O-01 and O-03 keep one trigger per stub). Trade-off: a GitHub-source loop now reads GS (2,498 bytes) on every tick, one more Read, while a file-source loop saves 1,839 bytes per tick | decided |
| J-3 | Behavioral contract (emission trigger and call sites) | Trigger EE (exact text in section 5.1) is the body of the `### Emission points` stub. It fires **before the tick's first item-level change that the event log records**. The earliest such change is a Reconstruction at tick-start step 3. Trigger EE names the others: a status change, an `inflight` entry written or moved, a persisted stage outcome, a gate step result, a PR opened, pushed or merged, a relaunch, an infra retry and a recorded consultation. These are the causes of emission points 1–14, inverted in the table below. The trigger is keyed on what the tick is about to do, not on "emitting an event". The core outside the moved lines says only that every item-level change is appended ("Every item-level change is appended to…"). Which type each change emits is only in EE, so a trigger keyed on emitting would be circular. Every tick reads EE itself before its first change, so no cross-tick relaunch needs a separate clause, unlike O-02's `push-pr` (D-25) | Map row: "before emitting an event", made precise. The change, not the append, is the trigger, because "Append **after** the change is persisted" and the `needs-human` / `decision` rules (after another event) mean the loop must know the type before it acts. A tick that changes no item (IDLE, STOPPED before any write, or an `ERROR`) does not read EE. That is the saving | decided |
| J-4 | Internal mapping (reference shape and links) | Layout in section 5.1:<br>• GS: title `# Backlog source — GitHub issues`, a bridge paragraph, `## GitHub source`, the seven bullets.<br>• EE: title `# Event log — emission points`, a bridge paragraph, `## Emission points`, the numbered list with its indentation kept byte for byte (3, 4 and 6 spaces).<br>The bridges name the section each file belongs to, what stays there, the meaning of "Step n" versus "tick-start step n", and when the loop reads the file. The link substitution covers every moved link: one in GS (`#step-1b--resume-unblocked-items`) and 17 in EE (`#step-3--start-the-next-ready-item` ×2, `#file-source` ×2, `#inflight-registry`, `#quality-gate`, `#push-and-pr` ×2, `#step-1--service-open-prs`, `#failure-handling` ×2, `#infra-failures` ×2, `#step-1b--resume-unblocked-items` ×2, `#unit-results`, `#remote-operations`). Every target heading stays in the core. `${CLAUDE_PLUGIN_ROOT}/references/event-log.md` (baseline 317) is unchanged and resolves under check 4 | Same pattern as O-02 and O-03 J-4. The `##` headings give checks 9 and 15 a section to bind to that holds only the moved lines. Text after the heading would not count (J-6). No file links to `#emission-points`. `#github-source` is linked from core lines 28 and 113, which land on the kept stub | decided |
| J-5 | Configuration (registry and README) | Two `OD_SECTIONS` entries are **appended** after the Salvage-and-restore entry: GS stub (`heading="### GitHub source"`, `reference=GH_REF`), then EE stub (`heading="### Emission points"`, `reference=EE_REF`). Their `trigger` and `when` strings are the section 5.1 sentences and cells, character for character. The two README rows are appended after the Salvage-and-restore row in the same order | Appending keeps entries [0]–[3] unchanged. `mut_rest_fallbacks.py` indexes `OD_SECTIONS[0]`, and the other runners find entries by heading (AC-6). The check-16 self-test builds its fixture from every entry, so it needs no change. The two triggers do not contain each other. Each stub span (up to `## Project config`, and up to `### Unit Results`) holds only its own trigger | decided |
| J-6 | Internal mapping (lint retarget, per assertion) | **Check 9:**<br>• `_event_log_compare` gains a fourth parameter `emission_text` and the finding file key `"emission"`.<br>• (a) "every `event: <type>` marker names a known type" scans the core **and** EE.<br>• (b) "every known type has a marker" and (e) "every source and reason is named as a backticked literal" read only the `EVENT_EMISSION_SECTION` (`## Emission points`) section of EE. Their messages name that section instead of `## Event log`.<br>• The core keeps the assertion that it has a `## Event log` section.<br>• A missing EE reports `event-log contract: references/backlog-event-emission.md does not exist` at EE:1, and only (a)-on-EE, (b) and (e) are skipped.<br>• (c1), (c2) and (d) are unchanged.<br>• The self-test fixture is split: `EVENT_SELFTEST_SKILL` keeps the status and stage lines and the `## Event log` heading, and the new `EVENT_SELFTEST_EMISSION` holds the three markers.<br>• Every `EVENT_SELFTEST_MUTANTS` key and expected substring is unchanged. Lb, Le4 and Le5 now mutate the emission fixture, and two mutants are added: `La2-unknown-marker-emission` and `Lf-emission-section-missing`.<br>**Check 15:**<br>• The `LS_SECTION_STRINGS` assertion for the GitHub source reads the `LS_GITHUB_HEADING` section of `GH_REF`. That constant is now `"## GitHub source"`, the heading in GS, and the core stub is pinned by check 16.<br>• A missing GS reports `loop-state contract: file does not exist` at GS:1.<br>• The File source half (section strings and the state block example) and `LS_SKILL_STRINGS` stay on the core.<br>**Per-constant scan.** It covered every upper-case constant of `scripts/lint_plugin.py` (strings, tuples, dicts and regexes, raw and normalized) over baseline 139–145 and 278–317, against the rest of the core. Only three pins read moved text:<br>• `LS_SECTION_STRINGS` (`LS_MARKER` 1 inside / 4 outside, `LS_LABEL` 2 / 8), only through the section-scoped assertion;<br>• `EVENT_MARKER`: 14 markers inside, 0 outside;<br>• the Sources and Reasons values (assertion (e), read from `references/event-log.md`): all 10 inside. Outside, `advisor-reviewed`, `self-decided` and `from-evidence` occur once each, on core line 38 (Advisor Consultation Protocol). `from-input` and the six reasons occur 0 times. So E3 is also a binding row.<br>False positives:<br>• `EVENT_STATUS_LIST` only matches raw text inside the moved lines. Check 9 applies it to the normalized anchor line 76, which stays.<br>• `INLINE_REF_SECTIONS[0]` ("Trigger") is read from `references/inline-roles.md`, not the core.<br>• Generic substrings occur 2–138 times outside: `EK_KEYS[0]` `remote.mark_ready`, the `INLINE_SKILLS` Result names, `EVENT_KEYS`, `LS_BLOCK_KEYS` and `AN_LABELS`.<br>No other check reads the moved lines (checks 7, 10–14, pr-servicing, remote-mode, endpoint-keys, artifact-notes, backlog-archive, backlog-scan) | Map R-3 and §2.1 ("moved, never dropped") and the O-01/O-02 learning (per-assertion splits with binding rows E5 and S3). A section-scoped read of the reference keeps the positional meaning of (b) and (e). A marker outside `## Emission points` does not count, and self-test Lb still proves it. Rejected: a whole-file read of EE (drops the section scope); keeping `LS_GITHUB_HEADING` as `### GitHub source` and giving GS a `###` heading under its `#` title (skips a level, unlike O-03's `##` reference headings); a dead old constant next to a new one. Dry run in a scratch clone, built from sections 5.1 and 5.2:<br>• the state after Step 1 (references only), after Step 2 (references and the check 9/15 binding) and after Step 4 each gave lint `0 problem(s)`;<br>• on the final state, every row of AC-2, AC-3 and AC-4 was hand-applied (T1–T10, C1, E1–E10, S1–S6, L1, L2). Each gave exit 1 and its expected message in the named file;<br>• the three earlier runners gave 93/93, 90/90 and 15/15 | decided |
| J-7 | Error model (map acceptance reinterpreted) | The map's O-04 acceptance, "exits 1 on a mutant emission file whose status list differs from `scripts/agentic_events.py schema`", is read as row E1: an emission file whose `event: <type>` markers differ from the schema's type set. It is backed by E2 (a type the schema does not know), E3 and E4 (a source or reason of the vocabularies not named), E5 (binding) and E10 (file missing). The status and stage lists stay in the core, so the map's "status and stage lists" retarget becomes regression rows E8 and E9. **This reinterprets the map's acceptance wording**, and the report recommends a refine fix of the O-04 row | Evidence: the emission text (baseline 278–317) has no status list. The status list is on core line 76 (`Loop-managed fields per item:`, `State and sources`), and the stage list is on core line 218 (`"stage":`, `Inflight registry`). Neither is in either moved section, so check 9's (c2) keeps reading the core. Of check 9's assertions, only (a), (b) and (e) read moved text. A status-list mutant of the emission file cannot exist, so the faithful failure path is the schema-derived set that the emission file does carry: one marker per schema type | decided |
| J-8 | Edge cases (eval verification scope) | No eval case is added or changed. Scoped verification is lint, the Runner, the Verbatim script and the three earlier runners (AC-6). The full smoke suite runs once, in the quality gate (deferred to gate; see the Smoke suite note under section 2) | Map D-10 declares both sections review-only. Grep of `evals/*/prompt.md` and `evals/*/graders/*.md` for `emission`, `\bevent\b`, `events.jsonl`, `needs-human`, `pr-push`, `stage-start`, `gate-pass`, `gate-fail`, `infra-retry`, `agent:[a-z]`, `github` and `--source github`, and of `evals/*/fixture.sh` for `agent:[a-z]`, `--source github` and `gh issue`. No hit touches the loop's moved text. The hits are `workflow-status-*` cases (they read `skills/workflow-status/SKILL.md` and `references/event-log.md`), `qga-lists-every-contract-claim` (a fixture's own events) and `github.com` URLs in `backlog-archive-*` graders | decided |
| J-9 | Configuration (ceiling) | `CORE_CEILING_BYTES` is set to the exact `wc -c` of the core after Step 3, measured in Step 4. A dry run with the section 5.1 lines gave **83,952** bytes: 93,136 − 10,349 moved + 1,165 for the two trigger lines (556 + 609). Use the measured value | Map R-4 ratchet. Any later core edit in this outcome (for example a trigger change request) means re-measuring. 83,952 − 63,358 = 20,594 bytes are left for O-05, which matches D-34's estimate of about 20 KB | decided |

**J-2 call sites (GitHub source).** Baseline line numbers of the core. Every site runs only when `--source` is `github:<label>`, so Trigger GS has already fired at tick start.

| Core line | Context | Covered by |
|-----------|---------|------------|
| 4, 15, 28 | Argument hint, `/loop` line, `--source github:<label>` with link `#github-source` | Trigger GS (the link lands on the stub) |
| 113 | PR state block: "the same hidden-comment form as the [GitHub source](#github-source)" | informational; link lands on the stub |
| 181, 183 | Idempotent creates (label, state comment); Unsynced GitHub writes | Trigger GS |
| 196–208 | Remote-operations rows for labels, issues and comments (kept) | Trigger GS; REST forms via the O-01 trigger |
| 229 | `inflight` kept in local `state.json` for the GitHub source | Trigger GS (GS line 144 says the same) |
| 354 | Retry `pending_sync` writes (both sources), tick-start step 3 | Trigger GS (before step 2) |
| 399, 416, 420, 441, 457, 458 | Step 1, Step 1b, Step 2 and Step 3 GitHub parentheticals (`agent:triaged`, `agent:unblocked`, issue comments, `agent:needs-input`, child issues) | Trigger GS |
| 453 | Step 3 eligibility ("Eligible (new)" in GS for this source) | Trigger GS |
| 506, 511, 512 | Push and PR: issue link, `Refs #<issue>`, `agent:in-review` | Trigger GS |
| 535, 570, 587 | Failure handling, Infra failures, End of tick: labels and comments | Trigger GS |
| 651 | Result `ERROR`: "`gh` not authenticated" (the moved `gh auth status` rule) | Trigger GS (before step 2, so before any side effect) |
| `skills/workflow-status/SKILL.md` 22 | "state fields, statuses, labels" read from the core | the stub's trigger names GS (no edit, note for later outcomes) |

**J-3 call sites (emission points).** Each cause of an emission point, where the core or a reference makes the change, and what covers it. Trigger EE fires before the tick's first such change.

| Emission point | Change site | Covered by |
|----------------|-------------|------------|
| 1 `transition` | Reconstruction (tick-start step 3, File source 125–135); Step 3 item 1 triage; unit start (Step 2/3 item 1); Step 2 item 3; Step 1b `failed_stage: ci`; Step 1b bookkeeping (needs-input → triaged) | Trigger EE (Reconstruction is the earliest change of a tick) |
| 2 `stage-start`, 3 `stage-end` | `## Inflight registry` (212–231) writes and moves an entry; a stage's outcome is persisted | Trigger EE |
| 4 `gate-pass`, 5 `gate-fail` | `references/backlog-quality-gate.md` steps 1–3; Step 1 red CI | Trigger EE (the gate itself is read through the O-02 trigger) |
| 6 `pr-open`, 7 `pr-push`, 8 `pr-merge` | Push and PR; Step 2 item 3 refine PR; Step 1b item 4; Step 1 | Trigger EE |
| 9 `block` | Failure handling step 2; Infra failures step 3; CI rerun not permitted; tick-start step 5.1 (`references/backlog-inflight-reconciliation.md`); tick-start step 6 | Trigger EE |
| 10 `unblock` | Step 1b pick (line 414: the pre-step "emits no event of its own") | Trigger EE |
| 11 `relaunch`, 12 `infra-retry` | tick-start step 5.4 (inflight reference); Step 1b; Infra failures step 2; CI rerun | Trigger EE |
| 13 `decision` | After `stage-end` of `spec`/`map`/`refine`/`implement`/`deliver`; triage consultation (Step 3 item 1); pre-block consultation (Failure handling step 2) | Trigger EE (read before the stage-end, which is itself a change) |
| 14 `needs-human` | After an entry into `in-review` (Push and PR, Step 2 item 3, Step 1b item 4 and `ci`, no-PR transition); failed mark-ready (Remote operations) | Trigger EE |
| — | Event log intro 273 ("emission points 13 and 14"), Unit Results 321 ("Emission points 13 and 14 read …"), Result `Fallbacks used` 634, Rules 659 | informational; kept in the core |

## 5. Contract

### 5.1 Skill text

Core after the change. `⟨…⟩` marks unchanged baseline text. Each block below is one line:

```markdown
### GitHub source

When `--source` is `github:<label>`, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-github-source.md` at the start of every tick, before tick-start step 2 reads state, because it holds how this source implements the contract above: which open issues are items, the status kept as exactly one `agent:*` label, where the other loop-managed fields live, which items are eligible, how a human unblocks or resumes an item, how SPLIT creates child issues, which fields stay in the local `state.json`, and the `ERROR` end of the tick when `gh auth status` fails.

## Project config
⟨baseline lines 148–276 unchanged, ending with the `### Emission points` heading⟩

Before the tick's first item-level change that this log records (the earliest is a [Reconstruction](#file-source) at tick-start step 3; the others are a status change, an `inflight` entry written or moved, a persisted stage outcome, a gate step result, a PR opened, pushed or merged, a relaunch, an infra retry and a recorded consultation), read `${CLAUDE_PLUGIN_ROOT}/references/backlog-event-emission.md`, because it holds the 14 emission points: which event type each change appends, with its `from`, `to` and `ref` values, and when and in which order the `decision` and `needs-human` events are appended.

### Unit Results
⟨baseline lines 320–end unchanged⟩
```

Line by line: the Trigger GS line (no indentation) replaces baseline 139–145, between the kept blank lines 138 and 146. The Trigger EE line (no indentation) replaces baseline 278–317, between the kept blank lines 277 and 318. The registry `trigger` strings are these two lines.

GS, `references/backlog-github-source.md`:

```markdown
# Backlog source — GitHub issues

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the body of its [GitHub source](../skills/agentic-backlog/SKILL.md#github-source) section: how the `github:<label>` source implements the [State and sources](../skills/agentic-backlog/SKILL.md#state-and-sources) contract. Step names (Step 1b, Step 2, Step 3) are [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps of that skill. The loop reads this file at the start of every tick whose `--source` is `github:<label>`.

## GitHub source

⟨baseline lines 139–145, with the link substitution⟩
```

EE, `references/backlog-event-emission.md`:

```markdown
# Event log — emission points

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the emission points of its [Event log](../skills/agentic-backlog/SKILL.md#event-log) section. Every event is appended with the helper command and the rules of that section, and its [Unit Results](../skills/agentic-backlog/SKILL.md#unit-results) and [Logging failures](../skills/agentic-backlog/SKILL.md#logging-failures) rules stay there. Step names (Step 1, Step 1b, Step 2, Step 3) are [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps, and "tick-start step" names a step of [Tick start — reconciliation and preconditions](../skills/agentic-backlog/SKILL.md#tick-start--reconciliation-and-preconditions). The loop reads this file before the tick's first item-level change that the event log records.

## Emission points

⟨baseline lines 278–317, with the link substitution, indentation kept⟩
```

README, appended to the table under `### Loop skill layout`, right after the Salvage-and-restore row, in this order:

```markdown
| GitHub source | `references/backlog-github-source.md` | At the start of every tick whose `--source` is `github:<label>`, before tick-start step 2 |
| Emission points | `references/backlog-event-emission.md` | Before the tick's first item-level change that the event log records (the earliest is a Reconstruction at tick-start step 3) |
```

### 5.2 Lint changes (`scripts/lint_plugin.py`)

Module docstring, entries 9 and 15 (each replaces the baseline entry in full):

```text
  9. Event-log contract: the helper's schema, references/event-log.md and the
     agentic-backlog skill agree; event markers (the skill and its emission reference);
     helper self-tests.
  15. Loop-state contract: the agentic-backlog File source section and the GitHub source
      section of its reference name the PR state block marker and agent:unblocked; the skill
      carries the /unblock form, the trust rule, the loop-PR filter, five Remote-operations
      rows and the state block example keys; workflow-status has the handoff summary and the
      /goal line, which README also carries.
```

Check 9 (event-log), after `EVENT_SECTION`:

```python
# Emission points moved out of the core (card: odd/P160-context-diet/outcomes/O-04-github-source-emission-points.md):
# markers (b) and source/reason literals (e) are read from this file's EVENT_EMISSION_SECTION.
EE_REF = "references/backlog-event-emission.md"
EVENT_EMISSION_SECTION = "## Emission points"

EVENT_SELFTEST_SKILL = (
    "Loop-managed fields per item: `status` (`ready | done`), `method` (`A | B`).\n"
    "```json\n"
    '  "stage": "build | ship",\n'
    "```\n"
    "## Event log\n"
    "Unrelated text.\n"
)
EVENT_SELFTEST_EMISSION = (
    "## Emission points\n"
    "- `event: alpha` — when an item changes status.\n"
    "- `event: beta` — when a stage ends.\n"
    "- `event: delta` — `s-one`, `s-two`, `r-one`.\n"
    "## Next\n"
    "Unrelated text.\n"
)
# EVENT_SELFTEST_MUTANTS: every baseline entry kept (key, description, expected substring),
# except that the descriptions of Le4 and Le5 say "the emission fixture's delta line"; two keys appended:
    "La2-unknown-marker-emission": (
        "a marker `event: gamma` after the emission section", "names an unknown type"),
    "Lf-emission-section-missing": (
        "the emission heading renamed '## Emission'", "no '## Emission points' section"),


def _event_log_compare(skill_text: Optional[str], ref_text: Optional[str],
                       helper_schema: Optional[Schema],
                       emission_text: Optional[str]) -> List[Finding]:
    """Pure core of check 9; used by the real check and by the logic self-tests.
    None for a text or the schema means "absent" (the caller reports that) and
    skips every comparison that needs it.
      (c1) helper_schema vs reference: type sets, per-type from/to sets and
           status_carrying, statuses and stages lists (ordered).
      (c2) reference vs skill: statuses and stages lists (ordered).
      (a)  every EVENT_MARKER anywhere in skill_text and in emission_text names a known type.
      (b)  every known type has a marker inside the EVENT_EMISSION_SECTION section of
           emission_text; skill_text keeps its EVENT_SECTION section.
      (d)  reference: statuses are disjoint from stages, sources and reasons.
      (e)  every source and reason is named as a backticked literal inside the
           EVENT_EMISSION_SECTION section of emission_text (specs/decision-events/spec.md).
    Known types = the reference's types when the reference parsed, else the
    helper's types, else none ((a) and (b) are skipped).

    Validates:  none — internal, inputs read or built by the caller
    Fails with: never raises; returns Findings (file key "skill" | "reference" | "emission")
    Invariants: pure; deterministic order (reference, skill vocab, markers of the skill then
                of the emission text, the skill's section, the emission section)
    """
    # ... (c1), (c2), (d) and `known` unchanged ...
    if known is not None:
        for key, text in (("skill", skill_text), ("emission", emission_text)):
            if text is None:
                continue
            for n, line in enumerate(text.split("\n"), start=1):
                for m in EVENT_MARKER.finditer(line):
                    if m.group(1).strip() not in known:
                        findings.append((key, n, f"marker 'event: {m.group(1).strip()}' names an unknown type"))
    if skill_text is not None and _section(skill_text, EVENT_SECTION) is None:
        findings.append(("skill", 1, f"no '{EVENT_SECTION}' section"))
    if emission_text is not None:
        section = _section(emission_text, EVENT_EMISSION_SECTION)
        if section is None:
            findings.append(("emission", 1, f"no '{EVENT_EMISSION_SECTION}' section"))
        else:
            if known is not None:
                marked = {m.group(1).strip() for m in EVENT_MARKER.finditer(section[1])}
                for name in sorted(known - marked):
                    findings.append(("emission", section[0],
                                     f"type '{name}' has no 'event: {name}' marker in '{EVENT_EMISSION_SECTION}'"))
            if ref_schema is not None:
                for vocab_key, label in (("sources", "source"), ("reasons", "reason")):
                    for value in ref_schema.get(vocab_key) or []:
                        if f"`{value}`" not in section[1]:
                            findings.append(("emission", section[0],
                                             f"{label} '{value}' not named in '{EVENT_EMISSION_SECTION}'"))
    return findings
```

`_selftest_compare`:
- `build(case_id)` returns `(skill, ref, schema, emission)` and starts from `EVENT_SELFTEST_EMISSION`.
- `Lb-marker-outside-section`, `Le4-skill-mention` and `Le5-delta-marker` apply their unchanged replacement to `emission` instead of `skill`.
- `La2-unknown-marker-emission` appends ``"See `event: gamma`.\n"`` to `emission`.
- `Lf-emission-section-missing` replaces `"## Emission points\n"` with `"## Emission\n"`.
- Each case also writes `tmp/<id>/emission.md`, reads it back and passes it as the fourth argument. The docstring names the third file.

`check_event_log_contract`:
- `paths` gains `"emission": root / EE_REF`.
- After the reference read it adds `emission_text = read(paths["emission"])`. When that is None it reports `EVENT_PREFIX + f"{EE_REF} does not exist"` at `paths["emission"]`, line 1.
- It calls `_event_log_compare(skill_text, ref_text, helper_schema, emission_text)`.
- Its docstring says that every type has a marker in the `## Emission points` section of `EE_REF`, and that markers are checked in the skill and in `EE_REF`.

Check 15 (loop-state):

```python
LS_FILE_HEADING = "### File source"
# GitHub source moved out of the core (card: odd/P160-context-diet/outcomes/O-04-github-source-emission-points.md):
# its section, with LS_SECTION_STRINGS, is read from GH_REF under LS_GITHUB_HEADING.
GH_REF = "references/backlog-github-source.md"
LS_GITHUB_HEADING = "## GitHub source"        # was "### GitHub source" (the core stub, now pinned by check 16)


def check_loop_state_contract(root: Path) -> None:
    """Check 15 — loop-state contract (spec §3.2–§3.3): the File source section of the
    agentic-backlog skill and the LS_GITHUB_HEADING section of GH_REF name LS_MARKER and
    LS_LABEL; the File source has a state block example with exactly LS_BLOCK_KEYS; the
    skill carries LS_SKILL_STRINGS; ... (rest of the baseline docstring unchanged, plus:
    an unreadable GH_REF reports row 1 at GH_REF:1 and skips its section check only)
    """
    skill = root / LS_SKILL
    text = _ls_read(skill)
    if text is None:
        report(skill, 1, LS_PREFIX + "file does not exist", root)
    github = root / GH_REF
    github_text = _ls_read(github)
    if github_text is None:
        report(github, 1, LS_PREFIX + "file does not exist", root)
    for path, source, heading in ((skill, text, LS_FILE_HEADING), (github, github_text, LS_GITHUB_HEADING)):
        if source is None:
            continue
        section = _ls_section(source, heading)
        if section is None:
            report(path, 1, LS_PREFIX + f"no '{heading}' section", root)
            continue
        start, body = section
        joined = "\n".join(line for _, line in body)
        for needle in LS_SECTION_STRINGS:
            if needle not in joined:
                report(path, start, LS_PREFIX + f"'{heading}' section does not mention '{needle}'", root)
        if heading == LS_FILE_HEADING and LS_MARKER in joined:
            _ls_check_example(root, path, start, body)
    if text is not None:
        for needle in LS_SKILL_STRINGS:
            if needle not in text:
                report(skill, 1, LS_PREFIX + f"missing fixed string '{needle}'", root)
    # ... LS_REMOTE_ROWS, LS_REST_FILE, workflow-status and README parts unchanged ...
```

Registry and ceiling:

```python
OD_SECTIONS: Tuple[OnDemandSection, ...] = (
    # entries [0]–[3] unchanged: Remote operations, Quality gate, Tick start, Salvage-and-restore
    OnDemandSection(
        heading="### GitHub source",
        reference=GH_REF,
        trigger=("<Trigger GS of section 5.1, character for character>"),
        when=("<the first README cell of section 5.1, character for character>"),
    ),
    OnDemandSection(
        heading="### Emission points",
        reference=EE_REF,
        trigger=("<Trigger EE of section 5.1, character for character>"),
        when=("<the second README cell of section 5.1, character for character>"),
    ),
)

# Ratchet (map R-4): an outcome may only LOWER this, to the core's new `wc -c`. Never raise it.
CORE_CEILING_BYTES = <measured wc -c of the core after Step 3>   # was 93136 (O-03); dry run 83952
```

No other constant, function or docstring changes. AC-5(d) enforces this.

### 5.3 Retargeted pins (every assertion kept)

Count = occurrences in the moved lines (baseline 139–145 and 278–317) / in the rest of the core.

| Check | Assertion | Constant(s) | Count | File read, after |
|-------|-----------|-------------|-------|------------------|
| 9 event-log | (c1) helper schema = reference table and vocabularies | `EVENT_TABLE_HEADER`, `EVENT_VOCAB_PREFIX`, … | — | `references/event-log.md` (unchanged) |
| 9 event-log | (c2) skill status list = reference | `EVENT_STATUS_ANCHOR`, `EVENT_STATUS_LIST` | 0 / 1 (line 76) | core (unchanged; rows E8) |
| 9 event-log | (c2) skill stage list = reference | `EVENT_STAGE_LINE` | 0 / 1 (line 218) | core (unchanged; row E9) |
| 9 event-log | (a) every marker names a known type | `EVENT_MARKER` | 14 / 0 | core **and** EE (rows E2, E6) |
| 9 event-log | The skill has a `## Event log` section | `EVENT_SECTION` | — | core (unchanged) |
| 9 event-log | (b) every type has a marker in the section | `EVENT_MARKER`, `EVENT_EMISSION_SECTION` | 14 / 0 | **EE**, `## Emission points` section (rows E1, E5, E7) |
| 9 event-log | (e) every source and reason named | Sources/Reasons of `references/event-log.md` | 10 values / 3 of them once (line 38) | **EE**, same section (rows E3, E4) |
| 9 event-log | (d) disjoint vocabularies; helper self-tests; logic self-tests | — | — | unchanged (self-test fixture split, J-6) |
| 15 loop-state | File source names `LS_MARKER`, `LS_LABEL`; state block example keys | `LS_FILE_HEADING`, `LS_SECTION_STRINGS`, `LS_BLOCK_KEYS` | — | core (unchanged; row S6) |
| 15 loop-state | GitHub source names `LS_MARKER`, `LS_LABEL` | `LS_GITHUB_HEADING`, `LS_SECTION_STRINGS` | 1 + 2 / 4 + 8 | **GS**, `## GitHub source` section (rows S1–S5) |
| 15 loop-state | Fixed strings | `LS_SKILL_STRINGS` | 0 / ≥ 1 each | core (unchanged) |
| 15 loop-state | Remote-operations rows; REST fallbacks; workflow-status; README | `LS_REMOTE_ROWS`, `LS_REST_FILE`, `LS_STATUS_STRINGS`, `LS_README_STRINGS` | — | unchanged |
| 16 on-demand | Stub, trigger, file, README row | `OD_SECTIONS[4]`, `OD_SECTIONS[5]` | — | core, GS, EE, README (rows T1–T10) |
| 17 core-ceiling | Core size | `CORE_CEILING_BYTES` | — | core (lowered; row C1) |

Checks 1–8, 10–14, pr-servicing, remote-mode, endpoint-keys, artifact-notes, backlog-archive and backlog-scan pin no text of the moved lines, and their code is not changed (J-6).

### Defensive contract

```text
GH_REF, EE_REF (module constants)
  Validates:  existence of each file by check 16 (missing → "reference file '…' does not exist" at <file>:1),
              by check 15 (GH_REF) and by check 9 (EE_REF)
  Fails with: n/a (constants)
  Invariants: GH_REF == OD_SECTIONS[4].reference; EE_REF == OD_SECTIONS[5].reference; both fullmatch OD_REFERENCE

EVENT_EMISSION_SECTION, LS_GITHUB_HEADING (module constants)
  Validates:  n/a (constants)
  Fails with: n/a
  Invariants: each equals the stripped `##` heading line of its reference file (EE, GS); neither equals a
              heading of the core, so a pin copied into the core never satisfies the reference check

_event_log_compare(skill_text, ref_text, helper_schema, emission_text) -> List[Finding]
  Validates:  none — internal, texts read and schema built by check_event_log_contract or _selftest_compare;
              None for any input means "absent" and skips only the comparisons that need it
  Fails with: never raises; each violation → one Finding (file key, 1-based line, message) with the messages of
              section 5.2 (unknown marker at "skill" or "emission"; "no '## Event log' section" at "skill";
              "no '## Emission points' section", missing marker, source or reason at "emission")
  Invariants: pure; deterministic order; every baseline assertion kept, (b) and (e) bound to the emission section

check_event_log_contract(root: Path) -> None
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; unreadable EE → "event-log contract: references/backlog-event-emission.md does not
              exist" at EE:1; every Finding → one report(...) at paths[key]; self-test failures at the lint file
  Invariants: reads files under root, writes only inside a TemporaryDirectory, appends to `problems` only

check_loop_state_contract(root: Path) -> None
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; unreadable GS → "loop-state contract: file does not exist" at GS:1 (its section check
              skipped, every other part still runs); missing section → "no '## GitHub source' section" at GS:1;
              missing string → "'## GitHub source' section does not mention '<s>'" at the GS heading line
  Invariants: read-only; the File source half, LS_SKILL_STRINGS and the rest are unchanged and read the core

OD_SECTIONS[4] — GS stub, OD_SECTIONS[5] — EE stub (registry entries)
  Validates:  by _od_findings at run time: reference fullmatches OD_REFERENCE; trigger names
              "${CLAUDE_PLUGIN_ROOT}/" + reference; the heading line exists in the core; the trigger is on one line
              inside the stub span (GS: up to "## Project config"; EE: up to "### Unit Results"); README has its row
  Fails with: each violation → its existing "on-demand contract: …" message at its file (lint exit 1)
  Invariants: trigger equals the core line character for character; entries [0]–[3] unchanged and first

CORE_CEILING_BYTES
  Validates:  ≤ CORE_BASELINE_BYTES, by _ceiling_findings
  Fails with: core above it → "core-ceiling contract: <size> bytes, above the ceiling …" (exit 1)
  Invariants: ratchet — lowered from 93136 to the measured post-O-04 size; never raised

Trigger GS (loop text, trust boundary: the --source argument and the GitHub API)
  Validates:  --source github:<label> → read GS at tick start, before tick-start step 2; the rules it holds
              (moved verbatim) are unchanged
  Fails with: `gh auth status` fails → end the tick with status ERROR and no side effects (unchanged rule, now in
              GS, read before any write); a missing GS is prevented at the repository level, not at run time:
              checks 4, 15 and 16 fail lint (T4, S5)
  Invariants: a file-source tick never needs GS; no GitHub write happens before GS is read

Trigger EE (loop text)
  Validates:  before the tick's first item-level change → read EE; type, from, to and ref per emission point are
              unchanged (moved verbatim)
  Fails with: a helper rejection or I/O error is handled by "Logging failures" (kept in the core, unchanged); a
              missing EE is prevented at the repository level: checks 9 and 16 fail lint (E10, T9)
  Invariants: the event log stays advisory; a tick that changes no item never needs EE
```

The behavior of the moved rules does not change. Trigger GS, Trigger EE, and the titles, bridge paragraphs and `##` headings of GS and EE are the only new loop text. Both triggers fail safe: they fire at or before the first moment the moved text can be needed.

## 6. Steps

### Step 1 — Create the two references

**Goal:** GS and EE hold the moved lines verbatim (links substituted, indentation kept), while the core is unchanged and lint stays green.

**File(s):** `references/backlog-github-source.md` (new), `references/backlog-event-emission.md` (new)

**Types/Signatures:**

```markdown
# Backlog source — GitHub issues
<GS bridge paragraph of section 5.1>
## GitHub source
<baseline 139–145, J-4 substitution>

# Event log — emission points
<EE bridge paragraph of section 5.1>
## Emission points
<baseline 278–317, J-4 substitution>
```

**Implementation Notes:**
- Build both files by script from `git show 54ee393:skills/agentic-backlog/SKILL.md`, not by retyping. The titles, bridge paragraphs and `##` headings are the only new text. Copy them exactly from section 5.1, with a blank line between blocks and one final newline (AC-5(a), (b)).
- Apply the J-4 substitution as a plain string replacement of `](#` → `](../skills/agentic-backlog/SKILL.md#` on every moved line. There is no exception.
- Do not touch the core, the lint or README in this step.

**Done-when:**
- Lint prints `0 problem(s)`. Check 5 resolves every link in GS and EE, and check 4 resolves `${CLAUDE_PLUGIN_ROOT}/references/event-log.md` in EE.
- The Verbatim script's checks `gs-ref`, `ee-ref` and `negatives` pass, and `new-text` passes for the two bridge paragraphs.
- `git diff --stat 54ee393 -- skills/ scripts/ README.md` is empty.

### Step 2 — Bind checks 9 and 15 to the references

**Goal:** Check 9's assertions (a), (b) and (e) and check 15's GitHub-source assertion read the reference files, with every assertion and self-test kept, while the core is still unchanged.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
EE_REF = "references/backlog-event-emission.md"
EVENT_EMISSION_SECTION = "## Emission points"
EVENT_SELFTEST_EMISSION: str            # section 5.2
GH_REF = "references/backlog-github-source.md"
LS_GITHUB_HEADING = "## GitHub source"

def _event_log_compare(skill_text: Optional[str], ref_text: Optional[str],
                       helper_schema: Optional[Schema],
                       emission_text: Optional[str]) -> List[Finding]: ...
# check_event_log_contract, check_loop_state_contract, _selftest_compare: signatures unchanged
```

**Implementation Notes:**
- Apply section 5.2 exactly: the docstring entries 9 and 15, the constants, the split self-test fixture, the two new mutants, the description edits of Le4 and Le5, and the bodies and docstrings of the four functions.
- Keep every `EVENT_SELFTEST_MUTANTS` key and expected substring. The check-9 self-test must report no failure on the real run.
- Define `EE_REF` in the event-log block and `GH_REF` in the loop-state block. Both are before `OD_SECTIONS`, which uses them in Step 3.
- Do not add `OD_SECTIONS` entries or change the ceiling yet. Change no other constant or function (AC-5(d)).

**Done-when:**
- Lint prints `0 problem(s)`. The core still carries the moved text, and GS and EE satisfy the retargeted assertions.
- Runner rows E1–E10, S1–S6 and L1–L2 are `ok`, including the binding rows E5 and S3.

### Step 3 — Cut the core to the stubs and register them

**Goal:** The core carries Trigger GS and Trigger EE instead of the moved lines. Lint pins both stubs through the registry, and README lists them.

**File(s):** `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py`, `README.md`

**Types/Signatures:** (trigger and cell texts in section 5.1)

```python
OD_SECTIONS: Tuple[OnDemandSection, ...] = (
    # [0]–[3] unchanged
    OnDemandSection(heading="### GitHub source", reference=GH_REF,
                    trigger="<Trigger GS>", when="<first README cell>"),
    OnDemandSection(heading="### Emission points", reference=EE_REF,
                    trigger="<Trigger EE>", when="<second README cell>"),
)
```

**Implementation Notes:**
- Rebuild the core by script from the baseline. Keep lines 1–138, write the Trigger GS line, keep 146–277, write the Trigger EE line, and keep 318 to the end. Copy both lines from section 5.1 exactly.
- Copy each trigger line into its registry `trigger`, and each README cell into `when`, character for character.
- Append the two README rows right after the Salvage-and-restore row of the `### Loop skill layout` table, GS row first.

**Done-when:**
- Lint prints `0 problem(s)`. The ceiling still holds, because the core shrank.
- The Verbatim script's checks `core-diff`, `new-text`, `negatives` and `evals-scope` pass. `lint-diff` passes, except that it reports the ceiling as not yet lowered.
- Runner rows T1–T10, E1–E10, S1–S6, L1 and L2 are `ok`.

### Step 4 — Lower the ceiling and verify

**Goal:** Lint fails when the core grows past its measured post-O-04 size, and the scoped verification shows that every pin, old and retargeted, still fails on its defect.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
CORE_CEILING_BYTES = <measured wc -c of the core>   # ratchet: was 93136 (O-03); only lowered
```

**Implementation Notes:**
- Run this step last, after Steps 1–3 are final. Measure `wc -c < skills/agentic-backlog/SKILL.md` and set `CORE_CEILING_BYTES` to exactly that integer (dry run: 83,952). Any later edit to the core in this outcome means re-measuring and re-setting it.
- The check-17 self-test reads the constant, so it needs no change.
- Before the Result, reconcile every card sentence about changed or unchanged code with `git diff 54ee393 -- scripts/ skills/ references/ README.md evals/` (map §2.5, D-29). Record any mismatch as a deviation.

**Done-when:**
- Lint prints `0 problem(s)` and exits 0.
- The Runner prints `failed: 0` over all rows, including B0, B1, B2 and C1.
- The Verbatim script prints `verbatim: ok`.
- **Scoped verification:**
  - lint as above;
  - the Runner and the Verbatim script as above;
  - the O-01, O-02 and O-03 runners print `rows: 93; ok: 93; failed: 0; pending: 0`, `rows: 90; ok: 90; failed: 0` and `rows: 15; ok: 15; failed: 0`, saved in `evidence/runners-regression-o04.txt` (AC-6).
- The full smoke suite is **deferred to gate** (the loop's quality gate runs it once for the unit; see the Smoke suite note under section 2).

## 7. Delivery Record

**Delivered:** 2026-12-17   **Baseline:** `54ee393b295973ba2ff9253f40b03001d500d4df`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evidence/mut_github_emission.py` › B0, B1, B2 | B2 PENDING: ceiling 93136 not below the O-03 ceiling (B0, B1 ok on baseline: regression rows) | passed: lint `0 problem(s)`; `CORE_CEILING_BYTES` = 83952 = `wc -c` of the core, below 93,136 |
| AC-2 | `evidence/mut_github_emission.py` › T1–T10 | PENDING: `OD_SECTIONS` has no entry for `### GitHub source` or `### Emission points` | passed: 10/10 rows, exit 1 with the expected `on-demand contract:` message in the named file |
| AC-3 | `evidence/mut_github_emission.py` › C1 | ok on baseline (regression row, not red evidence) | passed: `core-ceiling contract: 83953 bytes, above the ceiling CORE_CEILING_BYTES = 83952` |
| AC-4 | `evidence/mut_github_emission.py` › E1–E10, S1–S6, L1, L2 | PENDING for E1–E5, E7, E10, S1–S5, L1, L2: GS or EE does not exist (E6, E8, E9, S6 ok on baseline: regression rows) | passed: 18/18 rows, including the binding rows E3, E5 and S3 |
| AC-5 | `evidence/verbatim_github_emission.py` › gs-ref, ee-ref, core-diff, lint-diff, new-text, negatives, evals-scope | failed: GS and EE missing; `core-diff` first difference at line 139; `lint-diff` no `EE_REF` / `GH_REF`, 4 registry entries, ceiling not lower (`new-text`, `evals-scope` ok vacuously) | passed: `verbatim: ok` |
| AC-6 | `evidence/mut_rest_fallbacks.py`, `evidence/mut_quality_gate.py`, `evidence/mut_inflight_reconciliation.py` › all rows | regression rows (ok on baseline: 93/93, 90/90, 15/15) | passed: `rows: 93; ok: 93; failed: 0; pending: 0`, `rows: 90; ok: 90; failed: 0`, `rows: 15; ok: 15; failed: 0` (`evidence/runners-regression-o04.txt`) |

**Files changed:**
- `references/backlog-github-source.md` — new: the seven GitHub source bullets, verbatim with the J-4 link substitution.
- `references/backlog-event-emission.md` — new: emission points 1–14, verbatim with the J-4 link substitution.
- `skills/agentic-backlog/SKILL.md` — Trigger GS and Trigger EE replace the moved lines (93,136 → 83,952 bytes).
- `scripts/lint_plugin.py` — check 9 reads the markers (a) in the core and EE, and (b) and (e) in EE's `## Emission points`; check 15 reads the GitHub source half from GS; docstring entries 9 and 15; `EE_REF`, `EVENT_EMISSION_SECTION`, `EVENT_SELFTEST_EMISSION`, `GH_REF`; two self-test mutants added; two appended `OD_SECTIONS` entries; `CORE_CEILING_BYTES` 93136 → 83952.
- `README.md` — two `### Loop skill layout` rows; the **Lint** bullet's event-log and loop-state clauses name the two references (docs stage).
- `CLAUDE.md` — the lint bullet's check 9 and check 15 clauses name the two references (docs stage).
- `odd/P160-context-diet/outcomes/evidence/` — Runner, Verbatim script, their red and green outputs, `runners-regression-o04.txt`.

**Tests:** 2 added (Runner with 32 rows, Verbatim script with 7 checks), 0 updated — scoped command: `python3 -I -B odd/P160-context-diet/outcomes/evidence/mut_github_emission.py <repo> <scratch>` (32 passed, 0 failed), `python3 -I -B odd/P160-context-diet/outcomes/evidence/verbatim_github_emission.py <repo> <scratch>` (`verbatim: ok`, 7 checks), the O-01, O-02 and O-03 runners (198 passed, 0 failed) — lint: `python3 -I -B scripts/lint_plugin.py` exit 0. Full smoke suite: deferred to gate (no eval file changed; both sections review-only, J-8).
**Review findings:** 1 found, 1 fixed, 0 open. review-agent found 0 (three candidates dropped by its validation: the core line "typed by its cause (below)", CLAUDE.md check 15 wording, which the docs stage fixed, and Trigger EE not naming a red PR CI, which every path still covers through a named change). The docs contract sweep's code-side row D-14 (the map's O-04 acceptance names a "status list" that the emission file does not have) was resolved without a code change: the code follows card J-7, which Gate 1 approved (map D-37). The map row's wording goes to refine.
**Docs updated:** `README.md` (Lint bullet), `CLAUDE.md` (lint bullet). Contract sweep: 21 rows, 19 `none`, D-14 `code-side` (resolved above), D-20 `unverifiable` (the smoke suite, deferred to gate).
**Deviations from card:** none.
**Learnings:**
- The two moves save 9,184 bytes net (10,349 moved, 1,165 of trigger lines). The core is 83,952 bytes, 20,594 above the 63,358 target, which matches D-34's estimate for O-05.
- A GitHub-source loop now reads GS (2,498 bytes) on every tick. Only file-source loops save its 1,839 bytes. Emission points are read on every tick that changes an item, so they save context only on ticks that change nothing (IDLE, STOPPED, ERROR before any write).
- The map's O-04 acceptance wording ("a mutant emission file whose status list differs") and its claim that check 9's status and stage lists are retargeted do not match the code. Those lists stay in the core (lines 76 and 218), and the retargeted parts of check 9 are the markers and the source/reason literals (card J-7).
- Check 9's marker scan (a) covers the core and EE, not the earlier references. This is the same gap as D-28. O-05 can derive its file list from `OD_SECTIONS`, together with the negative pins.
- A pin that moves to a reference is bound to a `##` heading that the core does not have (`## GitHub source`, `## Emission points`). A copy of the pin into the core then cannot satisfy the check (binding rows E5 and S3).
