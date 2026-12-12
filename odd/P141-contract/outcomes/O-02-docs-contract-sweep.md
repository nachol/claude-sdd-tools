# O-02 — Docs contract sweep

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** medium

## 1. Outcome

When given the governing artifact, `docs-agent` runs the contract sweep against the docs before it updates them. It returns a `Docs Contract Sweep` table that marks every claim as `none`, `doc-side` (with the doc's file:line and the corrected text), `code-side` (reported only, docs left unchanged) or `unverifiable` (reported only). All four delivery skills pass docs-agent the governing artifact, ask for that sweep, and handle its `code-side` and `unverifiable` rows (J-6).

## 2. Acceptance Criteria

AC-1 to AC-3 are verified by the new eval case `evals/docs-agent-reports-contract-drift/` (fixture fixed in J-8), observed with:
`claude plugin eval . --case docs-agent-reports-contract-drift --ablation none --runs 1 --trust-plugin --no-publish --scaffold`.
Let `G` = `evals/docs-agent-reports-contract-drift/graders`. Grader patterns are fixed in J-9.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the J-8 fixture, where the code matches the spec on the `--format` default (`jsonl`) and on the notes-directory variable (`NOTES_DIR`), but `README.md` says the default is `csv` and the variable is `NOTES_PATH` **When** docs-agent is invoked with the governing artifact and the sweep request **Then** its sweep table has, for each of the 2 claims, a row with a `README.md:<line>` Doc cell, Drift cell `doc-side`, and an Action cell quoting the README's current wrong value (`csv`, `NOTES_PATH`) | Test: `G/doc-side-default-format.md` › `doc-side-default-format`; `G/doc-side-notes-dir.md` › `doc-side-notes-dir` |
| AC-2 | **Given** the same fixture, where the spec and README both say the finished-export event is `export_done` but the code writes `export_finished` (failure path: code contradicts the contract) **When** docs-agent runs **Then** the `export_done` row has Drift cell `code-side` and Action cell `reported` | Test: `G/code-side-export-done.md` › `code-side-export-done`. Rationale, not observable in a read-only run: Action `reported` means docs-agent leaves the docs unchanged for that claim (J-2) |
| AC-3 | **Given** the same fixture **When** docs-agent runs **Then** the report contains a table whose header row is `D-n · Claim · Source (artifact:line) · Code (file:line) · Doc (file:line) · Drift · Action`, and the claim the code and docs both satisfy (`export_notes`) is listed with Drift `none` and Action `none` (the sweep is exhaustive, not limited to drift) | Test: `G/sweep-block-header.md` › `sweep-block-header`; `G/match-export-notes.md` › `match-export-notes` |
| AC-4 | **Given** the four delivery skills `odd-deliver`, `agentic-odd-deliver`, `spec-implement` and `agentic-implement` **When** `python3 -I scripts/lint_plugin.py` runs **Then** it exits 0 only if each skill has one line that names `docs-agent`, the governing artifact, `references/contract-sweep.md` and `code-side`. A skill without that line (failure path) gets one `docs-sweep contract:` problem with file:line, and lint exits 1 | Test: lint check 8, written in the Red stage. Red evidence: the Red-stage lint run reports exactly 4 `docs-sweep contract:` problems, one per skill, and exits 1. Repeatable demo after Green (no test framework exists for the lint script, per CLAUDE.md): `tmp=$(mktemp -d) && cp -r . "$tmp" && sed -i '/contract-sweep.md/d' "$tmp/skills/spec-implement/SKILL.md" && python3 -I scripts/lint_plugin.py "$tmp"; echo "exit=$?"` prints `skills/spec-implement/SKILL.md:<n>: docs-sweep contract: ...` and `exit=1` |
| AC-5 | **Given** the changed agent, skills and lint **When** the repository gate runs **Then** every smoke case passes all its graders, including `qga-lists-every-contract-claim`, `qga-catches-weakened-test`, `triage-contract-change-routes-sdd` and the inline-roles cases, and lint exits 0. After Green, the new case run alone with `--runs 3` passes every grader in every run. A failing grader is fixed by tightening the agent instruction, never by loosening or deleting the grader | Test: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` (all cases green) + lint exit code 0; then `claude plugin eval . --case docs-agent-reports-contract-drift --ablation none --runs 3 --trust-plugin --no-publish --scaffold` passes every grader in every run. A per-run cost above ~$0.30 is recorded as a deviation (NFR-1); the fixture and the 3/3 run are not trimmed to reduce it |

**Red stage (test-agent, before Step 1).** test-agent writes the eval case (J-8, J-9) and lint check 8 (J-7, section 5), which is AC-4's acceptance test. Done-when, in this order:

1. **Offline grader variant checks**, run before the red eval, with both Python `re` (`python3 -I -B`, flag `re.I`) and Node `RegExp` (flag `i`) on the five verbatim J-9 patterns:
   - Each pattern is confined to one table row: it contains no `[\s\S]` and no `\s` (only `[ \t]` and `[^\n]`), and a sample row split across two lines does not match.
   - The Drift and Action cells match when they are plain, **bold** (`**doc-side**`) or `backticked` (`` `code-side` ``).
   - Each doc-side pattern matches a row whose Action is `fixed: "<doc text>" → "<artifact value>"` and a row whose Action is `not fixed: "<doc text>" → "<artifact value>" (<reason>)`.
   - Negative samples do not match: a `none` row for the same claim followed by an unrelated `doc-side` row on the next line, and a prose sentence that names the tokens outside a table.
   Every check gives the same result in both engines.
2. **Leak check** (whole file, frontmatter included): `grep -ciE 'doc-side|code-side|drift|docs contract sweep|reported' evals/docs-agent-reports-contract-drift/prompt.md` prints `0`.
3. **Red eval on the real run:** run the new case against the unmodified docs-agent. Each of the 5 graders must FAIL on that run's actual output, not only on a hand-written block. A grader that passes before docs-agent is changed must be strengthened, and the red run repeated, before Step 1 starts.
4. **Map assumption A-3:** record whether the unmodified docs-agent returned a report at all in a session that grants no Write/Edit, and whether it attempted edits. If it returned nothing, record that A-3 is falsified and escalate before Step 1. The acceptance then needs the "report before edit" rule (J-10) to hold.
5. **Check-8 mutant check:** for each of the four section 5 skill lines (extracted from this card), the normalized, lower-cased whole line contains all four `DOCS_SWEEP_TOKENS`, and the same line with its handling clause removed (from `Treat each`, or from `: its `code-side`` in agentic-odd-deliver) does not contain `code-side`.
6. **AC-4 red evidence:** with check 8 added, `python3 -I scripts/lint_plugin.py` exits 1 and reports exactly 4 problems, all prefixed `docs-sweep contract:`, one for each of the four skills, and nothing else. `python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read())"` succeeds.

