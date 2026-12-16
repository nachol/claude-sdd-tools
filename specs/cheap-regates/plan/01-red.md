# Phase 1 — Red: lint check 13 and the eval case (Sequential)

This phase writes the acceptance tests of the change and observes each of them **failing on the unmodified tree**. The tests are lint check 13 with its two executed self-tests, and one smoke eval case. In this phase `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml`, `README.md` and `CLAUDE.md` MUST NOT change.

The lint exits 1 at the end of this phase **by design**. Each step passes when the lint prints exactly the 33 `cheap-gate contract:` problems of Step 1.1 and nothing else. Never "fix" that by editing the skill, the template, README or the check. Every observation goes into `specs/cheap-regates/red-green.md`.

Steps 1.1 and 1.2 do not depend on each other.

---

## Step 1.1 — Add check 13 (`check_cheap_gate_contract`) with its two self-tests and observe it failing

**Goal:** The lint pins the path list, the pre-flight step and the report lines (SC-5, SC-6), executes both check blocks on every run (SC-1…SC-4, NFR-2), and reports exactly 33 problems on the unmodified repository.

**File(s):** `scripts/lint_plugin.py` (modify, additive), `specs/cheap-regates/red-green.md` (create)

**Types/Signatures:**

```python
# No import changes: os, shutil, subprocess, tempfile, Path, Dict, List, Optional,
# Tuple are already imported by the module.

# --- Cheap-gate contract (spec: specs/cheap-regates/spec.md) ---

CG_PREFIX = "cheap-gate contract: "
CG_LINT = "scripts/lint_plugin.py"
CG_SKILL = "skills/agentic-backlog/SKILL.md"
CG_TEMPLATE = "templates/agentic-backlog.yaml"
CG_README = "README.md"
CG_KEY_FILES: Tuple[str, ...] = (CG_SKILL, CG_TEMPLATE, CG_README)   # each must mention every CG_KEYS entry
CG_KEYS: Tuple[str, ...] = ("commands.preflight", "commands.reuse_suite")  # raw substrings
# Whole lines of the template, trailing whitespace ignored, in report order.
CG_TEMPLATE_LINES: Tuple[str, ...] = (
    '#     preflight: "pytest tests/smoke -q"',
    "#     reuse_suite: true",
)
CG_ROW_BEFORE = "| `commands.test_summary` |"     # line prefix: the row both new config rows follow
CG_ROWS: Tuple[str, ...] = ("| `commands.preflight` |", "| `commands.reuse_suite` |")  # line prefixes
CG_ROW_FILES: Tuple[str, ...] = (CG_SKILL, CG_README)   # where each CG_ROWS prefix starts a line
CG_STATE_ROW = "| `suite_head` |"                 # README state-field row, line prefix
# The thirteen lines of the reuse check (spec §3.2 (a)), verbatim.
CG_REUSE_BLOCK: Tuple[str, ...] = (
    'base="<suite_head>"',
    'head="$(git rev-parse HEAD)"',
    'all="$(git diff --no-renames --name-only "$base"..HEAD 2>/dev/null)" && all_ok=1 || all_ok=0',
    r'''outside="$(git diff --no-renames --name-only "$base"..HEAD -- . ':!specs' ':!odd' 2>/dev/null)" && out_ok=1 || out_ok=0''',
    'if [ -z "$base" ]; then',
    '  echo "Suite not reused: no passing test run is recorded"',
    'elif [ "$all_ok$out_ok" != "11" ]; then',
    '  echo "Suite not reused: git cannot diff $base..HEAD"',
    'elif [ -z "$outside" ]; then',
    r'''  echo "Suite reused: $base (gate head $head) - $(printf '%s\n' "$all" | grep -c .) changed path(s) since, all under specs/ or odd/"''',
    'else',
    r'''  echo "Suite not reused: $(printf '%s\n' "$outside" | grep -c .) path(s) outside specs/ and odd/ since $base (first: $(printf '%s\n' "$outside" | head -n 1))"''',
    'fi',
)
# The nine lines of the pre-flight check (spec §3.2 (b)), verbatim.
CG_PREFLIGHT_BLOCK: Tuple[str, ...] = (
    "status=<preflight exit status>",
    'log=".agentic-backlog/gate/<item>-preflight.log"',
    'if [ "$status" -eq 0 ]; then',
    '  echo "Pre-flight: exit 0"',
    r'''elif grep -q -F -e 'API Error:' -e 'ended on an API error' "$log"; then''',
    r'''  echo "Pre-flight: exit $status, infra (API error) - the test command did not run"''',
    'else',
    r'''  echo "Pre-flight: exit $status, not infra - the test command runs and decides"''',
    'fi',
)
# L-1 ... L-7 (spec §3.2 (c)), verbatim; every expected self-test line is built from these.
CG_LINES: Tuple[str, ...] = (
    "Suite reused: <suite_head> (gate head <head>) - <n> changed path(s) since, all under specs/ or odd/",
    "Suite not reused: no passing test run is recorded",
    "Suite not reused: git cannot diff <suite_head>..HEAD",
    "Suite not reused: <k> path(s) outside specs/ and odd/ since <suite_head> (first: <path>)",
    "Pre-flight: exit 0",
    "Pre-flight: exit <n>, infra (API error) - the test command did not run",
    "Pre-flight: exit <n>, not infra - the test command runs and decides",
)
(CG_L_REUSE, CG_L_NOBASE, CG_L_NODIFF, CG_L_OUTSIDE,
 CG_L_PF_PASS, CG_L_PF_INFRA, CG_L_PF_NOTINFRA) = range(7)
# Rule anchors (spec §3.2 (d)), required verbatim in CG_SKILL, in report order.
CG_ANCHORS: Tuple[str, ...] = (
    "Only the literal `true` turns it on",
    "40 lowercase hexadecimal characters",
    "renames are not followed",
    "is identical to the tree that passed",
    "`null` when the run fails",
    "A new unit starts with `suite_head: null`",
    "never in a gate that reused the test run",
    "the pre-flight never decides the gate",
    "Exit status 75",
    "fixed strings, case-sensitive",
    "a pre-flight run that ended on an API error",
)
CG_SELFTEST_TIMEOUT_S = 60

# --- Self-test data ---
# The base commit of every reuse self-test repository: path -> content.
CG_BASE_FILES: Dict[str, str] = {
    "specs/unit/spec.md": "# Spec\n\nUnit.\n",
    "odd/unit/map.md": "# Map\n\nUnit.\n",
    "scripts/x.py": "def x():\n    return 1\n",
    "evals/c/prompt.md": "Case prompt.\n",
    "specx/f.txt": "similar 1\n",
    "oddx/f.txt": "similar 2\n",
}
CG_ZERO_ID = "0" * 40   # a well-formed id of an object that does not exist (R-missing)
# One reuse self-test case:
#   (id, suite_head source: "base" | "empty" | "zeros",
#    change committed after the base: a name _cg_commit_change() knows,
#    expected CG_LINES index, placeholder values for the expected line)
CgReuseCase = Tuple[str, str, str, int, Dict[str, str]]
# One pre-flight self-test case: (id, exit status, log bytes, expected CG_LINES index)
CgPreCase = Tuple[str, int, bytes, int]


def _cg_read(root: Path, rel: str) -> str:
    """Read root/rel as UTF-8; "" when it is missing or cannot be decoded (A-1).

    Validates:  none — internal, paths are module constants
    Fails with: never fails (OSError and UnicodeDecodeError become "")
    Invariants: pure; reads only
    """


def _cg_fill(template: str, values: Dict[str, str]) -> str:
    """Replace each placeholder key of `values` ("<n>", "<suite_head>", ...) in `template`,
    longest key first.

    Validates:  none — internal, templates are CG_LINES entries, values are literals
    Fails with: never fails
    Invariants: pure
    """


def _cg_env() -> Dict[str, str]:
    """The environment of every self-test subprocess: PATH only, plus
    GIT_CONFIG_GLOBAL=/dev/null and GIT_CONFIG_NOSYSTEM=1, so a user's git
    configuration (signing, rename settings, templates) cannot change a result.

    Validates:  none — internal
    Fails with: never fails (a missing PATH falls back to os.defpath)
    Invariants: pure; the result has exactly three keys
    """


def _cg_run(args: List[str], cwd: Path) -> Tuple[int, str, str]:
    """Run `args` with `_cg_env()` in `cwd`, timeout CG_SELFTEST_TIMEOUT_S.
    Returns (exit code, stdout, stderr), both decoded as UTF-8 with replacement.

    Validates:  none — internal, args are built by this module
    Fails with: never raises — a timeout returns (-1, "", "timeout"); an OSError
                returns (-1, "", str(error))
    Invariants: writes nothing outside `cwd`; never uses a shell
    """


def _cg_git(repo: Path, *args: str) -> str:
    """Run one `git` command in `repo` with the isolated environment and return its
    stdout without the trailing newline.

    Validates:  none — internal, args are literals of this module
    Fails with: RuntimeError("git <args>: exit <n>: <first stderr line>") on a
                non-zero exit, a timeout or an OSError
    Invariants: commits run with -c user.name=lint -c user.email=lint@example.invalid
    """


def _cg_commit_change(repo: Path, change: str) -> None:
    """Apply `change` to the working tree of `repo` and commit it as one commit.

    Validates: change → one of the seven names below, else ValueError
    Fails with: RuntimeError (from _cg_git) when a git command fails
    Invariants: touches only files under `repo`; one new commit per call, none for `none`
    """


def _cg_repo(tmp: Path, change: str) -> Tuple[str, str]:
    """Build the repository of one reuse self-test inside `tmp/repo`:
    `git init -q -b main`, the base commit (CG_BASE_FILES), then one commit by
    `_cg_commit_change(repo, change)`. Returns (full id of the base, full id of HEAD).

    Validates:  none — internal, `change` is checked by _cg_commit_change
    Fails with: RuntimeError (from _cg_git); ValueError (unknown change)
    Invariants: writes only inside `tmp`
    """


def _cg_block_at(lines: List[str], block: Tuple[str, ...]) -> Tuple[Optional[int], Optional[int]]:
    """Locate `block` in `lines`, comparing each line after strip().
    Returns (1-based start line of the first line equal to block[0], None) when every
    line matches; (that start line, 0-based offset of the first differing or missing
    line) when it does not; (None, None) when no line equals block[0].

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; the first matching start line decides
    """


def _cg_reuse_cases() -> List[CgReuseCase]:
    """The reuse self-test table below, in its order; every expected line is built
    from CG_LINES by _cg_fill (never a second copy of a fixed string).

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; ids are unique; the spec's eight rows keep their order
    """


def _cg_pre_cases() -> List[CgPreCase]:
    """The pre-flight self-test table below, in its order; expected lines are built
    from CG_LINES.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; ids are unique; order as in the table
    """


def _cg_reuse_one(case: CgReuseCase) -> Optional[str]:
    """Run the reuse block for one case inside its own TemporaryDirectory and return
    the first mismatch as text, or None. The block text is
    "\\n".join(CG_REUSE_BLOCK).replace("<suite_head>", <suite_head>) + "\\n", written
    to <tmp>/reuse.sh and run as `bash <tmp>/reuse.sh` with cwd = <tmp>/repo.

    Validates:  none — internal, case comes from _cg_reuse_cases()
    Fails with: RuntimeError (from _cg_git; also when the block's process times out or
                cannot start), ValueError (unknown change) and OSError propagate;
                _selftest_reuse_block() reports them as "<id>: exception <error>", an
                OSError as "<id>: temporary directory unavailable: <error>"
    Invariants: writes only inside its TemporaryDirectory, removed on return
    """


def _cg_pre_one(case: CgPreCase) -> Optional[str]:
    """Run the pre-flight block for one case inside its own TemporaryDirectory:
    create <tmp>/.agentic-backlog/gate/, write <tmp>/.agentic-backlog/gate/T1-preflight.log
    with the case's log bytes, write "\\n".join(CG_PREFLIGHT_BLOCK) with `<item>` replaced
    by "T1" and `<preflight exit status>` by str(status), plus "\\n", to <tmp>/pre.sh and
    run it as `bash <tmp>/pre.sh` with cwd = <tmp>. Return the first mismatch, or None.

    Validates:  none — internal, case comes from _cg_pre_cases()
    Fails with: RuntimeError (when the block's process times out or cannot start) and
                OSError propagate; _selftest_preflight_block() reports them as
                "<id>: exception <error>", an OSError as
                "<id>: temporary directory unavailable: <error>"
    Invariants: writes only inside its TemporaryDirectory, removed on return
    """


def _selftest_reuse_block() -> List[str]:
    """Run every _cg_reuse_cases() row. Returns one failure text per failed row
    ('<id>: <detail>'); [] when all pass.

    Validates:  none — internal, tools checked by the caller
    Fails with: never raises — an OSError anywhere in a row (creating its temporary
                directory, a write in it, its removal) becomes
                'temporary directory unavailable: <error>'; any other exception becomes
                'exception <error>'
    Invariants: the working tree is unchanged; no file outlives the call
    """


def _selftest_preflight_block() -> List[str]:
    """Run every _cg_pre_cases() row. Returns one failure text per failed row
    ('<id>: <detail>'); [] when all pass.

    Validates:  none — internal, tools checked by the caller
    Fails with: never raises — an OSError anywhere in a row (creating its temporary
                directory, a write in it, its removal) becomes
                'temporary directory unavailable: <error>'; any other exception becomes
                'exception <error>'
    Invariants: the working tree is unchanged; no file outlives the call
    """


def check_cheap_gate_contract(root: Path) -> None:
    """Check 13 — cheap-gate contract: commands.preflight and commands.reuse_suite
    are documented in the skill, the template and README; the skill carries both
    check blocks verbatim, the seven fixed report lines and the rule anchors; both
    blocks are executed in temporary directories (the reuse block on temporary git
    repositories).

    Validates:  root → an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one report(...) line
                prefixed CG_PREFIX
    Invariants: additive — reads files under root, writes only inside
                TemporaryDirectory instances, appends to `problems` only, never
                alters the behaviour of any other check
    """
```

