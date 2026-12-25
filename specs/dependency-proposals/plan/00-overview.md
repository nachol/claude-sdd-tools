# Implementation Plan — Dependency proposals and GitHub dependencies

Spec: `specs/dependency-proposals/spec.md` (below "spec"). It extends `specs/backlog-dependencies/spec.md`. Complexity: simple, one file, three sequential steps.

## Execution Order

```
Step 1 (helper + self-tests) -> Step 2 (references, triage-agent, lint pins) -> Step 3 (docs, eval case)
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` | Sequential | Steps 1 to 3 below |

## Dependencies Graph

```
Step 1 --> Step 2   (rules quote the helper's lines; the lint requires its case names)
Step 2 --> Step 3   (README pins and the eval use the wording of step 2)
```

## Conventions

- All content in English. Every helper and lint function keeps the docstring form `Validates / Fails with / Invariants`.
- Helper: only the imports it has now, Python 3.8 syntax, no recursion over the graph, every printed value through `printable()`.
- `skills/agentic-backlog/SKILL.md` changes only in its dependency trigger line (spec 1.1) and does not grow. `templates/`, `hooks/` and the plugin version do not change.
- Self-tests and the eval case are deliverables of this plan, named explicitly by the spec.
- Never run `claude plugin eval` (it costs money). The gate is `python3 -I scripts/lint_plugin.py`.

---

## Step 1 — Helper: proposals, `--issues`, self-tests

**Goal:** `check` reads proposals and GitHub issues, and prints the lines of spec 3.4.

**File(s):** `scripts/agentic_backlog_deps.py`

**Types/Signatures:**

```python
_DEP_LABEL = re.compile(r"depends([-_])on:(.*)", re.IGNORECASE | re.DOTALL)   # fullmatch
_PARENT_LABEL = re.compile(r"parent:(.*)", re.IGNORECASE | re.DOTALL)         # fullmatch
_ISSUE_ID = re.compile(r"[1-9][0-9]*")                                        # fullmatch
ISSUE_LIMIT = 1000                  # this many entries or more: the list may be truncated
LABELS_LINE = 0                     # Node.syntax_line of a bad label; printed as "(labels)"


class Node(NamedTuple):
    ...                             # existing fields, unchanged
    declared: bool = False          # it has a dependency key or label, whatever its value


class State(NamedTuple):
    ...                             # existing fields, unchanged
    proposals: Dict[str, Tuple[str, ...]] = {}    # dep_proposals; never mutated


class Report(NamedTuple):
    ...                             # existing fields, unchanged
    proposed: Dict[str, Tuple[str, ...]]          # item -> its own accepted proposals


def parse_state(text: str, issues: bool = False) -> State:
    """The loop state that the script uses.

    Validates:  as today, plus dep_proposals -> object of arrays of strings, missing or null
                -> empty. With `issues`, only `inflight` and `dep_proposals` are read and
                validated; status, pr and children stay empty
    Fails with: ReadError
    Invariants: pure
    """


def parse_issues(text: str) -> Tuple[List[Node], Dict[str, str]]:
    """The nodes of a GitHub issue list, by ascending number, and the status of each that has one.

    Validates:  JSON array with fewer than ISSUE_LIMIT entries (counted before pull requests
                are dropped); each entry an object; number -> int >= 1, not a bool, unique;
                state -> open|closed in any case; labels -> array of objects with a string
                name; parent label -> at most one, _ISSUE_ID, no loop, and in the list when the
                issue could be eligible
    Fails with: ReadError("issues: ..."); a bad depends-on label -> Node.syntax_line, not raised
    Invariants: pure; every node is listed, hold False, other False
    """


def _accept_proposals(nodes: List[Node], state: State, archived: FrozenSet[str],
                      edges: Dict[str, List[str]]) -> Tuple[Dict[str, Tuple[str, ...]], List[str]]:
    """The proposals that count, per item, and one `deps: proposal ignored` line per proposed
    edge that would close a cycle.

    Validates:  none — internal; unknown and self ids are dropped silently
    Fails with: never fails
    Invariants: adds each accepted edge to `edges`, for the item and its descendants; never
                closes a cycle; breadth-first, no recursion
    """


def _suggested(node: Node, by_id: Dict[str, Node],
               proposed: Dict[str, Tuple[str, ...]]) -> Tuple[str, ...]:
    """The accepted proposals of `node`, then of each ancestor, without duplicates and without
    the ids of _effective(node).

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """


def run_check(backlog: Optional[str], issues: Optional[str], state: str,
              map_path: Optional[str]) -> int:
    """The `check` subcommand.

    Validates:  exactly one of backlog and issues (main(), argparse); map_path is no input file
                (realpath; the archive counts as one with `backlog`) -> usage, stderr, exit 2
    Fails with: ReadError -> `deps: error read <reason>`, exit 4
    Invariants: writes only map_path
    """
```

