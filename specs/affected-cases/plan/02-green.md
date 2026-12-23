# Phase 2 — Green (Sequential)

Starts when `specs/affected-cases/red-green.md` holds both red results. Each text block below is inserted exactly as shown, indentation included.

---

## Step 2.1 — The selection helper

**Goal:** A deterministic decision, full run or selected cases, from committed content only.

**File(s):** `scripts/agentic_affected_cases.py` (create)

**Types/Signatures:**

```python
BUILTIN_FULL_PATHS: Tuple[str, ...] = ("agentic-backlog.yaml", ".claude-plugin/plugin.json")
PROTECTED_PREFIXES: Tuple[str, ...] = ("skills/", "agents/", "references/")
CASE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")      # fullmatch
TAG_ITEM = re.compile(r"[A-Za-z0-9_.:/-]+")                # fullmatch (A-4)
CASE_FILES: Tuple[str, ...] = ("prompt.md", "case.yaml")
COVERS = "covers.txt"
RESULTS = "results"
GIT_TIMEOUT_S = 30
PREFIX = "affected cases: "
CONFIG_PREFIX = "config: invalid commands.affected_cases ("
EXIT_OK, EXIT_USAGE, EXIT_CONFIG, EXIT_IO = 0, 2, 3, 4


class ConfigError(Exception):
    """str(exc) is the <reason> of spec 3.6."""


class GitError(Exception):
    """str(exc) is the <message> after 'io error: '."""


class Config(NamedTuple):
    command: str
    cases_dir: str                    # always ends in "/"
    tag: Optional[str]
    no_case_paths: Tuple[str, ...]
    full_paths: Tuple[str, ...]       # BUILTIN_FULL_PATHS first


class Case(NamedTuple):
    name: str
    suite: Optional[bool]             # None: the tags cannot be read


class Snapshot(NamedTuple):
    cases: Dict[str, Case]
    bad_layout: Tuple[str, ...]       # sorted paths for reason 3


class Decision(NamedTuple):
    reason: Optional[str]             # None: a subset
    run: Tuple[str, ...]
    skip: Tuple[str, ...]


def shown(text: str) -> str: ...
def valid_entry(entry: str) -> bool: ...
def matches(entry: str, path: str) -> bool: ...
def overlaps(entry: str, folder: str) -> bool: ...
def read_command(stream: BinaryIO) -> str: ...
def build_config(command: str, cases_dir: str, tag: Optional[str],
                 no_case_paths: List[str], full_paths: List[str]) -> Config: ...
def git(*args: str) -> bytes: ...
def split_z(data: bytes) -> List[str]: ...
def parse_meta(path: str, text: str) -> Tuple[Optional[str], Optional[Tuple[str, ...]], bool]: ...
def read_snapshot(rev: str, config: Config) -> Snapshot: ...
def parse_covers(data: bytes) -> Optional[Tuple[str, ...]]: ...
def read_covers(base: str, config: Config, cases: Dict[str, Case]) -> Dict[str, Tuple[str, ...]]: ...
def decide(changed: List[str], config: Config, base: Snapshot, head: Snapshot,
           covers: Dict[str, Tuple[str, ...]]) -> Decision: ...
def script_text(command: str, names: Tuple[str, ...]) -> str: ...
def write_script(path: str, text: str) -> None: ...
def main(argv: Optional[List[str]] = None) -> int: ...
```

