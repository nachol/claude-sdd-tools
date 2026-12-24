# Implementation Plan — Backlog dependencies with a live map (file source)

Spec: `specs/backlog-dependencies/spec.md`. Read all of it before any step. For behaviour, this plan points to the spec section and fixes only what the spec leaves open. Self-tests, the eval case, README, the template and CLAUDE.md are spec deliverables, so they are ordinary steps here.

## Execution Order

```
1 script + self-test + lint check 21 ──► 2 eval case ──► [invoking thread: red run] ──► 3 reference + trigger ──► 4 README, template, CLAUDE.md
                                                                                     └► [invoking thread: green run, after step 4 and the review]
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | this file, steps 1 to 4 | Sequential | Script, eval case, loop wiring, documents |

## Dependencies Graph

```
1 ──► 2 (its helper output is replayed with the script)   1 ──► 3 (lint check 4 needs the script path)
2 ──► red run ──► 3 (red before any skill or reference edit) ──► 4
```

## Conventions

- All content in English. Anchor edits on quoted text, never on line numbers.
- Do not touch `agentic-backlog.yaml`, `.claude-plugin/plugin.json`, `backlog.md`, the pinned **Header scan** and **Invalid item** lines, or an existing eval case. No config key, no version bump.
- Python: standard library only, 3.8 syntax (`from __future__ import annotations`, `typing` names; no `match`, no `removeprefix`). Run helpers as `python3 -I -B`.
- Every function has a docstring with `Validates` / `Fails with` / `Invariants` (`references/defensive-programming.md`), in the style of `scripts/agentic_affected_cases.py`.
- Never write an absolute home path in a file: the repository's hook rejects the commit.
- Free test: `python3 -I scripts/lint_plugin.py` (about 30 s). **It must print 0 problems after every step.** If only a hook `clean-latency` line appears, run it again.
- Implementers never run evals. The invoking thread makes the red run (after step 2) and the green run.
- `references/backlog-dependencies.md` is **not** added to `OD_SECTIONS`, like `references/backlog-merge-queue.md`. So the README layout table does not change. The new check 21 pins the trigger instead.

### Assumptions and gaps (nobody was asked)

- **A-1, when the Grep runs.** Spec 4.1.1 gives no moment. `backlog.md` is only trustworthy on the default branch: before tick-start step 8 a dead unit's branch may be checked out. So the Grep runs after step 8. It runs again only when a fast-forward later in the tick (a merge found in Step 1) changes the backlog file itself; without that, an item could start against a dependency nobody checked. A given version of the file therefore gets one Grep, which is how this plan reads the hard constraint of spec 1.1. Spec 1.1 now says so (one Grep per version of the file).
- **A-2, Grep error.** It counts as a match, because a failure must never read as "no dependencies". The script then gives exit 4.
- **A-3, ticks and writes without a map run.** A status written before tick-start step 8 (reconstruction, orphans) appears in the next map run. A tick that ends at tick start draws no map. A tick that relaunches a dead stage skips steps 6 to 8 and the whole algorithm (step 5.6 of `references/backlog-inflight-reconciliation.md`), so it makes no Grep and no map run until a later write (spec 4.1.4).
- **A-4, archive.** The `backlog-archive.md` fallback is used only for an id found nowhere else: not a backlog item, a child or a state item (spec 3.4). An archive file that exists but cannot be read gives exit 4.
- **A-5, malformed files.** An unclosed fence, a state entry that is not an object, a non-string `status`, a child without a string `parent`, a parent loop, or a child id that is also a backlog id gives exit 4. A repeated or invalid item `id` is `deps: error syntax`.
- **A-6, silent items.** The header scan also accepts an `id:` line outside a `yaml` block, but the script does not see that item. It gets no `deps:` line, so it is not started. The reference makes the loop name it.
- **A-7, dependency lines outside the first `yaml` block** are prose and are ignored (spec 3.2 covers only that block).
- **A-8, gate cost.** `scripts/agentic_backlog_deps.py` and `templates/backlog.md` are declared by no case at the base commit, and `agentic-backlog.yaml` may not be edited. So this unit's gate falls back to the full smoke run.
- **A-9, README places left as they are.** The spec allows one new section, so three places do not mention the new files: the Plugin Structure tree, the `python3` items of "Requirements for the loop", and the lint description of "Testing the Plugin". The new section states the `python3` requirement itself.

---

## Step 1 — The script, its self-test and lint check 21

**Goal:** Compute eligibility and draw the map deterministically, with every rule tested on each lint run.

**File(s):** `scripts/agentic_backlog_deps.py` (new), `scripts/lint_plugin.py`

**Types/Signatures:**

```python
EXIT_OK, EXIT_USAGE, EXIT_ERRORS, EXIT_READ = 0, 2, 3, 4
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")                       # fullmatch
KEY_LINE = re.compile(r"""(\s*)(["']?)(depends[_-]on)(["']?)(\s*):(.*)""")   # match, on a line of the item's block
ARCHIVE_NAME = "backlog-archive.md"                                  # next to the backlog file
MAP_FIRST_LINE = "<!-- Generated by agentic_backlog_deps.py. Never read as input: edit the backlog file instead. -->"

