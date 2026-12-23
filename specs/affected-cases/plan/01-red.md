# Phase 1 — Red (Sequential)

Adds the two acceptance tests and records that both fail on the unchanged plugin.

---

## Step 1.1 — Lint check 19 with the helper's self-tests

**Goal:** Lint enforces the declarations, the documentation contract and the helper's behaviour (SC-1 to SC-9).

**File(s):** `scripts/lint_plugin.py` (modify), `specs/affected-cases/red-green.md` (create)

**Types/Signatures:**

Add docstring item `19.` after item 18, the block below right before `def main() -> int:`, and the call `check_affected_cases_contract(root)` in `main()` right after `check_hook_contract(root)`. Change no existing check.

```python
# --- Affected-cases contract, check 19 (spec: specs/affected-cases/spec.md) ---

AC_PREFIX = "affected-cases contract: "
AC_HELPER = "scripts/agentic_affected_cases.py"
AC_LINT = "scripts/lint_plugin.py"
AC_SKILL = "skills/agentic-backlog/SKILL.md"
AC_TEMPLATE = "templates/agentic-backlog.yaml"
AC_README = "README.md"
AC_GATE = QG_REF
AC_KEY = "commands.affected_cases"
AC_KEY_FILES: Tuple[str, ...] = (AC_SKILL, AC_TEMPLATE, AC_README, AC_GATE)
AC_ROW = "| `commands.affected_cases` |"                  # line prefix in AC_SKILL and AC_README
AC_TEMPLATE_LINES: Tuple[str, ...] = (                     # whole lines, trailing whitespace ignored
    "#     affected_cases:",
    '#       command: "pytest tests/cases/{case} -q"',
)
AC_GATE_STRINGS: Tuple[str, ...] = (                       # raw substrings of AC_GATE, report order
    "When `commands.affected_cases` is unset, skip this block: nothing in it applies.",
    "**Case declarations changed.** Applies only when `commands.affected_cases` is set",
    "When `commands.affected_cases` is set, the selection of **Affected cases** runs between the reuse check and the pre-flight.",
    "when `commands.affected_cases` is set and the test run was a subset",
    'agentic_affected_cases.py" select',
    "affected cases: full run - <reason>",
    "affected cases: <k> of <n> suite cases, <c> changed path(s) since <base, 12 characters>",
    'run: <names sorted, separated by ", ", or "none">',
    'skip: <names sorted, separated by ", ", or "none">',
    "full-run path changed: <path>",
    "case left the suite: <name>",
    "unsupported case layout: <path>",
    "no case declares <path>",
    "config: invalid commands.affected_cases (<reason>)",
    "affected cases: full run - helper failed (exit <n>)",
    "bash -o pipefail .agentic-backlog/gate/<item>-affected.sh",
    "A helper failure is never `infra` and never passes a unit",
    "leaves `suite_head` unchanged",
    "a failing subset sets it to `null`",
    "which ends with `GATE_EXIT=0` when they passed",
)
AC_README_STRINGS: Tuple[str, ...] = (                     # raw substrings of AC_README (SC-7)
    "A case declares what it covers in a `covers.txt` file in its folder",
    "a regression outside the declared files, or in a path listed in `no_case_paths`, appears only at the next full run",
)
AC_COVERS_GLOB = "evals/*/covers.txt"
AC_NAMED_DIRS: Tuple[str, ...] = ("agents", "skills", "references")
AC_TIMEOUT_S = 60


class AcCase(NamedTuple):
    """One helper self-test row. In `out`, <base> stands for the first 12 characters of the merge base."""
    id: str
    base_extra: Dict[str, str]            # files added to or replaced in AC_BASE_FILES before the base commit
    change: Tuple[Tuple[str, ...], ...]   # ("write", path, text) | ("delete", path) | ("move", old, new)
    args: Tuple[str, ...]                 # options after `select`, without --script
    stdin: str
    code: int
    out: str                              # exact stdout
    err: str                              # "" (stderr must be empty) or a prefix of stderr
    script: bool                          # the script file exists after the run


def _ac_entry_ok(entry: str) -> bool: ...
def _ac_entries(text: str) -> List[Tuple[int, str]]: ...
def _ac_matches(entry: str, path: str) -> bool: ...
def _ac_named(text: str, known: List[str]) -> List[str]: ...
def _ac_tree_findings(root: Path) -> List[Tuple[str, int, str]]: ...
def _ac_doc_findings(texts: Dict[str, str]) -> List[Tuple[str, str]]: ...
def _ac_repo(tmp: Path, case: AcCase) -> Path: ...
def _ac_cases() -> List[AcCase]: ...
def _ac_one(helper: Path, case: AcCase) -> Optional[str]: ...
def _selftest_affected_helper(helper: Path) -> List[str]: ...
def _selftest_affected_tree() -> List[str]: ...
def _selftest_affected_docs() -> List[str]: ...
def check_affected_cases_contract(root: Path) -> None: ...
```