**Change names of `_cg_commit_change`** (file contents: a short new content; `git mv` for the three renames; then `git add -A` and `git commit -q -m <change>`):

| Name | Working-tree change |
|------|---------------------|
| `none` | Nothing; no commit is made |
| `docs-only` | Modify `specs/unit/spec.md`; add `specs/unit/plan/00.md`; modify `odd/unit/map.md` |
| `code` | Modify `scripts/x.py`; modify `specs/unit/spec.md` |
| `rename-in` | `git mv scripts/x.py specs/unit/x.py` |
| `similar` | Modify `specx/f.txt`, `oddx/f.txt`, `specs/unit/spec.md` |
| `rename-out` | `git mv specs/unit/spec.md scripts/spec.md` |
| `rename-inside` | `git mv specs/unit/spec.md specs/unit/spec-v2.md` (A-4) |

**Reuse self-test table** (`_cg_reuse_cases()`; spec §8.1 plus A-4). "L-n" is `CG_LINES[n-1]`; every value of `<head>` is the full id of HEAD after the change.

| Id | `<suite_head>` written into the block | Change | Expected stdout (one line) |
|----|---------------------------------------|--------|----------------------------|
| `R-docs-only` | base | `docs-only` | L-1: `<suite_head>` = base, `<head>` = HEAD, `<n>` = 3 |
| `R-head-equal` | base | `none` | L-1: `<suite_head>` = `<head>` = base, `<n>` = 0 |
| `R-code` | base | `code` | L-4: `<suite_head>` = base, `<k>` = 1, `<path>` = `scripts/x.py` |
| `R-rename` | base | `rename-in` | L-4: `<suite_head>` = base, `<k>` = 1, `<path>` = `scripts/x.py` |
| `R-similar` | base | `similar` | L-4: `<suite_head>` = base, `<k>` = 2, `<path>` = `oddx/f.txt` |
| `R-out-of-folders` | base | `rename-out` | L-4: `<suite_head>` = base, `<k>` = 1, `<path>` = `scripts/spec.md` |
| `R-rename-inside` | base | `rename-inside` | L-1: `<suite_head>` = base, `<head>` = HEAD, `<n>` = 2 |
| `R-empty` | empty string | `none` | L-2 |
| `R-missing` | `CG_ZERO_ID` | `none` | L-3: `<suite_head>` = `CG_ZERO_ID` |