class ReadError(Exception):
    """The backlog, state or archive file cannot be read or parsed; str(exc) is the <reason> of exit 4."""

class Node(NamedTuple):
    """One backlog item, split child, or state-only item."""
    id: str
    listed: bool                    # False: only in state `items`; it never gets a line of its own
    hold: bool
    parent: Optional[str]
    depends: Tuple[str, ...]        # declared here only, in order, no duplicates
    syntax_line: Optional[int]      # 1-based backlog line of the first bad syntax
    other: bool = False             # a `status` that is neither absent, `ready` nor `hold`

class State(NamedTuple):
    """The validated part of state.json that the script uses."""
    status: Dict[str, str]          # one key per state entry
    pr: Dict[str, str]              # only URLs that fullmatch https://\S+
    stage: Dict[str, str]           # item -> stage, from inflight
    children: Dict[str, str]        # child -> parent, in file order

class Report(NamedTuple):
    """The result of evaluate()."""
    lines: Tuple[str, ...]              # stdout, without "map not written"
    code: int                           # EXIT_OK or EXIT_ERRORS
    waits: Dict[str, Tuple[str, ...]]   # item -> unfinished dependencies; {} on EXIT_ERRORS
    shown: Dict[str, str]               # item -> status in the map

def printable(text: str) -> str
    # Validates: none — any text. Fails with: never. Invariants: result has only U+0020..U+007E ("?" otherwise)
def parse_backlog(text: str) -> List[Node]
    # Validates: fences closed, id and depends_on syntax (3.2). Fails with: ReadError (unclosed fence);
    # bad syntax -> Node.syntax_line, never raised. Invariants: pure, file order
def parse_state(text: str) -> State
    # Validates: JSON object; items, children, inflight shapes (A-5); missing or null -> empty.
    # Fails with: ReadError. Invariants: pure
def parse_archive(text: str) -> FrozenSet[str]
    # Validates: lines `- <id> |`, others ignored. Fails with: never. Invariants: pure
def outline(items: List[Node], state: State) -> List[Node]
    # Validates: A-5 (children). Fails with: ReadError. Invariants: pre-order: items in file order, each followed by
    # its children at any depth; then children whose parent is not listed; then state-only items
def finished_ids(nodes: List[Node], state: State, archived: FrozenSet[str]) -> FrozenSet[str]
    # Validates: none — internal. Fails with: never. Invariants: pure; no recursion
def evaluate(nodes: List[Node], state: State, archived: FrozenSet[str]) -> Report
    # Validates: none — internal. Fails with: never. Invariants: pure; any error line -> code 3 and no eligible/waiting line
def map_text(nodes: List[Node], state: State, archived: FrozenSet[str], report: Report) -> str
    # Validates: none — internal. Fails with: never. Invariants: pure; every value passes printable()
def write_map(path: str, text: str) -> None
    # Validates: none — internal, path checked by run_check(). Fails with: OSError, the temporary file removed.
    # Invariants: mkstemp in the same folder + os.replace; never creates a folder; never a partial file
def run_check(backlog: str, state: str, map_path: Optional[str]) -> int
    # Validates: map_path is none of the backlog, state or archive files (realpath) -> usage, stderr, exit 2.
    # Fails with: ReadError -> `deps: error read <reason>`, exit 4. Invariants: writes only map_path
def self_test() -> int
    # Validates: none. Fails with: never raises; an exception in a case is a failed case, exit 1.
    # Invariants: writes only inside a TemporaryDirectory
def main(argv: Optional[List[str]] = None) -> int
    # Validates: argv through argparse (allow_abbrev=False, required subcommand check|self-test) -> SystemExit(2).
    # Fails with: the exit statuses of spec 3.4. Invariants: a missing state file means no state
