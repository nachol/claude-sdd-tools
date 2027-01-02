# Implementation Plan — Test Map (SDD traceability)

Governing spec: `specs/sdd-traceability/spec.md`. "§" cites that file.

## Execution Order

```text
1.1 eval case, red run -> 1.2 checker -> 1.3 lint contract (lint red) -> 1.4 texts (lint and case green)
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` | Sequential | The four steps below |

## Dependencies Graph

```text
1.1 <- 1.4 (the red run needs the unchanged agents/plan-agent.md)
1.2 <- 1.4 (the texts name the tests command)
1.3 <- 1.4 (the texts carry the phrases that the check pins)
```

## Conventions

- Lint: `python3 -I scripts/lint_plugin.py`. One eval case: `commands.affected_cases.command` of `agentic-backlog.yaml`, with the case name. Never run the whole smoke suite.
- All content in English. No home-directory path in any file.
- MUST NOT change: `skills/agentic-backlog/SKILL.md`, `agents/quality-gate-agent.md`, anything under `references/`, `agentic-backlog.yaml` (a change there selects the full suite), the "What's new" sections of `README.md`.
- No new file under `scripts/`. Both scripts stay parseable as Python 3.8; the checker imports only modules in `PC_IMPORTS`.
- The README and `CLAUDE.md` edits are implementation work: the spec asks for them (§8.3).
- No commit.

---

## Step 1.1 — Eval case and its red run

**Goal:** A smoke case shows that `plan-agent` does not write the Test Map today.

**File(s):** `evals/plan-agent-test-map/` (`prompt.md`, `case.yaml`, `fixture.sh`, `covers.txt`, `graders/*.md`), `specs/sdd-traceability/red-green.md`

**Types/Signatures:**

| Grader (regex, positive) | Matches |
|--------------------------|---------|
| `heading` | the section heading of §3.2 as a whole line |
| `header-line` | the header line of §3.2, free spacing inside cells |
| `evidence-line` | the `Not evidence` line of §3.2 |
| `failure-row` | a row of kind `failure` whose last cell has the `path › name` form of D-3 |
| `inspection-row` | a row of kind `criterion` with method `Inspection` whose last cell is `-` |

**Implementation Notes:**
- Model: `evals/plan-agent-text-file-rules/`. Same frontmatter keys, tags and tools; same fixture guard and run-time copies. `covers.txt` as in §8.5.
- The fixture's `spec.md` is tiny: one small module, a success-criteria table with a Verification Method column (one `Test`, one `Inspection`), and one declared failure mode with its error name.
- The prompt asks for the whole `00-overview.md` as the reply, not in a code fence, with no file written and no agent launched. Neither the prompt nor the fixture names the table, its columns or its kinds.
- Run the case before any other file changes. Record in `red-green.md`: command, score, and the result of each grader.

**Done-when:** the lint exits 0; `red-green.md` has the red run, in which the case fails and at least `heading` and `header-line` fail; `git diff --quiet -- agents/plan-agent.md` exits 0.

---

## Step 1.2 — Checker: format findings and the `tests` command

**Goal:** The plan checker reports a malformed Test Map and a named test that does not exist.

**File(s):** `scripts/agentic_plan_limits.py`, `scripts/lint_plugin.py` (`PC_CASES` only)

**Types/Signatures:**

```text
_scan(text: str) -> Tuple[List[Tuple[int, str]], List[Tuple[int, str]]]
    (limit findings, lines outside fences as (number, line)); today's _findings loop, extended
  Validates:  none — internal, text decoded by the caller
  Fails with: never raises
  Invariants: pure; limit findings unchanged

_map_scan(prose: List[Tuple[int, str]]) -> Tuple[bool, List[Tuple[int, str]], List[Tuple[int, str, str]]]
    (section present, format findings, named tests as (line, path, name))
  Validates:  none — internal, lines come from _scan
  Fails with: never raises
  Invariants: pure

_tests(path: str) -> int                      CLI: tests <overview>
  Validates:  overview -> readable UTF-8; each named path -> resolves inside the working directory
  Fails with: finding -> EXIT_FINDINGS; a named test file that cannot be opened is
              "test file not found"; overview that cannot be read -> "io error", EXIT_IO
  Invariants: read-only; never opens a file outside the working directory; reads no git state

_check(paths: List[str]) -> int               CLI: check <file>...
  Validates:  as today
  Fails with: as today, plus EXIT_FINDINGS for a format finding
  Invariants: read-only; findings of a file stay in line order

main(argv: Optional[List[str]] = None) -> int
  Validates:  as today, plus "tests" with exactly one file
  Fails with: anything else -> usage on stderr, EXIT_USAGE
  Invariants: changes no checked file
```

