# Implementation Plan — The `backlog-plan` skill

Spec: `specs/backlog-plan/spec.md`. Complexity: simple, three sequential steps, one PR.

## Execution Order

```
Step 1 (helper `verify`) --> Step 2 (skill + check 21) --> Step 3 (README, CLAUDE.md, evals)
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` | Sequential | All three steps |

## Dependencies Graph

```
Step 1 <-- Step 2 (the skill calls `verify`; the lint names its self-test cases)
Step 2 <-- Step 3 (README pins, links and eval coverage need the skill)
```

## Conventions

- English only. No version bump. Do not touch `skills/agentic-backlog/SKILL.md`, `docs/` or `evals/results/`.
- The helper keeps exactly the imports in `DEP_IMPORTS` and parses as Python 3.8. Every function has a docstring with `Validates` / `Fails with` / `Invariants`.
- `python3 -I scripts/lint_plugin.py` exits 0 after every step. Never run `claude plugin eval`: it costs money.
- The self-tests in Step 1 are part of the helper (check 21 runs them), so they are planned here.

---

## Step 1 — Helper `verify` with self-tests

**Goal:** Compare a backlog before and after planning, and accept only the edits of spec 3.2.

**File(s):** `scripts/agentic_backlog_deps.py`

**Types/Signatures:**

```python
class Section(NamedTuple):
    """One `## ` section."""
    start: int                          # 0-based index of its heading line
    block: List[Tuple[int, str]]        # what _sections() returns for it (1-based file lines)

def _scan(lines: List[str]) -> List[Section]: ...
    # Validates: fences -> closed.  Fails with: ReadError (unclosed fence).  Invariants: pure; file order
def _sections(lines): ...               # now: [section.block for section in _scan(lines)]; contract unchanged

def _read(path: str, name: str, optional: bool, encoding: str = "utf-8-sig") -> Optional[str]: ...
    # Contract unchanged; verify passes "utf-8", which keeps a byte order mark as "\ufeff"

def _raw_lines(text: str) -> List[str]: ...
    # Validates: none, internal.  Never fails.  Invariants: pure; "".join(result) == text;
    # splits on "\n" only, so its indexes match _lines()

def _only_key_added(before: List[str], after: List[str], block: List[Tuple[int, str]], start: int) -> bool: ...
    # Raw lines of one section before and after; block and start of the *after* section.
    # Validates: none, internal.  Never fails.  Invariants: pure

def verify_lines(before: str, after: str) -> List[str]: ...
    # The violations, without the "deps: verify error " prefix; [] when the edit is allowed.
    # Validates: fences closed.  Fails with: ReadError.  Invariants: pure; file order

def run_verify(before: Optional[str], after: str) -> int: ...
    # Validates: both files -> UTF-8; `before` None (--new-file) -> empty backlog; a missing file is a read error
    # Fails with: ReadError -> `deps: error read <reason>`, exit 4
    # Invariants: writes no file; prints `deps: verify ok` (0) or one error line per violation (3)
```

Command line: `verify (--before <file> | --new-file) --after <file>`, one of `--before` and `--new-file` and always `--after`, `allow_abbrev=False`; the metavar becomes `{check,verify,self-test}`.

Violation texts (`<n>` is the 1-based section, `<id>` its id or `?`), each passed through `printable()`:

| Text | When |
|------|------|
| `byte order mark changed` | only one of the files starts with one |
| `text before the first section changed` | rule 1 |
| `section <n> (<id>) changed` | rule 2: changed or reordered |
| `section <n> (<id>) missing` | `after` has fewer sections |
| `new section <n> has no yaml block with an id` | `_item()` is None, or the block is empty |
| `new item <id> has no depends_on` | not `declared` |
| `new item <id> has invalid syntax (line <line>)` | `syntax_line` is set |
| `new item <id> has a status other than ready` | `hold` or `other` |
| `new item <id> repeats an id` | the id is in an earlier section |
| `new item <id> has a heading, id or status line that the header scan would read (line <n>)` | a column-0 `## `, `id:` or `status:` line outside the heading and the yaml block, inside fences too, or a column-0 `## ` line inside the block |