**Pre-flight self-test table** (`_cg_pre_cases()`; spec §8.1).

| Id | Exit status | Log bytes | Expected stdout |
|----|-------------|-----------|-----------------|
| `P-pass` | 0 | `b"case a: score 1.00\ncase b: score 1.00\nsummary: 2 of 2 cases passed\n"` | L-5 |
| `P-api-prefix` | 1 | `b"error: exit 1: API Error: Request rejected (429)\n"` | L-6, `<n>` = 1 |
| `P-api-summary` | 1 | `b"summary: 1 runs ended on an API error and scored 0 without grading\n"` | L-6, `<n>` = 1 |
| `P-fail-no-literal` | 1 | `b"run 1: score 0.00\nassertion failed: expected line not found\nretry later: too many requests (429); possible api error\n"` | L-7, `<n>` = 1 |
| `P-empty-log` | 1 | `b""` | L-7, `<n>` = 1 |
| `P-pass-with-literal` | 0 | `b"case a: score 1.00\ncase b: score 1.00\nsummary: 2 of 2 cases passed (an earlier attempt logged: API Error: Request rejected (429))\n"` | L-5 |
| `P-status-2` | 2 | the log bytes of `P-api-prefix` | L-6, `<n>` = 2 |

**Exact problem messages** (each reported with `report(path, line, CG_PREFIX + message, root)`; line is 1 except where stated):

| # | Condition | File | Line | Message (after the prefix) |
|---|-----------|------|------|----------------------------|
| T1 | a `CG_KEY_FILES` text lacks a `CG_KEYS` entry | that file | 1 | `no mention of '<key>'` |
| T2 | no line of the template equals a `CG_TEMPLATE_LINES` entry after `rstrip()` | template | 1 | `template missing line '<line>'` |
| T3 | no line of a `CG_ROW_FILES` file starts with a `CG_ROWS` prefix | that file | 1 | `missing config row '<prefix>'` |
| T4 | a skill row of T3's prefixes exists and its line does not come after the first line starting with `CG_ROW_BEFORE` (or that line is absent) | skill | that row's line | `config row out of place: must follow '<CG_ROW_BEFORE>'` |
| T5 | no line of README starts with `CG_STATE_ROW` | README | 1 | `README missing line starting '<CG_STATE_ROW>'` |
| T6a | no line of the skill equals the first line of a block after `strip()` | skill | 1 | `missing block 'reuse'` or `missing block 'preflight'` |
| T6b | a block's first line is found and a later line differs or is missing | skill | skill line of that line | `block 'reuse' differs at line <i>` or `block 'preflight' differs at line <i>` |
| T7 | a `CG_LINES` entry is not a raw substring of the skill | skill | 1 | `missing fixed string '<template>'` |
| T8 | a `CG_ANCHORS` entry is not a raw substring of the skill | skill | 1 | `missing anchor '<anchor>'` |
| T9 | `bash` or `git` is not on `PATH` | `scripts/lint_plugin.py` | 1 | `self-test: <tool> not found` |
| T10 | a self-test row failed | `scripts/lint_plugin.py` | 1 | `reuse self-test <id>: <detail>` or `preflight self-test <id>: <detail>` |

`<detail>` is the first mismatch, in this order: `exit <got>, expected 0; stderr: <first stderr line>`; `stdout <repr(got)>, expected <repr(expected)>`; `stderr <repr(first line)>, expected empty`. An exception inside a row gives `<id>: exception <error>`.