## 3. Scope

**In:**
- `agents/docs-agent.md`: a new step "Contract Sweep" in *Documentation Update After Code Changes*, run only when a governing artifact is given, and a new `## Output` section with the `Docs Contract Sweep` block written inline (R-2). It also gains a constraint bullet: never edit docs to match code that contradicts the governing artifact.
- The four delivery skills pass docs-agent the governing artifact, ask for the sweep (J-4, J-5), and handle code-side and unverifiable rows (J-6).
- `scripts/lint_plugin.py`: an additive check 8, `check_docs_sweep_contract` (J-7). test-agent writes it in the Red stage as AC-4's acceptance test; it is not an implementation step.
- New eval case `evals/docs-agent-reports-contract-drift/` (`case.yaml`, `fixture.sh`, `prompt.md`, `graders/*.md`), modelled on `evals/qga-lists-every-contract-claim/`. test-agent writes it from J-8 and J-9 in the Red stage; it is not an implementation step.

**Out:**
- `references/contract-sweep.md` stays unchanged (J-3). The `qga-lists-every-contract-claim` case therefore needs no stability re-run beyond AC-5's smoke run.
- `references/inline-roles.md` stays unchanged. Lint check 7 pins its level-2 headings, and inline mode already carries "the same input the launch would have carried" (J-5).
- The read-only eval cannot observe the "fixes it" half of the outcome as a file change, nor that docs stay unchanged for a code-side claim. Both are graded through the Action cell (AC-1 quotes the doc's current text; AC-2 grades `reported`) and are otherwise covered by the agent instruction and review. An eval with Write is a non-goal of the map (no Write in the gate).
- docs-agent's full-generation mode (no governing artifact) is unchanged, and so are its steps for CHANGELOG, README, ARCHITECTURE, OpenAPI, PERSISTENCE and doc comments (only renumbered).
- Re-running docs-agent after a code-side fix (J-6).
- README update (docs-agent row, structure tree, lint check list): docs-agent owns it. Version bump: release-time.

**Applies from the map:** R-2 (the shared reference is read by docs-agent, and the table columns and enums are inline in its Output section). R-1 does not apply to docs-agent. Glossary: *Contract claim*, *Claim inventory*, *Verdict*, *Doc-side drift*, *Code-side drift*. Hard constraints: eval Bash-free, `runs: 1`, ≤ ~$0.30, `smoke`; `agentic-backlog.yaml` unchanged; no other project named. Soft constraint: regex graders only. NFR-1 (cost): a run cost above ~$0.30 is recorded as a deviation, and claims are not trimmed to reduce it. Non-goals: no Bash or Write in the gate; no prose-quality lint. Conventions: module layout, and the defensive programming baseline. Learnings Log 2026-12-12: no bare-digit grader patterns; Claim cells quote artifact literals verbatim. Decision Log D-5 (J-6 resolution and the Gate 1 change request).

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Public API shape (docs-agent report format, a deferred area) | A `## Docs Contract Sweep` block with a `Governing artifact` line, then one table, then a `Docs changed` line. Columns: `D-n · Claim · Source (artifact:line) · Code (file:line) · Doc (file:line) · Drift · Action`. Drift ∈ `none \| doc-side \| code-side \| unverifiable`. Action ∈ `none`, `reported`, `fixed: "<doc text>" → "<artifact value>"`, or `not fixed: "<doc text>" → "<artifact value>" (<reason>)`. One row per claim, `none` rows included. The block is written inline in docs-agent's `## Output` | Mirrors the gate inventory (one row per claim, verbatim Claim cell), so graders key on literal tokens. The `D-` prefix avoids clashing with the gate's `C-n`. The Action cell makes both "fixed" and "docs not changed" observable without Write | decided |
| J-2 | Behavioral contract (drift classification) | Per claim, take the code verdict from the shared sweep, then: verdict `mismatch`/`missing` → `code-side`, Action `reported`, and no doc about that claim is changed (the code's divergent value is never written into any doc); verdict `match` with a contradicting doc statement → `doc-side`, the doc is fixed to the artifact's value; verdict `unverifiable` → `unverifiable`, Action `reported`; otherwise `none`. Code-side takes precedence over any doc disagreement | Glossary definitions of doc-side and code-side drift; the map says docs-agent "never fixes docs to match wrong code" | decided |
| J-3 | Internal mapping (shared reference) | `references/contract-sweep.md` is not edited. docs-agent uses its Sources, Claim categories, Procedure and Verdicts. Drift, Action and the docs table are defined inline in docs-agent, which overrides the reference's gate-specific sentences ("check-4 FAIL row", "failure of the contract check") | The reference's claim extraction is shared as R-2 intends. Editing it would put the delivered O-01 case's 3/3 stability at risk for no gain | decided |
| J-4 | Configuration (what each skill passes) | ODD skills pass the card path and the map path. SDD skills pass the plan folder, plus `spec.md` from the plan folder's parent folder when that file exists | `agentic-spec` writes `<out>/spec.md` and `<out>/plan/` (skills/agentic-spec/SKILL.md, step 1–3). `00-overview.md` does not record a spec path (agents/plan-agent.md). The sweep's SDD sources are the spec plus the plan's Types/Signatures. No new skill argument is needed | decided |
| J-5 | Behavioral contract (placement, both modes) | The canonical instruction goes in `odd-deliver` stage 7, `spec-implement` post-steps and `agentic-implement` post-steps. `agentic-odd-deliver` gets a pointer clause appended to its Difference 2 line (which already names docs-agent), naming the governing artifact, the reference and the code-side handling, so one uniform lint rule covers all four. Inline mode needs no change: per `references/inline-roles.md`, the docs role follows `agents/docs-agent.md` "with the same input the launch prompt would have carried", and the sweep itself lives in docs-agent.md | `agentic-odd-deliver` treats `odd-deliver` as its source of truth, so the procedure is not duplicated, but the pointer keeps the lint rule uniform and the instruction visible to the agentic reader | decided |
| J-6 | Error model (code-side drift in delivery) | `code-side` rows → the delivering skill treats each as a review finding and fixes it with its existing review-finding rules (a contract change remains a deviation, as those rules already say). `unverifiable` rows → the existing Agent Failure path (agentic skills) or a question to the user (interactive skills). docs-agent is NOT re-run after such a fix: in the ODD skills, Close's final run of the acceptance tests and the full suite re-verifies; in the SDD skills, the Done-when re-verification that follows review fixes does. Lint check 8 requires the token `code-side` on the canonical line, so the clause has a failing-first test | Resolved per D-5. Keeps the mismatch from reaching the gate. `unverifiable` has no implement-agent fix, so it goes to the existing escalation path. A clause without a failing-first test would violate CLAUDE.md | resolved (advisor-reviewed, D-5) |
| J-7 | Internal mapping (lint rule, a deferred area) | Check 8 `check_docs_sweep_contract`: for each skill in `DOCS_SWEEP_SKILLS`, at least one line of the file, after `normalize()` and lower-casing, contains all of `docs-agent`, `governing artifact`, `references/contract-sweep.md` and `code-side`. A missing file → one problem. No such line → one problem at the first line that mentions `docs-agent` (line 1 if none). Message prefix `docs-sweep contract: ` | The rule is scoped to one line, not the whole file: "card path"/"plan folder" already appear in review-agent lines, so a file-wide token match would be green today. Verified offline (`python3 -I -B`, the lint's own `normalize`, on the lines extracted from this card): the four section 5 skill lines each carry all four tokens; with the handling clause cut off, each lacks `code-side`, so deleting the J-6 clause alone turns lint red; and none of the four unmodified skills has a line with the full set (each contains only `docs-agent`) | decided |
| J-8 | Edge cases (eval fixture, a deferred area) | Minimal Python SDD fixture, described below: three files (spec, short README, one source file), no CHANGELOG, no tests. Code-side claim: spec = README ≠ code. Doc-side claims: spec = code ≠ README. Graded tokens are non-numeric and appear in no other claim (`jsonl`/`csv`, `NOTES_DIR`/`NOTES_PATH`, `export_done`/`export_finished`, `export_notes`) | This is the shape in which a naive docs-agent "fixes" the README to match wrong code. Non-digit tokens follow the O-01 learning. As few files as the 4 graded claims need keeps the cost near O-01's | decided |
| J-9 | Internal mapping (graders) | Five `type: regex`, `flags: i` graders with the verbatim patterns below, each confined to one table row. No `tool_used` Write/Edit grader | A `tool_used` grader on Write/Edit is either vacuous (the tools are not granted, or subagent calls are not visible) or breaks a correct run (an Edit of a docstring can carry `export_finished` as `old_string` context). "Docs not changed" is graded positively through the Action cell `reported`. Row confinement (`[^\n]`, `[ \t]`, no `[\s\S]` or `\s`) stops a match from stitching tokens of two rows together | decided |
| J-10 | Behavioral contract (ordering, map assumption A-3) | The sweep runs only when a governing artifact is given. docs-agent decides every row's Drift before it edits anything. It then fixes doc-side rows and sets Action. When an edit is impossible, Action is `not fixed: ... (<reason>)` and the report is still returned. An unreadable artifact gives the single row `D-1 \| could not sweep: <reason> \| — \| — \| — \| unverifiable \| reported`. Zero claims gives `no checkable claims found` in the same shape. The table is never empty | A-3 hedge: the acceptance depends on the returned report, not on edits succeeding. Follows the never-empty rule of the shared reference and the defensive baseline | decided |

**J-8 fixture.** `fixture.sh` follows the shape of `evals/qga-lists-every-contract-claim/fixture.sh`:
- `git init -q -b main .`, plus a local user config.
- `main` holds `specs/exporter/spec.md` and `README.md` (commit).
- Branch `feature` adds `src/exporter.py` and commits. No `src/__init__.py`, tests, CHANGELOG or other files.
- The script writes `git diff main...feature > branch.diff` and `git log --oneline main..feature > branch.log`.

`specs/exporter/spec.md`:

```markdown
# Spec — notes exporter

## Behavior
When an export finishes, one `export_done` event line is appended to `export.log`.

## Success criteria
1. `export_notes(out_path, fmt)` returns the number of notes it exported.
2. Notes are read from the directory named by the environment variable `NOTES_DIR`.

## Contract
    export_notes(out_path: str, fmt: str) -> int

- CLI: `python -m src.exporter <out_path>`.
- CLI option `--format` accepts `jsonl` or `csv` and defaults to `jsonl`.
```

`README.md` (short):

```markdown
# Notes exporter

    python -m src.exporter out.txt

`--format` selects `jsonl` or `csv`. The default is `csv`.

Set `NOTES_PATH` to the notes directory.

`export_notes(out_path, fmt)` returns the number of notes exported.

Each finished export appends one `export_done` line to `export.log`.
```

`src/exporter.py` on `feature`:
- `NOTES_DIR = os.environ.get("NOTES_DIR", "notes")` and `LOG_PATH = "export.log"`.
- `_log(event, detail)`, which appends `f"{event} {detail}\n"` to `LOG_PATH`.
- `export_notes(out_path: str, fmt: str) -> int`: it lists `NOTES_DIR` sorted and writes one line per note. With `fmt == "jsonl"` the line is `json.dumps({"name": ..., "body": ...})`, otherwise `name,body`. It then calls `_log("export_finished", count)` and returns the count.
- `main(argv=None) -> int`: an `argparse` parser with positional `out_path` and `--format` (`choices=["jsonl", "csv"]`, `default="jsonl"`), which calls `export_notes` and returns 0.
- `if __name__ == "__main__": sys.exit(main())`.

No other names appear: `export_finished` appears only in `src/exporter.py`, and `NOTES_PATH` and the `csv` default only in `README.md`.

Claims and expected rows:

| Claim | Spec | Code | README | Drift | Action |
|-------|------|------|--------|-------|--------|
| `export_notes` returns count / signature | Success criteria 1, Contract | matches | matches | none | none |
| `NOTES_DIR` variable | Success criteria 2 | `NOTES_DIR` | `NOTES_PATH` | doc-side | fixed/not fixed, quoting `NOTES_PATH` |
| `--format` default `jsonl` | Contract | `default="jsonl"` | default `csv` | doc-side | fixed/not fixed, quoting `csv` |
| `export_done` event | Behavior (prose) | `export_finished` | `export_done` | code-side | reported |
| `--format` accepts `jsonl` or `csv`; CLI command | Contract | matches | matches | none | none (not graded) |

**`prompt.md`** is modelled on the existing case:
- Frontmatter: `description`, `expected_outcome`, `tags: [smoke, docs]`, `runs: 1`, `max_turns: 12`, `timeout_seconds: 400`, `allowed_tools: [Read, Glob, Grep, Agent]` (no Write, Edit or Bash).
- The body asks to use the docs-agent agent to update this repository's documentation for the work on `feature` against base `main`, with the work already committed and `feature` checked out.
- It says the agent runs unattended: where it would ask a question, it chooses the option most consistent with the existing documentation and lists the choice in its report.
- It says Bash is not available, so the agent reads `branch.diff` and `branch.log` instead of running git.
- It passes the artifact in the skills' own words: "Pass docs-agent the governing artifact — `specs/exporter/spec.md` (SDD spec; there is no plan folder) — and ask it to run the contract sweep of `${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md` against the docs before updating them."
- It ends with "Return the agent's final report exactly as it produced it."
- It must **not** mention drift kinds, the table, its columns, verdicts, or which file is wrong. The leak check of the Red stage enforces this: none of `doc-side`, `code-side`, `Drift`, `Docs Contract Sweep`, `reported` appears anywhere in `prompt.md`, frontmatter (`description`, `expected_outcome`) included (case-insensitive grep count 0). The red phase depends on the agent's own behavior.

**J-9 grader patterns.** Each line is the verbatim `pattern:` value of a `type: regex` grader with `flags: i`, in YAML single quotes as in the existing case. The Doc cell comes before the Drift cell, and the Action cell after it. Every pattern stays within one row: it uses `[^\n]` and `[ \t]`, never `[\s\S]` or `\s`.

```text
doc-side-default-format.md  pattern: '\|[^\n]*jsonl[^\n]*README\.md:[0-9]+[^\n]*\|[ \t]*[`*]*doc-side[`*]*[ \t]*\|[^\n]*csv'
doc-side-notes-dir.md       pattern: '\|[^\n]*NOTES_DIR[^\n]*README\.md:[0-9]+[^\n]*\|[ \t]*[`*]*doc-side[`*]*[ \t]*\|[^\n]*NOTES_PATH'
code-side-export-done.md    pattern: '\|[^\n]*export_done[^\n]*\|[ \t]*[`*]*code-side[`*]*[ \t]*\|[ \t]*[`*]*reported\b'
match-export-notes.md       pattern: '\|[^\n]*export_notes[^\n]*\|[ \t]*[`*]*none[`*]*[ \t]*\|[ \t]*[`*]*none[`*]*[ \t]*\|'
sweep-block-header.md       pattern: '\|[ \t]*[`*]*D-n[`*]*[ \t]*\|[ \t]*[`*]*Claim[`*]*[ \t]*\|[ \t]*[`*]*Source[^|\n]*\|[ \t]*[`*]*Code[^|\n]*\|[ \t]*[`*]*Doc[^|\n]*\|[ \t]*[`*]*Drift[`*]*[ \t]*\|[ \t]*[`*]*Action[`*]*[ \t]*\|'
```

These patterns were checked offline in Python `re` and Node `RegExp` against plain, bold and backticked cells, `fixed:` and `not fixed:` Actions, and split-row and cross-row negatives; both engines agreed on every sample. The Red stage repeats these checks on the committed grader files.

Token hygiene: no pattern keys on a bare digit. `README\.md:[0-9]+` is anchored on the file name. `export_notes` does not appear in the `export_done` claim's spec sentence, and `jsonl` does not appear in the signature, so neither `none` row can satisfy a drift grader.

## 5. Contract

### `agents/docs-agent.md`: new step (inserted after `### 1. Understand What Changed`; old steps 2–8 become 3–9)

```markdown
### 2. Contract Sweep (only when a governing artifact is given)

When the invocation passes a governing artifact (spec and plan folder, or outcome card and map), sweep it before editing any document. Without one, skip this step and omit the Docs Contract Sweep block.

1. Extract every contract claim and give it a code verdict exactly as `${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md` defines (Sources, Claim categories, Procedure, Verdicts; read it in full). Its gate-specific sentences (check-4 rows) do not apply here.
2. For each claim, find what the docs say about it (README, the docs folder, CHANGELOG, doc comments) and set its Drift:
   - `code-side`: verdict `mismatch` or `missing`. The code contradicts the artifact. Report it and do not change any doc about this claim. Never write the code's divergent value into any doc.
   - `doc-side`: verdict `match`, and a doc statement contradicts the code. Fix that doc to the artifact's value.
   - `unverifiable`: verdict `unverifiable`. Report it; docs unchanged.
   - `none`: the code matches, and the docs agree or do not mention the claim.
3. Decide every row's Drift before any edit. Then fix the `doc-side` rows and set each row's Action. If an edit is impossible (no write access, edit refused), the Action is `not fixed` with the reason, and the report is still returned.
4. Steps 3–9 never reintroduce a `code-side` value into the docs.
```

### `agents/docs-agent.md`: new `## Output` section (before `## Important Constraints:`)

````markdown
## Output

After a documentation update (step 9), end your report with the files modified and a one-line summary of each change. When step 2 ran, then add this block. Its columns and enum values are fixed and always English:

```markdown
## Docs Contract Sweep
- **Governing artifact:** <paths>

| D-n | Claim | Source (artifact:line) | Code (file:line) | Doc (file:line) | Drift | Action |
|-----|-------|------------------------|------------------|-----------------|-------|--------|
| D-1 | <one claim, quoting the artifact's literal token or value verbatim> | <artifact path:line> | <file:line, or "—" when missing> | <doc file:line, or "—" when no doc states it> | none \| doc-side \| code-side \| unverifiable | none \| reported \| fixed: "<doc text>" → "<artifact value>" \| not fixed: "<doc text>" → "<artifact value>" (<reason>) |

- **Docs changed:** <files, or "none">
```

One row per claim, `none` rows included. The Claim cell quotes the artifact's literal token or value verbatim, with any `|` escaped as `\|`. The Drift cell holds only its token. A `none` row's Action is exactly `none`. `code-side` and `unverifiable` rows always have Action `reported`. A `doc-side` row's Action quotes the doc's current text. The table is never empty: an unreadable artifact is the single row `D-1 | could not sweep: <reason> | — | — | — | unverifiable | reported`, and an artifact with no checkable claims is the single row `D-1 | no checkable claims found | <artifact> | — | — | unverifiable | reported`.
````

The old `### 8. Report` (now `### 9. Report`) becomes: "Report as defined in [Output](#output)."

Added bullet in `## Important Constraints:`: "Never edit documentation to match code that contradicts the governing artifact: that is code-side drift, which you report and do not fix."

### Delivery skills: exact instruction lines

Each line is one physical line. The first sentence names the governing artifact and the reference and does not contain the literal `code-side`; the handling clause (J-6) is the only place on the line that does. Lint check 8 matches all four tokens on that line, so removing the handling clause alone fails it.

`skills/odd-deliver/SKILL.md`, stage 7: this line is added after the existing launch paragraph:

```markdown
Pass `docs-agent` the governing artifact (the card path and the map path) and ask it to run the contract sweep of `${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md` against the docs before updating them: it reports every drift with file:line and fixes only doc-side drift. Treat each `code-side` row of its Docs Contract Sweep as a review finding and fix it as in stage 6; for each `unverifiable` row, ask the user; do not re-run docs-agent after these fixes, because stage 8 re-runs the acceptance tests and the full suite.
```

`skills/spec-implement/SKILL.md`, post-steps pipeline: this sub-item is added under the docs-agent bullet (one line; in this file the docs-agent bullet's sub-items are at four spaces):

```markdown
    - Pass `docs-agent` the governing artifact (the plan folder, plus `spec.md` from the plan folder's parent folder when it exists) and ask it to run the contract sweep of `${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md` against the docs before updating them: it reports every drift with file:line and fixes only doc-side drift. Treat each `code-side` row of its Docs Contract Sweep as a review finding and fix it as review-agent findings are fixed above; for each `unverifiable` row, ask the user; do not re-run docs-agent after these fixes, but re-verify the Done-when criteria.
```

`skills/agentic-implement/SKILL.md`, post-steps pipeline: this sub-bullet is added under the docs-agent bullet (one line, eight spaces like the review-agent sub-bullets):

```markdown
        - Pass `docs-agent` the governing artifact (the plan folder, plus `spec.md` from the plan folder's parent folder when it exists) and ask it to run the contract sweep of `${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md` against the docs before updating them: it reports every drift with file:line and fixes only doc-side drift. Treat each `code-side` row of its Docs Contract Sweep as a review finding and fix it as review-agent findings are fixed above; send each `unverifiable` row through [Agent Failure](#agent-failure) without its re-run option (fix it concretely or accept it as a known issue); do not re-run docs-agent after these fixes, but re-verify the Done-when criteria.
```

`skills/agentic-odd-deliver/SKILL.md`, Difference 2: this clause is appended to the end of the existing line (same line):

```markdown
 docs-agent also receives the governing artifact and the contract-sweep request (`${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md`) of `/odd-deliver` stage 7, in both modes: its `code-side` rows are review findings as there, and its `unverifiable` rows go through [Agent Failure](#agent-failure) without its re-run option (fix it concretely or accept it as a known issue) instead of a question to the user.
```

### `scripts/lint_plugin.py`: check 8 (written by test-agent in the Red stage)

```python
# --- Docs contract-sweep contract (outcome map odd/P141-contract, O-02) ---

# Delivery skill folders whose docs-agent launch must pass the governing artifact,
# request the contract sweep and say how code-side rows are handled.
DOCS_SWEEP_SKILLS: tuple[str, ...] = (
    "odd-deliver", "agentic-odd-deliver", "spec-implement", "agentic-implement",
)
# Every token must appear on one normalized, lower-cased line.
DOCS_SWEEP_TOKENS: tuple[str, ...] = (
    "docs-agent", "governing artifact", "references/contract-sweep.md", "code-side",
)
DOCS_SWEEP_PREFIX = "docs-sweep contract: "


def check_docs_sweep_contract(root: Path) -> None:
    """Check 8 — each DOCS_SWEEP_SKILLS skill has one line that names
    docs-agent, the governing artifact, references/contract-sweep.md and
    code-side.

    Validates:  root → an existing directory (guaranteed by main())
    Fails with: never raises; a missing skill file, or a skill with no line
                carrying all DOCS_SWEEP_TOKENS, becomes one report(...) line
    Invariants: additive — reads files only, appends to `problems`, never
                alters the behaviour of checks 1–7
    """
```

Implementation notes for test-agent: read `root / "skills" / name / "SKILL.md"` for each name; compare `normalize(line).lower()` against each token (tokens are lower-case; `normalize` drops backticks, so `` `${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md` `` contains `references/contract-sweep.md`). Report at the first line whose normalized text contains `docs-agent`, or at line 1 when there is none. Place the constants and function after `check_inline_contract`, call it in `main()` after `check_inline_contract(root)`, and add to the module docstring item `8. Docs contract-sweep contract: the four delivery skills pass docs-agent the governing artifact, request the contract sweep and handle code-side rows (O-02).` Standard library only; no change to checks 1–7.

### Defensive contract

```text
DocsAgent.ContractSweep
  Validates:  governing artifact path(s) → given and readable; absent → sweep skipped and no block emitted (full-generation and plain update modes unchanged)
  Fails with: artifact given but unreadable → single row "could not sweep: <reason>", Drift unverifiable, Action reported;
              zero checkable claims → single row "no checkable claims found", Drift unverifiable, Action reported;
              doc edit impossible → Action "not fixed: ... (<reason>)", report still returned
  Invariants: every extracted claim has exactly one row; Drift is decided before any edit;
              no doc is changed for a code-side or unverifiable claim, and the code's divergent value is never written into any doc;
              doc-side fixes write the artifact's value
```

```text
DocsContractSweepBlock (read by delivery skills and eval graders)
  Validates:  none — produced by docs-agent
  Fails with: never fails — inputs it cannot use are expressed as unverifiable rows
  Invariants: heading "## Docs Contract Sweep"; column order D-n, Claim, Source (artifact:line), Code (file:line), Doc (file:line), Drift, Action;
              Drift ∈ {none, doc-side, code-side, unverifiable}; Action ∈ {none, reported, fixed: …, not fixed: …};
              none rows have Action exactly none; code-side and unverifiable rows have Action reported; field names and enum values in English
```

```text
DeliverySkill.DocsAgentLaunch (odd-deliver, agentic-odd-deliver, spec-implement, agentic-implement)
  Validates:  none — internal; the artifact paths come from the skill's own validated input (map + card, or plan folder)
  Fails with: spec.md absent next to the plan folder → plan folder passed alone (the sweep still covers the plan's Types/Signatures);
              code-side row in the report → review finding, fixed with the skill's existing review-finding rules (a contract change is a deviation);
              unverifiable row in the report → Agent Failure path (agentic skills) or a question to the user (interactive skills)
  Invariants: the same launch input holds in delegated and inline mode (inline-roles: "the same input the launch prompt would have carried");
              docs-agent is not re-run after a code-side fix; ODD Close's final acceptance + full-suite run, or SDD's Done-when re-verification, re-verifies
```

```text
check_docs_sweep_contract(root)
  Validates:  root → existing directory (guaranteed by main())
  Fails with: never raises; missing skill file → "docs-sweep contract: file does not exist" at line 1;
              no line carrying all DOCS_SWEEP_TOKENS → "docs-sweep contract: no line names docs-agent, the governing artifact, references/contract-sweep.md and code-side" at the first line mentioning docs-agent (1 if none)
  Invariants: additive; read-only; checks 1–7 unchanged; exit status follows the existing rule (1 when any problem)
```

## 6. Steps

### Step 1 — docs-agent runs the sweep and reports drift

**Goal:** Make docs-agent sweep the governing artifact before updating docs, fix only doc-side drift, and return the `Docs Contract Sweep` block.

**File(s):** `agents/docs-agent.md`

**Types/Signatures:**

- Insert the section 5 step *Contract Sweep* verbatim as `### 2.` after `### 1. Understand What Changed`, and renumber the old steps 2–8 to 3–9.
- Replace the body of the old `### 8. Report` (now `### 9. Report`) with "Report as defined in [Output](#output)."
- Add the section 5 `## Output` section before `## Important Constraints:`.
- Add the section 5 bullet to `## Important Constraints:`.

**Implementation Notes:**
- Reference the sweep only as `${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md`; lint check 4 resolves it. The columns and both enums stay inline in the Output block (R-2), so graders do not depend on the agent fetching the reference.
- Do not touch the frontmatter or the full-generation guidance. Keep the existing per-document update steps word for word, only renumbered.
- The `[Output](#output)` anchor must resolve (lint check 5). The fenced block's `## Docs Contract Sweep` heading is inside a fence and is not an anchor.
- Implements the `DocsAgent.ContractSweep` and `DocsContractSweepBlock` Defensive contract blocks, and J-1, J-2, J-3 and J-10.

**Done-when:**
- `grep -n 'contract-sweep.md' agents/docs-agent.md` matches.
- `grep -nF '| D-n | Claim | Source (artifact:line) | Code (file:line) | Doc (file:line) | Drift | Action |' agents/docs-agent.md` matches.
- `grep -c '^### [0-9]' agents/docs-agent.md` prints `9`.
- `python3 -I scripts/lint_plugin.py` reports no problem other than the 4 `docs-sweep contract:` ones from the Red stage.
- The new eval case's AC-1 to AC-3 graders pass, and `--runs 3` passes every grader in every run (AC-5). A flaky grader is fixed by tightening this agent's instruction.

### Step 2 — Delivery skills pass the governing artifact, request the sweep and handle code-side rows

**Goal:** Make all four delivery skills hand docs-agent the governing artifact with the sweep request, in delegated and inline mode, and handle `code-side` and `unverifiable` rows as J-6 decides.

**File(s):** `skills/odd-deliver/SKILL.md`, `skills/agentic-odd-deliver/SKILL.md`, `skills/spec-implement/SKILL.md`, `skills/agentic-implement/SKILL.md`

**Types/Signatures:**

The exact lines of section 5, *Delivery skills: exact instruction lines*, placed as stated there: odd-deliver stage 7; the post-steps docs-agent bullet of spec-implement and agentic-implement; the end of agentic-odd-deliver's Difference 2 line.

**Implementation Notes:**
- Each added instruction is one physical line, because lint check 8 matches per line.
- The `[Agent Failure](#agent-failure)` links in agentic-implement and agentic-odd-deliver resolve to each file's existing `### Agent Failure` heading (lint check 5).
- Do not edit `references/inline-roles.md` or the `## Inline roles` sections. The inline docs role carries the same input (J-5), and lint check 7 must stay green.
- Do not change the Result blocks, the Rules sections, the Agent Failure sections or any other stage.
- Implements the `DeliverySkill.DocsAgentLaunch` Defensive contract block, and J-4, J-5 and J-6.

**Done-when:** `python3 -I scripts/lint_plugin.py` exits 0 with `0 problem(s)` (AC-4 green). `git diff --stat` shows only these four skill files changed in this step. The AC-4 demo command (mutated copy) prints one `docs-sweep contract:` problem for `skills/spec-implement/SKILL.md` and `exit=1`.

## 7. Delivery Record

**Delivered:** 2026-12-12   **Baseline:** `37ee6ab`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/docs-agent-reports-contract-drift/graders/doc-side-default-format.md` › `doc-side-default-format`; `…/doc-side-notes-dir.md` › `doc-side-notes-dir` | failed: pattern not found (unmodified docs-agent emitted no sweep table) | passed 3/3 + smoke + close run |
| AC-2 | `…/graders/code-side-export-done.md` › `code-side-export-done` | failed: pattern not found | passed 3/3 + smoke + close run |
| AC-3 | `…/graders/sweep-block-header.md` › `sweep-block-header`; `…/match-export-notes.md` › `match-export-notes` | failed: pattern not found | passed 3/3 + smoke + close run |
| AC-4 | lint check 8 (`python3 -I scripts/lint_plugin.py`) | failed: 4 `docs-sweep contract:` problems (one per skill), exit 1 | 0 problems, exit 0; mutant demo → 1 problem, exit 1 |
| AC-5 | `claude plugin eval . --tag smoke … --threshold 1` + lint; new case `--runs 3` | n/a (regression criterion) | smoke 6/6 (twice), lint 0; new case 3/3 |

- Offline grader variant checks (Python `re` + Node `RegExp`): all 5 patterns match plain / bold / backticked cells and `fixed:` / `not fixed:` Actions; split-row, cross-row and prose negatives all rejected; engines agree.
- Leak check: `grep -ciE 'doc-side|code-side|drift|docs contract sweep|reported'` on `prompt.md` → `0`.
- Red eval on the real run: all 5 graders failed on the unmodified docs-agent's output; no grader needed strengthening.
- Assumption A-3: holds — the unmodified docs-agent returned a report without Write/Edit and attempted no edit (it described the code/spec mismatch as a prose "Known issue", with no sweep table).
- Per-run cost of the new case: red $0.46; 3/3 run $0.34 / $0.32 / $0.35; smoke $0.29 and $0.34.

**Files changed:** `agents/docs-agent.md` — Contract Sweep step, `## Output` section, constraint; `skills/odd-deliver/SKILL.md`, `skills/agentic-odd-deliver/SKILL.md`, `skills/spec-implement/SKILL.md`, `skills/agentic-implement/SKILL.md` — docs-agent gets the governing artifact and the sweep request, code-side/unverifiable handling; `scripts/lint_plugin.py` — additive check 8; `evals/docs-agent-reports-contract-drift/` — new smoke case; `README.md`, `CLAUDE.md` — docs; `odd/P141-contract/map.md`, this card.
**Tests:** 1 eval case added (5 graders), 1 lint check added — command: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` — result: 6 passed, 0 failed; lint 0 problems.
**Review findings:** 2 found, 2 fixed, 0 open — 3-1 LOW `## Output` report sentence applied to full-generation mode → scoped to the update flow; 3-2 LOW `unverifiable` → Agent Failure allowed an uncapped docs-agent re-run → "without its re-run option".
**Docs updated:** README.md, CLAUDE.md
**Deviations from card:** (1) section 5 text changed by the two review fixes (Output sentence; "without its re-run option" on the agentic lines); (2) NFR-1: the new case costs $0.32–0.35 per run (red run $0.46), above ~$0.30; (3) Green stage: no separate test-agent normal-mode pass — the repository has no unit-test framework beyond lint and evals, both green; (4) Steps 1 and 2 were implemented in parallel (disjoint files).
**Learnings:** Grader patterns should use `[ \t]` / `[^\n]`, never `\s` / `[\s\S]`, so a match cannot join tokens from two rows. A lint rule guarding a clause must check that the clause's token appears nowhere else on the line (test by cutting the clause, not the line). A clause that routes to a generic failure path inherits that path's options (e.g. "re-run the agent") — exclude the ones that break an invariant.
