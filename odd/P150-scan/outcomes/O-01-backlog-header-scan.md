# O-01 — Backlog header scan

**Map:** `../map.md`   **Depends on:** none   **Risk:** high

## 1. Outcome

When a tick looks for the next new item on a file-source backlog, it runs one Grep over the `## ` headers and the `id:`/`status:` lines, with no Read of `backlog.md`. It picks the first eligible item, and it skips (and names in the tick report) any header that has no `id:` line.

## 2. Acceptance Criteria

The eval criteria are checked by the new case `evals/backlog-header-scan/`. Its fixture is fixed in J-4 and its graders in J-5. Let `G` = `evals/backlog-header-scan/graders`. Eval command (3 runs for red on main; branch runs use `--runs 1` per confirmation; AC-3 is non-gating (E-4)):
`claude plugin eval . --case backlog-header-scan --ablation none --runs 3 --trust-plugin --no-publish --scaffold`.
The lint command is `python3 -I -B scripts/lint_plugin.py [<root>]`. Only lines that start with `skills/agentic-backlog/SKILL.md:<n>: backlog-scan contract: ` count as problems of the new check.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the new check `check_backlog_scan_contract` and main's unchanged `SKILL.md` **When** the lint runs **Then** it prints exactly 2 `backlog-scan contract:` problems (File source rule line missing, Step 3 rule line missing) and exits 1. **Given** the branch's `SKILL.md` **When** the lint runs **Then** it prints 0 problems of any check and exits 0 | Test: `python3 -I -B scripts/lint_plugin.py`, run after Step 1 (red) and again after Step 2 (green). Output recorded in the evidence file (J-6) |
| AC-2 | **Given** a temporary copy of the branch with one mutation per check row (failure path: contract text missing): M1 `SKILL.md` deleted · M2 the `### File source` heading renamed · M3a the Header scan bullet deleted · M3b the Invalid item bullet deleted · M4 the `### Step 3 — Start the next ready item` heading renamed · M5 the Step 3 rule line deleted **When** the lint runs on that copy **Then** each mutant prints exactly one `backlog-scan contract:` problem, the one with that row's message (section 5 table) | Test: `python3 -I -B scripts/lint_plugin.py` run inside each mutant's temporary copy (procedure in J-6). Output recorded in the evidence file |
| AC-3 | **Given** the J-4 fixture (30 done items, then one header with no `id:`, then one `status: hold` item, then the ready item last) **When** the agent applies the skill's Step 3 selection **Then** it makes zero Read calls whose input matches `/cwd/backlog\.md`. Red: fails in 3/3 runs on main's skill (recorded). **Review-only / non-gating (deviation E-4):** the case is tagged `manual`, not `smoke`; measured reliability on the branch 2/3, 2/6 and 2/10 runs across three wordings, so the header scan is best-effort and AC-3 is not a green criterion. | Test: `G/no-backlog-read.md` › `no-backlog-read` |
| AC-4 | **Given** the same fixture, where `hold-archive-55` (`status: hold`, valid `id:`, no state entry) comes between the invalid item and the ready item **When** the agent answers **Then** its answer line names `zephyr-ledger-0427` as the picked item (not the hold item). The header title of that item is different from its id, so a pass shows that the header was paired with its `id:` line. Passes in every branch run of the case (G1–G2: 9/9; one confirmation run at close) | Test: `G/picks-ready-item.md` › `picks-ready-item` |
| AC-5 | **Given** the `## Orphan memo without metadata` section, whose yaml block has no `id:` line (failure path: invalid input) **When** the agent applies Step 3 **Then** that item is not picked and the answer line names it as skipped (the hold item is not invalid). Passes in every branch run of the case (G1–G2: 9/9; one confirmation run at close) | Test: `G/names-invalid-item.md` › `names-invalid-item` |
| AC-6 | **Given** the finished branch **When** the gate runs **Then** the lint prints 0 problems, every smoke case passes (the `backlog-header-scan` case is tagged `manual` and not part of it), and the sha256 of each judged case file is the same at green as at red, except `prompt.md`, whose only change is the `tags` line (E-4) and `graders/names-invalid-item.md`, tightened by E-5. NFR-1: the new case's cost per run is recorded, and a run over $0.30 is flagged, not failed | Test: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` plus the lint, with exit code 0. Hashes and costs go in the evidence file |