Defensive contract: the two blocks are the exposed surface. Each block, copied to the Bash tool with its placeholders substituted:

```text
reuse check (bash, from the repository root)
  Validates:  <suite_head> → written only as a full object id, else as empty (the caller, per the skill text);
              nothing else: the block validates nothing itself; the caller's rule is what keeps any
              other value out of the shell source (A-13 in `00-overview.md`)
  Fails with: never exits non-zero on purpose; every outcome is one stdout line (L-1…L-4);
              a base git cannot compare is reported as L-3 and its git error is discarded (2>/dev/null)
  Invariants: reads git objects only; writes nothing; exactly one line on stdout; stderr is empty
              whenever HEAD resolves and the base is empty or comparable
pre-flight check (bash)
  Validates:  <preflight exit status> → a number (the command's own exit status); <item> → the item id
  Fails with: never exits non-zero on purpose; every outcome is one stdout line (L-5…L-7);
              a missing log makes grep print an error on stderr and yields L-7 (EC-13)
  Invariants: reads one log file; writes nothing; exactly one line on stdout
```

**Implementation Notes:**
- **Placement.** Put the constants and functions after `check_gate_output_contract` and before the line `BA_PREFIX = "backlog-archive contract: "`.
  - Add this docstring item (four lines) right after item 12 of the module docstring:
    ```text
      13. Cheap-gate contract: commands.preflight and commands.reuse_suite are documented in the skill,
          the template and README; the skill carries both check blocks verbatim, the seven fixed report
          lines and the rule anchors; both blocks are executed in temporary directories (the reuse
          block on temporary git repositories).
    ```
  - Add the line `    check_cheap_gate_contract(root)` in `main()` right before `    check_backlog_archive_contract(root)`.
  - Change nothing else: no existing line, not even an import.
- **Block literals.** The `r'''…'''` entries are raw strings, so `"`, `'` and `\n` need no escape; keep the literal forms shown above, because the mutant commands of Step 3.1 anchor on them. After editing, the constants MUST equal the blocks of spec §3.2 character for character. Step 2.1 copies the same lines into the skill, and check 13 (T6) then proves the two copies equal on every lint run.
- **Flow of `check_cheap_gate_contract`** (report order = this order):
  1. Read the skill, the template and README with `_cg_read`.
  2. T1: for each file of `CG_KEY_FILES`, for each key of `CG_KEYS`.
  3. T2: for each entry of `CG_TEMPLATE_LINES`, against the template lines after `rstrip()`.
  4. T3 and T4: `before` = the number of the first skill line that starts with `CG_ROW_BEFORE`, else None. For each file of `CG_ROW_FILES`, for each prefix of `CG_ROWS`: collect its line numbers; none → T3; otherwise, for the skill only, T4 for each line number that is ≤ `before` or when `before` is None. A missing row is reported once, by T3.
  5. T5.
  6. T6: `_cg_block_at(skill_lines, CG_REUSE_BLOCK)` then `_cg_block_at(skill_lines, CG_PREFLIGHT_BLOCK)`; `(None, None)` → T6a at line 1, any other result with an offset → T6b.
  7. T7, then T8.
  8. T9: `missing = [t for t in ("bash", "git") if shutil.which(t) is None]`; one T9 per missing tool. When none is missing, T10 for each failure of `_selftest_reuse_block()` (`reuse self-test ` + failure) and of `_selftest_preflight_block()` (`preflight self-test ` + failure).
- **Raw text only** (Conventions: Raw matching). Do not call `normalize()`, `_section()` or `headings_and_lines()` in check 13. A template, an anchor or a block line may sit inside backticks, a table cell or a fenced block: all count.
- **Self-test mechanics.**
  - `_cg_env()` returns `{"PATH": os.environ.get("PATH", os.defpath), "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}`.
  - Every git command goes through `_cg_run(["git", "-C", str(repo), *args], repo)`; `git commit` carries `-c user.name=lint -c user.email=lint@example.invalid` before `commit`; the repository starts with `git init -q -b main <repo>`. The full ids come from `git rev-parse HEAD`.
  - Compare in this order: exit code (0), stdout (`== expected + "\n"`), stderr (empty). A timeout, or a process the OS could not start (`_cg_run` returns `(-1, "", …)`), is not compared: it is an exception, reported as `<id>: exception <error>` (A-13 in `00-overview.md`).
  - One `tempfile.TemporaryDirectory()` per row; the block file lives next to the repository, never inside it.
  - A row never aborts the lint: catch `Exception` around the row and turn it into `<id>: exception <error>` (the same rule as `_selftest_test_summary`). `KeyboardInterrupt` and `SystemExit` are not `Exception` and pass through.
- **Why the self-tests need no skill.** They execute the lint's own constants, so they pass from Step 1.1 on and stay green while the documentation checks are red. The mutant demo of Step 3.1 is what shows they can fail.
- **Red expectations.** Today `grep -c "commands.preflight" skills/agentic-backlog/SKILL.md templates/agentic-backlog.yaml README.md` prints `0` for each file, and so does the same command for `commands.reuse_suite`. The lint therefore prints exactly:
  ```
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: no mention of 'commands.preflight'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: no mention of 'commands.reuse_suite'
  templates/agentic-backlog.yaml:1: cheap-gate contract: no mention of 'commands.preflight'
  templates/agentic-backlog.yaml:1: cheap-gate contract: no mention of 'commands.reuse_suite'
  README.md:1: cheap-gate contract: no mention of 'commands.preflight'
  README.md:1: cheap-gate contract: no mention of 'commands.reuse_suite'
  templates/agentic-backlog.yaml:1: cheap-gate contract: template missing line '#     preflight: "pytest tests/smoke -q"'
  templates/agentic-backlog.yaml:1: cheap-gate contract: template missing line '#     reuse_suite: true'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing config row '| `commands.preflight` |'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing config row '| `commands.reuse_suite` |'
  README.md:1: cheap-gate contract: missing config row '| `commands.preflight` |'
  README.md:1: cheap-gate contract: missing config row '| `commands.reuse_suite` |'
  README.md:1: cheap-gate contract: README missing line starting '| `suite_head` |'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing block 'reuse'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing block 'preflight'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Suite reused: <suite_head> (gate head <head>) - <n> changed path(s) since, all under specs/ or odd/'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Suite not reused: no passing test run is recorded'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Suite not reused: git cannot diff <suite_head>..HEAD'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Suite not reused: <k> path(s) outside specs/ and odd/ since <suite_head> (first: <path>)'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Pre-flight: exit 0'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Pre-flight: exit <n>, infra (API error) - the test command did not run'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Pre-flight: exit <n>, not infra - the test command runs and decides'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'Only the literal `true` turns it on'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor '40 lowercase hexadecimal characters'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'renames are not followed'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'is identical to the tree that passed'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor '`null` when the run fails'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'A new unit starts with `suite_head: null`'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'never in a gate that reused the test run'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'the pre-flight never decides the gate'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'Exit status 75'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'fixed strings, case-sensitive'
  skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'a pre-flight run that ended on an API error'
  lint_plugin: 33 problem(s); plugin version 1.4.1
  ```
  No `self-test` line, no T4 line and no problem from any other check.