| Finding | Message | Line |
|---------|---------|------|
| no evidence line | `Test Map has no "Not evidence" line` | heading |
| no header | `Test Map has no header line` | heading |
| no rows | `Test Map has no rows` | header |
| cell count | `Test Map row has <n> cells (expected 5)` | row |
| kind | `Test Map row has unknown kind "<kind>"` | row |
| no test named | `Test Map row names no test` | row |
| path outside | `test path is outside the working directory: <path>` | row |
| no file | `test file not found: <path>` | row |
| no name | `test not found: <path> › <name>` | row |

New cases, in `CASES` and in `PC_CASES`: `map-check-accepts`, `map-no-evidence-line`, `map-header`, `map-no-rows`, `map-cells`, `map-kind`, `map-no-test`, `tests-existing`, `tests-inspection`, `tests-no-file`, `tests-no-name`, `tests-outside`, `tests-no-map`, `tests-format`. `usage-error` also covers `tests` with no file and with two.

**Implementation Notes:**
- Section: from the level-2 heading `Test Map` to the next heading of level 1 or 2. A heading or table inside a fence does not count (the spec shows the section in one). Every such section in a file is checked.
- The evidence line and the header cells are compared with §3.2 after trimming. The delimiter row after the header is not a row.
- Cells split at a `|` that is not escaped; `\|` in a cell is a literal `|`.
- A row gives at most one format finding, in the order cells, kind, no test. Only a row without a format finding has its tests looked up.
- Which rows need a test: §3.2, whole words, any case. A `failure` row always does.
- A cell may name several tests; each is looked up. A test exists as defined in §3.3: escape the name, and use "no word character beside it", not `\b`, because a name may start or end with punctuation.
- Resolve symbolic links before the inside check. A path that the system rejects is `test file not found`. Undecodable bytes in a test file are replaced, not an error.
- `tests` prints no limit finding. Without the section it prints the line of §3.3 and exits 0.
- The `tests-*` cases change the working directory to their temporary one and restore it in `finally`. `tests-no-name` includes a name that exists only as part of a longer word; `map-no-test` includes a `failure` row with method `Inspection` and `-`, and a row with an unknown method.
- Update the module docstring, `USAGE` and the exit-code text.

**Done-when:** `python3 -I -B scripts/agentic_plan_limits.py self-test` exits 0 with an `ok` line for every case above; `check` and `tests` on `specs/sdd-traceability/spec.md` report no Test Map finding, and `tests` prints `no test map`; the lint exits 0.

---

## Step 1.3 — Lint check `check_test_map_contract`

**Goal:** The lint fails when a shipped file loses a rule of §4.1 or brings back a retired sentence.

**File(s):** `scripts/lint_plugin.py`, `CLAUDE.md`

**Types/Signatures:**

```text
TM_PREFIX: str = "test-map contract: "
TM_PINS: Tuple[Tuple[str, str, str], ...]     (file, label, phrase) that must be present
TM_BANNED: Tuple[Tuple[str, str], ...]        (file, phrase) that must be absent

_tm_findings(texts: Dict[str, str]) -> List[Tuple[str, str]]
_selftest_test_map() -> List[str]
  Validates:  none — internal, texts read by check_test_map_contract (missing file -> "")
  Fails with: never raises; a missed mutant -> "self-test: <label> not detected"
  Invariants: pure, in memory

check_test_map_contract(root: Path) -> None
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; each violation, an unreadable file included -> one report line with TM_PREFIX
  Invariants: read-only on root
```

One pin for each label and file:

