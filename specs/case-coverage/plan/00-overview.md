# Implementation Plan — Case coverage for the two uncovered references

Governing spec: `specs/case-coverage/spec.md` ("the spec"). Complexity: simple, sequential, one file.

## Execution Order

```
Step 1 (lint check 19) -> Step 2 (eval case) -> Step 3 (README, CLAUDE.md)
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md`, Step 1 | Sequential | Listing and exercise pin in check 19, with self-tests |
| 2 | `00-overview.md`, Steps 2 and 3 | Sequential | The smoke case that satisfies the pin, then the two descriptions |

## Dependencies Graph

```
1 <- 2   the pin states what the case must hold; the lint is red until Step 2
2 <- 3   the texts describe the finished behaviour
```

## Conventions

- All content in English. Repository-relative paths only. No commit of `docs/` or `evals/results/`, no version bump.
- Change only `scripts/lint_plugin.py`, `evals/backlog-github-review-plan/`, `README.md` and `CLAUDE.md`. In particular, leave `scripts/agentic_affected_cases.py`, `references/`, `skills/`, `agents/` and `agentic-backlog.yaml` as they are.
- Python 3.8 or later, standard library only; the only new imports are `contextlib` and `io`, for the listing self-test. Names of check 19 start with `AC_` or `_ac_`; its self-tests are named `_selftest_affected_*`.
- Every new module-level function has the docstring lines `Validates:`, `Fails with:` and `Invariants:`. Update each docstring that a step makes false.
- The lint command is `python3 -I -B scripts/lint_plugin.py`, run from the worktree root. It takes over a minute.
- Every build, lint or test command `$CMD` runs as `flock -E 75 -w 1800 <git common dir>/agentic-backlog/locks/gate bash -o pipefail -c "$CMD"`, where `<git common dir>` is the output of `git rev-parse --git-common-dir`. Exit 75 means that the lock was not free: run it again, it is not a failure.
- No step runs `claude plugin eval`. The delivery worker runs the new case once before the implement commit; that run is the evidence for SC-3.

---

## Step 1 — Listing and exercise pin in check 19

**Goal:** The lint prints one info line per undeclared plugin file and reports each violation of the exercise pin of spec 3.4.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
AC_INFO = "lint_plugin: info: no smoke case declares "     # followed by the path
AC_PIN_CASE = "backlog-github-review-plan"

class AcPin(NamedTuple):
    """One row of the exercise pin (spec 3.4)."""
    reference: str
    literal: str       # exclusive to `reference`
    grader: str        # relative to the case folder, e.g. "graders/review-option.md"
    fragment: str      # raw text that the grader's `pattern:` line holds

AC_PINS: Tuple[AcPin, ...]      # the two rows of spec 3.4, in table order

def _ac_known(root: Path) -> List[str]: ...
def _ac_smoke_entries(root: Path, case: str) -> List[str]: ...
def _ac_undeclared(root: Path) -> List[str]: ...
def _ac_pin_findings(root: Path) -> List[Tuple[str, str]]: ...
def _selftest_affected_listing() -> List[str]: ...
def _selftest_affected_pin() -> List[str]: ...
def _finish(listing: List[str], found: List[str], version: str | None) -> int: ...   # the end of main(), so the self-test can call it
```

```text
_ac_known                     sorted paths of the files under AC_NAMED_DIRS
  Validates:  none — internal, root validated by main()
  Fails with: never fails
  Invariants: read-only
_ac_smoke_entries             covers.txt entries of a smoke case; [] for any other case
  Validates:  prompt.md -> frontmatter with an inline `tags:` list that holds `smoke`; anything else is not a smoke case
  Fails with: never fails; a missing or unreadable file counts as empty
  Invariants: read-only
_ac_undeclared                complete info lines, in path order
  Validates:  none — internal, root validated by main()
  Fails with: never fails
  Invariants: read-only; never touches `problems`
_ac_pin_findings              (file, message), one per violation, without AC_PREFIX
  Validates:  every AC_PINS row against the four checks of spec 3.4
  Fails with: never fails; each violation is one finding
  Invariants: read-only; rows in AC_PINS order, checks in table order, paths of the third check sorted