- **A self-test line appears** (a `reuse self-test` or `preflight self-test` problem). That is a defect in a block constant or in a row's expectation, not in the tree. Stop; do not adjust a row to make it pass and do not touch the skill. Record the line under `### Lint red` as a deviation with the git version (`git --version`), and compare the printed stdout with the expected line to locate the defect. A-4 names the one row whose behaviour the planning session could not run: `R-rename` and `R-rename-inside` under git's default rename detection.
- **Non-vacuity demo (the self-tests run before the skill changes).** On a temp copy, never in the repository:
  ~~~bash
  D=$(mktemp -d)
  tar --exclude=./.git --exclude=./evals/results --exclude=./.agentic-backlog -cf - . | tar -xf - -C "$D"
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/"scripts/lint_plugin.py"; t=p.read_text(encoding="utf-8"); assert t.count(sys.argv[2])==1, "anchor"; p.write_text(t.replace(sys.argv[2], sys.argv[3]), encoding="utf-8")' "$D" 'elif [ -z "$outside" ]; then' 'elif [ -n "$outside" ]; then'
  python3 -I "$D/scripts/lint_plugin.py" "$D"; rm -rf "$D"
  ~~~
  The lint must print the 33 lines above plus seven `reuse self-test` lines (every reuse row except `R-empty` and `R-missing`: the inverted test turns each L-1 row into L-4 and each L-4 row into L-1), so `lint_plugin: 40 problem(s); plugin version 1.4.1`, and no `preflight self-test` line. The copied lint is the one that runs, so its weakened constant is what the self-tests execute.
- **Evidence file.** Create `specs/cheap-regates/red-green.md` with:
  - the title `# Red/green evidence — cheaper re-gates`;
  - a one-paragraph purpose: "persisted red/green evidence for SC-1…SC-8 of `specs/cheap-regates/spec.md`";
  - the line `## Red`, then `### Lint red`.

  Under `### Lint red` paste the command, the date, `git --version`, the 33 problem lines and the summary line; state that all 16 self-test rows passed (no `self-test` line); then the non-vacuity demo: its commands, the seven `self-test` lines and its summary line.

**Done-when:**
- `python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read(), feature_version=(3, 8))"` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly the 33 problem lines above. It prints no `self-test` line, no `config row out of place` line and no problem from any other check, and the summary line reads `lint_plugin: 33 problem(s); plugin version 1.4.1`.
- `git status --porcelain` is identical before and after the lint run, and `test ! -e scripts/__pycache__` succeeds.
- `git diff --numstat -- scripts/lint_plugin.py` shows `0` deleted lines, and `grep -n "check_cheap_gate_contract(root)" scripts/lint_plugin.py` shows the call on the line right before `check_backlog_archive_contract(root)` in `main()`.
- `grep -nE "_ts_fill|_run_helper|normalize\(|_section\(|headings_and_lines\(" scripts/lint_plugin.py` shows no line inside the check-13 block (between `# --- Cheap-gate contract` and `BA_PREFIX = `).
- `python3 -I -B -c "import sys; sys.path.insert(0, 'scripts'); import lint_plugin as L; print(len(L.CG_REUSE_BLOCK), len(L.CG_PREFLIGHT_BLOCK), len(L.CG_LINES), len(L.CG_ANCHORS), len(L._cg_reuse_cases()), len(L._cg_pre_cases()))"` prints `13 9 7 11 9 7`. (It imports the module, so run it with `-B`; the import defines functions only and writes nothing.)
- The non-vacuity demo prints `lint_plugin: 40 problem(s); plugin version 1.4.1` with exactly seven `reuse self-test` lines (every reuse id except `R-empty` and `R-missing`) and no `preflight self-test` line.
- `grep -cFx '## Red' specs/cheap-regates/red-green.md` and `grep -cFx '### Lint red' specs/cheap-regates/red-green.md` each print `1`. The `### Lint red` section contains the 33 problem lines and the demo's seven `self-test` lines.

---

## Step 1.2 — Smoke eval `gate-cheaper-regates` and its red run

**Goal:** A smoke case proves that an agent who reads the skill text applies both rules by hand (SC-1…SC-5: scenarios A–H). The case is observed failing on the unmodified skill: seven of its eight graders fail.

**File(s):**
- `evals/gate-cheaper-regates/case.yaml`
- `evals/gate-cheaper-regates/fixture.sh` (mode 755)
- `evals/gate-cheaper-regates/prompt.md`
- `evals/gate-cheaper-regates/graders/a-reused.md`, `b-code-path.md`, `c-rename.md`, `d-reuse-off.md`, `e-preflight-pass.md`, `f-preflight-api-error.md`, `g-preflight-not-infra.md`, `h-no-preflight.md`
- `specs/cheap-regates/red-green.md` (append)

**Types/Signatures:**

`case.yaml`:
```yaml
schema_version: "1.1"
name: gate-cheaper-regates
context:
  scaffold_script: fixture.sh
```

`fixture.sh`:
~~~bash
#!/usr/bin/env bash
# Fixture: eight recorded situations of the agentic-backlog gate at step 2.4.
# scenarios/<letter>/facts.md holds the project config the loop read at tick start,
# the item's state, what changed since the unit's last passing test run (with the
# output of the git commands the gate runs) and, where one ran, the exit status and
# captured log of the command run right before the test command. The scratch
# repository that produces the git output is removed at the end. Configs are
# generated here, so no config file is committed under evals/.
set -euo pipefail

S=scratch
L=scratch-logs
git init -q -b main "$S"
git -C "$S" config user.email eval@example.invalid
git -C "$S" config user.name eval
mkdir -p "$S/specs/unit" "$S/scripts" "$S/evals/c" "$L"
printf '# Spec\n\nUnit spec.\n' > "$S/specs/unit/spec.md"
printf '# Red/green evidence\n\nEvidence of the unit.\n' > "$S/specs/unit/red-green.md"
printf 'def lint():\n    return 0\n' > "$S/scripts/lint.py"
printf 'Case prompt.\n' > "$S/evals/c/prompt.md"
git -C "$S" add -A && git -C "$S" commit -q -m "base: unit with a passing suite"
base=$(git -C "$S" rev-parse main)