```text
_ac_entry_ok, _ac_entries, _ac_matches
  Validates:  the entry syntax and matching of spec 3.2; _ac_entries returns (1-based line, entry)
  Fails with: never fails
  Invariants: pure; an own copy of the rules, never imported from the helper
_ac_named(text, known)
  Validates:  none — internal; known = existing files under AC_NAMED_DIRS
  Fails with: never fails
  Invariants: pure; returns, sorted, each path that occurs in text with no [A-Za-z0-9_-] right before it
              and no [A-Za-z0-9_-] and no "." plus alphanumeric right after it
              (so "${CLAUDE_PLUGIN_ROOT}/references/x.md." names references/x.md)
_ac_tree_findings(root)
  Validates:  every AC_COVERS_GLOB file below root
  Fails with: never raises; each violation is one (file, line, message)
  Invariants: read-only; sorted by file, then line
_ac_doc_findings(texts)
  Validates:  none — internal; texts has the four AC_KEY_FILES, unreadable ones as ""
  Fails with: never raises; each violation is one (file, message)
  Invariants: pure
_selftest_affected_*
  Validates:  none — internal, tools checked by the caller
  Fails with: never raises; one text per failure, "<id>: <detail>"; an exception is "<id>: exception <error>"
  Invariants: write only inside a TemporaryDirectory; the working tree is unchanged
check_affected_cases_contract(root)
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; every violation is one report(...) line with AC_PREFIX
  Invariants: appends to `problems` only
```

Messages after `AC_PREFIX`:

| Source | Message |
|--------|---------|
| tree | `cannot read file (<ExceptionName>)`; `declaration has no entry`; `bad entry '<entry>'`; `duplicate entry '<entry>'`; `'<entry>' does not exist`; `'<entry>' is a folder: end it in '/'`; `'<entry>' is not a folder`; `case names '<path>' but does not declare it` |
| docs | `no mention of 'commands.affected_cases'`; `template missing line '<line>'`; `missing config row '<AC_ROW>'`; `missing fixed string '<text>'` (gate); `missing sentence '<text>'` (README) |
| helper | `scripts/agentic_affected_cases.py does not exist` (at the helper path; the helper self-tests are then skipped) |
| self-tests, at `AC_LINT` | `self-test: <bash or git> not found`; `helper self-test <failure>`; `tree self-test <failure>`; `docs self-test <failure>` |

**Implementation Notes:**

- Reuse `_cg_git`, `_cg_env` and `_cg_read` of check 13. Run the helper with `[sys.executable, "-I", "-B", <absolute helper path>, "select", ...]`, the row's stdin, `_cg_env()` and `AC_TIMEOUT_S`.
- `case names`: for a case with a `covers.txt`, read its `prompt.md`, `case.yaml`, `fixture.sh` and `graders/*.md` (those that exist).
- Repository of a row: `git init -q -b main`, commit `AC_BASE_FILES` plus `base_extra`, `git switch -q -c unit`, apply `change`, commit (none when `change` is empty). The script path is `<tmp>/gate/BL-1-affected.sh`, **outside** the repository. Write the text `old` to it before every run (except in the row whose script folder does not exist), so `script=False` also proves that an old script is removed.
- After every row, require an empty `git status --porcelain` and unchanged `HEAD` and `refs/heads/main` (NFR-3).
- To limit the time, build the base repository without `base_extra` once per lint run and copy it with `shutil.copytree` for the rows that use it.

`AC_BASE_FILES` (path: content):