_selftest_affected_listing, _selftest_affected_pin
  Validates:  none — internal, no input
  Fails with: never raises; one text per failure, "<id>: <detail>"; an exception is "<id>: exception <error>"
  Invariants: write only inside a TemporaryDirectory; `problems` is unchanged
```

**Implementation Notes:**
- `_ac_known` replaces the inline expression in `_ac_tree_findings`; the behaviour there does not change.
- Write the review row with raw strings. The literal is six characters (one backslash); the fragment is seven (two backslashes). In a plain Python string the literal would become an apostrophe.
- Reuse `_cg_read`, `_ac_entries`, `_ac_matches` and `parse_frontmatter`. Strip spaces and quotes from each tag and compare whole tags, so that `smokey` is not `smoke`. Do not use the selection helper's broader tag rules (block lists, `case.yaml`): the glossary of the spec counts only the inline list.
- `_ac_undeclared` reads the entries of every folder that matches `evals/*/prompt.md`.
- Pin findings name these files, always at line 1:

| Check of spec 3.4 | File of the finding | When a file is missing or unreadable |
|---|---|---|
| Declared by the smoke case | the case's `covers.txt` | not declared |
| Reference holds the literal | the reference | the literal is not in it |
| Literal is exclusive | the other file that holds it | it holds nothing |
| Regex grader | the grader | not a regex grader |

- In the grader message, `<grader>` is the value of the Grader column. Read `type`, `match` and `pattern` from the frontmatter only; `type` and `match` may be quoted. Compare the fragment with the raw `pattern` value, not with a decoded one.
- In the exclusivity check, scan the files of `_ac_known` except the reference, then the case's `prompt.md` and `fixture.sh`. `covers.txt`, the graders and `scripts/` are not scanned.
- `check_affected_cases_contract` reports the pin findings with `AC_PREFIX`, and the failures of the two new self-tests against `AC_LINT` with the prefixes `listing self-test ` and `pin self-test `.
- After all checks, `main()` passes the lines of `_ac_undeclared(root)` to `_finish`, which prints them before the problems and the summary. They enter neither `problems` nor `_ac_tree_findings`, so the count and the exit status do not depend on them.
- Self-test rows, each on its own temporary tree. Compare the complete result with the expected one, not only its presence:

| Id | Tree | Expected |
|---|---|---|
| `undeclared-listed` | one file declared by a smoke case, three not | the three lines in path order; `_ac_tree_findings` gives nothing; `problems` is equal before and after; `_finish` prints the lines first and its exit status follows the problems only |
| `non-smoke-listed` | EC-1 | the line of that file |
| `folder-declared` | EC-2 | no line |
| `clean` | a valid pin tree | no finding |
| `not-declared` | one reference removed from `covers.txt`; separately, the case tagged `manual` | the message for that reference; the message for both |
| `literal-gone` | the literal removed from its reference | its message |
| `literal-elsewhere` | the literal also in another plugin file; separately in `prompt.md` and in `fixture.sh` | the message with that path |
| `weak-grader` | the fragment only after the frontmatter; separately, `match: not_contains` and another `type` | its message |

- Update item 19 of the module docstring and the docstring of `check_affected_cases_contract` with the listing and the pin.

**Done-when:** The lint exits 1 and its only problems are four with `AC_PREFIX`: for each of the two references, the not-declared message and the regex-grader message. No problem contains `self-test`. Before the problems it prints eight info lines in path order, two of them for the references of this unit.

---

## Step 2 — The smoke case `backlog-github-review-plan`

**Goal:** One smoke case declares both references and can pass only when the run has read them.

**File(s):** in `evals/backlog-github-review-plan/`: `prompt.md`, `case.yaml`, `fixture.sh`, `covers.txt`, `graders/child-labels.md`, `graders/review-option.md`

**Types/Signatures:**

| File | Contract |
|---|---|
| `prompt.md` | frontmatter and reply format of spec 4.1.1; other frontmatter values as in the model case `evals/backlog-remote-mode-routing/` |
| `case.yaml` | as the model case, with `name` equal to the folder name |
| `fixture.sh` | mode 0755; writes and commits `tick.md` and `git-show-config.txt` |
| `covers.txt` | one path per line, see the notes |
| `graders/*.md` | frontmatter keys `type: regex` and `pattern`, no `match`; the patterns of spec 4.1.1; one sentence after the frontmatter that says what passes |

```text
backlog-github-review-plan (eval case)
  Validates:  the reply -> both grader patterns match
  Fails with: a pattern without a match -> that grader fails and so does the case
  Invariants: the fixture writes only in the run's workspace and uses no network
```

**Text rules:**
- `prompt.md` says that the reader is the agentic-backlog loop, that it plans and runs no tick, and that Bash and the helper scripts are not available.
- `prompt.md` says to invoke the agentic-backlog skill with the Skill tool only to read its text, and not to invoke `agentic-implement`.
- `prompt.md` says to read the sections "Project config" and "GitHub source" of the skill, and only those files they point to whose read condition holds and that the two lines need; then to follow that text exactly. The reading stays this narrow so that `covers.txt` is complete and the cost stays low.
- `prompt.md` says what each fixture file holds and that the config is valid.
- `prompt.md` asks for exactly the two lines of spec 4.1.1, in order, with real values, without backticks or commentary.
- `prompt.md`, its `description` and `expected_outcome` included, gives no hint of the answers: no name of a reference file, no child label other than the source label, no name of the review option, nothing about escaping.
- `tick.md` holds every fact that spec 4.1.1 lists for it, and says that the spec and plan of issue #9 are ready and its `implement` stage is next. Issue #12 has no other label. The state has no `inflight` entry and no `dep_proposals`.
- `git-show-config.txt` has the layout of the model case's file (command, exit status, stdout, stderr) and the config keys of spec 4.1.1, no others.
- Neither `prompt.md` nor `fixture.sh`, comments included, holds a literal of spec 3.4.

**Implementation Notes:**
- Copy the structure of `fixture.sh` from the model case. Keep the quoted heredoc delimiters: the config value has an apostrophe. Do not write a file named `agentic-backlog.yaml`, because the gate's verifier-integrity rule fails on that name.
- The review pattern holds an apostrophe. Inside the single-quoted YAML value of `pattern:` write it twice; the backslashes stay as in the spec.
- `covers.txt` starts with the three files that spec 4.1.1 names. With the reading rule above, this tick needs no other: no `remote` key, `merge_queue` or `max_parallel`, no `depends*` label, no `inflight` entry, no `dep_proposals`, and the event reference is not needed for the two lines.

**Done-when:**
- The lint exits 0 with 0 problems and prints six info lines, none for the two references.
- `fixture.sh`, run in an empty temporary folder, exits 0 and leaves a clean repository with one commit that holds exactly the two files. `git ls-files -s`, once the file is staged, shows mode 100755 for it.
- After YAML decoding, each pattern equals the one in spec 4.1.1. It matches a correct sample reply; the review pattern does not match the same reply with a plain apostrophe, and the labels pattern does not match one without the parent label.

---

## Step 3 — README and CLAUDE.md

**Goal:** Each document describes the additions once, where spec 8.3 places them.

**File(s):** `README.md`, `CLAUDE.md`

**Types/Signatures:** none; no symbol is exposed.

**Pinned by:** lint check 19, `AC_README_STRINGS`: how a case declares its coverage, and the remaining risk. Both sentences stay unchanged.

**Text rules:**
- `README.md`, in the **Affected cases** paragraph: this repository's lint lists each file under `skills/`, `agents/` and `references/` that no smoke case declares; the listing is information and never fails the lint; a change to such a file runs the full suite.
- `CLAUDE.md`, in the affected-cases contract (check 19) of the Lint bullet: the same listing and that it is not a problem; the exercise pin, with the case name, the two references and its four conditions in short form; that both are self-tested.

**Implementation Notes:**
- Both places are single long lines: insert into the existing text and keep the line whole.
- Do not describe the pin in `README.md`: spec 8.3 asks only for the listing there.

**Done-when:** The lint exits 0. Each text rule can be found by reading the named paragraph. `git status --porcelain` shows changes only in the paths of the Conventions section and in `specs/case-coverage/`.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
