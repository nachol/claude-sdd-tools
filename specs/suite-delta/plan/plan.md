# Implementation Plan — Re-gate from the last passing run

Governing spec: `specs/suite-delta/spec.md` ("the spec"). Complexity: simple, sequential.

## Execution Order

```
Step 1 (selection helper) -> Step 2 (gate script) -> Step 3 (texts and pins)
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `plan.md` | Sequential | Steps 1 to 3 |

## Dependencies Graph

```
1 <- 2   the gate passes --since to the helper
2 <- 3   the texts describe the finished behaviour
```

## Conventions

- All content in English. Python >= 3.8, standard library only, no new import in either script.
- Every function has the docstring lines `Validates:`, `Fails with:` and `Invariants:`.
- Update each docstring that a step makes false.
- Do not edit `agentic-backlog.yaml` and add no eval case.
- Lint: `python3 -B -I scripts/lint_plugin.py`. Gate self-test: `python3 -B -I scripts/agentic_gate.py self-test`. Run both from the repository root.

---

## Step 1 — `--since` in the selection helper

**Goal:** `select --since <commit>` selects from the delta by the rules of spec 4.1, and the merge-base declarations stay in charge.

**File(s):** `scripts/agentic_affected_cases.py`, `scripts/lint_plugin.py`

**Types/Signatures:**

```python
# scripts/agentic_affected_cases.py
class LastPass(NamedTuple):
    """The last passing run, as the selection needs it."""
    commit: str
    snapshot: Snapshot
    covers: Dict[str, Tuple[str, ...]]     # valid declarations at `commit`

def read_last_pass(since: str, config: Config) -> Optional[Tuple[List[str], LastPass]]: ...
def decide(changed: List[str], config: Config, base: Snapshot, head: Snapshot,
           covers: Dict[str, Tuple[str, ...]], last: Optional[LastPass] = None) -> Decision: ...

# scripts/lint_plugin.py: new last fields of AcCase
    earlier: Tuple[Tuple[str, ...], ...] = ()   # operations of the unit commit that <since> names
    merged: Tuple[Tuple[str, ...], ...] = ()    # operations committed on main after it, then merged
```

```text
select ... [--since <commit>]
  Validates:  <commit> -> the usability rule of spec 4.1, selection item 1
  Fails with: an unusable <commit> -> the full-run line of spec 3.4, exit 0; otherwise as today
  Invariants: without --since the output is byte for byte that of today; git is only read
read_last_pass
  Validates:  since -> full object id, ancestor of HEAD
  Fails with: never for an unusable commit: returns None, a GitError of its own git calls included
  Invariants: reads `since` and HEAD only; the id format is checked before any git call
decide
  Validates:  none — internal, inputs from the functions above
  Fails with: never fails
  Invariants: pure; `last` only adds cases or gives a full run