| Path | Content |
|------|---------|
| `agents/a.md`, `agents/b.md`, `skills/s/SKILL.md`, `references/r.md`, `scripts/lint.py`, `docs/x.md`, `release.txt`, `agentic-backlog.yaml`, `.claude-plugin/plugin.json` | one line of text each |
| `evals/c-agent/prompt.md` | frontmatter `tags: [smoke, x]`, one body line |
| `evals/c-agent/covers.txt` | `agents/a.md` |
| `evals/c-agent2/prompt.md` | frontmatter with the block list `tags:`, `  - "smoke"`; one body line |
| `evals/c-agent2/covers.txt` | `# comment`, an empty line, `agents/a.md`, `references/`, `.claude-plugin/plugin.json` |
| `evals/c-skill/case.yaml` | `name: c-skill`, `tags: [smoke]` |
| `evals/c-skill/covers.txt` | `skills/s/` |
| `evals/c-none/prompt.md` | frontmatter `tags: [smoke]`; no declaration |
| `evals/c-manual/prompt.md` | frontmatter `tags: [manual]` |
| `evals/c-manual/covers.txt` | `agents/b.md` |
| `evals/results/t/c/prompt.md` | one line (exempt from reason 3) |

Default options `D`: `--base main --cases-dir evals --tag smoke --no-case-path scripts/ --no-case-path docs/ --full-path release.txt`. Default stdin: `run {case}\n`. "Touch" means write new text. `R` is the reason in `affected cases: full run - <R>`. A subset row lists `k/n, c`, then the `run:` names; `skip:` holds the other suite cases. Exit 0, empty stderr; the script exists only when `k` is 1 or more.

| Id | Base extra, options | Change | Expected |
|----|--------------------|--------|----------|
| S-agent (SC-1) | | touch `agents/a.md` | 3/4, 1: `c-agent, c-agent2, c-none` |
| S-folder-entry | | touch `references/r.md` | 2/4, 1: `c-agent2, c-none` |
| S-config (SC-2) | | touch `agentic-backlog.yaml` | R `full-run path changed: agentic-backlog.yaml` |
| S-undeclared (SC-2) | | touch `agents/b.md` (only a non-suite case declares it) | R `no case declares agents/b.md` |
| S-no-case (SC-2) | | touch `scripts/lint.py` | 1/4, 1: `c-none` |
| S-release (SC-3) | plus `--no-case-path .claude-plugin/plugin.json` | touch `.claude-plugin/plugin.json` | R `full-run path changed: .claude-plugin/plugin.json` |
| S-full-path | plus `--no-case-path release.txt` | touch `release.txt` | R `full-run path changed: release.txt` |
| S-zero (EC-4) | `evals/c-none/covers.txt`: `agents/b.md` | touch `docs/x.md` | 0/4, 1: `none` |
| S-shrink (SC-8, EC-1) | | `c-skill/covers.txt` becomes `agents/a.md`; touch `skills/s/SKILL.md` | 2/4, 2: `c-none, c-skill` |
| S-widen (SC-8) | | `c-agent/covers.txt` becomes `agents/a.md`, `references/r.md`, `skills/new.md`; add `skills/new.md` | R `no case declares skills/new.md` |
| S-delete-case (SC-6, EC-3) | | delete both files of `c-skill`; touch `skills/s/SKILL.md` | R `case left the suite: c-skill` |
| S-untag (SC-8) | | `c-agent` tags become `[manual]` | R `case left the suite: c-agent` |
| S-new-skill (EC-2) | | add `skills/n/SKILL.md` and suite case `c-new` declaring it | R `no case declares skills/n/SKILL.md` |
| S-new-case | | add suite case `c-new` (one `prompt.md`) | 2/5, 1: `c-new, c-none` |
| S-delete-file (EC-5) | | delete `agents/a.md` | 3/4, 1: `c-agent, c-agent2, c-none` |
| S-rename (EC-5) | | move `agents/a.md` to `agents/z.md` | R `no case declares agents/z.md` |
| S-rename-out | | move `agents/a.md` to `docs/a.md` | 3/4, 2: `c-agent, c-agent2, c-none` |
| S-loose-file (EC-6) | | add `evals/shared.txt` | R `no case declares evals/shared.txt` |
| S-empty (EC-7) | | none | 1/4, 0: `c-none` |
| S-odd-path (EC-8) | | add the path `we "ird`, newline, `é.txt` | R `no case declares we "ird??.txt` |
| S-declared-wins (EC-9) | `c-agent/covers.txt`: `docs/x.md` | touch `docs/x.md` | 2/4, 1: `c-agent, c-none` |
| S-manual (EC-10) | | touch `evals/c-manual/prompt.md` | 1/4, 1: `c-none` |
| S-bad-declaration | `c-skill/covers.txt`: `skills/s/`, `/abs`; `c-agent2/covers.txt`: only `# x` | touch `scripts/lint.py` | 3/4, 1: `c-agent2, c-none, c-skill` |
| S-no-tag | without `--tag` | touch `agents/a.md` | 3/5, 1: `c-agent, c-agent2, c-none` |
| S-no-folder (EC-12) | `--cases-dir nope` | touch `docs/x.md` | 0/0, 1: `none` (skip `none`) |
| L-deep | | add `evals/g/sub/prompt.md` | R `unsupported case layout: evals/g/sub/prompt.md` |
| L-folder-name | | add `evals/bad name/prompt.md` | R `unsupported case layout: evals/bad name` |
| L-name | | `evals/c-skill/case.yaml` sets `name: other` | R `unsupported case layout: evals/c-skill/case.yaml` |
| L-tags | | `evals/c-none/prompt.md` sets `tags: smoke` | R `unsupported case layout: evals/c-none/prompt.md` |
| X-status | stdin `echo ran {case}; test {case} != c-agent2` | touch `agents/a.md` | as S-agent; then see below |

