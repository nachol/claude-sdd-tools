# Implementation Plan — A retry runs every case the failed run selected

Governing spec: `specs/suite-delta-retry/spec.md` ("the spec"). Complexity: simple, sequential.

## Execution Order

```
Step 1 (helper, gate, self-test) -> Step 2 (documents)
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` | Sequential | Steps 1 and 2 |

## Dependencies Graph

```
1 <- 2   the documents describe the finished behaviour
```

## Conventions

- All content in English. Python 3.8, standard library only, no new import (the lint pins the gate's imports).
- Every function has the docstring lines `Validates:`, `Fails with:` and `Invariants:`. Update each docstring that the step makes false.
- No new `REPORT_LINES` entry, exit code, verdict or config key. Nothing changes under `references/`, in `scripts/agentic_usage.py` or in `agentic-backlog.yaml`.
- "Key on" means `commands.affected_cases` is set and its `since_last_pass` is true.
- Self-test: `python3 -I -B scripts/agentic_gate.py self-test`. Lint: `python3 -I scripts/lint_plugin.py`. Run both from the repository root, each under `flock -E 75 -w 1800 "$(git rev-parse --git-common-dir)/agentic-backlog/locks/gate"` (exit 75 is a lock timeout, not a failure). Never run `commands.test` or an eval.

---

## Step 1 — Retry file, `--also`, `--all` and `suite_head`

**Goal:** with the key on, the run after a failed or `infra` run selects at least the cases that run selected.

**File(s):** `scripts/agentic_affected_cases.py`, `scripts/agentic_gate.py`, `scripts/lint_plugin.py` (one `GS_CASES` entry only)

**Types/Signatures:**

```python
# scripts/agentic_affected_cases.py
def decide(changed: List[str], config: Config, base: Snapshot, head: Snapshot,
           covers: Dict[str, Tuple[str, ...]], last: Optional[LastPass] = None,
           also: Tuple[str, ...] = ()) -> Decision: ...        # new last parameter

# scripts/agentic_gate.py, class Gate
    since_last_pass: bool                 # the key is on; set in __init__
    retry: str                            # GATE_DIR/<item>-retry.json; set in __init__
    selection: Optional[List[str]]        # names of the `run:` line; None: full run

    def retry_options(self) -> List[str]: ...
    def keep_selection(self) -> None: ...
    def drop_selection(self) -> None: ...

def _case_since_retry(tmp: str) -> None: ...                 # case id "since-retry"
```

```text
select --also=<case> (repeatable), select --all (flag, default off)
  Validates:  --also -> a suite case at HEAD, else ignored; --all -> none
  Fails with: no new failure; the configuration and git errors of `select` are as before
  Invariants: both only add cases or give the full run; without them the output is as before
retry file (persisted format, spec 3.2)
  Validates:  on read: null, or a list of strings that are all str.isprintable()
  Fails with: missing -> no option; unreadable or any other content -> treated as null
  Invariants: read, written and removed only with the key on
suite_head (verdict field)
  Validates:  none — internal, written by Gate.test
  Fails with: never fails
  Invariants: key on -> HEAD after a passing test run, else "unchanged"; key off -> as before
decide
  Validates:  none — internal, inputs from _select
  Fails with: never fails
  Invariants: as before; `also` never removes a case and never replaces a full run
Gate.retry_options
  Validates:  the retry file, as above
  Fails with: never fails
  Invariants: read-only; [] with the key off or without a file; ["--all"] for null or bad content
Gate.keep_selection
  Validates:  none — internal, `selection` set by select_cases
  Fails with: GateError("cannot write the retry file: <strerror>")
  Invariants: writes nothing with the key off
Gate.drop_selection
  Validates:  none — internal
  Fails with: GateError("cannot remove the retry file: <strerror>"); a missing file is not an error
  Invariants: touches nothing with the key off
_case_since_retry
  Validates:  none — internal
  Fails with: AssertionError, OSError
  Invariants: writes only inside `tmp`
```

**Implementation Notes:**

Helper:
- `decide` adds `also` where it starts the selected set, limited to the suite cases at HEAD. `run`, `skip` and the count then stay consistent, and every full-run reason still wins.
- `_select` handles `--all` after the `--since` block and before `decide`. The suffix is then known, and an unusable `--since` keeps its own line. The line is in spec 3.4.
- Add both options to the usage text of the module docstring.

Gate:
- `select_cases` puts `retry_options()` after the `--since` option and before `--script`, also when no `--since` is given (EC-1). Each name is one `--also=<name>` argument. Without a file the argument list does not change, which `f18-helper-options` checks.
- `isprintable()` keeps out a NUL or a lone surrogate, which would make the start of the helper raise `ValueError`. `json.loads` can also raise `RecursionError`; treat it as bad content.
- `select_cases` sets `selection` from the `run:` line only where it accepts a subset. Every full run, the early returns and a failed helper included, leaves it `None`.
- `run_all` calls `keep_selection()` after the return for zero cases and before pre-flight.
- `keep_selection` writes the file in place: a write cut short is invalid JSON, which gives the full run. The new `run:` line already holds the names of the earlier file, so the set only grows until a pass.
- Suite reuse stays first and unchanged. When the fix restores exactly the content of the last pass, reuse passes without a selection, and `drop_selection` removes the file.
- `test` sets `suite_head` to `None` before judging only with the key off. Use `since_last_pass` also for the condition that records a subset.
- `run` calls `drop_selection()` after `write_verdict`, only for verdict `pass`, so passes by reuse and by zero cases count too. A `GateError` there ends in exit 4, and `main` then removes the verdict.

Self-test:
- In `since-last-pass` change only the assertion that spec 8.1 names, and the words of its docstring that say what a failed run records.
- Add `since-retry` to `_CASES` and to `GS_CASES`. Add no helper row to the lint: `since-retry` runs the real helper.
- Build the fixture inside the case, as `_since_box` does, with the key as a parameter. Its `run.sh` prints `one/marker` before it fails, so that the marker's text chooses between `code_failure` and `infra`. Let `box.on_main` and the gate's own catch-up do the merge.
- Segments, each after a passing subset at commit P and with `--suite-head=P` unless it says otherwise:
  1. SC-1: main adds `one/marker` and a file under `two/`. The run selects c1 and c2, c1 fails, `suite_head` is `unchanged`, and the file holds both names. A retry without a fix selects both again.
  2. EC-2, superset rule: the unit then deletes both files. The delta is empty, and the retry still runs c1 and c2, passes, records HEAD and removes the file.
  3. SC-2: segments 1 and 2 with an `infra` text in the marker.
  4. EC-1: no `--suite-head` in any run. The unit changes a file under `two/` and adds `one/marker`, and the first run fails. The unit then deletes the marker, and the retry still runs c1.
  5. Pre-flight ends on an API error: `infra`, `unchanged`, the test did not run, and the file holds the selection.
  6. A failed full run (main adds a path that no case declares and that makes the test command fail) writes `null`. After the unit deletes that path, the retry reports the `--all` line with its suffix.
  7. EC-3: a name in the file that is no suite case is ignored. EC-6: `{` and `[1]` each give the full run.
  8. A folder at the path of the retry file: exit 4 with the write message and no verdict.
  9. SC-4, key off: a failed subset records `null` and writes no file; a file that already exists stays unread and unchanged, also after a pass.

**Done-when:** the gate self-test exits 0 and prints `since-retry: ok` and `since-last-pass: ok`; the lint exits 0; the diff of the existing self-test cases is only the assertion and docstring words of `since-last-pass`.

---

## Step 2 — Documents

**Goal:** every text that describes `suite_head` after a failed run, or the retry, is true with the key on and off.

**File(s):** `skills/agentic-backlog/SKILL.md`, `README.md`, `specs/suite-delta/spec.md`, `specs/gate-script/spec.md`, `specs/gate-causes/spec.md`, `specs/affected-cases/spec.md`

**Types/Signatures:** no new symbol.

**Text rules:**
- `skills/agentic-backlog/SKILL.md`, `suite_head` paragraph: only the two edits of spec 8.3. The file gets shorter; `CORE_CEILING_BYTES` does not change.
- `README.md`: the 1.11.0 "Narrower re-gates" release note keeps the limit (it shipped with it); the limit is gone from the last sentence of the `commands.affected_cases` row.
- `README.md`, `suite_head` row (the lint pins its first cell): with the key on, a failed or `infra` run leaves the value as it was; with it off, a failed run clears it.
- `README.md`, "Since the last passing run" text: a retry also runs every case the failed run selected, or the full run when that was one; the gate keeps the selection in the retry file (give its path) until a pass; suite reuse still comes first; in a fresh clone the file is absent, so a case whose changed files were all restored can be missed.
- `specs/suite-delta/spec.md`: the three changes of spec 8.1 (Gate rule 1, SC-5, EC-1), with a pointer to `specs/suite-delta-retry/spec.md`.
- `specs/gate-script/spec.md`, the gate step that describes `--since`: with the key on, the retry options, when the file is written and removed, and `unchanged` after a run that did not pass.
- `specs/gate-causes/spec.md`, the assumption on `suite_head`: a failing run clears it only with the key off.
- `specs/affected-cases/spec.md`, the `suite_head` rule: a failing subset sets `null` only with the key off.

**Implementation Notes:**
- `docs-agent` makes these edits. Change no other sentence.
- The last file is not in spec 8.3; its rule becomes false with the key on.

**Done-when:** the lint exits 0; each text rule can be found in its file by reading; `git diff --stat` shows nothing under `references/`.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