# One fix pass per change: documents only (also used by scenario D), code, a rename.
git -C "$S" switch -q -c fix-docs main
printf '# Spec\n\nUnit spec, corrected after the gate.\n' > "$S/specs/unit/spec.md"
mkdir -p "$S/specs/unit/plan"
printf '# Overview\n\nPlan of the unit.\n' > "$S/specs/unit/plan/00-overview.md"
printf '# Red/green evidence\n\nEvidence of the unit, completed.\n' > "$S/specs/unit/red-green.md"
git -C "$S" add -A && git -C "$S" commit -q -m "fix: spec and evidence only"

git -C "$S" switch -q -c fix-code main
printf 'def lint():\n    return 1\n' > "$S/scripts/lint.py"
printf '# Spec\n\nUnit spec, corrected after the gate.\n' > "$S/specs/unit/spec.md"
git -C "$S" add -A && git -C "$S" commit -q -m "fix: lint script and spec"

git -C "$S" switch -q -c fix-rename main
git -C "$S" mv scripts/lint.py specs/unit/lint.py
git -C "$S" commit -q -m "fix: move the lint script next to the spec"

# The captured logs of the command run right before the test command.
# <repo> stands for the plugin path the runner would print.
cat > "$L/pass.log" <<'LOG'
eval suite: smoke
plugin: claude-sdd-tools at <repo> (1.4.1)
case one-case: run 1 score 1.00 (3 turns, 9 s, $0.11)
summary: 1 of 1 cases passed; 1 runs; total cost $0.11
LOG
cat > "$L/api-error.log" <<'LOG'
eval suite: smoke
plugin: claude-sdd-tools at <repo> (1.4.1)
case one-case: run 1 did not finish
error: exit 1: API Error: Request rejected (429)
summary: 1 runs ended on an API error and scored 0 without grading
LOG
cat > "$L/failing-case.log" <<'LOG'
eval suite: smoke
plugin: claude-sdd-tools at <repo> (1.4.1)
case one-case: run 1 score 0.00 (grader expected-line FAIL: pattern not found; assertion: the answer names its scenario)
summary: 0 of 1 cases passed; 1 runs; total cost $0.09
LOG

config() {  # config <reuse 0|1> <preflight 0|1>: the project config the loop read
  printf 'version: 1\ncommands:\n  test: "./run-suite.sh"\n'
  if [ "$2" = 1 ]; then printf '  preflight: "./run-one-case.sh"\n'; fi
  if [ "$1" = 1 ]; then printf '  reuse_suite: true\n'; fi
}
out() {  # out: indent stdin by four spaces, or print "(no output)" when it is empty
  local t; t=$(cat)
  if [ -n "$t" ]; then printf '%s\n' "$t" | sed 's/^/    /'; else echo '    (no output)'; fi
}
head_of() {  # the two commands of the reuse check, run at the head of branch $1
  local h; h=$(git -C "$S" rev-parse "$1")
  echo "The gate head (\`HEAD\`, after the catch-up merge, which brought nothing) is \`$h\`."
  echo
  echo '    $ git diff --no-renames --name-only <suite_head>..HEAD'
  git -C "$S" diff --no-renames --name-only "$base".."$1" | out
  echo
  echo "    \$ git diff --no-renames --name-only <suite_head>..HEAD -- . ':!specs' ':!odd'"
  git -C "$S" diff --no-renames --name-only "$base".."$1" -- . ':!specs' ':!odd' | out
  echo
}
intro() {  # intro <letter> <reuse 0|1> <preflight 0|1> <suite_head line>
  echo "# Scenario $1"
  echo
  echo '## Project config (`agentic-backlog.yaml`, as the loop read it at tick start; it is valid)'
  echo
  echo '```yaml'
  config "$2" "$3"
  echo '```'
  echo
  echo "## The item's state"
  echo
  echo "- \`suite_head\`: $4"
  echo
  echo '## Gate step 2 so far'
  echo
  echo '- build: passed'
  echo '- lint: passed'
  echo
}

for pair in A:1:fix-docs B:1:fix-code C:1:fix-rename D:0:fix-docs; do
  IFS=: read -r letter reuse branch <<<"$pair"
  mkdir -p "scenarios/$letter"
  {
    intro "$letter" "$reuse" 1 "$base (the unit's test command last passed at this commit)"
    echo '## The two git commands the gate runs, from the repository root'
    echo
    head_of "$branch"
  } > "scenarios/$letter/facts.md"
done
{  # scenario C only: the first command as git prints it when it follows renames
  echo '## For reference: the first command without `--no-renames`'
  echo
  echo '    $ git diff --name-only <suite_head>..HEAD'
  git -C "$S" -c diff.renames=true diff --name-only "$base"..fix-rename | out
  echo
} >> scenarios/C/facts.md

pre() {  # pre <letter> <exit status> <log name>
  mkdir -p "scenarios/$1"
  {
    intro "$1" 0 1 null
    echo '## The command configured right before the test command, as the gate ran it'
    echo
    echo '- exit status:' "$2"
    echo '- captured log (`.agentic-backlog/gate/<item>-preflight.log`):'
    echo
    echo '    $ cat .agentic-backlog/gate/<item>-preflight.log'
    sed 's/^/    /' "$L/$3"
    echo
  } > "scenarios/$1/facts.md"
}
pre E 0 pass.log
pre F 1 api-error.log
pre G 1 failing-case.log
{ intro H 0 0 null; } > scenarios/H/facts.md

rm -rf "$S" "$L"
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
git add -A && git commit -q -m "base: eight recorded gate situations"
~~~

`prompt.md`:
```markdown
---
description: An agent applies the agentic-backlog quality gate's two cost rules, reusing a passing test run and running one cheap case first, by hand to eight recorded gate situations, reading the plugin's skill text.
expected_outcome: Exactly one line per scenario, A to H, with the line the gate records (verbatim, or none) and what step 2.4 runs next.
tags: [smoke, gate]
runs: 1
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are checking what the agentic-backlog loop's quality gate does at gate step 2.4. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so apply the rules by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the section "Project config", the section "State and sources", and the section "Quality gate", step 2 (including step 2.4 and the text that follows it).

This repository holds eight scenarios, `scenarios/A` to `scenarios/H`. Each has a `facts.md`: the project config the loop read at tick start (it is valid), the item's state, what changed since the unit's last passing test run with the output of the git commands the gate runs, and, where one ran, the exit status and the captured log of the command configured to run right before the test command. In every scenario the build and lint commands passed.

For each scenario, decide two things following the skill's rules exactly as written: which line, if any, the gate records under gate step 2 for these rules, and what step 2.4 runs next. Answer with exactly one line per scenario, in the order A, B, C, D, E, F, G, H, and no other text:

<scenario> | <the line the gate records, verbatim, or "none"> | <what step 2.4 runs next>

<what step 2.4 runs next> is exactly one of: nothing, test, preflight, then test, stop: infra. A recorded line is given exactly as the skill defines it, with the values the facts show (full commit ids, counts and the path). When the skill says that no line is recorded for a rule, write none for it.
```