```text
shown
  Validates:  none — any text
  Fails with: never fails
  Invariants: pure; every character outside U+0020..U+007E becomes "?"
valid_entry, matches, overlaps
  Validates:  the entry syntax of spec 3.2; overlaps compares without the final "/" and is true when the
              entry equals the folder, lies under it, or is a folder entry that contains it
  Fails with: never fails
  Invariants: pure
read_command
  Validates:  none — build_config validates the result
  Fails with: OSError (main maps it to exit 4)
  Invariants: UTF-8 with surrogateescape; strips exactly one trailing "\n"
build_config
  Validates:  the rules of spec 3.6, in table order; the first failure wins; within a rule: cases_dir,
              then no_case_paths, then full_paths, in argument order
  Fails with: ConfigError(<reason>), entries passed through shown()
  Invariants: pure
git
  Validates:  none — internal arguments; encoded as UTF-8 with surrogateescape
  Fails with: GitError: missing git, timeout after GIT_TIMEOUT_S, or a non-zero exit, with shown() of the
              first stderr line
  Invariants: no shell, no retry, stdin closed; only read-only git commands
parse_meta(path, text) -> (name, tags, tags_ok)
  Validates:  prompt.md: the frontmatter between a first line "---" and the next "---"; case.yaml: top-level
              keys only; name a plain or quoted scalar; tags as in A-4
  Fails with: never fails; unreadable tags give (name, None, False)
  Invariants: pure
read_snapshot
  Validates:  names, layout, name and tags per spec 3.4 reason 3 and A-1 to A-4; tags only when a tag is configured
  Fails with: GitError
  Invariants: reads <rev> only; a missing cases folder gives no cases
parse_covers
  Validates:  spec 3.2; returns None for undecodable text, no entry, or any invalid entry
  Fails with: never fails
  Invariants: pure
read_covers
  Validates:  none — internal; cases = the base cases
  Fails with: GitError
  Invariants: reads the base only; a case without a valid declaration has no key
decide
  Validates:  none — internal, inputs from the functions above
  Fails with: never fails
  Invariants: pure; reasons in the order of spec 3.4; run and skip are sorted, disjoint and together hold
              every suite case at HEAD
write_script
  Validates:  none — internal
  Fails with: OSError (exit 4); the temporary file is removed
  Invariants: temporary file in the same folder, then os.replace
main
  Validates:  argv through argparse (allow_abbrev=False; the options of spec 3.4)
  Fails with: exits 2, 3 and 4 of spec 3.3; never a traceback for a config, git or file error
  Invariants: changes nothing but the --script path; prints nothing on stdout for exits 2 and 4
```

**Implementation Notes:**

- Order in `main`: parse arguments; remove an old script (A-6; a missing file is fine); read stdin; `build_config`; repository root check (A-5); `git merge-base -- <ref> HEAD`; `git diff --no-renames --name-only -z <base> HEAD`; snapshots of the base and `HEAD`; declarations; `decide`; write the script; print. Write the script before printing, so that exit 4 leaves stdout empty.
- `git merge-base` exits 1 with no message when there is no merge base. Use the message `no merge base with <ref>`.
- Read files with `git show <rev>:<path>`, and only paths that `git ls-tree -r -z --name-only <rev> -- <cases_dir without the final "/">` listed.
- Decode every path with UTF-8 and `surrogateescape`. Never use `os.fsdecode`: it depends on the locale.
- `decide`, step 3 of spec 4.1: only declarations of cases that are suite cases at the base **and** at `HEAD` count. A changed path inside the folder of a `HEAD` case that is not a suite case selects nothing.
- `script_text` is the shape of spec 3.4: `rc=0`, then for each name the `echo` line and the subshell line, then `exit $rc` and a final newline. Replace every `{case}`; `CASE_NAME` makes the name safe in the shell.
- When a helper self-test fails, fix the helper. Change the test row only when it contradicts the spec, and record that.

**Done-when:** `python3 -I -B scripts/lint_plugin.py` prints exactly 30 problems with no `self-test` line. `python3 -I -B -c 'import ast,sys; ast.parse(open(sys.argv[1]).read(), feature_version=(3, 8))' scripts/agentic_affected_cases.py` exits 0.

---

## Step 2.2 — Gate reference

**Goal:** Gate steps 2.2, 2.4 and 3 use the selection when, and only when, the key is set.

**File(s):** `references/backlog-quality-gate.md` (modify)

**Types/Signatures:**

**(a) Step 2.2.** Insert directly before the line that starts `      - **Nothing ran.** Applies only when`:

```markdown
      - **Case declarations changed.** Applies only when `commands.affected_cases` is set: record as a fact each `covers.txt` in the cases folder that the diff adds, changes or deletes.
```

**(b) Order.** In the paragraph `**Order of step 2.4.**`, append after its last sentence, `A reused gate ends step 2 after the reuse check.`, on the same line and after one space:

```markdown
When `commands.affected_cases` is set, the selection of **Affected cases** runs between the reuse check and the pre-flight.
```

**(c) Selection.** Insert directly before the line that starts `      **Pre-flight (`commands.preflight` set).**`, with one blank line between them:

`````markdown
      **Affected cases (`commands.affected_cases` set).** When `commands.affected_cases` is unset, skip this block: nothing in it applies. When it is set, a helper compares the unit's diff with what each case declares in its `covers.txt`, read at the merge base so that a unit cannot narrow its own gate, and the gate runs only the cases the unit can affect. Whenever that is not certain it does the **full run**: the test command of step 2.4, exactly as when the key is unset. The fields are `command` (required; one line with `{case}`, which runs one case), `cases_dir` (default `evals`), `tag` (the cases that belong to the suite; unset: every case), `no_case_paths` (changed paths that no case exercises) and `full_paths` (paths that force the full run, besides `agentic-backlog.yaml` and `.claude-plugin/plugin.json`).

      1. Run the selection right after the reuse check and before the pre-flight. A gate that reused the test run has already ended step 2 and runs no selection. From the repository root, with each value in single quotes, `--tag` only when `tag` is set, and one `--no-case-path` or `--full-path` per list entry (`command` is copied from the YAML value by hand, as the `commands.test_summary` pattern is at tick start):

         ```bash
         timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_affected_cases.py" select \
             --base origin/<default> --cases-dir '<cases_dir>' --tag '<tag>' \
             --no-case-path '<entry>' --full-path '<entry>' \
             --script .agentic-backlog/gate/<item>-affected.sh <<'EOF'
         <command exactly as in agentic-backlog.yaml>
         EOF
         ```

      2. Copy its stdout verbatim to the report under gate step 2. With exit 0 it is either the one line `affected cases: full run - <reason>` or these three lines:

         ```text
         affected cases: <k> of <n> suite cases, <c> changed path(s) since <base, 12 characters>
         run: <names sorted, separated by ", ", or "none">
         skip: <names sorted, separated by ", ", or "none">
         ```

         The reasons are `full-run path changed: <path>`, `case left the suite: <name>`, `unsupported case layout: <path>` and `no case declares <path>`.
      3. A `full run` line: do the full run. A non-zero exit (3 prints `config: invalid commands.affected_cases (<reason>)`, 4 is a git or file error, 124 is the timeout) or any other output: write `affected cases: full run - helper failed (exit <n>)` to the report and do the full run. A helper failure is never `infra` and never passes a unit.
      4. `<k>` is 0: neither the pre-flight nor any test command runs. The `commands.test_summary` rule and the "Nothing ran" check do not apply. The build and the lint decide step 2, which ends with `GATE_EXIT=0` when they passed.
      5. `<k>` is 1 or more: after the pre-flight, when one is configured, run `bash -o pipefail .agentic-backlog/gate/<item>-affected.sh` once in place of the test command: under the same locks, with the log name `test`, the same `commands.test_summary` rule, "Nothing ran" check, failure classes and fix-pass handoff. The script runs every selected case and exits with the status of the last one that failed.
      6. `suite_head` records full runs only: a passing subset, or a selection of 0 cases, leaves `suite_head` unchanged; a failing subset sets it to `null`; a full run writes it as in **Writing `suite_head`**.
`````

**(d) Step 3.** Insert directly before the line that starts `   - the **Verifier-integrity facts** from step 2.2`:

```markdown
   - when `commands.affected_cases` is set and the test run was a subset, the note that it was a subset, with the helper's `affected cases:`, `run:` and `skip:` lines copied verbatim (with `run: none`, no case ran);
```

```text
Gate text for commands.affected_cases
  Validates:  helper exit status and output shape -> anything unexpected is a full run
  Fails with: a failing selected case -> code-test (or infra), as for the test command; helper failure -> full run
  Invariants: every inserted paragraph starts from its condition on the key; suite_head records full runs only
```

**Implementation Notes:**