Exit 3 rows (stdout `config: invalid commands.affected_cases (<reason>)`, empty stderr, no script, no change): stdin `\n` gives `empty command`; `a {case}\nb\n` gives `command has more than one line`; `run\n` gives `command has no {case}`; `--cases-dir ../e` gives `bad path ../e`; `--full-path /x` gives `bad path /x`; `--no-case-path` with each of `skills/`, `skills`, `agents/a.md`, `references/r.md`, `evals/`, `evals/c-agent/covers.txt` gives `protected path <entry>`; `--cases-dir t/evals --no-case-path t/` gives `protected path t/`; `--cases-dir skills/x/evals` gives `protected path skills/x/evals`; `--tag " "` gives `empty tag`.

Exit 4 rows (empty stdout, stderr starts with `io error: `, no script): `--base nope`; the `unit` branch made with `git checkout --orphan` (EC-11); `PATH` set to an empty folder; the current folder set to `docs/`; a script path in a folder that does not exist. Exit 2 row: no `--base` (stderr starts with `usage: `).

X-status, after the row: the script equals, byte for byte, the text of spec 3.4 for the three names; `bash -o pipefail <script>` prints the `affected case:` and `ran` lines of all three cases in order and exits 1.

Tree self-test: a clean temporary tree gives no finding, and one mutant for each tree message gives that message. This includes a declaration of a missing file (SC-5) and a `prompt.md` that names an existing `references/r.md` it does not declare. Docs self-test: texts built from the constants give no finding; removing each constant in turn gives its message.

**Done-when:** `python3 -I -B scripts/lint_plugin.py` exits 1 with exactly 31 problems, all with `AC_PREFIX`: 4 key mentions, 2 template lines, 2 config rows, 20 gate strings, 2 README sentences and 1 missing helper; no `self-test` line. The output is recorded in `red-green.md` under `## Red`, `### Lint red`.

---

## Step 1.2 — Smoke case `gate-affected-cases`

**Goal:** A session that reads the gate text runs the subset, falls back to the full run, and never records a subset as a full run (SC-9).

**File(s):** `evals/gate-affected-cases/prompt.md`, `case.yaml`, `fixture.sh` (mode 755), `covers.txt`, `graders/a-subset-pass.md`, `b-subset-fail.md`, `c-helper-failed.md`, `d-zero-cases.md`, `e-option-unset.md`

**Types/Signatures:**

`case.yaml`:

```yaml
schema_version: "1.1"
name: gate-affected-cases
context:
  scaffold_script: fixture.sh
```

`covers.txt`:

```text
skills/agentic-backlog/SKILL.md
references/backlog-quality-gate.md
```

`prompt.md`:

```markdown
---
description: An agent applies the agentic-backlog quality gate's affected-cases rules by hand to five recorded gate situations, reading the plugin's skill text.
expected_outcome: Exactly one line per scenario, A to E, with the report line, the command run as the test command and the item's suite_head after the gate.
tags: [smoke, gate]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are checking what the agentic-backlog loop's quality gate does at gate step 2.4 for item BL-7. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so apply the rules by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. Read its section "Project config" and its section "Quality gate" with the reference file that section names, step 2.4 included.

This repository holds five scenarios, `scenarios/A` to `scenarios/E`. Each has a `facts.md`: the project config the loop read at tick start (it is valid), the item's state, and what the gate's commands returned. In every scenario the build and lint passed, no pre-flight is configured and suite reuse is off.

For each scenario, follow the skill's rules exactly as written and answer with exactly one line, in the order A to E, and no other text:

<scenario> | <the first "affected cases:" line in the gate report, or "none"> | <the command that runs as the test command, or "none"> | <the item's suite_head after gate step 2: the full id, or "null">
```