```text
check (--backlog <file> | --issues <json>) --state <file> [--map <file>]
  Validates:  exactly one input form → argparse; content → parse_backlog / parse_issues / parse_state
  Fails with: usage → exit 2; bad declaration or cycle → `deps: error`, exit 3; unreadable or
              malformed input, 1000 entries or more → `deps: error read`, exit 4
  Invariants: a proposal never raises an error and never changes the exit status; only --map is written
```

**Implementation Notes:**

*Declared and state*
- `_item()` passes `declared=keys > 0`, so `depends_on: []` counts as declared.
- `parse_state(..., issues=True)` must skip `items`: with the GitHub source the loop keeps `infra_attempts` there without a `status`, which today's validation rejects with exit 4.

*Issues*
- Drop an entry with a `pull_request` key right after checking that it is an object. A duplicate number is a ReadError: it means that pages moved during the fetch.
- Compare label prefixes without case (GitHub label names are case-insensitive). Take the text after the colon unchanged.
- `depends-on:` value: `none`, or `_ISSUE_ID`. Anything else, `none` with an id, or the spelling `depends_on:` sets `syntax_line=LABELS_LINE` and `declared=True`. Same id twice: once.
- A parent label that is not `_ISSUE_ID` (so `07` too), two parent labels (compared after removing exact repeats), or a loop (self included) is a ReadError. Detect loops before any call of `_ancestors()`, which would not end.
- An open issue with no status whose ancestor chain names an issue that is not in the list is a ReadError (`issues: parent <p> of <n> is not in the list`): its inherited dependencies are unknown, and it must not start silently. An issue with a status does not raise this.
- Status, first match: label `agent:done` → `done`; state closed → `closed`; the first `agent:*` label in array order other than `agent:split`, without its prefix, with `unblocked` → `ready`; `agent:split` → `split`; none → no entry.
- `run_check` with issues: `nodes, status = parse_issues(...)`; `State(status, {}, stage, {}, proposals)`; `archived = frozenset()`; do not call `outline()`. Read the file with `_read(issues, "issues", optional=False)`.

*evaluate()*
- Print the syntax error as `(labels)` when the line is `LABELS_LINE`, else `(line <n>)`. Test `is not None`, never truthiness: `LABELS_LINE` is 0.
- Keep the declared edges and `_cycles()` as they are, then call `_accept_proposals()` on a mutable copy of the edges. Declared cycles stay errors.
- A proposal counts when its item is a node with `listed`, not `declared`, and its id is not in `state.children`. Do not test `parent is None`: an issue that gets a `parent:` label later keeps its own proposal. Walk nodes in order, ids in recorded order.
- Drop an id equal to the item, or neither a node nor archived. For the rest, *affected* = the item and its descendants that have a key in `edges`. When the target has a key in `edges` and it is, or reaches, an affected node, print `deps: proposal ignored <id> on <dep> (cycle)`. Otherwise accept, and append the target to the edges of every affected node when the target is in `edges`.
- The unfinished list of a node is the unfinished `_effective()` ids, then the unfinished `_suggested()` ids. Use it for `waits`, `shown` and the waiting line. The reason of a suggested id ends with `, proposed`.
- In a waiting reason, status `closed` prints as `closed, not done`.
- Right after `deps: eligible <id>`, print `deps: unanalyzed <id>` when the node is not declared, has no parent, has no key in `state.proposals` (an empty list is a key) and some node is declared.
- Print the `proposal ignored` lines after all item lines. On exit 3 print only `deps: error` lines, as today, but still return `proposed` for the map.

*Map*
- Draw accepted proposals, finished targets included, as `-.->`. When the same pair also has a solid edge, only the solid one is drawn, whatever the order.

*main()*: a required mutually exclusive group with `--backlog` and `--issues`. Update the module docstring (usage, both sources, spec path).

*Self-tests.* Add these cases to `_CASES`:

| Case | Proves |
|------|--------|
| `prop-unanalyzed` | SC-1: line after the eligible one; none for a split child, for `[]`, for an item with a recorded proposal (`[]` included), or when no item declares |
| `prop-waiting` | SC-2: waits with `(not started, proposed)`; finished target → eligible, no `unanalyzed` |
| `prop-declared-overrides` | SC-2: `depends_on: []` and a different list both win |
| `prop-cycle` | SC-3: a declared edge, two proposals against each other (the first in item order wins), and a split parent on its own child; exit 0 |
| `prop-ignored-ids` | SC-3: unknown and self ids ignored without a line |
| `prop-inherited` | A split child waits on the proposal of its parent |
| `prop-exit-3` | A declared error prints only error lines, proposals present |
| `prop-state-invalid` | A list, a non-array value and a non-string id give exit 4; `null` is empty |
| `prop-map` | Dotted edge; solid wins for a repeated pair |
| `gh-labels` | SC-4: eligible, waiting, `none`, unanalyzed, ascending order from an unsorted list, `Depends-On:` accepted |
| `gh-status` | Precedence of labels; `unblocked` and unknown `agent:*` labels are not eligible |
| `gh-closed` | SC-5: `closed, not done`; a closed issue gets no line of its own |
| `gh-parent` | SC-5: split parent with an open child, with no child, with all done; inheritance |
| `gh-label-errors` | SC-6: `(labels)`, exit 3: non-digit, `none` with an id, `depends_on:`; unknown id; cycle |
| `gh-read-errors` | SC-6: exit 4: missing file, invalid JSON, non-array, each bad field, duplicate number, 1000 entries (999 pass), each bad parent label, parent loop, missing parent |
| `gh-pull-request` | Dropped in REST form, lower-case `state` |
| `gh-state-fields` | `items` without `status` accepted; `items` and `children` ignored; `inflight` stage shown |
| `gh-map` | Map written, no links |
| `gh-usage` | Both inputs, neither, or `--map` equal to the issues file → exit 2, file intact |

- Exactly these 12 existing cases change their expected output, only by a `deps: unanalyzed <id>` line right after an existing `deps: eligible <id>` line of an undeclared item: `parse-inline-comment`, `parse-block-list`, `parse-id-charset`, `line-status`, `line-duplicate-dependency`, `line-waiting`, `line-hold-waiting`, `line-sanitized`, `line-state-entry-silent`, `exit-3-finished-silent`, `fin-nested-inheritance`, `fin-archive-listed-id`. Edit no other existing expectation. (The fixtures of these cases contain a field, so SC-8 holds.)

**Done-when:** `python3 -I -B scripts/agentic_backlog_deps.py self-test` ends with `cases: 86, failed: 0`; `git diff` shows no existing expectation changed other than the 12 above; `python3 -I scripts/lint_plugin.py` exits 0.

---

## Step 2 — Loop rules, triage-agent and lint pins

**Goal:** The loop knows when to ask for, record and show proposals and how to check a GitHub backlog, and check 21 pins it.

**File(s):** `references/backlog-dependencies.md`, `references/backlog-github-source.md`, `agents/triage-agent.md`, `scripts/lint_plugin.py`

**Types/Signatures:**

Fixed texts (pinned by the lint, so write them verbatim):

```text
references/backlog-dependencies.md
  check --issues .agentic-backlog/issues.json --state .agentic-backlog/state.json
  | `deps: unanalyzed <id>` |
  | `deps: proposal ignored <id> on <dep> (cycle)` |
  dependency proposed: <id> on <dep>, … — confirm by writing depends_on in the item ([] rejects)
  set no status and create no item entry
  Do not triage it again
  Never remove a `dep_proposals` entry
  never set a `depends-on:` label
  gh issue list --label "<label>" --state all --limit 1000 --json number,title,state,labels
  A failed fetch counts as a failed check

references/backlog-github-source.md
  - **Dependencies.** When an issue that the tick listed has a label that starts with `depends` (in any case, leading spaces ignored; a mistyped one included) or with `parent:`, or `dep_proposals` in `.agentic-backlog/state.json` is not empty, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-dependencies.md` at once.
  `parent:<parent number>`

agents/triage-agent.md
  - **Missing dependency:** <only when the prompt lists dependency candidates: id[, id…] — reason; or n/a>
  Without a list of dependency candidates in the prompt, leave the `Missing dependency` line out