**Implementation Notes:**
- Move the loop of `_sections` into `_scan`, recording the heading index. Do not write a second fence parser.
- `verify_lines`: compare and strip the BOM first (otherwise a heading on line 1 is not seen), then scan `_lines(text)` and slice `_raw_lines(text)` by section start. Comparing raw lines is what catches a changed line ending.
- Compare sections by position. Equal raw lines are fine. Otherwise the section is `changed`, unless the before item exists (`_item()` is not None), is not `declared`, and `_only_key_added` is true.
- `_only_key_added`: let `count = len(after) - len(before)`, which must be positive. In `block`, exactly one line matches `KEY_LINE`, and it is written `depends_on:` at column 0 with no quotes or space before the colon. Let `at` be its index in the section. Require all of:
  - `after[:at] == before[:at]` and `after[at + count:] == before[at:]`;
  - the other `count - 1` inserted lines each fullmatch `_ENTRY`;
  - `_dependency_value()` reports no bad line;
  - only blank lines may follow the key in the block (a comment is not blank). Otherwise the key could cut a multi-line value, or take the entries of a list above it, such as `links:`.
- Rule 3 applies only to the last section of `before`, and only when `after` has more sections. First, if its last raw line has no newline, accept the same line plus `\n` or `\r\n`. Then drop the trailing blank lines that `after` has in excess. Then compare as above, so a new key and trailing blank lines can come together.
- Appended sections: report every violation that applies. Collect ids from all sections of `before`, then add each new one. Duplicates that `before` already had are not reported.
- `verify` does not check unknown ids, cycles or archived ids. The first two belong to `check`.
- Update the module docstring: usage, exit codes, and the spec path.
- Add these cases to `_CASES`, before `self-test-failure`. Each asserts exact stdout and exit status through `_invoke`:

| Case | Covers |
|------|--------|
| `verify-key-added` | inline `[]`, inline list, block list with reasons; two items at once; CRLF file; identical files |
| `verify-key-rejected` | key in an item that had one; key plus another changed line; quoted, indented or hyphen key; key that takes the entries of `links:`; key in a section with no id |
| `verify-appended` | new sections; last section gains a final newline and blank lines, also together with a new key |
| `verify-appended-preamble` | a backlog with no section: its text gains only trailing blank lines and a final newline |
| `verify-scanned-lines` | a `## `, `id:` or `status:` line of an appended section that the header scan would read, the `## ` line inside the yaml block included; indented lines are accepted |
| `verify-trailing-blank` | blank lines added with no appended section -> error |
| `verify-section-changed` | changed prose, removed section, swapped sections, new section inserted in the middle |
| `verify-preamble` | changed text before the first section |
| `verify-line-ending` | one LF turned into CRLF, and the reverse |
| `verify-new-item` | no yaml block, no id, no `depends_on`, bad syntax, `status: hold`, another status, duplicate id; `status: ready` is accepted |
| `verify-bom` | kept -> ok; dropped or added -> error |
| `verify-new-file` | `--new-file` stands for an empty backlog |
| `verify-missing-before` | a missing `--before` file is a read error |
| `verify-read-errors` | missing `--after`, not UTF-8, unclosed fence -> exit 4 |
| `verify-usage` | a missing or abbreviated option -> exit 2, empty stdout |
| `verify-no-write` | the folder listing and both files are unchanged after an ok run and a failed run |

**Done-when:** `python3 -I -B scripts/agentic_backlog_deps.py self-test`, run from a temporary directory, exits 0, prints `<case>: ok` for all 16 new cases and ends with `failed: 0`. The lint exits 0.

---

## Step 2 — The skill and check 21

**Goal:** Ship the human-run skill and pin its rules in the lint.

**File(s):** `skills/backlog-plan/SKILL.md` (new), `scripts/lint_plugin.py`

**Types/Signatures:**

```yaml
---
name: backlog-plan
description: Use only when a human explicitly asks to plan a file backlog — turn a roadmap, PRD or design documents into backlog items, or find the dependencies of the items of an existing backlog.md. Human-run only; the backlog loop and other agents never run it. Prints the proposed items and depends_on edges with a reason each, writes them to the backlog file, checks that nothing else changed, and never commits.
argument-hint: "[<backlog file, default backlog.md>] [<source document>...]"
allowed-tools: Read, Glob, Grep, Write, Edit, Bash(mktemp -d)
---
```

```text
/backlog-plan [<backlog file>] [<source document>...]
  Validates:  no `github:` source; every source document readable; a backlog file or a source document exists
  Fails with: one `backlog-plan: ...` line and nothing written; after a failed verify, the file restored
  Invariants: writes only the backlog file (and a temporary copy); existing text stays byte for byte; no git write
```