```

**Implementation Notes:**
- Config errors, the repository-root check, and failures on the merge base or HEAD keep their exit codes. Only the calls of `read_last_pass` turn a `GitError` into the unusable line.
- The delta uses the same diff options as today's diff, from `since` to HEAD.
- An unusable commit is reported before any selection rule is judged. Every reason from `decide` gets the suffix of spec 3.4 when `--since` is used.
- Read the cases and declarations at `since` with `read_snapshot` and `read_covers`, so a declaration there is valid by the tree of `since`. Problems in its layout join those of the merge base and HEAD.
- Selection by merge-base declaration must use every suite case at HEAD that has a valid declaration there, also a case that was not in the suite at the merge base. Otherwise a unit that tags a case and narrows its declaration before `since` narrows its own gate. Without `--since` this changes nothing: such a case is already selected because its folder changed.
- The "no case declares" rule keeps today's set of declaring cases.
- Add `--since` to the usage text of the module docstring.
- Lint fixture: `_ac_repo` applies `earlier`, then `merged`, then `change`; the operations are those of `change`. In `args`, `<since>` is the full id of the `earlier` commit, or of the unit's head at that point when `earlier` is empty. In `out`, `<since>` is the full id and `<since12>` its first 12 characters. Existing rows stay unchanged. `T-not-ancestor` and `T-unreadable` need their own fixture step: an unrelated commit made with `git commit-tree`, and the removal of one loose object.

Rows to add to `_ac_cases`, all with `--since`:

| Id | Before `since` | After `since` | Expected |
|----|----------------|---------------|----------|
| T-one-case | `agents/a.md` changes | `skills/s/SKILL.md` changes; `c-none` is declared at the base as in `S-zero` | only `c-skill` runs (SC-1) |
| T-merge | `scripts/lint.py` changes | main changes `agents/a.md`, merged | the cases that declare it, and `c-none` (SC-2) |
| T-config | none | `agentic-backlog.yaml` changes | full run (SC-3) |
| T-not-ancestor | none | `--since` names a commit outside HEAD's history | unusable line (SC-3) |
| T-undeclared | none | `agents/b.md` changes | full run (SC-3) |
| T-bad-id | none | `--since` is an abbreviated id | unusable line |
| T-unreadable | `evals/c-skill/covers.txt` changes | it changes again; the blob of the `since` version is deleted from the object store | unusable line |
| T-removed | `c-skill` drops its path from its declaration | that path changes | `c-skill` and `c-none` run (EC-2) |
| T-added | `c-agent` adds `docs/x.md` to its declaration | `docs/x.md` changes | `c-agent` and `c-none` run (EC-3) |
| T-new-case | new `c-new` and `c-none` get narrow declarations | `docs/x.md` changes | `c-new` and `c-none` run (EC-4) |
| T-empty | `agents/a.md` changes | nothing | only `c-none` runs (EC-5) |
| T-broken | the declaration of `c-skill` becomes invalid | `docs/x.md` changes | `c-skill` and `c-none` run (rule 7) |
| T-retag | `c-manual`, which declares `docs/x.md` at the base, gets the suite tag and drops that path | `docs/x.md` changes | `c-manual` and `c-none` run |
| T-since-only | `c-agent` adds `agents/b.md` to its declaration | `agents/b.md` changes | full run (rule 8) |
| T-left | `c-skill` is deleted | `docs/x.md` changes | full run: the case left the suite (rule 4) |
| T-layout | a nested case is added | it is deleted | full run: unsupported layout (rule 5) |
| T-suffix-id | none | `--since` is a full id followed by `^0` | unusable line |
| T-merge-no-since | as `T-merge`, without `--since` | as `T-merge` | only `c-none` runs (EC-1) |
| T-owner | `agents/a.md` changes | `evals/c-skill/note.txt` is added | `c-skill` and `c-none` run (rule 4) |
| T-odd-id | none | `--since` holds a newline | unusable line, the id shown with `?` in its place |

**Done-when:** the lint exits 0 with every row above present, and no existing row's expected output was edited.

---

## Step 2 — The key, `--since` and the subset `suite_head` in the gate

**Goal:** with `since_last_pass`, the gate selects from the last passing run and records a passing subset.

**File(s):** `scripts/agentic_gate.py`, `scripts/lint_plugin.py`

**Types/Signatures:**

```python
class AffectedCases(NamedTuple):
    ...                                    # existing fields, unchanged
    since_last_pass: bool                  # new last field

class Gate:
    def select_cases(self, suite_head: str) -> Optional[int]: ...

def _case_since_last_pass(tmp: str) -> None: ...      # case id "since-last-pass"
```

```text
commands.affected_cases.since_last_pass
  Validates:  only the literal true turns it on; any other value is off
  Fails with: never fails; it does not make affected_cases unusable
  Invariants: off -> helper arguments, report lines and suite_head as before
suite_head (verdict field)
  Validates:  none — written by the gate
  Fails with: never fails
  Invariants: HEAD after a passing full run and, with the key on, after a passing subset; null after
              a failed test run; "unchanged" when no test ran and, with the key off, after a
              passing subset
Gate.select_cases
  Validates:  none — internal; the helper judges suite_head
  Fails with: GateError
  Invariants: a helper failure gives the full run, never infra and never a pass
_case_since_last_pass
  Validates:  none — internal
  Fails with: AssertionError, OSError
  Invariants: writes only inside `tmp`