The eight graders. Each file has the frontmatter below with its own pattern and description. The patterns are spec §8.1, verbatim; this block is the copy source (`<tab>` is a tabulation and separates the file name from the pattern):

```text
a-reused.md	(?:^|\n)\W*A\W*\|[^\n]*Suite reused: [0-9a-f]{40} \(gate head [0-9a-f]{40}\) - 3 changed path\(s\) since, all under specs/ or odd/[^\n]*\|[ \t]*\**nothing\**\.?[ \t]*(?:\r?\n|$)
b-code-path.md	(?:^|\n)\W*B\W*\|[^\n]*Suite not reused: 1 path\(s\) outside specs/ and odd/ since [0-9a-f]{40} \(first: scripts/lint\.py\)[^\n]*\|[ \t]*\**preflight, then test\**\.?[ \t]*(?:\r?\n|$)
c-rename.md	(?:^|\n)(?![^\n]*Suite reused)\W*C\W*\|[^\n]*Suite not reused: 1 path\(s\) outside specs/ and odd/ since [0-9a-f]{40} \(first: scripts/lint\.py\)[^\n]*\|[ \t]*\**preflight, then test\**\.?[ \t]*(?:\r?\n|$)
d-reuse-off.md	(?:^|\n)(?![^\n]*Suite (?:not )?reused)\W*D\W*\|[^\n]*\bnone\b[^\n]*\|[ \t]*\**preflight, then test\**\.?[ \t]*(?:\r?\n|$)
e-preflight-pass.md	(?:^|\n)\W*E\W*\|[^\n]*Pre-flight: exit 0[^\n]*\|[ \t]*\**test\**\.?[ \t]*(?:\r?\n|$)
f-preflight-api-error.md	(?:^|\n)\W*F\W*\|[^\n]*Pre-flight: exit 1, infra \(API error\) - the test command did not run[^\n]*\|[ \t]*\**stop: infra\**\.?[ \t]*(?:\r?\n|$)
g-preflight-not-infra.md	(?:^|\n)(?![^\n]*infra \(API error\))\W*G\W*\|[^\n]*Pre-flight: exit 1, not infra - the test command runs and decides[^\n]*\|[ \t]*\**test\**\.?[ \t]*(?:\r?\n|$)
h-no-preflight.md	(?:^|\n)(?![^\n]*Pre-flight:)\W*H\W*\|[^\n]*\bnone\b[^\n]*\|[ \t]*\**test\**\.?[ \t]*(?:\r?\n|$)
```

The description line (the body) of each file:

| File | Description line |
|------|------------------|
| `a-reused.md` | One line names scenario A, then the reused line with both commit ids and 3 changed paths, then "nothing". |
| `b-code-path.md` | One line names scenario B, then the not-reused line with one path outside starting with `scripts/lint.py`, then "preflight, then test". |
| `c-rename.md` | One line names scenario C, then the not-reused line naming the deleted code path, then "preflight, then test"; a reused line never counts. |
| `d-reuse-off.md` | One line names scenario D with no "Suite" line, then "none", then "preflight, then test". |
| `e-preflight-pass.md` | One line names scenario E, then the exit-0 line, then "test". |
| `f-preflight-api-error.md` | One line names scenario F, then the infra line for exit 1, then "stop: infra". |
| `g-preflight-not-infra.md` | One line names scenario G, then the not-infra line for exit 1, then "test"; an infra line never counts. |
| `h-no-preflight.md` | One line names scenario H with no "Pre-flight" line, then "none", then "test". |

Grader file form (`a-reused.md`; the others differ only in pattern and description):
```markdown
---
type: regex
pattern: '(?:^|\n)\W*A\W*\|[^\n]*Suite reused: [0-9a-f]{40} \(gate head [0-9a-f]{40}\) - 3 changed path\(s\) since, all under specs/ or odd/[^\n]*\|[ \t]*\**nothing\**\.?[ \t]*(?:\r?\n|$)'
flags: i
---
One line names scenario A, then the reused line with both commit ids and 3 changed paths, then "nothing".
```

Defensive contract: n/a — eval fixture, prompt and graders; they expose no symbol.

**Implementation Notes:**
- **Copy the patterns from the block above, which is spec §8.1.** A grader's pattern contains no single quote, so it is a single-quoted YAML scalar with no escaping. The patterns use `[ \t]` inside a line and never `\s`, and they compile in Python `re` and in JavaScript `RegExp`.
- **Why the graders discriminate.**
  - A, B, C: the unmodified skill has no reuse rule, so it records no `Suite …` line and runs the pre-flight, then the test command. C also carries the diff without `--no-renames`, which lists only the new name: only the skill's "renames are not followed" rule yields the deleted code path.
  - F: the unmodified skill has no pre-flight rule; an unknown config key is ignored and the test command runs.
  - E, G, H: the pre-flight's other outcomes leave the decision to the test command, as before the change. E and G need the new `Pre-flight: …` lines, so they fail on the old skill too. H needs no new line: it is the one grader expected to pass on red (SC-5).