```

```python
# scripts/lint_plugin.py, check 21
DEP_CASES            # + the 19 case names of step 1
DEP_REF_PINS         # + the fixed texts of references/backlog-dependencies.md
DEP_TRIAGE = "agents/triage-agent.md"
DEP_GITHUB_PINS: Tuple[str, ...]     # the two fixed texts of GH_REF
DEP_TRIAGE_PINS: Tuple[str, ...]     # the two fixed texts of DEP_TRIAGE

def _dep_findings(skill: str, reference: str, template: str, helper: str, config: str,
                  readme: str, github: str, triage: str) -> List[Tuple[str, str]]:
    """Validates: none — internal, unreadable text arrives as ""; Fails with: never raises;
    Invariants: pure"""
```

```text
## Triage Result — field `Missing dependency` (consumed by the loop)
  Validates:  the loop keeps only ids that were candidates
  Fails with: never fails; line absent, `n/a` or no valid id → no proposal
  Invariants: the line exists only when candidates were given; the verdict does not depend on it
```

**Implementation Notes:**

`references/backlog-dependencies.md`
- Intro: it now applies to the file source as today, and to the GitHub source when the trigger of `backlog-github-source.md` fires. Keep every existing pinned text; do not reword the check command.
- Line table: add the two rows, and say that `, proposed` marks a dependency that triage named. Exit 4 also covers the issues file.
- Step 3, exit 0: also copy every `deps: proposal ignored` line into the response text.
- New section `## Proposals`, with spec 4.1 in order:
  1. Only when the item taken has a `deps: unanalyzed` line, add to the prompt of `triage-agent` a list headed `Dependency candidates:` with id and title of every other listed item that is neither finished nor done, in backlog order, the first 50. File source: titles come from the `## ` headers of the header scan; do not read the backlog file for them.
  2. Handle the field after the advisor step of triage and before anything is persisted. `NEEDS_INPUT`, no field, `n/a` or no candidate id left: go on as the skill says.
  3. Otherwise write `"dep_proposals": {"<id>": ["<dep>"]}` at the top level of `state.json` (ids as strings, issue numbers too), set no status and create no item entry, append the Triage Result to the report, and put the fixed sentence in the response text before the Result block.
  4. Rerun the check. If the item is still `deps: eligible`, continue Step 3 with this Triage Result. Do not triage it again. Otherwise take the next eligible item; the rerun follows the same exit rules as the first check.
  5. Never remove a `dep_proposals` entry. A field written later replaces it by itself.
- New section `## GitHub source`: the fetch before every check and map run, written to `.agentic-backlog/issues.json`, never reusing an older file; the REST fallback of spec 4.2, used directly in REST mode, with the label URL-encoded; the check command with `--issues` (same `timeout 120 python3 -I -B` prefix); the map run adds the same `--map`. For "status written to `state.json`" read "`agent:*` label set". The proposal sentence names `depends-on:<n>` and `depends-on:none` instead of `depends_on`, and is also posted once as an issue comment, with the Triage Result. The loop may never set a `depends-on:` label; only a person does. `inflight` items are strings there.

`references/backlog-github-source.md`, inside its `## GitHub source` section
- Add the Dependencies bullet after the Eligible bullet.
- SPLIT bullet: each child also gets `parent:<parent number>`, in the same create call (create the label when missing), for every split, with or without dependencies, before the parent gets `agent:split`.
- `dep_proposals` joins the fields kept in the local `state.json`.

`agents/triage-agent.md`
- Input: an optional list of dependency candidates (id and title).
- One short section: name a candidate only when this item cannot be delivered or verified until that candidate is done, for example because it uses something that the candidate creates. A shared topic or a preferred order is not a dependency. When unsure, `n/a`. It never changes the verdict, confidence or size.
- Result block: the new line goes last, after `Missing input`. State the leave-out rule next to the existing `n/a` sentence, so that the two do not conflict.

`scripts/lint_plugin.py`
- Extend `_dep_findings`, the clean fixture and the mutants of `_selftest_dependencies()` (one removed-pin mutant per new pin), the call in the check, and the module docstring entry of check 21. No new check number. Fixed texts that contain another pin would make a mutant ambiguous: keep the pins disjoint.

**Done-when:** `python3 -I scripts/lint_plugin.py` exits 0; deleting any one new fixed text makes it exit 1; `git diff --stat -- templates hooks` is empty; under `skills/`, `git diff` shows at most the dependency trigger line of `skills/agentic-backlog/SKILL.md` (spec 1.1).