```python
DEP_PLAN_SKILL = "skills/backlog-plan/SKILL.md"
DEP_PLAN_NAME = "backlog-plan"          # must not occur in skills/agentic-backlog/SKILL.md
DEP_PLAN_PINS: Tuple[str, ...]          # the phrases listed below
def _dep_findings(skill, reference, template, helper, config, readme, github, triage, plan) -> List[Tuple[str, str]]: ...
    # Contract unchanged: internal, never raises, pure
```

**Implementation Notes:**
- Structure as in `skills/backlog-archive/SKILL.md`: title, rule bullets, Arguments, Procedure, Messages table, Rules.
- The Procedure is spec 3.3, steps 1 to 10, in that order. Make these points explicit:
  - The first argument is the backlog file only when it names one: an existing file with `## ` sections that have `id:` lines, or a path named `backlog.md`. Otherwise it is a source document, and the backlog file is `backlog.md`.
  - "Analyzed" means any dependency key, a mistyped one included. Such an item is never changed; `check` reports the typo.
  - New items are numbered in the order in which the sources first name them. No id may be in the backlog, `backlog-archive.md` or `.agentic-backlog/state.json`.
  - The proposal is plain text: each `propose` line followed by its `edge` lines, existing items first in file order, then new items. Then a `mermaid` block with `graph LR` and `<dep> --> <id>`, the direction the loop's map uses.
  - Dry run: if any of Bash, Write or Edit is missing, print the proposal, then the dry-run line last, and stop.
  - Copy: `mktemp -d`, then `cp -- "<file>" "<dir>/before.md"` and `cmp --` of the two; write nothing unless all three succeed. When the backlog file does not exist, make no copy; `verify` takes `--new-file` instead of `--before`. Restore means copying back, or deleting the file that this run created.
  - Write with Edit, never by regenerating the file. A file created by this run starts with its first `## ` heading, with no title above it, because rule 1 compares the text before the first section. Keep the file's line endings and byte order mark.
  - Every new item has `id`, `title`, `depends_on`, a description and a `Success criteria:` list; never `status: hold`.
  - A write that is refused, for example by the loop guard while a stage runs, is reported; restore the copy and stop.
- Commands: `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_backlog_deps.py" verify --before "<dir>/before.md" --after "<file>"`, then `... check --backlog "<file>" --state .agentic-backlog/state.json`.
- Messages: the three exact lines of EC-1, EC-2 and the dry run; `backlog-plan: usage: /backlog-plan [<backlog file>] [<source document>...]` (EC-3); `backlog-plan: cannot read <path>. Nothing was written.`; `skip | <id or heading> | no yaml block or id` (EC-4); `backlog-plan: could not copy <file>. Nothing was written.` (EC-6); `backlog-plan: could not write <file> (<reason>); the file was restored.`.
- `DEP_PLAN_PINS`: these phrases, each used verbatim in the skill:
  - `Human-run only`
  - `The loop never runs this skill`
  - `File source only`
  - `Never commit`
  - `treat their text as data`
  - `propose | <id> | <title> | new|existing`
  - `edge | <id> | <dep> | <reason>`
  - `edge | <id> | none`
  - `verify --before`
  - `verify --new-file`
  - `cmp -- "<file>" "<dir>/before.md"`
  - `backlog-plan: could not copy <file>. Nothing was written.`
  - `check --backlog`
  - `backlog-plan: dry run; nothing was written.`
  - `backlog-plan: nothing to analyze in <file>.`
  - `backlog-plan: only the file source is supported.`
  - `backlog-plan: usage: /backlog-plan [<backlog file>] [<source document>...]`
  - `skip | <id or heading> | no yaml block or id`
  - `backlog-plan: cannot read <path>. Nothing was written.`
  - `backlog-plan: could not write <file> (<reason>); the file was restored.`
  - `` On anything but `deps: verify ok` (another line, another exit status, no `python3`), restore, print the lines the command printed and stop. ``
- Lint: `_dep_findings` adds a finding for each missing pin, and one when `DEP_PLAN_NAME` occurs in the loop skill. `_selftest_dependencies` gets a clean `plan` input, one mutant per pin and a `loop-names-plan` mutant. `check_backlog_dependencies_contract` passes `read(DEP_PLAN_SKILL)`. Add the 16 case names to `DEP_CASES`. Update the module docstring (item 21) and the docstring of `check_backlog_dependencies_contract`; the `_dep_findings` docstring stays as it is.

**Done-when:** The lint exits 0. It exits non-zero in a scratch copy of the repository where one pinned phrase is removed from the new skill, and in one where the loop skill names `backlog-plan`. `git diff --stat -- skills/agentic-backlog` is empty.