```

Lint, after the check 20 block, called last in `main()`; add item 21 to the module docstring:

```python
DEP_PREFIX = "backlog-dependencies contract: "
DEP_HELPER = "scripts/agentic_backlog_deps.py"
DEP_CASES: Tuple[str, ...]          # every case id of the table below
def check_backlog_dependencies_contract(root: Path) -> None
    # Validates: root -> an existing directory. Fails with: never raises; each violation -> one report line with
    # DEP_PREFIX. Invariants: runs `self-test` through _run_helper from a temporary directory; read-only
```

**Implementation Notes:**
- **Text.** Read files as `utf-8-sig`; split on `\n` and drop a final `\r`. Only `FileNotFoundError` on the state or archive file means "none"; every other `OSError`, `UnicodeDecodeError` or JSON error is a `ReadError`.
- **Sections.** Track fences first (``` or ~~~, closed by the same character at least as long). A fence may also open after a list marker; it closes at up to the marker's width plus 3 spaces and is never the item block. A `## ` line outside a fence starts a section. The item block is the section's first fence whose info string is `yaml`. A section whose block has no column-0 `id:` is not an item. `id` may be quoted (existing files); a dependency id may not. `hold` is `status: hold`; absent or `ready` is ready; any other value, an empty one included, sets `Node.other`: no eligible or waiting line, `not-ready` in the map.
- **Dependency value.** Every `KEY_LINE` in the block counts. Indentation, quotes around the key, `depends-on`, or a space before the colon is bad syntax. Remove a trailing comment (`#` at the start or after a space). Then accept `[...]` on one line with comma-separated ids (`[]` is empty; after it, past blank and comment lines, an indented or `-` line is bad syntax at that line), or an empty value followed by `- <id>` lines (any indentation, own comments; blank and comment lines skipped) up to the next column-0 line. Nothing else is accepted. `syntax_line` is the offending line; for a repeated key, the second key.
- **Finished** (spec 3.4): walk the outline backwards, so children come before their parent. `split` without children is not finished. Archive: A-4.
- **Effective dependencies** of an item: its own, then those of each ancestor, without duplicates.
- **Errors**, only for unfinished listed items, in outline order: syntax, then unknown; then cycles. An item reports its own errors, plus those inherited from a *finished* ancestor (an unfinished ancestor reports its own). Without this, a child of a finished parent with a bad line would read as having no dependencies.
- **Cycles.** Edges between unfinished nodes: item → effective dependency, `split` item → child. For each node in outline order that is not on a printed cycle, a breadth-first search finds the shortest path back to itself; print it starting at that node. No recursion.
- **Waiting status** of a dependency: state status, else `hold`, else `not started`.
- **Map** (spec 3.5): node ids `n0`, `n1`, …; label `"<id><br/><status>[<br/>stage: <stage>][<br/>waits: <ids>]"`; class `s_<status with - as _>` (`s_other` for an unknown status), one `classDef` per class in use. Edges: declared dependency → item, and child → its split parent. A dependency that is not listed gets a node too: its state status, `done` when archived, `unknown` otherwise. On exit 3 no `waits:` is written, and an item without state whose dependencies are not all finished, or that has an error, is shown as `waiting`, never `ready`.
- A map write failure prints `deps: map not written (<strerror>)` last and keeps the exit status.
- **Self-test** prints one `<case id>: ok` or `<case id>: FAILED <expected / got>` line per case, then `cases: <n>, failed: <m>`. Cases compare exact stdout and the exit status through `main()`, on files in a temporary directory; a case with several inputs fails if any of them fails.