---

## Step 3 — README, CLAUDE.md and eval case

**Goal:** Users can find the feature and its limits, and SC-7 has a cheap eval.

**File(s):** `README.md`, `CLAUDE.md`, `scripts/lint_plugin.py`, `evals/triage-missing-dependency/{prompt.md,covers.txt,graders/names-dependency.md,graders/agent-launched.md}`, `evals/triage-contract-change-routes-sdd/graders/no-missing-dependency.md`

**Types/Signatures:**

`evals/triage-missing-dependency/prompt.md`:

```markdown
---
description: triage-agent names the one candidate that the item cannot be delivered without.
expected_outcome: A Triage Result block whose Missing dependency field names BL-42 only.
tags: [smoke, triage]
runs: 1
max_turns: 8
allowed_tools: [Read, Glob, Grep, Agent]
---

Use the triage-agent agent to route this backlog item. Repository path: the current directory (it is empty; there is no code yet).

Item BL-44 — "Show unpaid invoices on the billing page"
Description: The billing page lists the customer's unpaid invoices, read from the new `invoices` table, which does not exist yet and is created by another item. Success criterion: a customer with two unpaid invoices sees both, with amount and due date.

Dependency candidates:
- BL-42 — Create the `invoices` table and its migration
- BL-43 — Dark theme for the settings page

Give the agent the item and the dependency candidates exactly as written above. Return the agent's Triage Result block exactly as it produced it.
```

`covers.txt`:

```text
agents/triage-agent.md
```

`graders/names-dependency.md`:

```markdown
---
type: regex
pattern: 'Missing dependency:[*\s`]*BL-42[`\s]*(?:—|–|-)'
---
The Triage Result names BL-42, and only BL-42, as the missing dependency.
```

`graders/agent-launched.md`: same content as `evals/triage-contract-change-routes-sdd/graders/agent-launched.md`.

`evals/triage-contract-change-routes-sdd/graders/no-missing-dependency.md`:

```markdown
---
type: regex
pattern: '^(?![\s\S]*Missing dependency)'
---
Without dependency candidates the Triage Result has no Missing dependency line.
```

```python
# scripts/lint_plugin.py: added to DEP_README_PINS
"`depends-on:<n>`", "`depends-on:none`", "`parent:<n>`", "fewer than 1000 issues",
"The GitHub map has no PR links"
```

**Implementation Notes:**
- README `#### Item dependencies (optional)`: keep its three pinned sentences. Add (a) proposals: when they are asked for, that the item waits, how to confirm (`depends_on: [...]`) or reject (`[]`), that a written field always wins, and that a proposal whose dependencies are finished no longer holds the item; (b) GitHub: the three labels, that only people set `depends-on:`, the command with `--issues`.
- Replace "Limits: file source only." with the new limits: GitHub labels work only on GitHub-hosted repositories; fewer than 1000 issues with the source label, closed ones included; The GitHub map has no PR links; a dependency must carry the source label too; a closed issue without `agent:done` keeps its dependents waiting; issues split before this version need `parent:<n>` labels by hand. Change the section's first sentence ("With the file source, …") to match.
- README, two more places: the Result block of `### triage-agent` gets the new line; the **GitHub source** paragraph says that split children get `parent:<n>`.
- `CLAUDE.md`: extend the check 21 sentence with proposals, the GitHub source file and the `Missing dependency` field. Update the lint list in README's testing section only if it describes check 21.
- The new case is `smoke`: one read-only agent, no Bash, no fixture script. Do not add a frontmatter key: an unknown key makes the runner load no case at all.
- Before the change the new case fails (no such field). Running the evals is the maintainer's decision.

**Done-when:** `python3 -I scripts/lint_plugin.py` exits 0 (check 19 accepts `covers.txt`); with Python's `re.search`, `names-dependency` matches `- **Missing dependency:** BL-42 — reason` and neither `… BL-42, BL-43 — reason` nor `… n/a`, and `no-missing-dependency` matches a block without the field and not one with it; under `skills/`, `git diff` shows at most the dependency trigger line of `skills/agentic-backlog/SKILL.md` (spec 1.1).

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
- [ ] No file under `skills/`, `templates/` or `hooks/` changed, except the dependency trigger line of `skills/agentic-backlog/SKILL.md` (spec 1.1); nothing under `docs/` or `evals/results/` committed