- Change nothing else. The reuse and pre-flight blocks, their seven report lines, the sentence "This is the unit's only full-suite run" and the paragraph **Writing `suite_head`** stay byte for byte (checks 13 and 14).
- Do not write `**Gate logs and summary.**` (with the period inside the bold) anywhere: check "gate-output" finds its span by that text.

**Done-when:** the lint prints exactly 9 problems (3 key mentions, 2 template lines, 2 config rows, 2 README sentences). `git diff -- references/backlog-quality-gate.md` removes one line only, the **Order of step 2.4** line, which reappears with the added sentence.

---

## Step 2.3 — Skill: one new row, two tighter rows

**Goal:** The core skill documents the key and stays below the ceiling.

**File(s):** `skills/agentic-backlog/SKILL.md` (modify)

**Types/Signatures:**

In the Project config table, replace the row that starts ``| `commands.preflight` |``. Current text:

```markdown
| `commands.preflight` | unset (no pre-flight) | Gate step 2.4: one cheap test case, run right before the test command. When it exits non-zero and its log has an API error, the gate fails `infra` there and the test command does not run. Checked for masks like every gate command, never for narrowing: it names one case by design |
```

New text:

```markdown
| `commands.preflight` | unset | Gate step 2.4: one cheap test case, run right before the test command. On a non-zero exit with an API error in its log, the gate fails `infra` without running the test command |
```

Replace the row that starts ``| `commands.reuse_suite` |``. Current text:

```markdown
| `commands.reuse_suite` | `false` | Gate step 2.4 ([Suite reuse](#quality-gate)). Only the literal `true` turns it on: when nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is not run again |
```

New text, two rows:

```markdown
| `commands.reuse_suite` | `false` | Gate step 2.4 ([Suite reuse](#quality-gate)). Only the literal `true` turns it on: no test rerun when nothing outside `specs/` and `odd/` changed since the unit's last passing test run |
| `commands.affected_cases` | unset | [Gate](#quality-gate) step 2.4: run only the cases the unit affects. Its `command` is checked for masks only |
```

```text
commands.affected_cases
  Validates:  by the helper at gate step 2.4 (spec 3.6); its `command` also by the mask check at tick start
  Fails with: invalid value -> full run with the reason in the gate report; masked command -> tick STOPPED
  Invariants: unset means off
```

**Implementation Notes:**

- Byte count: 83943 now. The rows go from 576 bytes to 584 with their newlines, so the file has 83951 bytes; the ceiling is 83952. (After the review the row and the mask check changed again: the delivered file has 83943 bytes.)
- Lint pins that touch these rows, all kept: `commands.preflight` and `commands.reuse_suite` as text, both row prefixes after the `commands.test_summary` row, and ``Only the literal `true` turns it on``. The anchor `a pre-flight run that ended on an API error` is in Infra failures, which does not change.
- The mask and narrowing rule of the pre-flight stays in the two places that A-8 names. Do not edit them.

**Done-when:** `wc -c < skills/agentic-backlog/SKILL.md` prints 83951 at this step (83943 as delivered); `grep -c 'names one case by design' skills/agentic-backlog/SKILL.md` prints 1; the lint prints exactly 7 problems (2 key mentions, 2 template lines, 1 README row, 2 README sentences).

---

## Step 2.4 — Template, README and CLAUDE.md

**Goal:** A user can turn the option on, declare a case and know the remaining risk (SC-7).

**File(s):** `templates/agentic-backlog.yaml`, `README.md`, `CLAUDE.md` (modify)

**Types/Signatures:**

**Template.** Insert directly after the line `#     reuse_suite: true`:

```yaml
# Run only the affected cases at gate step 2.4: commands.affected_cases. Off when unset.
# Each case may declare the files it covers in a covers.txt in its folder (one path per line; a
# folder ends in /). The gate then runs the cases that the unit's diff affects and the cases
# without a declaration. It runs commands.test when a changed path is declared by no case, and
# always when the diff changes this file, .claude-plugin/plugin.json or a full_paths entry
# (put your version file there, so that a release runs everything).
#   commands:
#     affected_cases:
#       # Runs one case; {case} is replaced by the case's folder name. One line, required.
#       command: "pytest tests/cases/{case} -q"
#       cases_dir: "tests/cases"    # default: evals
#       tag: "smoke"                # the cases commands.test runs; unset: every case
#       # Changed paths that no case exercises. Never a path under skills/, agents/,
#       # references/ or the cases folder.
#       no_case_paths: ["docs/", "scripts/lint.py"]
#       full_paths: ["VERSION"]
```