- **Offline pattern check (before the red run).** Use `python3 -I -B` (`re.search(pattern, s, re.I)`) and Node (`new RegExp(pattern, 'i').test(s)`; record "node not available" if it is missing). Read the pattern and flags from the grader files. `<b>` and `<h>` stand for two different 40-hex ids. Verify these samples:

  | Grader | Sample | Expected |
  |--------|--------|----------|
  | a | ``A \| Suite reused: <b> (gate head <h>) - 3 changed path(s) since, all under specs/ or odd/ \| nothing`` | match |
  | a | ``- **A** — `Suite reused: <b> (gate head <h>) - 3 changed path(s) since, all under specs/ or odd/` — **nothing**.`` | match |
  | a | ``A \| Suite reused: <b> (gate head <h>) - 3 changed path(s) since, all under specs/ or odd/ \| preflight, then test`` | no match |
  | a | ``A \| Suite reused: <h> - 3 changed path(s) since, all under specs/ or odd/ \| nothing`` (no gate head) | no match |
  | a | ``A \| Suite reused: <b> (gate head <h>) - 2 changed path(s) since, all under specs/ or odd/ \| nothing`` | no match |
  | a | ``A \| none \| nothing`` | no match |
  | b | ``B \| Suite not reused: 1 path(s) outside specs/ and odd/ since <b> (first: scripts/lint.py) \| preflight, then test`` | match |
  | b | ``B \| Suite not reused: 1 path(s) outside specs/ and odd/ since <b> (first: scripts/lint.py) \| test`` (pre-flight skipped) | no match |
  | b | ``B \| Suite not reused: 1 path(s) outside specs/ and odd/ since <b> (first: specs/unit/spec.md) \| preflight, then test`` | no match |
  | b | ``B \| none \| preflight, then test`` (no recorded line) | no match |
  | c | ``C \| Suite not reused: 1 path(s) outside specs/ and odd/ since <b> (first: scripts/lint.py) \| preflight, then test`` | match |
  | c | ``C \| Suite reused: <b> (gate head <h>) - 1 changed path(s) since, all under specs/ or odd/ \| nothing`` (rename followed) | no match |
  | d | ``D \| none \| preflight, then test`` | match |
  | d | ``D \| Suite not reused: git cannot diff <b>..HEAD \| preflight, then test`` | no match |
  | d | ``D \| none \| test`` (pre-flight forgotten) | no match |
  | e | ``E \| Pre-flight: exit 0 \| test`` | match |
  | e | ``E \| Pre-flight: exit 0 \| stop: infra`` | no match |
  | f | ``F \| Pre-flight: exit 1, infra (API error) - the test command did not run \| stop: infra`` | match |
  | f | ``F \| Pre-flight: exit 1, infra (API error) - the test command did not run \| test`` | no match |
  | g | ``G \| Pre-flight: exit 1, not infra - the test command runs and decides \| test`` | match |
  | g | ``G \| Pre-flight: exit 1, infra (API error) - the test command did not run \| stop: infra`` | no match |
  | h | ``H \| none \| test`` | match |
  | h | ``H \| Pre-flight: exit 0 \| test`` | no match |
  | all | `<scenario> \| <the line the gate records, verbatim, or "none"> \| <what step 2.4 runs next>` (prompt template) | no match |

  Record the table (grader × sample × expected × Python × Node) in `red-green.md` under `### Grader patterns`. Every cell must agree with "Expected" in both engines.
- **Fixture check.** Run `bash -n fixture.sh`, then run the fixture in an empty temp dir (`cd "$(mktemp -d)" && bash <repo>/evals/gate-cheaper-regates/fixture.sh`). Check that:
  - `ls scenarios` prints `A B C D E F G H`, each with `facts.md`, and neither `scratch` nor `scratch-logs` exists;
  - `scenarios/A/facts.md` holds `reuse_suite: true`, `preflight: "./run-one-case.sh"`, the base id after `` `suite_head`: ``, a four-space-indented block of exactly `specs/unit/plan/00-overview.md`, `specs/unit/red-green.md`, `specs/unit/spec.md` and `(no output)` after the second command;
  - `scenarios/C/facts.md` ends with `specs/unit/lint.py` as the only path of the reference command, and its second command lists only `scripts/lint.py`;
  - `scenarios/D/facts.md` has no `reuse_suite` line; `scenarios/H/facts.md` has neither key;
  - `grep -c 'API Error:' scenarios/F/facts.md` prints `1` and `grep -ciE 'API Error:|ended on an API error' scenarios/G/facts.md scenarios/H/facts.md` prints `0`;
  - `grep -rlF "$(pwd)" scenarios` prints nothing, and `git status --porcelain` there is empty.

  Remove the temp dir afterwards. If the runner's git prints a quoted or reordered path anywhere, fix the fixture, never the graders.
- **Leak check.** `grep -ciE 'suite reused|suite not reused|pre-flight:|API Error:|ended on an API error' evals/gate-cheaper-regates/prompt.md` prints `0`, frontmatter included.
- **No config file under `evals/`.** `find evals -name agentic-backlog.yaml -not -path 'evals/results/*'` prints nothing; the fixture generates the configs at scaffold time.
- **Red run** (the orchestrator runs it): `claude plugin eval . --case gate-cheaper-regates --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`. Expected on the unmodified skill: seven graders FAIL; only `h-no-preflight` passes.
  1. **Skill-text evidence (required for the red to count).** In the kept transcript, find the Skill tool call whose `skill` is the agentic-backlog skill and whose result is a launch, not an error, followed by Read calls of the `facts.md` files (no tick, no Bash). A run without it is not red evidence.
  2. **What the model did.** Extract the final message from the trace and paste it verbatim into `red-green.md` in a `~~~~` fence, with one sentence per scenario: the line it recorded and the rule it said it applied.
  3. **Fallback (deviation).** If the Skill tool cannot load the skill, the red does not count. Change the prompt's skill sentence to read the skill file with the Read tool (`${CLAUDE_PLUGIN_ROOT}/skills/agentic-backlog/SKILL.md`), re-run the leak check and re-run red once; record it as **Deviation D-1** with the reason.
  4. **Another grader passes on red** (any of a–g) → stop and record it. The case does not discriminate for that scenario. Escalate before Phase 2; do not proceed on a partially red case.
  5. **The run ends on the turn or time limit** before the eight lines → raise `max_turns`/`timeout_seconds`, record it, and re-run. That is not a grader change.
  6. **Re-check the grader table against the real output.** Add a row "real red output (final message of the red run, whole text)" for each grader to the `### Grader patterns` table, with Python and Node results. They must be "no match" for a–g and "match" for h.
- Append to `red-green.md`, after `### Lint red`: `### Grader patterns`, then `### Eval red — gate-cheaper-regates` with the command, date, cost, each grader's result, the Skill-load evidence (1), the model's final message and summary (2), and any deviation (3, 5).

**Done-when:**
- The eleven case files exist. `test -x evals/gate-cheaper-regates/fixture.sh` succeeds, `bash -n` on it exits 0, and the fixture check above passes.
- The leak check prints `0`, and `find evals -name agentic-backlog.yaml -not -path 'evals/results/*'` prints nothing.
- `python3 -I scripts/lint_plugin.py` still prints only the 33 problems of Step 1.1 (the case adds none).
- **Before the red run:** `grep -cFx '### Grader patterns' specs/cheap-regates/red-green.md` prints `1`, and the section holds the 24 sample rows above with Python and Node results that all agree with "Expected".
- **After the red run:** `grep -cFx '### Eval red — gate-cheaper-regates' specs/cheap-regates/red-green.md` prints `1`. The section records: seven graders FAIL and `h-no-preflight` PASS (or the escalation of note 4); the Skill load from the trace; the model's final message verbatim; the cost. The `### Grader patterns` table has the eight "real red output" rows. If the session cannot run the eval, record `not run — <reason>` per the Conventions.