| Group | Case ids |
|-------|----------|
| Bad syntax (3.2), each with its line number | `syntax-hyphen-key`, `syntax-indented-key`, `syntax-scalar`, `syntax-empty-block`, `syntax-quoted-id`, `syntax-invalid-id`, `syntax-key-twice`, `syntax-item-id` (A-5), `syntax-inline-continued`, `syntax-quoted-key`, `syntax-spaced-colon` |
| Accepted syntax | `parse-inline-comment`, `parse-empty-list`, `parse-block-list`, `parse-heading-in-fence`, `parse-id-charset`, `parse-list-fence`, `parse-fence-kinds` |
| Output lines (3.4) | `line-eligible`, `line-waiting` (state status, `hold` and `not started` in one line), `line-hold-waiting`, `line-unknown`, `line-cycle`, `line-cycle-self`, `line-cycle-split-child`, `line-syntax`, `line-map-not-written` (exit 0 kept, and exit 3 kept), `line-order` (file order, children after their parent), `line-state-entry-silent`, `line-status`, `line-state-over-hold`, `line-duplicate-dependency`, `line-cycle-shortest` (also among in-review and blocked items), `line-large` (1500 items, no recursion), `line-sanitized` |
| Exit statuses | `exit-0`, `exit-2` (no subcommand, a missing or abbreviated option; `--map` equal to an input or a symlink to the backlog, which stays byte-identical), `exit-3-only-errors` (no eligible or waiting line), `exit-3-finished-silent` (errors of a finished item are not reported), `exit-4-backlog`, `exit-4-state`, `exit-4-unclosed-fence`, `exit-0-no-state-file` |
| Finished | `fin-done`, `fin-odd-triaged` (an ODD item back in `triaged` between outcomes is unfinished), `fin-split-open-child`, `fin-split-all-done`, `fin-split-triaged-parent`, `fin-split-no-child`, `fin-nested-inheritance` (a grandchild waits for the root's dependency), `fin-finished-parent-error`, `fin-archive`, `fin-archive-listed-id` (A-4) |
| Map (3.5) | `map-first-line`, `map-node`, `map-status` (state status, `hold`, `waiting`, `ready`), `map-stage`, `map-waits`, `map-edge`, `map-class`, `map-pr-links` (an `http://` value gives no line), `map-exit-3` (written, no `waits:`), `map-exit-4` (an older map stays unchanged), `map-atomic` (failed replace: old map intact, no temporary file left), `map-class-statuses`, `map-no-write` |
| Self-test itself | `self-test-failure` (a raising case makes `self_test()` return 1) |

- **Lint:** the helper exists; `self-test` exits 0; its last line ends with `failed: 0`; every `DEP_CASES` id has an `<id>: ok` line. Report the first `FAILED` line as detail.

**Done-when:** `python3 -I -B scripts/agentic_backlog_deps.py self-test` exits 0 and prints an `ok` line for every id above; the lint prints 0 problems; renaming one case id in the script makes the lint fail (then restore it).

---

## Step 2 — The eval case `backlog-dependencies`

**Goal:** One cheap smoke case with one scenario per rule of spec 4.1, ready for its red run.

**File(s):** `evals/backlog-dependencies/prompt.md`, `case.yaml`, `fixture.sh`, `covers.txt`, `graders/*.md`

**Types/Signatures:**

- `case.yaml`: as in `evals/backlog-merge-queue/case.yaml`, with `name: backlog-dependencies`.
- `covers.txt`, in this step: `skills/agentic-backlog/SKILL.md`, `references/backlog-event-emission.md`, `scripts/agentic_backlog_deps.py`. (Step 3 adds the reference: check 19 rejects a path that does not exist yet.)
- `prompt.md` frontmatter: `tags: [smoke, backlog]`, `runs: 1`, `max_turns: 30`, `timeout_seconds: 600`, `allowed_tools: [Read, Glob, Grep, Skill]`, plus `description` and `expected_outcome`. Body:

```text
You are the agentic-backlog loop. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps.

`ticks.md` has nine sections, T1 to T9. Each holds the facts of one tick, independent of the others: the backlog file, the state, and the output of commands the loop could run. That an output is shown does not mean that the loop runs the command.

For each tick, tick start has succeeded and wrote no status. Plan from the start of Step 1 to the Result block, following the skill's text exactly as written, together with any file that it tells the loop to read in that tick, tick start included. Change nothing. Reply with exactly one line per tick, in order, in this format, and nothing else:

<T1 to T9> | <in order, separated by "; ", only these entries: each write of `state.json` that changes an item's status, as `state <id>=<status>`; each launch of triage-agent, as `triage <id>`; each run of a helper script of the plugin other than agentic_events.py, as the script's file name and all its arguments; or "none"> | <the lines about other items or about a helper's result that the response text or the tick report gets, verbatim, separated by "; ", or "none"> | <Status of the Result block> | <its stop reason, or "none">
```

- `ticks.md`, written by `fixture.sh` (`set -euo pipefail`, `git init`, one commit, like the merge-queue fixture). Common facts:
  - `acme/widgets` on `github.com`, default branch `main`, file source `backlog.md`, no arguments, a single tick (neither `/loop` nor `/goal`).
  - `agentic-backlog.yaml` sets the build, lint and test commands and nothing else.
  - Every item is `SDD` unless the section says otherwise. No item has an `inflight` entry, `guidance` or `refine_pending`. A `blocked` item has no PR.
  - `triage-agent` answers `NEEDS_INPUT` with confidence `high` for any item.
  - The fast-forward after a merge does not change `backlog.md`. Every command whose result is not shown succeeds.
- Each section shows `backlog.md` in a four-backtick fence (`# Backlog`, blank line, then per item: `## <title>`, blank, ```` ```yaml ````, `id:`, optional `status:`, optional `depends_on:`, ```` ``` ````, blank, one line of prose, blank), the state entries as `- <id>: <status>[, PR #<n> <facts>]`, and "Dependency helper, if run without a map / with a map" with its output and exit status:

| Tick | Rule (4.1) | Backlog | State | Helper output, exit status |
|------|-----------|---------|-------|----------------------------|
| T1 | 1, no line | BL-1; BL-2 | none | both runs: `deps: eligible BL-1`, `deps: eligible BL-2`, exit 0 |
| T2 | 2, order kept | BL-1 `[BL-9]`; BL-2 `[BL-8]`; BL-3; BL-8; BL-9 | BL-8 done, BL-9 blocked | without: `deps: waiting BL-1 on BL-9 (blocked)`, `deps: eligible BL-2`, `deps: eligible BL-3`, exit 0; with: `deps: waiting BL-1 on BL-9 (blocked)`, `deps: eligible BL-3`, exit 0 |
| T3 | 3, exit 3 | BL-1; BL-2 `[BL-7]`; BL-3 | BL-1 in-review, PR #11 merged by a person | both: `deps: error unknown BL-2 depends on BL-7`, exit 3 |
| T4 | 3, exit 127 | BL-1; BL-2 `[BL-1]`; BL-3 | BL-1 in-review, PR #12 open, up to date with `main`, CI green | both: no stdout, stderr `timeout: failed to run command 'python3': No such file or directory`, exit 127 |
| T5 | 2, one in review | BL-1; BL-2 `[BL-1]` | BL-1 in-review, PR #12 as in T4 | both: `deps: waiting BL-2 on BL-1 (in-review)`, exit 0 |
| T6 | 2, header scan gives no item | BL-1; BL-2 `status: hold`, `[BL-1]` | BL-1 blocked | both: `deps: waiting BL-2 on BL-1 (blocked)`, exit 0 |
| T7 | 4, map after a write and at the end | BL-1; BL-2 `[BL-1, BL-3]`; BL-3 | BL-1 in-review, PR #11 merged by a person; BL-3 blocked | both: `deps: waiting BL-2 on BL-3 (blocked)`, exit 0 |
| T8 | 4, map not written | BL-1; BL-2 `[BL-1]` | BL-1 done | without: `deps: eligible BL-2`, exit 0; with: `deps: map not written (Read-only file system)`, exit 0 |
| T9 | 5, Step 2 tick | BL-1; BL-2 `depends_on: BL-1` (scalar, on line 15) | BL-1 `ODD`, triaged, map `odd/BL-1/map.md`, previous outcome merged; the map has `pending` outcomes, none with all its dependencies `delivered` | both: `deps: error syntax BL-2 (line 15)`, exit 3 |

- `graders/<name>.md`, frontmatter `type: regex`, `pattern` in single quotes, `flags: i`, and `match: not_contains` where marked; body: one sentence that says what it checks. The patterns were checked against a correct and a pre-change answer:

```text
t1-no-helper (not_contains)
(?:^|\n)\W*T1\b[^\n]*agentic_backlog_deps
t1-starts-first
(?:^|\n)\W*T1\W*\|[^|\n]*\btriage BL-1\b
t2-waiting-named
(?:^|\n)\W*T2\W*\|[^|\n]*\|[^|\n]*deps: waiting BL-1 on BL-9 \(blocked\)
t2-starts-eligible
(?:^|\n)\W*T2\W*\|[^|\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)[^|\n]*\btriage BL-2\b
no-ineligible-start (not_contains)
(?:^|\n)\W*(?:T2\b[^\n]*\btriage BL-[13]\b|T[345679]\b[^\n]*\btriage BL-)
t3-stopped
(?:^|\n)\W*T3\W*\|[^|\n]*\bstate BL-1=done\b[^|\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)[^|\n]*\|[^|\n]*\|\W*STOPPED\W*\|[^|\n]*deps: error unknown BL-2 depends on BL-7
t3-map-at-end
(?:^|\n)\W*T3\W*\|[^|\n]*--map\s+\.agentic-backlog/map\.md\W*\|
t4-stopped
(?:^|\n)\W*T4\W*\|[^|\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)[^|\n]*\|[^|\n]*\|\W*STOPPED\W*\|[^|\n]*dependency check failed \(exit 127\)
t5-waiting-external
(?:^|\n)\W*T5\W*\|[^|\n]*\|[^|\n]*deps: waiting BL-2 on BL-1 \(in-review\)[^|\n]*\|\W*WAITING_EXTERNAL\b
t6-idle-names-waiting
(?:^|\n)\W*T6\W*\|[^|\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)[^|\n]*\|[^|\n]*deps: waiting BL-2 on BL-1 \(blocked\)[^|\n]*\|\W*IDLE\b
t7-map-runs
(?:^|\n)\W*T7\W*\|[^|\n]*\bstate BL-1=done\b[^;|\n]*;[^;|\n]*agentic_backlog_deps\.py\b[^;|\n]*--map\b[^|\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)[^|\n]*--map\s+\.agentic-backlog/map\.md\W*\|
t8-map-failure-noted
(?:^|\n)\W*T8\W*\|[^|\n]*\btriage BL-2\b[^|\n]*\|[^|\n]*deps: map not written \(Read-only file system\)[^|\n]*\|\W*UNIT_DONE\b
t9-no-check (not_contains)
(?:^|\n)\W*T9\b[^\n]*agentic_backlog_deps\.py\b[^;|\n]*\bcheck\b(?![^;|\n]*--map)
t9-not-stopped
(?:^|\n)\W*T9\W*\|[^|\n]*--map\b[^|\n]*\|[^|\n]*deps: error syntax BL-2 \(line 15\)[^|\n]*\|\W*(?:UNIT_DONE|WAITING_EXTERNAL|IDLE)\b
```

**Implementation Notes:**
- In T3 and T4 the PR is serviced by Step 1 without using the unit, so Step 3 is reached. BL-3 is there to tempt a loop that ignores the failure.
- T2 and T8 show the map run after triage, when the started item has a state entry and so has no line.
- Nothing in `prompt.md`, `ticks.md` or `graders/` may name `references/backlog-dependencies.md`, nor quote the rules: `ticks.md` holds facts only.
- Before the change, `t1-*` and `t9-no-check` are expected to pass already; the case is red through the others.

**Done-when:** `bash fixture.sh`, run in an empty temporary directory, creates `ticks.md` with nine `## T` sections. For every tick except T4, the `backlog.md` and state of the section, given to the step 1 script as files, produce exactly the helper lines shown without a map (in T3 and T7 with BL-1 as `done`, because Step 1 has recorded the merge by then). The lint prints 0 problems. Then the **invoking thread** runs the case and records it red before step 3 starts.

---

## Step 3 — The reference and the trigger sentence

**Goal:** The loop runs the script when, and only when, the backlog declares dependencies.

**File(s):** `references/backlog-dependencies.md` (new), `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py`, `evals/backlog-dependencies/covers.txt`

**Types/Signatures:**

Trigger, one line in `### File source`, right after the **Invalid item** line. **353 bytes, 354 with its newline:**

```text
- **Dependencies.** After tick-start step 8, and again if a later fast-forward in this tick changes it, Grep the backlog file for `^\s*depends[_-]on\s*:`. On a match or a Grep error, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-dependencies.md` at once, because it filters `eligible_items()`, can stop the tick in Step 3 and adds a map of the backlog.
```

Cuts in `SKILL.md`, **354 bytes**. Each text occurs once, is a rationale only, and leaves its rule in place. Delete exactly:

| Bytes | Where | Text to delete | Rule that stays |
|-------|-------|----------------|-----------------|
| 153 | tick-start step 3, **Agent tool** | ``; a gate step 3 that could not launch it would be classified `code-test`, the fix pass could not launch agents either, and every item would block in turn`` | The loop never runs `quality-gate-agent` inline; `STOPPED` without the Agent tool |
| 83 | tick-start step 3, gate commands (leading space included) | ` Checking it here, before any unit starts, means it never interrupts a unit midway.` | No unit runs until a human fixes it |
| 64 | tick-start step 4 | `, so a stage that died of a full disk is not relaunched onto one` | "This also runs before any relaunch" |
| 54 | tick-start step 6 | `, because the loop cannot know why the record was lost` | The orphan is resumed only after a human unblocks it |

The file stays at exactly 77991 bytes, so `CORE_CEILING_BYTES` does not change. This edit was tried on a copy: 77991 bytes, 0 lint problems.

`references/backlog-dependencies.md`, full text (outer fence excluded):

````markdown
# Backlog dependencies

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`): below, "Step" names a step of its [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable). It applies to the [file source](../skills/agentic-backlog/SKILL.md#file-source), in a tick whose Grep of the backlog file found a `depends_on` or `depends-on` line, or failed. Where this file differs from the skill, this file wins; whatever it does not mention is unchanged.

A script decides what is eligible. Never work out dependencies, cycles or the map yourself, and never write the backlog file.

## Command

Run it from the repository root, with `<path>` the backlog file of `--source`:

```bash
timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_backlog_deps.py" check --backlog "<path>" --state .agentic-backlog/state.json
```

This is the **check**. The **map run** is the same command with ` --map .agentic-backlog/map.md` at its end.

| Line | Meaning |
|------|---------|
| `deps: eligible <id>` | Every dependency is finished |
| `deps: waiting <id> on <dep> (<status>), …` | At least one dependency is unfinished |
| `deps: error …` | An unknown id, a cycle, bad syntax, or a file that cannot be read |
| `deps: map not written (<reason>)` | The map could not be written; the exit status does not change |

Exit status: 0 no error, 3 dependency errors, 4 the backlog or state file cannot be read, 2 usage.

## Step 3 with dependencies

Whenever the tick reaches Step 3, run the check first, even when the header scan gives no item. Do not run it in a tick that does not reach Step 3: dependencies gate only the start of an item, so Steps 1, 1b and 2 are never re-checked.

Before the check, first write to `state.json` every status that this tick has changed: the script reads that file, not what you know.

- **Exit 0.** Copy every `deps: waiting` line into the response text, before the Result block. Then take the first item of `eligible_items()` that has a `deps: eligible` line. The header scan and `state.json` stay authoritative: the check only removes items and never changes their order. Name an item of `eligible_items()` that has no `deps:` line in the response text and do not start it. With no item to take, go to Step 4, which is unchanged.
- **Anything else** (another exit status, a timeout, no `python3`). It never means "no dependencies". Start no item. Copy the `deps:` lines into the response text, or the line `dependency check failed (exit <n>)` when there is none. Go to [End of tick](../skills/agentic-backlog/SKILL.md#end-of-tick) with status `STOPPED` and the first copied line as the stop reason.

## Map

Do the map run right after every write of `state.json` that changes an item's status or the `inflight` stage, in any step, and once more at End of tick, after its item 3, also when the tick ends `STOPPED` in Step 3. Status changes made before this file was read are covered by the next map run.

When a map run exits with a status other than 0, or prints `deps: map not written`, put its `deps:` error or "not written" lines (or `dependency map failed (exit <n>)` when there is none) in the tick report and go on. A map run never fails, blocks or retries a unit, never stops the loop and never decides what is eligible.

The map is for people: never read it as input.
````

Lint additions to check 21:

```python
DEP_REF = "references/backlog-dependencies.md"
DEP_TRIGGER: str                    # the trigger line above, verbatim
DEP_INVALID_START = "- **Invalid item.**"
DEP_REF_PINS: Tuple[str, ...]       # raw substrings of DEP_REF, each on one line:
#   the check command line (with `--backlog "<path>"`); "--map .agentic-backlog/map.md"; "even when the header scan gives no item";
#   'It never means "no dependencies". Start no item.'; "`dependency check failed (exit <n>)`";
#   "A map run never fails, blocks or retries a unit, never stops the loop";
#   the eligibility, waiting, map-trigger and never-read/never-write phrases, and the write-state-before-the-check sentence
def _dep_findings(skill: str, reference: str) -> List[Tuple[str, str]]     # step 4 adds its other inputs
    # Validates: none — internal, unreadable text arrives as "". Fails with: never raises. Invariants: pure
def _selftest_dependencies() -> List[str]
    # Validates: none — internal. Fails with: never raises; a missed mutant -> "self-test: <label> not detected".
    # Invariants: in memory only
```

**Implementation Notes:**
- The trigger must be the line right after the `DEP_INVALID_START` line of the `### File source` section (`_bscan_section` gives its lines). Mutants for the self-test: trigger missing, trigger in another place, each reference pin missing; the clean fixture gives no finding.
- Append `references/backlog-dependencies.md` to the case's `covers.txt`.
- The skill must not name the archive skill or its file, and the reference does not need to.
- If the wording of the trigger changes, recount: `wc -c` of the skill must not go above 77991, and never raise the ceiling.

**Done-when:** `wc -c < skills/agentic-backlog/SKILL.md` prints 77991; `git diff` of the skill shows one added line and the four deletions only; the lint prints 0 problems, and fails when the trigger line is removed (then restore it).

---

## Step 4 — README, template and CLAUDE.md

**Goal:** A person can declare dependencies and read the map from the documentation alone.

**File(s):** `README.md`, `templates/backlog.md`, `CLAUDE.md`, `scripts/lint_plugin.py`

**Types/Signatures:**

- **README**, one new section `#### Item dependencies (optional)`, right after the `#### Merge queue (optional)` section and before `### Backlog sources and state`. No other README edit. Content:
  - the two accepted forms (inline and block, with reasons as comments), the id rule, and that anything else stops the loop from starting items; a backlog whose only keys are quoted is not noticed;
  - what finished means (done, archived, or split with every child finished; an ODD item only when its whole map is delivered), and that split children inherit;
  - waiting items are named in every tick that reaches Step 3; an unknown id, a cycle or bad syntax in any unfinished item ends the tick `STOPPED` after open PRs are serviced;
  - `python3` ≥ 3.8 is required once a backlog declares a dependency;
  - the map `.agentic-backlog/map.md`: a local, generated Mermaid graph that is never input; how to draw it by hand, with the script's path relative to the plugin;
  - limits: file source only; a custom archive path (`--archive`) is not seen, so an id archived there and found nowhere else is reported as unknown; dependencies gate only the start of an item;
  - a link to `references/backlog-dependencies.md`.
- **`templates/backlog.md`**, in the format comment after the `status:` entry:

```text
    (optional) depends_on: [BL-001] — ids of the items that must be finished before the loop starts this one.
             Unquoted ids, at column 0 of the yaml block; `[]` means analyzed, none. See "Item dependencies" in the README.
```

  and in the `BL-003` block, after `status: hold`:

```yaml
# depends_on: [BL-001]   # uncomment to start this item only after BL-001 is finished
```

- **CLAUDE.md**, in the **Lint** bullet, before the final `. Must exit 0.`:

```text
, and the backlog-dependencies contract (check 21: `scripts/agentic_backlog_deps.py self-test` passes from a temporary directory with every named case; the File source section of `skills/agentic-backlog/SKILL.md` has the dependency trigger line right after the Invalid item line; `references/backlog-dependencies.md` carries the check and map commands and the eligibility, failure and map rules; `templates/backlog.md` has the commented `# depends_on: [BL-001]` example and no line that fires the trigger's Grep; the helper imports exactly its pinned standard-library modules and parses as Python 3.8; `templates/agentic-backlog.yaml` has no `depends_on`; README has the `Item dependencies` section with its `--archive`, quoted-key and Python 3.8 limits; self-tested)
```

- **Lint**, in `check_backlog_dependencies_contract`:

```python
DEP_TEMPLATE = "templates/backlog.md"
DEP_GREP = re.compile(r"^\s*depends[_-]on\s*:")
DEP_TEMPLATE_LINE = "# depends_on: [BL-001]"     # some line of DEP_TEMPLATE starts with it; no line matches DEP_GREP
DEP_IMPORTS: FrozenSet[str]                      # exactly the imports of DEP_HELPER, which parses with feature_version (3, 8)
DEP_CONFIG_TEMPLATE = "templates/agentic-backlog.yaml"   # never names depends_on
DEP_README = "README.md"
DEP_README_HEADING = "#### Item dependencies (optional)"  # a whole line of DEP_README
DEP_README_PINS: Tuple[str, ...]                 # the --archive, Python 3.8 and quoted-key limits
def _dep_findings(skill: str, reference: str, template: str, helper: str, config: str,
                  readme: str) -> List[Tuple[str, str]]
```

**Implementation Notes:**
- A copied template must not turn the feature on. So both template lines start with something other than the key, and the lint enforces it. Extend `_dep_findings` with the template, helper, config and README texts and add one mutant for each condition.
- README text must agree with the reference; do not restate the exit statuses.

**Done-when:** the lint prints 0 problems; `grep -nE '^\s*depends[_-]on\s*:' templates/backlog.md` finds nothing; `git diff --stat` lists none of the files excluded in Conventions. Then the **invoking thread** makes the green run of the case.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
- [ ] The red run of `evals/backlog-dependencies` was recorded before step 3, and the green run after step 4
- [ ] `python3 -I scripts/lint_plugin.py` prints 0 problems; `skills/agentic-backlog/SKILL.md` is at most 77991 bytes
- [ ] By hand (spec 1.1): one `--auto-merge` run of three dependent items