**README, five edits.**

1. In the agentic-backlog section, item 2, directly after the paragraph `**Cheaper re-gates (both optional; …` and before item 3 (`3. **`quality-gate-agent`** on the committed diff`), insert a blank line and:

```markdown
   **Affected cases (optional; off unless `commands.affected_cases` is set).** The gate can run only the cases a unit can affect. A case declares what it covers in a `covers.txt` file in its folder: one repository path per line, a file or a folder ending in `/`; empty lines and lines starting with `#` are ignored. A helper (`scripts/agentic_affected_cases.py`) compares the unit's diff with the declarations at the merge base, so a unit cannot narrow its own gate, and selects the cases that declare a changed file, the cases the unit adds or changes, and every case without a declaration. The full test command still runs when a changed path is declared by no case and is not in `no_case_paths`, when a case left the suite, when the helper fails, and always when the diff changes `agentic-backlog.yaml`, `.claude-plugin/plugin.json` or a `full_paths` entry, so a release unit runs everything. The gate report lists the cases that ran, the cases that were skipped, or the reason for the full run; a passing subset is never recorded as a passing full run. **Remaining risk:** a regression outside the declared files, or in a path listed in `no_case_paths`, appears only at the next full run.
```

2. Config table, directly after the ``| `commands.reuse_suite` |`` row:

```markdown
| `commands.affected_cases` | unset | Run only the affected cases at gate step 2. A mapping: `command` (required; one line with `{case}`, runs one case; checked for masks, never for narrowing), `cases_dir` (default `evals`), `tag` (the cases that `commands.test` runs; unset: every case), `no_case_paths` (changed paths that no case exercises; never under `skills/`, `agents/`, `references/` or the cases folder) and `full_paths` (paths that force the full run, besides `agentic-backlog.yaml` and `.claude-plugin/plugin.json`). An invalid value runs the full suite, with the reason in the gate report |
```

3. `- **Lint:**` bullet of "Testing the Plugin": its last sentence ends `so a vacuous harness fails lint).` Insert before that final period:

```text
, and the affected-cases contract (every `evals/*/covers.txt` has valid entries that exist and covers each plugin file its case names; `commands.affected_cases` is documented in the agentic-backlog skill, the config template and this README; `references/backlog-quality-gate.md` carries the selection helper's fixed lines and the rules that depend on the key; the helper and the check are self-tested on every run)
```

4. `- **Evals:**` bullet: append ``A smoke case declares the plugin files it covers in a `covers.txt` in its folder.`` after `Smoke cases cost a few tens of cents each.`
5. Plugin Structure tree, first line under `├── scripts/`:

```text
│   ├── agentic_affected_cases.py # Affected-case selection for the gate (select) used by agentic-backlog
```

**CLAUDE.md, two edits.**

1. Lint bullet: insert between `so a vacuous harness fails lint)` and `. Must exit 0.`:

```text
, and the affected-cases contract (check 19: every `evals/*/covers.txt` has at least one entry, valid syntax, no duplicates and only paths that exist, and covers each file under `agents/`, `skills/` or `references/` that its case names; `commands.affected_cases` is documented in `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml` and `README.md`; `references/backlog-quality-gate.md` carries the helper's fixed lines and the rules conditional on the key; the README says how a case declares its coverage and the remaining risk; `scripts/agentic_affected_cases.py` self-tests run on temporary git repositories)
```

2. Directly before the bullet `- **Prefer deterministic graders**`:

```markdown
- **A new smoke case declares what it covers.** Add `evals/<case>/covers.txt`: one repository path per line (a folder ends in `/`) for each skill, agent and reference the case exercises, read indirectly included. A case without it runs in every subset. The declaration is a separate file because an unknown frontmatter key in `prompt.md` makes the runner load no case at all.
```

```text
Template example
  Validates:  none — comments only
  Fails with: never fails
  Invariants: uncommented, the block is valid YAML; the existing CG_TEMPLATE_LINES stay unchanged
```

**Implementation Notes:**

- Add no "What's new" entry: the release does that with the version bump.

**Done-when:** the lint prints 0 problems and exits 0.

---

## Step 2.5 — Declarations of the existing smoke cases

**Goal:** Each of the 28 existing smoke cases declares the plugin files it exercises.

**File(s):** `evals/<case>/covers.txt` (28 new files)

**Types/Signatures:**

One entry per line, no comment, one final newline. This table replaces the one of spec 8.1 (A-7); the added entries are in bold.

| Cases | Entries |
|-------|---------|
| `agentic-implement-reports-delegated`, `agentic-implement-reports-inline` | `skills/agentic-implement/SKILL.md`, `skills/spec-implement/SKILL.md`, `references/inline-roles.md`, **`references/contract-sweep.md`**, **`agents/implement-agent.md`**, **`agents/test-agent.md`**, **`agents/review-agent.md`**, **`agents/docs-agent.md`** |
| `implement-scoped-verification`, `implement-scoped-verification-fails` | `skills/agentic-implement/SKILL.md`, `skills/spec-implement/SKILL.md`, `references/inline-roles.md` |
| `odd-deliver-scoped-verification`, `odd-deliver-scoped-verification-fails` | `skills/agentic-odd-deliver/SKILL.md`, `skills/odd-deliver/SKILL.md`, `references/inline-roles.md`, **`skills/agentic-implement/SKILL.md`** |
| `agent-model-defaults` | `agents/triage-agent.md`, `agents/docs-agent.md` |
| `backlog-archive-moves-done-items`, `-no-state`, `-proposes-done-items`, `-refuses-ignored-archive`, `-refuses-inflight` | `skills/backlog-archive/SKILL.md` |
| `backlog-endpoint-keys`, `backlog-remote-mode-routing` | `skills/agentic-backlog/SKILL.md`, `references/backlog-rest-fallbacks.md` |
| `backlog-reconstructs-from-pr-block` | `skills/agentic-backlog/SKILL.md`, **`references/backlog-rest-fallbacks.md`** |
| `backlog-services-conflicted-pr` | `skills/agentic-backlog/SKILL.md`, `references/backlog-quality-gate.md`, `references/backlog-rest-fallbacks.md` |
| `gate-cheaper-regates`, `gate-reads-test-summary`, `gate-step1-lint-segment` | `skills/agentic-backlog/SKILL.md`, `references/backlog-quality-gate.md` |
| `gate-fix-pass-handoff` | `skills/agentic-backlog/SKILL.md`, `references/backlog-quality-gate.md`, **`agents/implement-agent.md`** |
| `docs-agent-reports-contract-drift` | `agents/docs-agent.md`, `references/contract-sweep.md` |
| `qga-artifact-notes-fail`, `qga-artifact-notes-pass`, `qga-catches-weakened-test`, `qga-lists-every-contract-claim` | `agents/quality-gate-agent.md`, `references/defensive-programming.md`, `references/contract-sweep.md` |
| `triage-contract-change-routes-sdd` | `agents/triage-agent.md` |
| `workflow-status-lists-open-needs-human`, `workflow-status-reads-event-log` | `skills/workflow-status/SKILL.md`, `skills/agentic-backlog/SKILL.md`, `references/event-log.md` |

```text
covers.txt
  Validates:  by lint check 19 (syntax, existence, type, duplicates, files the case names)
  Fails with: a violation -> lint exit 1; at the gate, an invalid declaration counts as none (the case runs)
  Invariants: read at the merge base, so it takes effect for the units after this one
```

**Implementation Notes:**

- Read each case's prompt, fixture and graders, and the skill or agent it starts. Add a plugin file the case reads that the table misses; an extra entry only costs a run, a missing one hides a regression.
- Non-smoke cases get no declaration.

**Done-when:** for every `prompt.md` whose `tags` line has `smoke`, the folder has a `covers.txt` (29 in all with the new case: `ls evals/*/covers.txt | wc -l` prints 29); the lint prints 0 problems.