| File | Labels |
|------|--------|
| `agents/plan-agent.md` | evidence line; header line; row coverage; method copied; method default; failure always tested; test named; no test code; map findings fixed; section left out; claim id; literal test reference |
| `agents/test-agent.md` | rows first; target with rows; target without rows; existing test kept; no duplicate test; dash row |
| `skills/agentic-implement/SKILL.md` | rows passed; only with a section; tests command; when it runs; undone rows ignored; one pass; only the Test cell; known issue; not-checked line |
| `skills/spec-implement/SKILL.md` | the same nine |
| `README.md` | test-agent target; plan-agent Test Map; `tests` command |

`TM_BANNED` is the list of negative pins in §8.4.

**Implementation Notes:**
- Choose each phrase here; Step 1.4 writes the sentence around it. Keep phrases short and one per rule.
- Pattern: `_rl_findings` and `_selftest_review_level`, text part only. Mutants: every pin removed, every banned phrase added to its file. The self-test uses in-memory fixtures, so it passes while the real files are still red.
- An empty `agents/quality-gate-agent.md` must not pass its negative pin silently: a file with no text is a finding.
- Call it in `main()` after `check_review_level_contract`, and add it to the check list in the module docstring.
- `CLAUDE.md`, lint bullet. `Text rules:` names the check; the files that carry the pins; the negative pins; that it is self-tested. In the plan-contracts entry, nothing changes.

**Done-when:** the lint exits 1, every problem line has `TM_PREFIX`, no line says `not detected`, and no line names `agents/quality-gate-agent.md`; the output is recorded in `red-green.md`.

---

## Step 1.4 — Agent, skill and README texts

**Goal:** `plan-agent` writes the Test Map, `test-agent` works from its rows, and both implement skills check it.

**File(s):** `agents/plan-agent.md`, `agents/test-agent.md`, `skills/agentic-implement/SKILL.md`, `skills/spec-implement/SKILL.md`, `README.md`, `specs/sdd-traceability/red-green.md`

**Types/Signatures:**

```text
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_plan_limits.py" tests <plan folder>/00-overview.md
  Validates:  run from the repository root, only when the overview has the section
  Fails with: exit 3 with any other finding -> one test-agent launch, one re-run; any other non-zero exit, or no start -> the not-checked line of §4.1
  Invariants: changes nothing
```

`Pinned by:` `check_test_map_contract` — the labels of Step 1.3, one for each file.

**Implementation Notes:**

`Text rules:` for `agents/plan-agent.md`:
- The overview structure shows the section of §3.2, for simple and complex plans, and the rules of §4.1 flow 1 and §3.2 (which rows need a test, `-` otherwise).
- With no success criterion and no declared failure mode, the section is left out.
- The "No test specifications" item is replaced: the plan names tests only in this table and holds no test code; "No test phase" stays.
- Limit check: a Test Map finding is fixed the same way as a limit finding. The `PC_PINS` phrases stay word for word.

`Text rules:` for `agents/test-agent.md`:
- §4.1 flow 3, in the coverage requirements, which also covers launches without rows. Both mentions of the old target go: the requirement and the integration trigger.
- Acceptance-first mode and Scoped verification mode keep their rules.

`Text rules:` for both implement skills:
- Test step: the launch carries the step's rows when the overview has the section. The sentence that the plan specifies no tests goes.
- §4.1 flow 4, once, in Completion, before its first item. EC-1 is stated.
- `agentic-implement`: the command runs before the last scoped verification; the launch is in Scoped verification mode with the baseline; a remaining finding and the not-checked line go to `Known issues`. No Result field is added and no scoped-verification or review-by-risk text changes.
- `/implement`: the command runs before the Delivery Checklist; both go to the final summary.

`Text rules:` for `README.md` (never "What's new"):
- `test-agent`: the new target. `plan-agent`: the Test Map replaces the "Never includes test specifications" item. Checker: what `tests` does and its exit codes, and the file-tree comment.
- Lint description: the new contract.

Evidence, after all texts are final: run `plan-agent-test-map` and `qga-catches-weakened-test` once each and record them in `red-green.md`, with the check that no file in a `qga-*` `covers.txt` is in the diff. If a later fix changes a file that a case's fixture reads, run that case again.

**Done-when:** the lint exits 0; both case runs pass and are recorded; `git diff --name-only` lists no file that the Conventions forbid.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
- [ ] `red-green.md` holds the red and green runs of the case, the qga run and the diff check of SC-2