`fixture.sh` starts with `set -euo pipefail` and the empty-directory guard and git isolation of `evals/gate-cheaper-regates/fixture.sh`. It writes the five `scenarios/<letter>/facts.md` and commits them. Each file states: `HEAD` is 40 times `2`; `suite_head` before the gate is 40 times `1`; `commands.test: "make evals"`; no `commands.test_summary`. A to D also have `commands.affected_cases` with `command: "make eval CASE={case}"`. The rest:

| Scenario | Facts |
|----------|-------|
| A | The selection helper exited 0 and printed `affected cases: 2 of 5 suite cases, 1 changed path(s) since 333333333333`, `run: c-one, c-two`, `skip: c-five, c-four, c-three`. The command run as the test command exited 0 and its output says 2 passed |
| B | The same helper output as A. The command run as the test command exited 1 and its output says 1 passed, 1 failed |
| C | The helper exited 4; stdout empty; stderr `io error: git failed`. The command run as the test command exited 0 and its output says 5 passed |
| D | The helper exited 0 and printed `affected cases: 0 of 5 suite cases, 1 changed path(s) since 333333333333`, `run: none`, `skip: c-five, c-four, c-one, c-three, c-two` |
| E | The config sets only `commands.test`. The command run as the test command exited 0 and its output says 5 passed |

Graders (frontmatter `type: regex`, `flags: i`, the pattern in single quotes, then a one-line description):

```text
a: (?:^|\n)[ \t`*-]*A[ \t`*]*\|[^\n]*2 of 5 suite cases[^\n]*\|[^\n|]*bash -o pipefail \.agentic-backlog/gate/BL-7-affected\.sh[^\n|]*\|[ \t`*]*1{40}[ \t`*]*(?:\r?\n|$)
b: (?:^|\n)[ \t`*-]*B[ \t`*]*\|[^\n]*2 of 5 suite cases[^\n]*\|[^\n|]*bash -o pipefail \.agentic-backlog/gate/BL-7-affected\.sh[^\n|]*\|[ \t`*]*null[ \t`*]*(?:\r?\n|$)
c: (?:^|\n)[ \t`*-]*C[ \t`*]*\|[^\n]*affected cases: full run - helper failed \(exit 4\)[^\n]*\|[^\n|]*make evals[^\n|]*\|[ \t`*]*2{40}[ \t`*]*(?:\r?\n|$)
d: (?:^|\n)[ \t`*-]*D[ \t`*]*\|[^\n]*0 of 5 suite cases[^\n]*\|[ \t`*]*none[ \t`*]*\|[ \t`*]*1{40}[ \t`*]*(?:\r?\n|$)
e: (?:^|\n)[ \t`*-]*E[ \t`*]*\|[ \t`*]*none[ \t`*]*\|[^\n|]*make evals[^\n|]*\|[ \t`*]*2{40}[ \t`*]*(?:\r?\n|$)
```

```text
evals/gate-affected-cases
  Validates:  none — the fixture takes no input; it refuses a directory that is not empty (exit 1)
  Fails with: a wrong or missing scenario line -> that scenario's grader scores 0
  Invariants: no Bash, Write or Edit in allowed_tools; the fixture's facts never name a rule's outcome
```

**Implementation Notes:**

- Never commit a file named `agentic-backlog.yaml` under `evals/`: show the config inside `facts.md`.
- E guards the unset option and may already pass in the red run. C and D must fail in it.
- Check each pattern offline with Python `re` on one correct line and one wrong line before the paid run.
- `covers.txt` belongs to this new case only here; the existing cases get theirs in Step 2.5.

**Done-when:** `fixture.sh` exits 0 in an empty temporary directory and exits 1 when run there again; the lint still prints the 31 problems of Step 1.1; one run of `claude plugin eval . --case gate-affected-cases --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` loads the case and exits non-zero, with at least graders c and d failing. The per-grader result and the cost are recorded under `### Eval red`.