```

**Implementation Notes:**
- `run_all` passes its `suite_head` on. The order stays: suite reuse, then selection. A selection of zero cases still returns before `test`, so `suite_head` stays `unchanged`.
- Add `--since=<suite_head>` as one argument, directly before `--script`, under the condition of spec 3.4.
- The helper prints the new lines. `REPORT_LINES` and the parsing of the helper's output do not change.
- Extend `config-affected`: the literal `true` is on; `yes`, `"true"`, `1` and a missing key are off, and the value stays usable.
- Extend `f18-helper-options`: with the key off and `--suite-head` given, the arguments equal today's list (SC-4). With the key on and no `--suite-head`, they equal it too (EC-1). With both, only the `--since=` argument is added.
- `since-last-pass` uses the real helper, without `stub`, on a fixture with the key on and two cases that declare different folders. Commit only under declared folders, because `_affected_box` adds an undeclared file that forces a full run. The case command fails when a marker file exists in the first case's folder. In order (SC-5):
  1. a change for the first case passes: the subset runs and `suite_head` is HEAD;
  2. with that value as `--suite-head`, a change for the second case selects only that case, and the report line ends as spec 3.4 says;
  3. the marker file is committed: the verdict is `code_failure` and `suite_head` is `null`.
- In the same case, a run with the key on whose selection is zero cases passes and leaves `suite_head` `unchanged`.
- In the same case, on a second fixture with `reuse_suite` also on: after a passing subset, a change under `specs/` gives the `Suite reused:` line and runs no test.
- The existing `f18-affected-*` cases stay unchanged: they prove that a subset with the key off records nothing.
- Add `since-last-pass` to `_CASES` and to `GS_CASES` of the lint.

**Done-when:** the gate self-test exits 0 and prints `since-last-pass: ok`, and the lint exits 0.

---

## Step 3 — Texts and their pins

**Goal:** every text that describes the selection or `suite_head` is true with the key on and off.

**File(s):** `references/backlog-quality-gate.md`, `skills/agentic-backlog/SKILL.md`, `README.md`, `templates/agentic-backlog.yaml`, `references/usage-log.md`, `scripts/agentic_usage.py`, `specs/gate-script/spec.md`, `specs/affected-cases/spec.md`, `scripts/lint_plugin.py`

**Types/Signatures:** no new symbol. `AC_GATE_STRINGS` in `scripts/lint_plugin.py` gets one entry for each of the two gate-reference sentences.

**Pinned by:** check 19 (`AC_GATE_STRINGS`) — the reused run that may be a subset; the scope of a subset selected since the last passing run.

**Text rules:**
- `references/backlog-quality-gate.md`, step 3: the notes (a) and (b) of spec 8.3, each in the note for `quality-gate-agent` that it qualifies.
- `skills/agentic-backlog/SKILL.md`: only the insertion of spec 8.3 in the `suite_head` sentence. No other edit, and `CORE_CEILING_BYTES` does not change.
- `README.md`, affected-cases paragraph: what the key does; that it is off unless the literal `true`; that the merge-base declarations stay in charge; that a commit that cannot be used gives the full run; that a passing subset is recorded only with the key on.
- `README.md`, reuse paragraph: with the key on, the reused run may be a subset.
- `README.md`, `suite_head` row: with the key on, also a passing subset, and the selection starts from it.
- `README.md`, `commands.affected_cases` row: the key, its default and its valid value.
- `templates/agentic-backlog.yaml`: the key as a commented line in the `affected_cases` example, with a comment that says what it does and that only the literal `true` turns it on.
- `references/usage-log.md` and the `_passing_commit` docstring: `suite_head` records full runs only when the key is off. No code change in `scripts/agentic_usage.py`.
- `specs/gate-script/spec.md`: when the gate passes `--since`, and when a passing subset records `suite_head`.
- `specs/affected-cases/spec.md`: where it says that a passing subset is never recorded, add that `since_last_pass` changes that.

**Implementation Notes:**
- Update the module docstring of `scripts/lint_plugin.py` (check 19) and the docstrings of `_ac_doc_findings` and `check_affected_cases_contract`, which speak of one subset note or one fixed string.
- The documentation self-test builds its mutants from `AC_GATE_STRINGS`, so the new entries need no new mutant code.

**Done-when:** the lint exits 0, the size checks of both loop files included, and each text rule above can be found in its file by reading.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