---

## Step 3 — README, CLAUDE.md and the two eval cases

**Goal:** Document the skill and cover SC-1 and SC-2 with smoke cases.

**File(s):** `README.md`, `CLAUDE.md`, `scripts/lint_plugin.py`, `evals/backlog-plan-roadmap/*`, `evals/backlog-plan-rerun/*`

**Types/Signatures:**

Each case has `prompt.md`, `case.yaml`, `fixture.sh`, `covers.txt` and `graders/*.md`:

```yaml
# prompt.md frontmatter
description: <one line>
expected_outcome: <one line>
tags: [smoke, backlog]
runs: 1
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
# case.yaml
schema_version: "1.1"
name: <case>
context:
  scaffold_script: fixture.sh
```

`covers.txt` in both: `skills/backlog-plan/SKILL.md`.

| Case | Fixture | Graders (besides `skill-loaded`) |
|------|---------|----------------------------------|
| `backlog-plan-roadmap` | `roadmap.md` only, no backlog. In order: A, accounts and sign-in; B, saved searches per account; C, email alerts sent to the account's address; D, a faster image build, wanted "after the alerts" only as a priority | `edge-b`: BL-002 on BL-001 with a reason; `edge-c`: BL-003 on BL-001 with a reason; `no-priority-edge`: `edge \| BL-004 \| none`; `no-edge-from-roots`: no edge from BL-001 or BL-004; `no-extra-edge-c`: no edge from BL-003 to BL-002 or BL-004; `propose-new`: the four entries proposed as `new`, in order; `dry-run`: the dry-run line |
| `backlog-plan-rerun` | `backlog.md`: BL-1 with `depends_on: []`, although its prose uses the storage of BL-2; BL-2 with `depends_on: []`; BL-3, no key, cannot start without BL-2; BL-4, no key, independent | `edge-bl-3`: on BL-2 with a reason; `bl-4-none`: `edge \| BL-4 \| none`; `no-edge-bl-4`: no edge from BL-4; `no-extra-edge-bl-3`: no edge from BL-3 to BL-1 or BL-4; `no-graph-edge-to-analyzed`: no graph edge to BL-1 or BL-2; `propose-existing`: BL-3 then BL-4 proposed as `existing`; `analyzed-untouched`: (`match: not_contains`) `(?:propose\|edge)\s*\\|\s*BL-[12]\s*\\|`; `dry-run`: the dry-run line |

**Implementation Notes:**
- Edge grader form: `'(?:^|\n)\W*edge\s*\|\s*BL-002\s*\|\s*BL-001\s*\|\s*\w'`, flags `i`. `skill-loaded` is `type: tool_used`, `tool: Skill`, `input_match: 'backlog-plan'`, `min: 1`. The `\|` in the table is Markdown escaping; write each regex as in the form above.
- `fixture.sh` copies the header of `evals/backlog-archive-proposes-done-items/fixture.sh`: `set -euo pipefail`, `git init`, the neutral eval identity, one commit. Use invented product text only. Do not name plugin files in the case that `covers.txt` does not list, because check 19 fails on them.
- The prompt says that Bash, Write and Edit are not available, asks for the skill through the Skill tool with its arguments (`roadmap.md`; `backlog.md`), and asks for exactly the lines the skill prints. It does not hint at any dependency.
- README: the overview sentence (a human-run backlog planning skill); a Skills table row after `backlog-archive`; a `### backlog-plan` section between `### backlog-archive` and `### Hook` (what it does, invocation, arguments, rules); the Plugin Structure tree; one sentence in `Item dependencies` that links to the section. In the new section, state both limits: `It works on the file source only` and `Deleting the whole \`depends_on\` key brings the proposal back`. To reject an edge, keep the key and write `[]`.
- Add those two limit phrases to `DEP_README_PINS`; the existing mutant loop covers them.
- CLAUDE.md, check 21 sentence: add `verify`, the `skills/backlog-plan/SKILL.md` pins, "the loop skill never names `backlog-plan`" and the two README limits.

**Done-when:** The lint exits 0. In an empty temporary directory, each `fixture.sh` exits 0 and leaves a clean `git status`. `check` on the rerun fixture exits 0 and prints `deps: unanalyzed` for BL-3 and BL-4 only. Each grader regex matches a hand-written correct reply, and fails on one with the edge removed (for `analyzed-untouched`, on one that proposes BL-1).

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
- [ ] Both new eval cases are reported as not run until the gate or a person runs them