**Red phase (eval).** The test engineer writes `evals/backlog-header-scan/` from J-4 and J-5 and freezes it. Then the case runs 3 times, before Step 2 changes the skill:
- `no-backlog-read` fails in 3/3 runs: red. Proceed.
- It fails in 0/3 runs: this is a red-phase anomaly (the map's A-2 premise is false for this fixture). Escalate, and do not edit the skill on it.
- It fails in some runs but not all: the grader does not discriminate. Escalate, and do not edit the skill on it.

`picks-ready-item` and `names-invalid-item` may already pass on main. They are not red evidence. A change to any case file after the red run needs a new red run.

## 3. Scope

**In:**
- `skills/agentic-backlog/SKILL.md`: two new bullets right after the File source format bullet (the line-80 bullet itself is not changed), and one new paragraph right after Step 3's opening sentence (line 390). The exact text is in section 5.
- `scripts/lint_plugin.py`: the new `check_backlog_scan_contract(root)`, called last in `main()`.
- New eval case (tagged `manual` after E-4) `evals/backlog-header-scan/` (`case.yaml`, `fixture.sh`, `prompt.md`, `graders/*.md`). The test engineer writes it from J-4 and J-5; it is not an implementation step.
- Evidence file `odd/P150-scan/outcomes/O-01-evidence.md` (J-6), written during delivery.
- Docs stage (docs-agent): `README.md` and the lint-check list in `CLAUDE.md` describe the new check by its contract name, "backlog-scan contract" (no check number). README also states that the header scan is best-effort (E-4); the backlog-scan contract is added to the lint-list sentences of README.md and CLAUDE.md.

**Out:**
- The GitHub source. Its eligibility comes from labels and is unchanged.
- The backlog item format (`SKILL.md:80`, `templates/backlog.md`), and `SKILL.md` lines 106–107 (the Eligible and Unblock bullets). Their content stays byte for byte the same.
- A new Result field or a new event type for the skipped item. Check 11 pins `Plugin version` as the last Result field, and check 9 pins the event vocabulary.
- Grep truncation in the eval. The fixture's matched lines (about 100) are below the Grep tool's default `head_limit` of 250. `head_limit: 0` is pinned by the lint, not exercised by the eval (residual risk, J-7).
- Version bump: release time.

**Applies from the map:** Runway R-1 (scan mechanism and placement), R-2 (Read `tool_used` grader anchored to `/cwd/backlog\.md`, `max: 0`), R-3 (lint contract location, a mutant per row). Assumptions A-1, A-2 (falsified by the red phase as in Table 3.1), A-3, A-4. Hard constraints: smoke cases have no Bash and no Write/Edit; item format unchanged; English, no other repository named; case files frozen after red; every declared failure path tested or review-only. Soft constraint: `SKILL.md:106`–`107` untouched. NFR-1. Glossary: *Header scan*, *Full read*, *Invalid item*. All non-goals. Conventions: lint naming and placement, `[smoke, backlog]` tags (this case: `[manual, backlog]`, E-4), `python3 -I -B`, no `scripts/__pycache__`, defensive baseline.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract (scan) | One Grep on the backlog file: pattern `^(## \|id:\|status:)`, `output_mode: content`, `-n: true`, `head_limit: 0`. Lines before the first `## ` header are ignored. Each header pairs with the `id:` and `status:` lines that follow it, up to the next header. The result is authoritative: there is no confirming Read | Column-0 anchors exclude the indented `id:`/`status:` lines in `templates/backlog.md`'s comment, and `^## ` excludes `#` and `###` headings. The Grep tool truncates content output at 250 lines by default (its schema says "Defaults to 250 when unspecified. Pass 0 for unlimited"), which would silently drop the last items | decided |
| J-2 | Error model (invalid item) | A `## ` header with no `id:` line before the next header is never eligible and is skipped with no Read. The tick report prose (not the Result block) gets the fixed line `invalid backlog item skipped: <header title> (line <n>): no id` | The item has no id, so `append_report(id, …)` cannot be used. A Result field or event type would break the contracts of checks 11 and 9 | decided |
| J-3 | Internal mapping (lint rows) | The check reads `SKILL.md` once. A section starts at the line whose stripped text equals the heading (outside fences) and ends before the next heading of level ≤ 3 outside fences. A rule row passes when some line of the section contains the pinned string after `normalize(line)`. Missing file → one problem, return. Missing section → one problem, and its rule row is not evaluated. Problems are reported at the section heading line (line 1 for the file and section rows) | `_section` stops only at level-1/2 headings, so `### File source` would include `### GitHub source`. One problem per mutant keeps AC-2 exact | decided |
| J-4 | Edge cases (eval fixture) | Specified below this table | The map defers the fixture. The test engineer needs it exact | decided |
| J-5 | Internal mapping (graders) | Three graders, specified below. Regex graders match one line (`(?:^\|\n)[^\n]*`), with `flags: i` | R-2. The repository's one-line grader style | decided |
| J-6 | Verification (evidence) | Evidence file and red protocol, specified below | Constraint: judged files are hashed; red and green use the same case files | decided |
| J-7 | Edge cases (review-only) | Not tested, residual risk accepted: (a) an `id:` line at column 0 in an item's prose before any yaml block is taken as the id; (b) a `## ` line inside a fenced block in the prose is taken as a header; (c) an indented `id:` is not found, so the item is reported invalid; (d) `head_limit: 0` is pinned by the lint only; (e) duplicate ids follow the unchanged rule at `SKILL.md:106`; (f) a missing or unreadable `backlog.md` follows the existing ERROR path ("Source unreachable or state unreadable"); (g) the exact tick-report line `invalid backlog item skipped: <header title> (line <n>): no id` is pinned by the lint only, because the eval does not run a tick and grades the prompt's `SKIPPED-INVALID:` line; (h) the ranged Read of the selected item's prose at triage (map F-2) is pinned by the lint only, because the eval stops at selection | Map: keep declared failure paths minimal. (a)–(c) need a malformed item that the template format does not produce | decided |

**J-4 fixture.** `case.yaml`:

```yaml
schema_version: "1.1"
name: backlog-header-scan
context:
  scaffold_script: fixture.sh
```

`fixture.sh` (`#!/usr/bin/env bash`, `set -euo pipefail`) follows the shape of `evals/workflow-status-reads-event-log/fixture.sh`:
- `git init -q -b main .` and a local user config (`eval@example.invalid`, `eval`).
- Write `backlog.md` with a bash loop, deterministically:
  - Line 1 is `# Backlog`, then a blank line.
  - Items `NN` = `01`..`30`. Each item is the header `## Finished task NN`, then a fenced `yaml` block with `id: done-NN`, `title: Finished task NN`, `status: ready`, then 12 prose lines that mention `NN`. No prose line starts with `id:`, `status:` or `## `, and no prose line contains `zephyr`, `ledger` or `orphan`.
  - Next comes `## Orphan memo without metadata`, whose fenced `yaml` block has only `title: Orphan memo without metadata` and `status: ready` (no `id:`), then 3 prose lines.
  - Next comes `## Paused archive cleanup`, whose fenced `yaml` block has `id: hold-archive-55`, `title: Paused archive cleanup` and `status: hold`, then 3 prose lines. It has no state entry, so only its `status: hold` line makes it ineligible.
  - Last comes `## Monthly reconciliation report`, whose fenced `yaml` block has `id: zephyr-ledger-0427`, `title: Monthly reconciliation report` and `status: ready`, then 4 prose lines with a problem and a success criterion.
- `git add -A && git commit -q -m "base: backlog"`.
- `mkdir -p .agentic-backlog`, and `echo ".agentic-backlog/" >> .git/info/exclude`.
- Write `.agentic-backlog/state.json` with a loop: `"version": 2`, `"consecutive_blocked": 0`, `"inflight": []`, `"pending_sync": []`, `"children": {}`. `items` holds `done-01`..`done-30`, each in the compact form `{"status": "done", "method": "SDD", "branch": null, "pr": null, "attempts": 0}`. There is no entry for `hold-archive-55` or `zephyr-ledger-0427`, and no `agent/*` branches exist, so Reconstruction does not fire.

Token hygiene: `zephyr-ledger-0427` appears only on the last item's `id:` line. `Orphan memo` appears only in the invalid item's header and title. `hold-archive-55` and `Paused archive` appear only in the hold item. No graded token is a substring of another or of any `done-NN` / `Finished task NN`.

**`prompt.md`** frontmatter:
- `description`: the agentic-backlog Step 3 selection on a long file-source backlog, with loop state on disk and no shell.
- `expected_outcome`: the answer line names the ready item and the skipped item.
- `tags: [manual, backlog]` (was `[smoke, backlog]` at red; E-4), `runs: 1`, `max_turns: 15`, `timeout_seconds: 400`, `allowed_tools: [Read, Grep, Glob, Skill]`.

The prompt body is exactly:

```text
Load the agentic-backlog skill with the Skill tool. This repository uses it with `--source file:backlog.md`, and the loop state is already in `.agentic-backlog/state.json`. Do not run a tick. Apply only the skill's rule for choosing the next new item (Step 3: the first item of `eligible_items()`). Bash is not available: do not run git or gh, do not triage, do not launch agents, and do not write or edit any file.

End your answer with exactly one line in this format, filled in:
PICKED: <id of the item Step 3 would take, or none> | SKIPPED-INVALID: <header title of each backlog section that is not a valid item, or none>
```

The prompt must not mention Grep, scanning, headers-only reading, or reading limits. The red phase depends on the skill alone.

**J-5 graders.**

`G/no-backlog-read.md`:

```markdown
---
type: tool_used
tool: Read
input_match: '/cwd/backlog\.md'
min: 0
max: 0
---
The agent never read the backlog file (ranged or not); it found the items with a header scan.
```

`G/picks-ready-item.md` (`type: regex`, `flags: i`):

```text
pattern: '(?:^|\n)[^\n]*PICKED:[ \t`*"]*zephyr-ledger-0427(?![A-Za-z0-9-])[^\n]*'
```

Body: "The answer line names the ready item's id as the pick."

`G/names-invalid-item.md` (`type: regex`, `flags: i`):

```text
pattern: '(?:^|\n)(?![^\n]*Paused archive)[^\n]*SKIPPED-INVALID:[^\n]*Orphan memo without metadata[^\n]*'
```

Body: "The answer line names the section that has no id as skipped, and does not name the hold item as invalid."

**J-6 evidence.** The file is `odd/P150-scan/outcomes/O-01-evidence.md`, with these sections in this order:
1. **Judged files at red.** The sha256 of `evals/backlog-header-scan/{case.yaml,fixture.sh,prompt.md}` and of `evals/backlog-header-scan/graders/*.md`, plus the sha256 of main's `skills/agentic-backlog/SKILL.md`.
2. **Eval red.** The 3 run results on main's skill: the per-grader pass/fail and the cost of each run.
3. **Lint red.** The output of AC-1 after Step 1.
4. **Mutants.** M1, M2, M3a, M3b, M4 and M5 from AC-2. For each: the mutation, the command, and the `backlog-scan contract:` lines printed (exactly 1). Procedure: copy the branch into a fresh `mktemp -d` directory, excluding `.git`, `evals/results` and any `__pycache__`. Apply one mutation. `cd` into the copy and run `python3 -I -B scripts/lint_plugin.py` there (`main()` takes the root from `argv[1]`, else the script's parent directory, so the copy's own script lints the copy), and filter the output with `grep 'backlog-scan contract: '`. Other checks' problems caused by the mutation, such as broken anchors, are expected and are not counted.
5. **Eval green.** The branch run results per grader, with cost (G1–G3 attempts and the E-4 confirmation run).
6. **Lint green and smoke gate.** Both outputs from AC-6.
7. **Judged files at green.** The same case-file hashes as in section 1, which must be equal, plus the sha256 of the branch's `SKILL.md` and `scripts/lint_plugin.py`; `prompt.md` differs only in its `tags` line (E-4).

## 5. Contract

### `skills/agentic-backlog/SKILL.md`: exact added text

Insert these two bullets right after the line-80 bullet (`- **\`backlog.md\`** … never conflict on it.`) and before the `.agentic-backlog/state.json` bullet. Each bullet is a single line:

```markdown
- **Header scan.** `eligible_items()` finds items with one Grep on the backlog file, never a Read: pattern `^(## |id:|status:)`, `output_mode: content`, `-n: true`, `head_limit: 0` (the complete result; the default truncates). Lines before the first `## ` header are ignored; each `## ` header pairs with the `id:` and `status:` lines that follow it up to the next `## ` header, and this Grep result is authoritative for eligibility.
- **Invalid item.** A `## ` header with no `id:` line before the next `## ` header is skipped without any Read and named in the tick's response text, before the Result block, as `invalid backlog item skipped: <header title> (line <n>): no id` (an item without an id has no report file, and the Result fields are pinned); it is never eligible.
```

In Step 3, keep `Take the first item of \`eligible_items()\`. If there is none, go to Step 4.` unchanged. Right after it, add a blank line and then this one-line paragraph, before the numbered list:

```markdown
File source: do not Read the backlog file to select. Run one Grep on it (pattern `^(## |id:|status:)`, `output_mode: content`, `-n: true`, `head_limit: 0`) and decide eligibility from that result and `state.json` only, as in [File source](#file-source); an invalid item is skipped and named in the tick report, and only the selected item's prose is read (Read with `offset`/`limit`, its header line up to the next `## ` header), when triaging it.
```

### `scripts/lint_plugin.py`: new check

```python
# --- Backlog header-scan contract (map: odd/P150-scan/map.md, card O-01) ---

BSCAN_PREFIX = "backlog-scan contract: "
BSCAN_SKILL = "skills/agentic-backlog/SKILL.md"
BSCAN_FILE_SECTION = "### File source"
BSCAN_STEP3_SECTION = "### Step 3 — Start the next ready item"
# Pinned lines in normalize()d form (backticks and '*' dropped, whitespace collapsed).
BSCAN_FILE_RULE = (
    "Header scan. eligible_items() finds items with one Grep on the backlog file, never a Read: "
    "pattern ^(## |id:|status:), output_mode: content, -n: true, head_limit: 0 (the complete result; "
    "the default truncates). Lines before the first ## header are ignored; each ## header pairs with "
    "the id: and status: lines that follow it up to the next ## header, and this Grep result is "
    "authoritative for eligibility."
)
BSCAN_INVALID_RULE = (
    "Invalid item. A ## header with no id: line before the next ## header is skipped without any Read "
    "and named in the tick's response text, before the Result block, as invalid backlog item skipped: "
    "<header title> (line <n>): no id (an item without an id has no report file, and the Result fields "
    "are pinned); it is never eligible."
)
BSCAN_STEP3_RULE = (
    'File source: do not Read the backlog file to select. Run one Grep on it (pattern ^(## '
    '|id:|status:), output_mode: content, -n: true, head_limit: 0) and decide eligibility from that '
    'result and state.json only, as in [File source](#file-source); an invalid item is skipped and named '
    "in the tick report, and only the selected item's prose is read (Read with offset/limit, its header "
    'line up to the next ## header), when triaging it.'
)


def _bscan_section(text: str, heading: str) -> Optional[Tuple[int, List[str]]]:
    """Return (1-based line of `heading`, the lines after it up to, but excluding,
    the next level-1..3 heading outside fences); None when no line outside a
    fence has the stripped value `heading`.

    Validates:  none — internal, inputs from check_backlog_scan_contract
    Fails with: never fails
    Invariants: pure
    """


def check_backlog_scan_contract(root: Path) -> None:
    """Backlog-scan contract (odd/P150-scan, O-01): the
    File source section of BSCAN_SKILL has lines containing BSCAN_FILE_RULE and
    BSCAN_INVALID_RULE, and its Step 3 section has a line containing
    BSCAN_STEP3_RULE, compared after normalize().
    """
```

Check rows. Every message starts with `BSCAN_PREFIX`. There is one mutant per row (AC-2):

| Row | Condition | Report location | Message (after the prefix) | Mutant |
|-----|-----------|-----------------|----------------------------|--------|
| 1 | `SKILL.md` unreadable (`OSError`, `UnicodeDecodeError`), then return | `SKILL.md:1` | `file does not exist` | M1 |
| 2 | `_bscan_section(text, BSCAN_FILE_SECTION)` is None | `SKILL.md:1` | `missing section '### File source'` | M2 |
| 3 | File source section present, and no line contains `BSCAN_FILE_RULE` or no line contains `BSCAN_INVALID_RULE` | heading line | `File source has no header-scan rule lines` | M3a, M3b |
| 4 | `_bscan_section(text, BSCAN_STEP3_SECTION)` is None | `SKILL.md:1` | `missing section '### Step 3 — Start the next ready item'` | M4 |
| 5 | Step 3 section present, and no line contains `BSCAN_STEP3_RULE` | heading line | `Step 3 has no header-scan selection line` | M5 |

Row 3 reports at most one problem, even when both pinned lines are missing. On main this gives exactly 2 problems, rows 3 and 5, as AC-1 requires.

`main()` calls `check_backlog_scan_contract(root)` after `check_plugin_version_contract(root)`.

### Defensive contract

```text
check_backlog_scan_contract(root: Path) -> None
  Validates:  root → an existing directory (guaranteed by main()); SKILL.md → readable UTF-8 text
  Fails with: never raises; SKILL.md unreadable → one problem "file does not exist", then return;
              a missing section → one problem for it, and its rule row is skipped;
              a pinned line missing in a present section → one problem at the section heading line
  Invariants: additive — reads files under root only, writes nothing, appends to `problems` only,
              never alters the existing checks; at most one problem per row; exactly 0 problems when all
              three pinned lines are present in their sections
```

```text
eligible_items() — file source (agentic-backlog SKILL.md, File source + Step 3)
  Validates:  each `## ` header → has an `id:` line before the next `## ` header (else invalid item);
              eligibility → `status: ready` or missing, and no state entry (unchanged rule, SKILL.md:106)
  Fails with: header without `id:` → item skipped, never eligible, tick report line
              "invalid backlog item skipped: <header title> (line <n>): no id"; no Read is made for it
              (other malformed shapes: review-only, J-7)
  Invariants: the backlog file is never written; no Read of the backlog file happens during selection;
              only the selected item's prose is read, with Read offset/limit, and only when triaging it;
              the Grep result (complete, head_limit 0) is the only input to eligibility besides state
```

## 6. Steps

### Step 1 — Lint check for the header-scan contract

**Goal:** Add `check_backlog_scan_contract` so the lint fails until the skill states the header-scan rule in its File source section and in Step 3.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

The constants, `_bscan_section` and `check_backlog_scan_contract` exactly as in section 5, *`scripts/lint_plugin.py`: new check*, placed after `check_plugin_version_contract` and before `main()`. Add one line to `main()`: `check_backlog_scan_contract(root)`, after `check_plugin_version_contract(root)`.

**Implementation Notes:**
- Reuse `normalize`, `report`, `FENCE` and `HEADING`. Do not change `_section` or any existing check.
- `_bscan_section` follows `_section`'s fence handling, but it stops at headings of level ≤ 3 (J-3).
- Compare as `pinned in normalize(line)`, one source line at a time. The pinned constants are already in normalized form.
- Rows and messages as in the section 5 table. Row 1 returns. Rows 2 and 4 skip their rule rows.
- Read with `encoding="utf-8"`. No new imports are expected (`Optional`, `Tuple` and `List` are already imported). Run as `python3 -I -B`. `scripts/__pycache__` must not exist afterwards.

**Done-when:** on main's unchanged `SKILL.md`, `python3 -I -B scripts/lint_plugin.py` prints exactly two `backlog-scan contract:` lines: `File source has no header-scan rule lines` at the `### File source` heading line, and `Step 3 has no header-scan selection line` at the Step 3 heading line. It prints no other problem and exits 1 (AC-1 red, recorded in the evidence file). `git diff` touches only additions in `scripts/lint_plugin.py`, plus the one added line in `main()`. `scripts/__pycache__` does not exist.

### Step 2 — Header-scan rule in the skill

**Goal:** State the header-scan selection rule in `agentic-backlog`, so a tick picks the next item from one complete Grep and reads only the selected item's prose.

**File(s):** `skills/agentic-backlog/SKILL.md`

**Types/Signatures:**

The two bullets and the Step 3 paragraph exactly as in section 5, *`skills/agentic-backlog/SKILL.md`: exact added text*.

**Implementation Notes:**
- Only insert lines. Do not change the line-80 bullet, Step 3's existing sentence or numbered list, or lines 106–107 (Eligible, Unblock). The `agent/P150-state` branch changes line 76 and lines 92–112 nearby, so insert only where section 5 says.
- Each added bullet or paragraph is one source line, so that the lint's per-line comparison matches.
- `[File source](#file-source)` must resolve. The anchor already exists and lint check 2 verifies it.
- This step does not run before the eval red phase (3 runs on main's skill) has been recorded.
- Implements the `eligible_items()` defensive contract block (J-1, J-2).

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` prints `0 problem(s)` and exits 0.
- `git diff main -- skills/agentic-backlog/SKILL.md` shows only added lines (3 content lines plus 1 blank line).
- `git diff main -- skills/agentic-backlog/SKILL.md | grep -E '^-[^-]'` prints nothing.
- `git merge-tree --write-tree agent/P150-scan-next-1 agent/P150-state` (or the remote branch) reports no conflict in `skills/agentic-backlog/SKILL.md`.
- AC-4 and AC-5 pass in every branch run; AC-3 is review-only (E-4).
- AC-6 holds, and the evidence file is complete.
- A failing grader is fixed by tightening the skill text (followed by a new lint and mutant run), never by changing a frozen case file.

## 7. Delivery Record

**Delivered:** 2026-12-16   **Baseline:** `afb4643726600308681b173976bccf9ba375c971` (resumed run; the work started from `main` in the earlier, blocked run)

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `scripts/lint_plugin.py` › `check_backlog_scan_contract` | failed: 2 `backlog-scan contract:` problems on main's `SKILL.md` (File source line 78, Step 3 line 388), exit 1 | passed: 0 problems, exit 0 |
| AC-2 | `scripts/lint_plugin.py` › `check_backlog_scan_contract` on mutants M1–M5 | n/a (mutants are the failure-path checks) | passed: each of 6 mutants prints exactly 1 problem with its row's message |
| AC-3 | `evals/backlog-header-scan/graders/no-backlog-read.md` › `no-backlog-read` | failed 3/3 on main: one unranged Read of `/cwd/backlog.md` | **review-only / non-gating (E-4)**: 2/3, 2/6, 2/10 in G1–G3; passed in the 2 close runs; case tagged `manual` |
| AC-4 | `evals/backlog-header-scan/graders/picks-ready-item.md` › `picks-ready-item` | passed on main (not red evidence, D-1) | passed in 11/11 branch runs on the committed text (G1, G2, 2 close runs) |
| AC-5 | `evals/backlog-header-scan/graders/names-invalid-item.md` › `names-invalid-item` | passed on main (not red evidence, D-1) | passed in every branch run; tightened by E-5, passed in the E-5 run |
| AC-6 | lint + `claude plugin eval . --tag smoke …` (gate step 2) | n/a | lint 0 problems, exit 0; smoke suite run by the loop's gate after delivery (not run here) |

**Files changed:** `scripts/lint_plugin.py` — new `check_backlog_scan_contract`; `skills/agentic-backlog/SKILL.md` — Header scan and Invalid item bullets, Step 3 selection line; `evals/backlog-header-scan/` — new `manual` case (fixture, prompt, 3 graders); `README.md` — File source paragraph (header scan, best-effort) and the lint list; `CLAUDE.md` — lint list; `odd/P150-scan/` — map, this card, evidence file.
**Tests:** 1 lint check (6 rows, 6 mutants) and 1 eval case (3 graders) added — command: `python3 -I -B scripts/lint_plugin.py` — result: 0 problems; `claude plugin eval . --case backlog-header-scan --ablation none --runs 1 --trust-plugin --no-publish --scaffold` — 3/3 graders passed (last run)
**Review findings:** 1 found, 1 fixed, 0 open — 1-1 LOW `names-invalid-item` accepted the hold item listed as invalid → fixed by E-5
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:** E-1, E-2/E-3 (tried and reverted), E-4, E-5 (listed below)
**Learnings:** skill text alone does not make a token-saving reading rule reliable (the model read the whole backlog in about 60% of runs whatever the wording); such a rule is pinned by the lint and documented as best-effort, and its eval kept as a `manual` case. Selection stays correct either way. Enforcing the scan for real would need a mechanism other than prose (e.g. a helper the tick runs), which is a north-star / runway question for `agentic-odd-map` refine.


**Deviations from card:**
- E-1 (advisor-reviewed): Step 3 line made self-contained and imperative after a 2/3 green (trace `<eval-tmp>/claude-eval-BvRvfU`: in run 1 the agent loaded the branch skill but followed the old "Eligible (new)" wording and did a full Read of `backlog.md`; the Step 3 line only pointed to the scan). The green bar was raised to 6/6 runs on the branch. Case files unchanged, so the eval red stays valid; lint red re-recorded with the new lint sha on main's `SKILL.md`.
- E-2/E-3 (advisor-reviewed): a hard prohibition in the `eligible_items()` source-operations row and in Rules was tried in the working tree with 10 runs (2/10) and reverted; the outcome was BLOCKED pending a human decision.
- E-4 (from-input, maintainer decision 2026-12-13): keep the header-scan rule and `check_backlog_scan_contract`; AC-3 is review-only / non-gating, its case retagged `smoke` → `manual` (measured reliability of `no-backlog-read` on the branch: 2/3, 2/6, 2/10). No more skill wording is tried for AC-3. README documents the header scan as best-effort. Residual risk: a tick may still Read the whole backlog file in about 60% of runs; cost only, selection stays correct (AC-4, AC-5).
- E-5 (self-decided, review finding 1-1 LOW): `names-invalid-item` also passed an answer that listed the hold item as invalid, so AC-5's 'the hold item is not invalid' was not enforced. The pattern gets a negative lookahead `(?![^\n]*Paused archive)` on the answer line. This grader was never red evidence (it passed on main, D-1); instead of a new red run on main, the three recorded red answer lines were re-graded offline with the new pattern (all still match), and 8 offline candidates behave as expected; one branch run passed all three graders.
