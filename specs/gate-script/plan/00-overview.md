# Implementation Plan — Gate step 2 as a script

Governing spec: `specs/gate-script/spec.md` (below "spec"). A rule the spec states is cited here by section, not repeated.

## Execution Order

```text
Phase 1  script, additive      1.1 > 1.2 > 1.3 > 1.4 > 1.5 > 1.6 > 1.7
Phase 2  cut the reference     2.1 > 2.2 > 2.3 > 2.4 > 2.5
Phase 3  skill, merge queue    3.1 > 3.2
Phase 4  eval cases, docs      4.1 > 4.2
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-script.md` | Sequential | `scripts/agentic_gate.py`, its self-test, its lint check, the usage log's fallback |
| 2 | `02-reference.md` | Sequential | Remove each block of the reference together with its lint pins |
| 3 | `03-skill-and-queue.md` | Sequential | Tick start calls the script; the queue reference keeps the loop's part |
| 4 | `04-evals-and-docs.md` | Sequential | Eval cases, README, CLAUDE.md |

## Dependencies Graph

```text
1.1 (config) -> 1.2 (catch-up) -> 1.3 (integrity) -> 1.4 (commands) -> 1.5 (run) -> 1.6 (lint check) -> 1.7 (usage log)
1.7 -> 2.1 .. 2.5 -> 3.1 -> 3.2 -> 4.1 -> 4.2
```

## Conventions

- Everything ships in one PR. The lint is green at the end of every step. Between 2.1 and 2.5 the reference is incomplete, never lint-red.
- "The reference" and `ref:N` are as in spec 1. Later steps find blocks by their heading, because line numbers move.
- The self-test cases and the eval case are part of the deliverable (spec SC-1, 8.1), so the plan names them.
- Self-test cases that no plan step names: `catch-up-fetch`, `exit4-check-commands`, `exit4-fetch`, `exit4-out`, `exit4-report`, `exit4-merge`, `exit4-command-log`, `exit4-git`, `exit4-files`, `exit2-arguments`, `config-reasons`, `helper-contract`, `pipefail`, `self-test-failure`, `ec4-no-flock`, `f17-diff-fails`, `f18-subset-guards`, `f18-helper-output`, `f18-helper-options`, `report-lines`, `config-one-line`, `fact-length` (gate) and `record-order` (usage).
- Python: standard library only, valid 3.8 syntax, type hints. Each function's docstring has the Defensive contract, as in the other helpers of `scripts/`.
- English only; no machine, account or private project names.
- Not run or changed: `claude plugin eval`, `bench/`, `agentic-backlog.yaml`, `.claude-plugin/plugin.json`.

## Pin Map

Every lint pin of `scripts/lint_plugin.py` that this change removes or retargets. Numbers in brackets are 0-based indices of the named constant. Successors are self-test cases of `scripts/agentic_gate.py` (Phase 1), or existing rows of `_ts_cases` and `_ac_cases`, which stay and compare helper output exactly.

| Check | Pin | Action, step | Successor |
|-------|-----|--------------|-----------|
| gate-output | `GO_SECTION`, `GO_SECTION_END`, `GO_FILE_ANCHORS[0]`, `GO_SENTENCES[0,1]` | removed, 2.1 | `commands-logged` |
| gate-output | `GO_CAPTURE_LINE`, `GO_MKDIR_CMD`, `GO_MKDIR_SENTENCE`, `_selftest_capture_line` (C-exit0, C-exit3) | removed, 2.1 | `commands-logged` |
| gate-output | `GO_SENTENCES[2,3]` | kept, now read in the whole reference, 2.1 | — |
| gate-output | `GO_SENTENCES[4]` | removed, 2.1 | `f15-lock-timeout` |
| gate-output | `GO_SENTENCES[5]` | removed, 2.1 | `f11-summary-a-summed-failure` |
| gate-output | `GO_SENTENCES[6]` | removed, 2.1 | `helper-lines` |
| gate-output | `GO_SENTENCES[7-10]` | removed, 2.1 | `summary-helper-fails` |
| gate-output | `GO_SENTENCES[11-14]` | removed, 2.1 | `gate-exit` |
| gate-output | `GO_HANDOFF_ANCHORS[4]` | removed, 2.2 | `f11-summary-a-summed-failure` |
| 10 | `TEST_SUMMARY_REASONS[0-5]` in the reference | removed, 2.2 | `f11-summary-a-summed-failure`, `f11-summary-b-no-match`, `helper-lines`; `_ts_cases` R-a to R-f |
| 10 | `TS_ANCHORS[2,5]` | removed, 2.2 | `f11-summary-a-summed-failure` |
| 10 | `TS_ANCHORS[3]` | removed, 2.2 | `f15-log-cause` |
| 10 | `TS_ANCHORS[4]` | removed, 2.2 | `f12-helper-fails` |
| 10 | `TEST_SUMMARY_REASONS[6,7]` and `TS_ANCHORS[0]` in the skill | removed, 3.1 | `config-test-summary`; `_ts_cases` V rows |
| 13 | `CG_REUSE_BLOCK`, `_selftest_reuse_block` (its nine R rows) | removed, 2.3 | the nine `f17-r-` cases, one for each row |
| 13 | `CG_PREFLIGHT_BLOCK`, `_selftest_preflight_block` (its seven P rows) | removed, 2.3 | the seven `f16-p-` cases, one for each row |
| 13 | `CG_LINES` | retargeted to `REPORT_LINES` of the script, 2.3 | the `f16-p-` and `f17-r-` cases |
| 13 | `CG_ANCHORS[1]` | removed, 2.3 | `ec3-suite-head` |
| 13 | `CG_ANCHORS[2,3,6]` | removed, 2.3 | `f17-r-rename`, `f17-r-docs-only`, `f17-regate-a-reused` |
| 13 | `CG_ANCHORS[4]` | removed, 2.3 | `suite-head` |
| 13 | `CG_ANCHORS[7,9]` | removed, 2.3 | `f16-regate-g-preflight-not-infra`, `f16-p-fail-no-literal` |
| 13 | `CG_ANCHORS[8]` | removed, 2.3 | `f15-lock-timeout` |
| 13 | `CG_ANCHORS[10]`, `CG_ANCHORS_IN_FAILURE` | removed, 2.3 | `f16-p-api-prefix`, `f16-p-api-summary` |
| 19 | `AC_GATE_STRINGS[0]` | removed, 2.4 | `f18-affected-e-option-unset` |
| 19 | `AC_GATE_STRINGS[1]` | removed, 2.4 | `f08-covers-changed` |
| 19 | `AC_GATE_STRINGS[2]` | removed, 2.4 | `command-order` |
| 19 | `AC_GATE_STRINGS[4,16,20]` | removed, 2.4 | `f18-affected-a-subset-pass` |
| 19 | `AC_GATE_STRINGS[5-13]` | removed, 2.4 | `f18-full`, `f18-affected-a-subset-pass`; `_ac_cases` S and L rows |
| 19 | `AC_GATE_STRINGS[14]` | removed, 2.4 | `f18-invalid-config`; `_ac_cases` C rows |
| 19 | `AC_GATE_STRINGS[15,17,18]` | retargeted to `REPORT_LINES`, 2.4 | `f18-affected-c-helper-failed`, `f18-full` |
| 19 | `AC_GATE_STRINGS[19]` | removed, 2.4 | `f18-affected-c-helper-failed` |
| 19 | `AC_GATE_STRINGS[21]` | removed, 2.4 | `f18-affected-b-subset-fail` |
| 19 | `AC_GATE_STRINGS[22]` | removed, 2.4 | `f18-affected-d-zero-cases` |
| 16 | `OD_SECTIONS`, entry `## Quality gate`: `trigger` | retargeted to the new sentence, 3.1 | check 16 itself |
| 17 | `CORE_CEILING_BYTES` | lowered, 3.1 | check 17 itself |

