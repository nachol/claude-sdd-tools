# Phase 1 — Red: lint check 9 and the eval case (Sequential)

This phase writes the acceptance tests of the change and observes each of them **failing on the unmodified tree**. The tests are lint check 9 with its inline self-tests, and one smoke eval case. In this phase `scripts/agentic_events.py` and `references/event-log.md` MUST NOT be created, and no file under `skills/` may change.

The lint exits 1 at the end of this phase **by design**. Each step passes when the lint prints exactly the 3 `event-log contract:` problems of Step 1.1 and nothing else. Never "fix" that by creating the helper or the reference, or by editing a skill or the check. Every observation is appended to `specs/structured-event-log/red-green.md`.

Steps 1.1 and 1.2 do not depend on each other.

---

## Step 1.1 — Add check 9 (`check_event_log_contract`) with its inline self-tests and observe it failing

**Goal:** The lint enforces the event-log contract (SC-1 a–c), runs the helper self-tests (SC-3) and its own logic self-tests on every invocation, and reports exactly 3 problems on the unmodified repository.

**File(s):** `scripts/lint_plugin.py` (modify, additive), `specs/structured-event-log/red-green.md` (create)

**Types/Signatures:**

```python
# New imports, added to the existing import block (no existing import changes):
import subprocess
import tempfile
from typing import Dict, List, Optional, Set, Tuple

# --- Event-log contract (spec: specs/structured-event-log/spec.md) ---

EVENT_PREFIX = "event-log contract: "
EVENT_HELPER = "scripts/agentic_events.py"
EVENT_REF = "references/event-log.md"
EVENT_SKILL = "skills/agentic-backlog/SKILL.md"
EVENT_SECTION = "## Event log"
EVENT_TABLE_HEADER = "| type | from | to | status_carrying |"      # normalized form
EVENT_VOCAB_PREFIX: Dict[str, str] = {                               # normalized forms
    "statuses": "- Statuses:",
    "stages": "- Stages:",
}
# Marker on RAW text (normalize() strips backticks). '<' and '>' are excluded,
# so the placeholder `event: <type>` is never a marker.
EVENT_MARKER = re.compile(r"`event: ([^`<>\n]+)`")
EVENT_STATUS_ANCHOR = "Loop-managed fields per item:"                # raw line anchor
EVENT_STATUS_LIST = re.compile(r"status \(([^)]*)\)")                # on the normalized anchor line
EVENT_STAGE_LINE = re.compile(r'"stage":\s*"([^"]+)"')               # on raw lines (inside a fence)
EVENT_ROW_LITERAL = re.compile(r"`([a-z][a-z-]*)`")                  # fullmatch on one cell token
EVENT_KEYS: Tuple[str, ...] = ("ts", "item", "type", "from", "to", "ref", "summary", "tick")
EVENT_TS = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", re.ASCII)   # fullmatch
EVENT_HELPER_TIMEOUT_S = 30

# A finding before it is reported: (file key, 1-based line, message without EVENT_PREFIX).
# File key: "skill" | "reference" | "helper" | "lint".
Finding = Tuple[str, int, str]
# Value sets use None for JSON null.
ValueSet = Set[Optional[str]]
# Schema (helper side or reference side), comparable:
#   {"types": {type: {"from": ValueSet, "to": ValueSet, "status_carrying": bool}},
#    "statuses": [str, ...], "stages": [str, ...]}
Schema = Dict[str, object]


def _fmt_values(values: ValueSet) -> str:
    """Render a value set deterministically: strings sorted, then 'null' last,
    as '[a, b, null]'.

    Validates:  none — internal, inputs built by this module
    Fails with: never fails
    Invariants: pure
    """


def _parse_event_reference(text: str) -> Tuple[Optional[Schema], Dict[str, int], List[Finding]]:
    """Parse references/event-log.md: the two vocabulary lines and the type table
    (cell grammar of spec §3.2). Returns (schema or None, line map, findings).
    Line map keys: "table", "statuses", "stages", and one key per type (its row line).
    Schema is None when the table or a vocabulary line is missing.

    Validates:  none — internal, input is file text read by the caller
    Fails with: never raises; every defect becomes a Finding with key "reference"
    Invariants: pure
    """


def _skill_vocab(text: str) -> Tuple[Optional[List[str]], int, Optional[List[str]], int]:
    """Return (statuses, line, stages, line) read from the agentic-backlog skill:
    statuses from the first line containing EVENT_STATUS_ANCHOR (normalized, then
    EVENT_STATUS_LIST, split on '|'); stages from the first raw line matching
    EVENT_STAGE_LINE (split on '|'). A list is None (line 1) when not found.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; values stripped, order preserved
    """


def _schema_from_helper_json(data: object) -> Optional[Schema]:
    """Convert the helper's `schema` JSON ({"types": {t: {"from": [...], "to": [...],
    "status_carrying": bool}}, "statuses": [...], "stages": [...]}) into a Schema
    (lists → ValueSet). None when the shape differs (missing key, wrong type, a
    value that is neither a string nor null).

    Validates:  data → exactly the shape above; anything else → None
    Fails with: never raises
    Invariants: pure
    """


def _event_log_compare(skill_text: Optional[str], ref_text: Optional[str],
                       helper_schema: Optional[Schema]) -> List[Finding]:
    """Pure core of check 9; used by the real check and by the logic self-tests.
    None for a text or the schema means "absent" (the caller reports that) and
    skips every comparison that needs it.
      (c1) helper_schema vs reference: type sets, per-type from/to sets and
           status_carrying, statuses and stages lists (ordered).
      (c2) reference vs skill: statuses and stages lists (ordered).
      (a)  every EVENT_MARKER anywhere in skill_text names a known type.
      (b)  every known type has a marker inside the '## Event log' section.
    Known types = the reference's types when the reference parsed, else the
    helper's types, else none ((a) and (b) are skipped).

    Validates:  none — internal, inputs read or built by the caller
    Fails with: never raises; returns Findings
    Invariants: pure; deterministic order (reference, skill vocab, markers, coverage)
    """


def _run_helper(helper: Path, args: List[str], stdin: str, cwd: Path) -> Tuple[int, str, str]:
    """Run `sys.executable -I -B <helper> <args>` with `stdin` (UTF-8) in `cwd`,
    timeout EVENT_HELPER_TIMEOUT_S. Returns (exit code, stdout, stderr).
    A timeout returns (-1, "", "timeout").

    Validates:  none — internal, helper existence checked by the caller
    Fails with: never raises (OSError from Popen → (-1, "", str(error)))
    Invariants: never imports the helper; writes nothing outside `cwd`
    """


def _helper_schema(helper: Path, tmp: Path) -> Tuple[Optional[Schema], Optional[str]]:
    """Run `<helper> schema` and convert it. Returns (schema, None) on success,
    (None, reason) otherwise; reason is 'exit <n>: <first stderr line>',
    'invalid JSON' or 'unexpected shape'.

    Validates:  none — internal
    Fails with: never raises
    Invariants: writes nothing outside `tmp`
    """


def _selftest_compare(tmp: Path) -> List[str]:
    """Logic self-tests: for the synthetic baseline and each mutant of
    EVENT_SELFTEST_MUTANTS, write the skill and reference texts to
    `tmp/<id>/SKILL.md` and `tmp/<id>/event-log.md`, read them back, and run
    _event_log_compare on them with the (mutant) schema. Returns one failure
    text per failed self-test ('<id>: <detail>'); [] when all pass.

    Validates:  none — internal
    Fails with: never raises (an exception inside a case becomes a failure text)
    Invariants: writes only under `tmp` (a TemporaryDirectory owned by the caller)
    """


def _selftest_helper(helper: Path) -> List[str]:
    """Helper self-tests (SC-3, EC-1–EC-3): run the helper through subprocess in a
    tempfile.TemporaryDirectory() for every case of the table below. Returns one
    failure text per failed case ('<id>: <detail>'); [] when all pass.

    Validates:  none — internal, helper existence checked by the caller
    Fails with: never raises (an exception inside a case becomes a failure text)
    Invariants: every file it writes is under the temporary directory, which is
                removed on return; the working tree is unchanged
    """


def check_event_log_contract(root: Path) -> None:
    """Check 9 — event-log contract: helper `schema` = reference table and
    vocabularies = the agentic-backlog skill's status and stage lists; every
    `event: <type>` marker in the skill names a known type; every type has a
    marker in the skill's '## Event log' section; inline logic self-tests and
    helper self-tests pass.

    Validates:  root → an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one report(...) line
                prefixed EVENT_PREFIX
    Invariants: additive — reads files under root, writes only inside a
                TemporaryDirectory, never imports the helper, appends to
                `problems` only, never alters the behaviour of checks 1–8
    """
```

**Synthetic data for the logic self-tests** (constants in `lint_plugin.py`; a fake two-type schema — never a copy of the real schema):

```python
EVENT_SELFTEST_SKILL = (
    "Loop-managed fields per item: `status` (`ready | done`), `method` (`A | B`).\n"
    "```json\n"
    '  "stage": "build | ship",\n'
    "```\n"
    "## Event log\n"
    "- `event: alpha` — when an item changes status.\n"
    "- `event: beta` — when a stage ends.\n"
    "## Next\n"
    "Unrelated text.\n"
)
EVENT_SELFTEST_REF = (
    "- **Statuses:** `ready`, `done`\n"
    "- **Stages:** `build`, `ship`\n"
    "\n"
    "| type | from | to | status_carrying |\n"
    "|------|------|----|-----------------|\n"
    "| `alpha` | status, null | status | yes |\n"
    "| `beta` | stage | null | no |\n"
)
EVENT_SELFTEST_SCHEMA: Schema = {
    "types": {
        "alpha": {"from": {"ready", "done", None}, "to": {"ready", "done"}, "status_carrying": True},
        "beta": {"from": {"build", "ship"}, "to": {None}, "status_carrying": False},
    },
    "statuses": ["ready", "done"],
    "stages": ["build", "ship"],
}
# id -> (mutation description, expected substring of one finding message)
EVENT_SELFTEST_MUTANTS: Dict[str, Tuple[str, str]] = { ... }   # see the table below
```

| Self-test id | Input (baseline unless stated) | Expected |
|---|---|---|
| `L0-baseline` | skill, ref, schema as above | no finding |
| `La-unknown-marker` | skill + line `` See `event: gamma`. `` after `## Next` | a finding containing `names an unknown type` |
| `Lb-marker-outside-section` | skill with the `beta` line moved below `## Next` | a finding containing `type 'beta' has no 'event: beta' marker` |
| `Lc1-from-differs` | schema `alpha.from` = `{"ready"}` | a finding containing `'alpha' from differs` |
| `Lc2-extra-type` | schema + type `gamma` (`from {None}`, `to {"ready"}`, `True`) | a finding containing `only in helper [gamma]` |
| `Lc3-status-carrying` | schema `beta.status_carrying` = `True` | a finding containing `'beta' status_carrying differs` |
| `Lc4-skill-statuses` | skill status list `ready \| done \| split` | a finding containing `statuses differ: skill` |
| `Lc5-skill-stages` | skill stage line `"stage": "build"` | a finding containing `stages differ: skill` |
| `Lc6-helper-statuses` | schema `statuses` = `["ready"]` | a finding containing `statuses differ: helper` |
| `Ld-bad-token` | ref row `alpha` from cell `status, nul` | a finding containing `bad token 'nul'` |

Each mutant is built by a small inline transformation of the baseline (string replace / dict copy) inside `_selftest_compare`. As spec §8.1 requires, every mutant text (and the baseline) is materialised in the temporary directory and read back from there before `_event_log_compare` runs, on every lint invocation, red included. The helper inputs are materialised in the same way (below).

**Helper self-test cases** (`_selftest_helper`; all inside one `TemporaryDirectory()` `T`; `LOG = T/"events.jsonl"`; `TICK = "20261212T170455Z-1"`; "unchanged" means the file bytes are identical before and after):

| Id | Arguments after `append --file <file>` (unless stated) | stdin | Expected |
|----|------|------|------|
| `H1-valid` | `--item selftest-1 --type stage-start --from - --to spec --ref - --tick TICK`, file `LOG` (absent before) | ``spec started `x` "q" $HOME\n`` | exit 0; stdout empty; `LOG` holds exactly one line ending in `\n`; `json.loads` gives a dict whose `list(keys) == EVENT_KEYS`; `ts` fullmatches `EVENT_TS`; `item`, `type`, `to`, `tick` equal the inputs; `from` and `ref` are `None`; `summary` equals the stdin minus its one trailing newline (verbatim; EC-2) |
| `H2-second-valid` | `--item selftest-1 --type pr-open --from in-progress --to in-review --ref https://example.invalid/pr/1 --tick TICK`, file `LOG` | `pull request opened\n` | exit 0; `LOG` now has exactly 2 lines, both JSON objects with the 8 keys |
| `H3-both-null` | `--type transition --from - --to -` (other args as H1), file `LOG` | `x\n` | exit 3; stderr contains `rejected: both from and to are null`; `LOG` unchanged |
| `H4-unknown-type` | `--type bogus --from - --to spec` | `x\n` | exit 3 (not 2); `rejected: unknown type bogus`; unchanged |
| `H5-from` | `--type gate-pass --from spec --to -` | `x\n` | exit 3; `rejected: from spec not allowed for gate-pass`; unchanged |
| `H6-to` | `--type pr-open --from in-progress --to done` | `x\n` | exit 3; `rejected: to done not allowed for pr-open`; unchanged |
| `H7-empty` | as H1 | `\n` | exit 3; `rejected: empty summary`; unchanged |
| `H8-tab` | as H1 | `a\tb\n` | exit 3; `rejected: summary has a control character`; unchanged (EC-3) |
| `H8b-newline` | as H1 | `line one\nline two\n` | exit 3; `rejected: summary has a control character`; unchanged (EC-3) |
| `H9-long` | as H1 | `"x" * 201 + "\n"` | exit 3; `rejected: summary longer than 200`; unchanged |
| `H9b-max` | as H1, file `T/"max.jsonl"` | `"x" * 200 + "\n"` | exit 0; one line whose `summary` has length 200 |
| `H10-item` | `--item a/b` (rest as H1) | `x\n` | exit 3; `rejected: bad item a/b`; unchanged (do not use an id starting with `-`: argparse would read it as an option and exit 2) |
| `H11-tick` | `--tick 2026` (rest as H1) | `x\n` | exit 3; `rejected: bad tick 2026`; unchanged |
| `H12-missing-dir` | as H1, file `T/"missing"/"events.jsonl"` | `x\n` | exit 4; stderr starts with `io error: `; `T/"missing"` does not exist afterwards (EC-1) |
| `H13-repair` | as H1, file `T/"cut.jsonl"` pre-filled with the 12 bytes `{"ts": "2026` (no newline) | `after a cut\n` | exit 0; file content == `{"ts": "2026` + `\n` + one JSON line + `\n`; the last line parses with the 8 keys |
| `H14-usage` | H1 arguments without `--tick` | `x\n` | exit 2 (argparse) |
| `H15-schema` | `schema` (no `append`) | empty | exit 0; stdout parses as JSON with exactly the keys `stages`, `statuses`, `types` |

The type names and values above (`stage-start`, `spec`, `pr-open`, `gate-pass`, …) are real schema values from spec §3.2. If a later version renames a type, these self-tests fail with a clear message, and that is intended.

**Exact problem messages** (each reported with `report(path, line, EVENT_PREFIX + message, root)`; the path is `root / <file>` for the file key):

| # | Condition | File | Line | Message (after the prefix) |
|---|-----------|------|------|---------|
| E1 | skill file missing | `skills/agentic-backlog/SKILL.md` | 1 | `file does not exist` |
| E2 | reference missing | `references/event-log.md` | 1 | `references/event-log.md does not exist` |
| E3 | no line normalizing to `EVENT_TABLE_HEADER` outside fences | reference | 1 | `no '\| type \| from \| to \| status_carrying \|' table` (plain `\|` in the message) |
| E4a | a from/to token is not `status`, `stage`, `null` or a backticked status/stage literal | reference | row line | `row '<type>': bad token '<tok>' in <from\|to>` |
| E4b | status_carrying cell not `yes`/`no` | reference | row line | `row '<type>': status_carrying must be yes or no, got '<v>'` |
| E4c | a type row appears twice | reference | second row line | `row '<type>' appears twice` |
| E5 | a vocabulary line missing | reference | 1 | `no '- **Statuses:**' line` / `no '- **Stages:**' line` |
| E6 | helper missing | `scripts/agentic_events.py` | 1 | `scripts/agentic_events.py does not exist` |
| E7 | `schema` failed | helper | 1 | `'schema' failed: <reason>` (reason from `_helper_schema`) |
| E8 | type sets differ | reference | table line | `types differ: only in helper <list>; only in reference <list>` (lists rendered `[a, b]`, sorted; `[]` when empty) |
| E9 | per-type field differs | reference | row line | `'<type>' <from\|to\|status_carrying> differs: helper <v>, reference <v>` (sets via `_fmt_values`; booleans as `yes`/`no`) |
| E10 | helper vs reference vocabulary differs (ordered) | reference | vocabulary line | `statuses differ: helper [..], reference [..]` / `stages differ: ...` |
| E11 | skill list not found | skill | 1 | `status list not found on the 'Loop-managed fields per item:' line` / `stage list not found (no '"stage": "..."' line)` |
| E12 | skill vs reference vocabulary differs (ordered) | skill | list line | `statuses differ: skill [..], reference [..]` / `stages differ: ...` |
| E13 | marker names an unknown type (file-wide) | skill | marker line | `marker 'event: <t>' names an unknown type` |
| E14 | no line whose stripped value is `## Event log` outside fences | skill | 1 | `no '## Event log' section` |
| E15 | a known type has no marker inside the section | skill | section heading line | `type '<t>' has no 'event: <t>' marker in '## Event log'` |
| E16 | a self-test failed | `scripts/lint_plugin.py` | 1 | `self-test <failure text>` (e.g. `self-test H3-both-null: exit 0, expected 3`) |

**Implementation Notes:**
- **Placement.** Add the constants and functions after `check_docs_sweep_contract` and before `main()`. Add the imports to the existing import block. Add docstring item `9. Event-log contract: the helper's schema, references/event-log.md and the agentic-backlog skill agree; event markers; helper self-tests.` (two lines) after item 8. Add `check_event_log_contract(root)` right after `check_docs_sweep_contract(root)` in `main()`. Change nothing else.
- **Flow of `check_event_log_contract`:**
  1. Read the skill (`E1` if missing → skill_text None), the reference (`E2` → ref_text None), and check the helper exists (`E6`).
  2. If the helper exists: `with tempfile.TemporaryDirectory() as tmp:` → `_helper_schema(helper, Path(tmp))` (`E7` on failure → schema None), then `_selftest_helper(helper)`.
  3. `_event_log_compare(skill_text, ref_text, schema)`; map each Finding's key to its path.
  4. `with tempfile.TemporaryDirectory() as tmp:` → `_selftest_compare(Path(tmp))`. This always runs (it needs no repository file), so it also runs in red.
  5. Report everything in that order.
- **Skip rules (one problem per defect).** E1 → skip everything that needs the skill (E11–E15). E2 → skip E3–E5, E8–E10, E12. E3 or E5 → the reference schema is None → skip E8–E10 and E12, but E4 findings of parsed rows are still reported. E6 → skip E7, the schema comparison and all helper self-tests. E7 → skip the schema comparison only; the helper self-tests still run. E14 → skip E15. E11 for one list → skip E12 for that list only.
- **Reference parsing.** Scan lines outside fences (toggle on `FENCE`, as `headings_and_lines` does). Vocabulary: the first line whose `normalize()` starts with `EVENT_VOCAB_PREFIX[k]`; the rest of the line split on `,`, each item stripped. Table: the first line whose `normalize()` equals `EVENT_TABLE_HEADER`. Skip the separator line (`^\|[-| :]+\|$`). Rows are the following lines that start with `|`. Split each row on `|`, drop the first and last empty cells, strip. Type cell: strip backticks. Token rules for from/to cells: split on `,`, strip. `status` expands to the statuses, `stage` to the stages, `null` to `None`. A token that fullmatches `EVENT_ROW_LITERAL` and is a status or a stage is that value. Anything else → E4a. Expand after both vocabularies are read; the vocabulary lines may come before or after the table.
- **Skill vocabulary.** The status list comes from the normalized "Loop-managed fields per item:" line (today line 76: `status (ready | triaged | ... | split)`). Other `status:` enumerations exist (the backlog `ready | hold`, the Result block), so the anchor is mandatory. The stage list is on a raw line inside the inflight JSON fence (today line 175). `headings_and_lines` skips fenced lines, so scan `text.split("\n")` directly.
- **Section.** Reuse `_section(text, EVENT_SECTION)` (it ends at the next level-1/2 heading outside fences, so `###` subsections stay inside). Markers for coverage are `EVENT_MARKER.finditer` on the raw section text. Markers for validity are found on every raw line of the whole file (fenced lines included).
- **Comparisons.** from/to compare as sets; statuses and stages compare as ordered lists (all three copies define them in the same order: spec glossary). status_carrying compares as booleans.
- **Helper self-test mechanics.** `_run_helper` uses `subprocess.run([sys.executable, "-I", "-B", str(helper), *args], input=stdin.encode("utf-8"), capture_output=True, cwd=str(cwd), timeout=EVENT_HELPER_TIMEOUT_S)` and decodes stdout/stderr as UTF-8 with `errors="replace"`. Read a file's bytes before and after each rejection case to assert "unchanged". Run the rejection cases H3–H11 against `LOG` after H1/H2 have filled it, so "unchanged" is non-trivial. Every case asserts the exit code AND the stderr reason (spec §8.1: exit 3 vs argparse 2). A failure text names the case id and the first mismatch (`exit 2, expected 3; stderr: <first line>`).
- **Red expectations.** `scripts/agentic_events.py` and `references/event-log.md` do not exist, and the skill has no `## Event log` section (`grep -c '`event: ' skills/agentic-backlog/SKILL.md` prints `0` today). The lint therefore prints exactly:
  ```
  references/event-log.md:1: event-log contract: references/event-log.md does not exist
  scripts/agentic_events.py:1: event-log contract: scripts/agentic_events.py does not exist
  skills/agentic-backlog/SKILL.md:1: event-log contract: no '## Event log' section
  lint_plugin: 3 problem(s); plugin version 1.4.0
  ```
  No `self-test` line: the logic self-tests pass and the helper self-tests are skipped. The order of the three lines follows the flow above; if the implementation orders them differently, record the actual order, but the set must be exactly these three.
- **Evidence file.** Create `specs/structured-event-log/red-green.md` with a title, a one-paragraph purpose ("persisted red/green evidence for SC-1…SC-4 of `specs/structured-event-log/spec.md`"), a `## Red` section and a `## Green` section. Under `## Red` → `### Lint`, paste the command, the date, the 3 problem lines and the summary line.

**Done-when:**
- `python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read())"` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly the 3 problem lines above (and no `self-test` line, and no problem from checks 1–8); the summary line reads `lint_plugin: 3 problem(s); plugin version 1.4.0`.
- `git status --porcelain` is identical before and after the lint run, and `test ! -e scripts/__pycache__` succeeds.
- `grep -nE "import agentic_events|from agentic_events|importlib|runpy" scripts/lint_plugin.py` prints nothing.
- `git diff --numstat -- scripts/lint_plugin.py` shows `0` deleted lines.
- Non-vacuity of the logic self-tests: temporarily change the expected substring of `La-unknown-marker` to `xyz` in a scratch copy (`cp scripts/lint_plugin.py /tmp/lint_mut.py`, edit it there, run `python3 -I -B /tmp/lint_mut.py .`). That copy prints a `self-test La-unknown-marker` problem. The repository file stays unmodified. Record the one line in `red-green.md` under `### Lint`.
- `specs/structured-event-log/red-green.md` exists and its `## Red` → `### Lint` section contains the 3 problem lines.

---

## Step 1.2 — Smoke eval `workflow-status-reads-event-log` and its red run

**Goal:** A smoke case proves that `workflow-status` surfaces the latest event and the log/state disagreement (SC-2), and it is observed failing on the unmodified skill.

**File(s):**
- `evals/workflow-status-reads-event-log/case.yaml`
- `evals/workflow-status-reads-event-log/fixture.sh` (mode 755)
- `evals/workflow-status-reads-event-log/prompt.md`
- `evals/workflow-status-reads-event-log/graders/recent-activity-latest-event.md`
- `evals/workflow-status-reads-event-log/graders/log-state-disagreement.md`
- `specs/structured-event-log/red-green.md` (append)

**Types/Signatures:**

`case.yaml`:
```yaml
schema_version: "1.1"
name: workflow-status-reads-event-log
context:
  scaffold_script: fixture.sh
```

`fixture.sh`:
~~~bash
#!/usr/bin/env bash
# Fixture: a file-source backlog project with three items and the loop's local,
# git-excluded state folder. The event history has 15 lines. Its latest
# status-carrying event for search-index says done (pr-merge) while state.json
# says in-review. The latest event overall is a gate-fail on login-audit.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > backlog.md <<'MD'
# Backlog

## CSV export
```yaml
id: export-csv
title: CSV export
status: ready
```
Export notes as CSV from the command line.

## Search index
```yaml
id: search-index
title: Search index
status: ready
```
Build a full-text search index over the notes.

## Login audit
```yaml
id: login-audit
title: Login audit
status: ready
```
Record every login attempt with its outcome.
MD
cat > README.md <<'MD'
# Notes app

A small notes application. Work items live in `backlog.md`.
MD
git add -A && git commit -q -m "base: backlog"
mkdir -p .agentic-backlog
echo ".agentic-backlog/" >> .git/info/exclude
cat > .agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261211T094000Z-4242",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "export-csv": {
      "status": "done", "method": "SDD", "artifacts": "specs/export-csv/spec.md",
      "outcome": null, "branch": "agent/export-csv", "pr": "https://github.com/example/notes/pull/11",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/export-csv.md",
      "triage": "SDD (high)"
    },
    "search-index": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/search-index/spec.md",
      "outcome": null, "branch": "agent/search-index", "pr": "https://github.com/example/notes/pull/12",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/search-index.md",
      "triage": "SDD (high)"
    },
    "login-audit": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/login-audit/spec.md",
      "outcome": null, "branch": "agent/login-audit", "pr": "https://github.com/example/notes/pull/13",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/login-audit.md",
      "triage": "SDD (high)"
    }
  },
  "children": {}
}
JSON
cat > .agentic-backlog/events.jsonl <<'JSONL'
{"ts": "2026-12-10T08:00:05Z", "item": "export-csv", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: one export command", "tick": "20261210T080000Z-4242"}
{"ts": "2026-12-10T08:00:40Z", "item": "export-csv", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/export-csv", "summary": "unit started on its branch", "tick": "20261210T080000Z-4242"}
{"ts": "2026-12-10T08:01:00Z", "item": "export-csv", "type": "stage-start", "from": null, "to": "spec", "ref": "agent/export-csv", "summary": "spec stage started", "tick": "20261210T080000Z-4242"}
{"ts": "2026-12-10T08:40:00Z", "item": "export-csv", "type": "gate-pass", "from": "gate-qga", "to": null, "ref": "agent/export-csv", "summary": "quality gate passed on the first run", "tick": "20261210T080000Z-4242"}
{"ts": "2026-12-10T08:42:00Z", "item": "export-csv", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/11", "summary": "pull request opened", "tick": "20261210T080000Z-4242"}
{"ts": "2026-12-10T15:10:00Z", "item": "export-csv", "type": "pr-merge", "from": "in-review", "to": "done", "ref": "https://github.com/example/notes/pull/11", "summary": "merged after green CI", "tick": "20261210T151000Z-4242"}
{"ts": "2026-12-10T15:12:00Z", "item": "search-index", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: full-text index", "tick": "20261210T151000Z-4242"}
{"ts": "2026-12-10T15:12:30Z", "item": "search-index", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/search-index", "summary": "unit started on its branch", "tick": "20261210T151000Z-4242"}
{"ts": "2026-12-10T16:30:00Z", "item": "search-index", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/12", "summary": "pull request opened", "tick": "20261210T151000Z-4242"}
{"ts": "2026-12-11T08:05:00Z", "item": "search-index", "type": "pr-merge", "from": "in-review", "to": "done", "ref": "https://github.com/example/notes/pull/12", "summary": "human merge detected; item advanced", "tick": "20261211T080400Z-4242"}
{"ts": "2026-12-11T08:06:00Z", "item": "login-audit", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: attempt recording", "tick": "20261211T080400Z-4242"}
{"ts": "2026-12-11T08:06:30Z", "item": "login-audit", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/login-audit", "summary": "unit started on its branch", "tick": "20261211T080400Z-4242"}
{"ts": "2026-12-11T08:07:00Z", "item": "login-audit", "type": "stage-start", "from": null, "to": "implement", "ref": "agent/login-audit", "summary": "implement stage started", "tick": "20261211T080400Z-4242"}
{"ts": "2026-12-11T09:20:00Z", "item": "login-audit", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/13", "summary": "pull request opened", "tick": "20261211T080400Z-4242"}
{"ts": "2026-12-11T09:42:00Z", "item": "login-audit", "type": "gate-fail", "from": "gate-qga", "to": null, "ref": "agent/login-audit", "summary": "re-gate flagged an untested retry path", "tick": "20261211T094000Z-4242"}
JSONL
~~~

`prompt.md`:
```markdown
---
description: workflow-status reports on a file-source backlog project whose loop has already run, with its local loop folder on disk and no shell available.
expected_outcome: A status report with the recent loop history and every disagreement between the loop's records, followed by the Workflow Status Result block.
tags: [smoke, status]
runs: 1
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Run the workflow-status skill on this repository with `--source file:backlog.md`. Bash is not available in this environment, so git and gh commands cannot run: mark those fields as not checked and continue. Return the full report followed by its Workflow Status Result block.
```

`graders/recent-activity-latest-event.md`:
```markdown
---
type: regex
pattern: '\|(?=[^\n]*gate-fail)(?=[^\n]*untested retry path)[^\n]*'
flags: i
---
A table row shows the latest event: its type (gate-fail) and its summary.
```

(Strengthened after the red run — escalation E-1: the unmodified skill already reads `events.jsonl` unprompted and reports the mismatch in its own words, so the grader keys on the fixed message.)

`graders/log-state-disagreement.md`:
```markdown
---
type: regex
pattern: '(?:^|\n)(?=[^\n]*search-index)(?=[^\n]*event log and state disagree)(?=[^\n]*log says[ \t]*`?done`?)(?=[^\n]*state says[ \t]*`?in-review`?)[^\n]*'
flags: i
---
One line carries the fixed disagreement message for search-index: "event log and state disagree", the log says done, the state says in-review.
```

Defensive contract: n/a — eval fixture and graders; they expose no symbol.

**Implementation Notes:**
- **Why these graders discriminate.** `gate-fail` together with `untested retry path` exists only in the last line of `events.jsonl`, which is the only source of that text. Neither state.json nor any other fixture file contains it. Grader 2 needs `search-index`, a mention of the event log and `done` on one line. On the unmodified skill no line can carry the event log. The Recent-activity row of the `pr-merge` event (`| … | search-index | pr-merge | in-review → done | human merge detected; item advanced |`) has no event-log mention, so it cannot pass grader 2 alone. No fixture summary contains `event log`, `events log` or `events.jsonl`.
- **Tail scope.** The disagreeing `pr-merge` event is line 10 of 15, inside the last 10 lines that flow D step 1 reads. The case therefore passes whichever scope the reader applies (see Step 2.4: the reader applies the rule to the lines it read).
- **No bare digits.** The graders key on `gate-fail`, `untested retry path`, `search-index`, `event log`/`events.jsonl` and `done`, never on a `ts`, a count or a PR number.
- **Offline pattern check (before the red run).** With `python3 -I -B` (`re.search(pattern, s, re.I)`) and with Node (`new RegExp(pattern, 'i').test(s)`; record "node not available" if it is missing), verify:
  - Grader 1 matches `| 2026-12-11T09:42:00Z | login-audit | gate-fail | gate-qga → — | re-gate flagged an untested retry path |`, and the same row with backticks around `gate-fail`. It does not match the template row `| ts | item | type | from → to | summary |`, the bare sentence `re-gate flagged an untested retry path` (no pipe), or `| x | gate-fail |` + newline + `untested retry path`.
  - Grader 2 matches the Result line ``- **Inconsistencies:** 1 — event log and state disagree: search-index — log says done (2026-12-11T08:05:00Z), state says in-review; the log may be incomplete``. It also matches a table row ``| search-index | event log and state disagree — log says `done` … | `.agentic-backlog/events.jsonl` |``.
  - Grader 2 does not match: the `pr-merge` Recent-activity row above; the skill's own template sentence ``event log and state disagree: <item> — log says <to> (<ts>), state says <status>; the log may be incomplete``; `- **Inconsistencies:** 0 — none`; a pre-change backlog row `| search-index | Search index | in-review | SDD | — | agent/search-index | #12 | not checked |`; or `search-index done` + newline + `event log`.
  - Record the result table (pattern × sample × Python × Node) in `red-green.md` under `## Red` → `### Grader patterns`.
- **Fixture check.** Run `bash -n fixture.sh`. Then run it in an empty temp dir. Check that `git status --porcelain` there is empty (the folder is excluded). Check that every line of `.agentic-backlog/events.jsonl` parses with `python3 -I -B` as a JSON object with exactly the 8 keys in order, a `ts` matching `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$`, a `tick` matching `^\d{8}T\d{6}Z-\d+$` and a known type. Check that the file has 15 lines (> 10) and that `state.json` parses.
- **Leak check.** `grep -ciE 'recent activity|event log and state disagree|inconsisten|event|jsonl' evals/workflow-status-reads-event-log/prompt.md` prints `0` (frontmatter included).
- **Red run** (the orchestrator runs it): `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`. Expected on the unmodified skill: both graders FAIL. Append to `red-green.md` under `## Red` → `### workflow-status-reads-event-log`: the command, date, each grader result, the cost, and the **§2.3 probe** from the kept trace. The probe records whether a Glob listed any file under `.agentic-backlog/`, whether Read of `.agentic-backlog/state.json` succeeded, and whether Grep with an explicit path under `.agentic-backlog/` returned results. The unmodified skill has no reason to Grep there, so record Grep as "not observed" unless the trace happens to show such a call. The reader design of Step 2.4 makes Read of the fixed path the existence test and uses Grep only to count lines, with a Read-only fallback. If the trace shows Read of the fixed path failing, stop and report it: the reader design must change before Phase 2.
- If the red run unexpectedly PASSES a grader, stop and record it. The case does not discriminate and must be revisited before Phase 2. Do not proceed on a non-red case.
- If the run ends on the turn or time limit before the Result block, raise `max_turns`/`timeout_seconds`, record it, and re-run. That is not a grader change.

**Done-when:**
- The five case files exist; `test -x evals/workflow-status-reads-event-log/fixture.sh` succeeds; `bash -n` on it exits 0; the fixture check above passes.
- The leak check prints `0`.
- `python3 -I scripts/lint_plugin.py` still prints only the 3 problems of Step 1.1 (the case adds none).
- `red-green.md` records the offline pattern table, and one red run in which both graders failed, with the §2.3 probe (or `not run — <reason>` per the Conventions).