Unchanged, so their text must survive the cuts: check 14 (`SV_BACKLOG_PINS`, both), check 7 (`ABSENT_DEFAULT`), the artifact-notes pins (`AN_STEP3_START`, `AN_STEP3_PIN`, `AN_STEP4_START`), `GO_HANDOFF_ANCHORS[0-3,5]`, `GO_HANDOFF_RETIRED`, `TS_ANCHORS[1]`, `CG_ANCHORS[0,5]`, `AC_GATE_STRINGS[3]`.

## Ported Cases

The oracle of SC-2 (spec 8.1). One case for each old row or scenario, with the same change, log and exit status, and the line that the row or the grader expects. The case name is the prefix plus the old id in lower case.

| Old test | Prefix | Old ids |
|----------|--------|---------|
| lint, `_cg_reuse_cases` (9) | `f17-` | `r-docs-only`, `r-head-equal`, `r-code`, `r-rename`, `r-similar`, `r-out-of-folders`, `r-rename-inside`, `r-empty`, `r-missing` |
| lint, `_cg_pre_cases` (7) | `f16-` | `p-pass`, `p-api-prefix`, `p-api-summary`, `p-fail-no-literal`, `p-empty-log`, `p-pass-with-literal`, `p-status-2` |
| `evals/gate-cheaper-regates`, A to D (4) | `f17-regate-` | `a-reused`, `b-code-path`, `c-rename`, `d-reuse-off` |
| `evals/gate-cheaper-regates`, E to H (4) | `f16-regate-` | `e-preflight-pass`, `f-preflight-api-error`, `g-preflight-not-infra`, `h-no-preflight` |
| `evals/gate-reads-test-summary` (2) | `f11-summary-` | `a-summed-failure`, `b-no-match` |
| `evals/gate-affected-cases` (5) | `f18-affected-` | `a-subset-pass`, `b-subset-fail`, `c-helper-failed`, `d-zero-cases`, `e-option-unset` |

`f11-summary-a-summed-failure` also checks that the test ran once, that `decided_by` is `test` and that the `check` line is in `report`.

## Plan Decisions

Points the spec leaves open, decided here:

| # | Point | Decision |
|---|-------|----------|
| P-2 | Invalid `merge_queue` or `conflict_keys` | the Config section of `references/backlog-merge-queue.md` is the definition and stays unchanged; the script applies its rules, messages and order, exit 3; without `merge_queue`, `conflict_keys` is not checked, as today |
| P-3 | Invalid type or value of another key | the key table of step 1.1; where it says exit 3: `config: invalid <key> (<reason>)` |
| P-4 | `check-commands` ends with 2, 4 or anything else | the tick stops with `config: gate commands could not be checked (<exit or error>)` |
| P-5 | A file that F-4 and F-20 both match | one fact, which also names the mask or narrowing |
| P-6 | A command that itself exits 75 | not a lock timeout: `code_failure` |
| P-7 | An auto-detected chain | passed whole as `--command test=`; with `commands.test_summary` set, split into `build=` and `test=` as today |
| P-8 | A refused `--command` (D-2) | bad arguments, exit 2 |
| P-9 | The warning for an allowed narrowing has no line in spec 3.3 | one more fixed line in `report`; `check-commands` prints nothing for it |
| P-10 | Spec 8.1 lists check 14 among the pins on removed text | both its pins are on text that stays, so nothing changes there |

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
- [ ] Every row of the Pin Map is done, and nothing else was unpinned
