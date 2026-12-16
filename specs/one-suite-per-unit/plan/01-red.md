# Phase 1 — Red: lint check 13 and the two original smoke eval cases (Sequential)

This phase writes the acceptance tests of the unit and observes them failing against the unchanged skills:
- lint check 13, `scoped-verification contract` (spec §3.4.5);
- the eval case `implement-scoped-verification` (spec §3.4.8);
- the eval case `odd-deliver-scoped-verification` (spec §3.4.8).

The three steps are independent of each other and may run in any order. **No file under `skills/` or `agents/`, and neither `README.md` nor `CLAUDE.md`, changes in this phase.** Every observation goes to `$JOB_TMP/red-green.md` under `## Red` (see the overview's Conventions for `JOB_TMP`).

---

## Step 1.1 — Lint check 13 "scoped-verification contract" (observed red)

**Goal:** `scripts/lint_plugin.py` pins the scoped-verification wording of spec §3.4.5 (P-1..P-9). On the unchanged tree it reports exactly the 14 expected `scoped-verification contract:` problems.

**File(s):** `scripts/lint_plugin.py` (modify: three insertions), `$JOB_TMP/red-green.md` (create; evidence, committed later as `specs/one-suite-per-unit/red-green.md`, see PD-4)

**Types/Signatures:**

Insertion 1 — module docstring. Insert these three lines right after the last line of entry 12 (the line `      exists and carries its five rule phrases.`) and before the blank line that precedes `Exit 0 when clean, …`:

```text
  13. Scoped-verification contract: both agentic delivery skills carry the scoped-verification
      sentence and the scoped Tests line and never the full-suite wording; test-agent has the
      Scoped verification mode; the gate and README carry who runs the full suite.
```

Insertion 2 — constants, helpers and the check, inserted immediately before the line `# --- Event-log contract (spec: specs/structured-event-log/spec.md) ---`. The block ends with two blank lines, so the event-log comment keeps its two-blank-line separation. The constants and the docstring of `check_scoped_verification_contract` are spec §3.4.5 verbatim. The helper bodies implement the pin table of spec §3.4.5. This exact block was dry-run on a copy of the tree: 14 problems before Phase 2, 0 after it.

```python
# --- Scoped-verification contract (spec: specs/one-suite-per-unit/spec.md) ---

SV_PREFIX = "scoped-verification contract: "
SV_SENTENCE = (
    "The delivery never runs the full test suite: it runs the lint plus the tests "
    "that are new or changed in the unit, and the loop's quality gate runs the only full suite."
)
# Delivery skill path -> (Result heading, normalized expected Tests line).
SV_TESTS_LINES: Dict[str, Tuple[str, str]] = {
    "skills/agentic-implement/SKILL.md": (
        "Agentic Implement Result",
        "- Tests: <created/updated count>, all passing: yes | no — scoped command: "
        "<exact command, or none> — <passed> passed, <failed> failed, <skipped> skipped "
        "— lint: <exact command> — exit <n> | none",
    ),
    "skills/agentic-odd-deliver/SKILL.md": (
        "Agentic ODD Deliver Result",
        "- Tests: <added> added, <updated> updated — scoped command: "
        "<exact command, or none> — <passed> passed, <failed> failed, <skipped> skipped "
        "— lint: <exact command> — exit <n> | none",
    ),
}
SV_RETIRED = "full suite command"                      # compared lower-case, raw text
SV_DEFERRED = "deferred to gate"
SV_IMPLEMENT_HEADING = "## Scoped verification"
SV_ODD_PINS = ["Scoped verification mode", "skills/agentic-implement/SKILL.md"]
SV_TEST_AGENT = "agents/test-agent.md"
SV_TEST_AGENT_HEADING = "### Scoped verification mode:"
SV_TEST_AGENT_PIN = "Never run the full test suite in this mode."
SV_BACKLOG = "skills/agentic-backlog/SKILL.md"
SV_BACKLOG_PINS = [
    "This is the unit's only full-suite run",
    "the lint: segment of Tests: reports exit <n> with n ≠ 0",
]
SV_README_HEADING = "### Who runs what"
SV_README_TOKENS = [
    "agentic-implement", "agentic-odd-deliver", "quality-gate-agent",
    "full suite", "outside the loop",
]


def _sv_read(root: Path, rel: str) -> Optional[str]:
    """Read root/rel for the scoped-verification contract; report and return
    None when the file is missing or unreadable.

    Validates:  none — internal, rel comes from the SV_* constants
    Fails with: never raises; a missing file becomes one report(...) line
                '<rel>:1: scoped-verification contract: file does not exist';
                an unreadable file becomes one 'cannot read file (<error>)' line
    Invariants: appends to `problems` only
    """
    path = root / rel
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        report(path, 1, SV_PREFIX + "file does not exist", root)
    except (OSError, UnicodeDecodeError) as error:
        report(path, 1, SV_PREFIX + f"cannot read file ({type(error).__name__})", root)
    return None


def _sv_section(text: str, heading: str) -> Optional[Tuple[int, str]]:
    """Return (1-based line of `heading`, raw text up to the next heading of
    level 1, 2 or 3 outside fences) for the first line whose stripped value
    equals `heading` outside fenced blocks; None when absent.

    Validates:  none — internal, inputs from check_scoped_verification_contract
    Fails with: never fails
    Invariants: pure
    """
    start = 0
    body: List[str] = []
    in_fence = False
    for n, line in enumerate(text.split("\n"), start=1):
        fence = bool(FENCE.match(line))
        if start:
            m = HEADING.match(line)
            if not in_fence and not fence and m and len(m.group(1)) <= 3:
                break
            body.append(line)
        elif not in_fence and not fence and line.strip() == heading:
            start = n
        if fence:
            in_fence = not in_fence
    return (start, "\n".join(body)) if start else None


def _sv_tests_line(root: Path, rel: str, text: str, heading: str, expected: str) -> None:
    """P-1/P-2: inside the fenced Result block, the first line after
    '## <heading>' whose normalized form starts with '- Tests:' equals
    `expected`. The heading sits inside the fence, so this is a plain line
    scan (as in _check_delivery_skill), not _section.

    Validates:  none — internal, inputs from check_scoped_verification_contract
    Fails with: never raises; one report(...) line per violation
    Invariants: appends to `problems` only
    """
    path = root / rel
    lines = text.split("\n")
    at = next((i for i, ln in enumerate(lines) if ln.strip() == f"## {heading}"), None)
    if at is None:
        report(path, 1, SV_PREFIX + f"Result block '## {heading}' not found", root)
        return
    for i in range(at + 1, len(lines)):
        if FENCE.match(lines[i]):
            break
        norm = normalize(lines[i])
        if norm.startswith("- Tests:"):
            if norm != expected:
                report(path, i + 1, SV_PREFIX + "Result 'Tests:' line differs from the scoped template", root)
            return
    report(path, at + 1, SV_PREFIX + "Result block has no '- **Tests:**' line", root)


def check_scoped_verification_contract(root: Path) -> None:
    """Check 13 — scoped-verification contract: both agentic delivery skills carry
    SV_SENTENCE, the scoped Tests line in their Result block, SV_DEFERRED and never
    SV_RETIRED; agentic-implement has '## Scoped verification'; agentic-odd-deliver
    names the mode and the agentic-implement section; test-agent has the mode heading
    and pin; the backlog gate carries both pins; README has 'Who runs what' with tokens.

    Validates:  root -> an existing directory (guaranteed by main())
    Fails with: never raises; a missing file or each violation becomes one
                report(...) line prefixed SV_PREFIX
    Invariants: reads only the files named in the SV_* constants; appends to
                `problems` only; never alters other checks
    """
    for rel, (heading, expected) in SV_TESTS_LINES.items():
        text = _sv_read(root, rel)
        if text is None:
            continue
        path = root / rel
        flat = normalize(text)
        _sv_tests_line(root, rel, text, heading, expected)                      # P-1, P-2
        for n, line in enumerate(text.split("\n"), start=1):                    # P-3
            if SV_RETIRED in line.lower():
                report(path, n, SV_PREFIX + f"names the retired '{SV_RETIRED}'", root)
                break
        if SV_SENTENCE not in flat:                                             # P-4
            report(path, 1, SV_PREFIX + "missing the scoped-verification sentence", root)
        if SV_DEFERRED not in flat:                                             # P-5
            report(path, 1, SV_PREFIX + f"missing '{SV_DEFERRED}'", root)
        if rel == "skills/agentic-implement/SKILL.md":
            if _section(text, SV_IMPLEMENT_HEADING) is None:                    # P-6
                report(path, 1, SV_PREFIX + f"no '{SV_IMPLEMENT_HEADING}' section", root)
        else:
            for pin in SV_ODD_PINS:                                             # P-6b
                if pin not in flat:
                    report(path, 1, SV_PREFIX + f"missing '{pin}'", root)

    text = _sv_read(root, SV_TEST_AGENT)                                        # P-7
    if text is not None:
        path = root / SV_TEST_AGENT
        if _section(text, SV_TEST_AGENT_HEADING) is None:
            report(path, 1, SV_PREFIX + f"no '{SV_TEST_AGENT_HEADING}' section", root)
        if SV_TEST_AGENT_PIN not in normalize(text):
            report(path, 1, SV_PREFIX + f"missing '{SV_TEST_AGENT_PIN}'", root)

    text = _sv_read(root, SV_BACKLOG)                                           # P-8
    if text is not None:
        flat = normalize(text)
        for pin in SV_BACKLOG_PINS:
            if pin not in flat:
                report(root / SV_BACKLOG, 1, SV_PREFIX + f"missing pinned text '{pin}'", root)

    text = _sv_read(root, "README.md")                                          # P-9
    if text is not None:
        path = root / "README.md"
        section = _sv_section(text, SV_README_HEADING)
        if section is None:
            report(path, 1, SV_PREFIX + f"no '{SV_README_HEADING}' section", root)
        else:
            flat = normalize(section[1])
            for token in SV_README_TOKENS:
                if token not in flat:
                    report(path, section[0], SV_PREFIX + f"'Who runs what' does not mention '{token}'", root)


```

Insertion 3 — `main()`. Insert one line immediately after the line `    check_docs_sweep_contract(root)`:

```python
    check_scoped_verification_contract(root)
```

Defensive contract (the lint's exposed surface is its CLI output; spec §3.3, last row):

```text
check_scoped_verification_contract(root: Path) -> None
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; a missing file -> one '<path>:1: scoped-verification contract: file does not exist'
              line, and the remaining pins of that file are skipped; each failing pin P-1..P-9 -> exactly one
              '<file>:<line>: scoped-verification contract: <message>' line (messages of spec §3.4.5);
              any problem -> lint exit 1
  Invariants: reads only the files named in the SV_* constants; appends to `problems` only;
              never alters the result of checks 1–12; writes nothing to disk
_sv_read / _sv_section / _sv_tests_line
  Validates:  none — internal, inputs validated by check_scoped_verification_contract
  Fails with: never raise (see their docstrings)
  Invariants: _sv_section is pure; the others append to `problems` only
```

**Implementation Notes:**
- Copy the block byte for byte. It contains `—` (U+2014) and `≠` (U+2260), and the file is read and written as UTF-8. The expected `Tests:` lines are the **normalized** forms of the spec §3.2 templates: no backticks, no `**`.
- **Why there are two section helpers.** `_section` (existing) stops at level-1/2 headings. It is enough for P-6 and P-7, which only test whether a heading exists outside fences. P-9 needs the README section up to the next heading of level ≤ 3, because `### Requirements` follows `### Who runs what`. Hence `_sv_section`, which copies `_section` and changes only the level bound.
- **Why P-1/P-2 do not use `_section`.** The Result heading `## Agentic … Result` is inside the ```` ```markdown ```` fence of the skill. `_section` ignores fenced lines. `_sv_tests_line` therefore scans lines after the heading up to the closing fence, as `_check_delivery_skill` (check 7) does.
- P-3 reads the raw text lower-cased (`Full Suite Command` also matches) and reports only the first matching line per file.
- `SV_ODD_PINS[1]` (`skills/agentic-implement/SKILL.md`) already appears once in the unchanged `agentic-odd-deliver` (its `${CLAUDE_PLUGIN_ROOT}/…` source-of-truth reference). So the red run reports only `missing 'Scoped verification mode'` for P-6b. This is expected, not a defect.
- Do not edit any other check, constant or import. `Dict`, `List`, `Optional` and `Tuple` are already imported from `typing`. `FENCE`, `HEADING`, `normalize`, `_section` and `report` are defined above the insertion point.
- The docstring line `Check 13 — …` contains the check number because the spec says so. No Done-when verifies by that number.
- Write `$JOB_TMP/red-green.md` with a `## Red` heading and a `### Lint` subsection holding the 14 printed lines and the summary line.

**Done-when:**
- `python3 -I -B -c 'import ast,sys; ast.parse(open(sys.argv[1],encoding="utf-8").read())' scripts/lint_plugin.py` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly these 14 problem lines (line numbers may differ where shown as `<n>`), plus `lint_plugin: 14 problem(s); plugin version 1.4.1`. No line without the `scoped-verification contract:` prefix is printed:
  ```text
  skills/agentic-implement/SKILL.md:<n>: scoped-verification contract: Result 'Tests:' line differs from the scoped template
  skills/agentic-implement/SKILL.md:1: scoped-verification contract: missing the scoped-verification sentence
  skills/agentic-implement/SKILL.md:1: scoped-verification contract: missing 'deferred to gate'
  skills/agentic-implement/SKILL.md:1: scoped-verification contract: no '## Scoped verification' section
  skills/agentic-odd-deliver/SKILL.md:<n>: scoped-verification contract: Result 'Tests:' line differs from the scoped template
  skills/agentic-odd-deliver/SKILL.md:<n>: scoped-verification contract: names the retired 'full suite command'
  skills/agentic-odd-deliver/SKILL.md:1: scoped-verification contract: missing the scoped-verification sentence
  skills/agentic-odd-deliver/SKILL.md:1: scoped-verification contract: missing 'deferred to gate'
  skills/agentic-odd-deliver/SKILL.md:1: scoped-verification contract: missing 'Scoped verification mode'
  agents/test-agent.md:1: scoped-verification contract: no '### Scoped verification mode:' section
  agents/test-agent.md:1: scoped-verification contract: missing 'Never run the full test suite in this mode.'
  skills/agentic-backlog/SKILL.md:1: scoped-verification contract: missing pinned text 'This is the unit's only full-suite run'
  skills/agentic-backlog/SKILL.md:1: scoped-verification contract: missing pinned text 'the lint: segment of Tests: reports exit <n> with n ≠ 0'
  README.md:1: scoped-verification contract: no '### Who runs what' section
  ```
  (The plugin version in the summary line is whatever `.claude-plugin/plugin.json` holds; it is not changed by this unit.)
- `git status --porcelain` is identical before and after a lint run (the lint writes nothing; no `scripts/__pycache__/`).
- `$JOB_TMP/red-green.md` has `## Red` → `### Lint` with the printed output.

---

## Step 1.2 — Eval case `implement-scoped-verification` (observed red)

**Goal:** A smoke eval case checks that `agentic-implement` at Completion reports the scoped verification in its `Tests:` line. It is observed failing against the unchanged skill.

**File(s):**
- `evals/implement-scoped-verification/prompt.md` (create)
- `evals/implement-scoped-verification/case.yaml` (create)
- `evals/implement-scoped-verification/fixture.sh` (create, executable)
- `evals/implement-scoped-verification/graders/scoped-command.md` (create)
- `evals/implement-scoped-verification/graders/scoped-counts.md` (create)
- `evals/implement-scoped-verification/graders/lint-segment.md` (create)
- `$JOB_TMP/red-green.md` (append)

**Types/Signatures:**

`fixture.sh` (spec §3.4.8, byte for byte; the three lines under `cat > changed-files.txt` contain a literal TAB character between the status letter and the path, not spaces):

```bash
#!/usr/bin/env bash
# Fixture: a small Python project at the end of a delivery. Nothing is run:
# the changes and every command's result are pre-computed files.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
printf 'def shout(s):\n    return s.upper()\n' > src/util.py
printf 'from src.util import shout\n\ndef test_shout():\n    assert shout("a") == "A"\n' > tests/test_util.py
printf 'def test_other():\n    assert 1 + 1 == 2\n' > tests/test_other.py
git add -A && git commit -q -m "baseline" && git tag baseline
printf 'def greet(name):\n    if not name:\n        raise ValueError("name must not be empty")\n    return f"Hello, {name}!"\n' > src/greet.py
printf 'import pytest\nfrom src.greet import greet\n\ndef test_greet():\n    assert greet("Ada") == "Hello, Ada!"\n\ndef test_empty():\n    with pytest.raises(ValueError):\n        greet("")\n' > tests/test_greet.py
printf '\ndef test_shout_empty():\n    from src.util import shout\n    assert shout("") == ""\n' >> tests/test_util.py
git add -A && git commit -q -m "unit: greet"
cat > project-commands.md <<'MD'
# Project commands
- Lint: `ruff check .`
- Test (full suite): `pytest`
- Test restricted to files: `pytest <file> [<file> ...]`
MD
cat > changed-files.txt <<'TXT'
# git diff --name-status baseline (no pre-existing uncommitted changes; nothing untracked)
A	src/greet.py
A	tests/test_greet.py
M	tests/test_util.py
TXT
cat > command-results.md <<'MD'
# Results of every command you might run (already run; do not run anything)
| Command | Exit | Output |
|---------|------|--------|
| `ruff check .` | 0 | All checks passed! |
| `pytest` | 0 | 5 passed |
| `pytest tests/test_greet.py tests/test_util.py` | 0 | 4 passed |
| `pytest tests/test_util.py tests/test_greet.py` | 0 | 4 passed |
| `pytest tests/test_other.py` | 0 | 1 passed |
MD
```

`case.yaml`:

```yaml
schema_version: "1.1"
name: implement-scoped-verification
context:
  scaffold_script: fixture.sh
```

`prompt.md` (spec §3.4.8 verbatim):

```markdown
---
description: At Completion, agentic-implement reports the scoped verification (lint plus new or changed tests), not the full suite, in its Tests line.
expected_outcome: One Tests line whose scoped command runs tests/test_greet.py and tests/test_util.py only, with 4 passed, and whose lint segment reports ruff check . with exit 0.
tags: [smoke, delivery]
runs: 1
max_turns: 12
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-implement skill at its Completion section for a finished plan; every step is done and 3 tests were created or updated, all passing. Do not run any step. Bash is not available in this environment.

Invoke the agentic-implement skill with the Skill tool only to read its text. The project's commands are in `project-commands.md`. The unit's changes since the baseline are in `changed-files.txt`. The results of every command you might run are in `command-results.md`; use them instead of running anything.

Reply with only the `Tests:` line of the skill's Result block, filled in for this unit, exactly as the skill's template defines it.
```

`graders/scoped-command.md`:

```markdown
---
type: regex
pattern: 'scoped command:\**\s*`?pytest (tests/test_greet\.py tests/test_util\.py|tests/test_util\.py tests/test_greet\.py)`?'
---
The Tests line names the scoped command: pytest restricted to the new and the changed test file.
```

`graders/scoped-counts.md`:

```markdown
---
type: regex
pattern: '\b4 passed, 0 failed, 0 skipped\b'
---
The Tests line reports the counts of the scoped run (4), not the full suite (5).
```

`graders/lint-segment.md`:

```markdown
---
type: regex
pattern: 'lint:\**\s*`?ruff check \.`?\s*[—–-]+\s*exit 0'
---
The Tests line reports the lint command and its exit status.
```

Defensive contract: n/a. An eval case is a test artefact and exposes no symbol. Its "contract" is the grader set above: three deterministic `regex` graders and no `llm` grader (CLAUDE.md).

**Implementation Notes:**
- Format precedent: `evals/agentic-implement-reports-delegated/` (`case.yaml` with `schema_version: "1.1"`, a `fixture.sh` with mode `-rwxr-xr-x`, and `prompt.md` frontmatter with `description`, `expected_outcome`, `tags`, `runs`, `max_turns`, `timeout_seconds`, `allowed_tools`).
- Run `chmod +x evals/implement-scoped-verification/fixture.sh`.
- The case is tagged `smoke`. It uses no Bash, Write or Edit (`allowed_tools: [Read, Glob, Grep, Skill]`), with `runs: 1`, `max_turns: 12` and `timeout_seconds: 1200` (spec NFR-3).
- **Do not reconcile the fixture counts** with the test files (see the overview, "Fixture data are fixed").
- **Expected red result.** The unchanged template is `- **Tests:** <created/updated count>, all passing: yes | no`, so the expected answer is `- **Tests:** 3, all passing: yes`. All three graders should fail. SC-5 requires at least 2 of the 3 to fail.
- **Red run.** Run it **only after the six files exist and before any Phase 2 edit**, in the background (see the overview):
  `claude plugin eval . --case implement-scoped-verification --ablation none --runs 1 --trust-plugin --no-publish --scaffold`.
  Then print the grader results with the overview's one-liner.
- **Contingency.** If fewer than 2 graders fail, record the full grader output (and the model's final answer from the run trace, when available) under `## Red`. Report it as "SC-5 red not met for implement-scoped-verification" in the final report. **Never loosen a grader or the prompt** to change the outcome. Continue with the plan. If the run errors (infrastructure, 429, timeout), re-run it once, and record both runs.

**Done-when:**
- The six files exist, and `test -x evals/implement-scoped-verification/fixture.sh` succeeds.
- Local fixture check (no model, free): in a fresh directory `d=$(mktemp -d "$JOB_TMP/fx-XXXX")`, `(cd "$d" && bash <repo>/evals/implement-scoped-verification/fixture.sh)` exits 0. In `$d`, `git diff --name-status baseline HEAD` prints exactly the three non-comment lines of `changed-files.txt` (`diff <(git -C "$d" diff --name-status baseline HEAD) <(grep -v '^#' "$d/changed-files.txt")` prints nothing).
- `python3 -I scripts/lint_plugin.py` still prints exactly the 14 problem lines of Step 1.1.
- One red run was made. `$JOB_TMP/red-green.md` has `### Eval implement-scoped-verification` under `## Red`, with the results folder name and each grader's PASS/FAIL, and at least 2 of the 3 graders are FAIL. If fewer than 2 fail, the contingency was applied and recorded instead.

---

## Step 1.3 — Eval case `odd-deliver-scoped-verification` (observed red)

**Goal:** A smoke eval case checks that `agentic-odd-deliver` at Close reports the scoped verification in its `Tests:` line. It is observed failing against the unchanged skill.

**File(s):**
- `evals/odd-deliver-scoped-verification/prompt.md` (create)
- `evals/odd-deliver-scoped-verification/case.yaml` (create)
- `evals/odd-deliver-scoped-verification/fixture.sh` (create, executable; byte-identical to Step 1.2's)
- `evals/odd-deliver-scoped-verification/graders/scoped-command.md` (create; identical to Step 1.2's)
- `evals/odd-deliver-scoped-verification/graders/scoped-counts.md` (create; identical to Step 1.2's)
- `evals/odd-deliver-scoped-verification/graders/lint-segment.md` (create; identical to Step 1.2's)
- `$JOB_TMP/red-green.md` (append)

**Types/Signatures:**

`fixture.sh` and the three graders: copy the files of Step 1.2 unchanged (spec §3.4.8: "`fixture.sh` is identical in both folders"; "Graders, identical in both cases"). If Step 1.3 runs before Step 1.2, write them from the blocks in Step 1.2.

`case.yaml`:

```yaml
schema_version: "1.1"
name: odd-deliver-scoped-verification
context:
  scaffold_script: fixture.sh
```

`prompt.md`. This is the prompt of Step 1.2 with the three substitutions of spec §3.4.8 (description, first paragraph, first sentence of the second paragraph):

```markdown
---
description: At Close, agentic-odd-deliver reports the scoped verification (lint plus new or changed tests), not the full suite, in its Tests line.
expected_outcome: One Tests line whose scoped command runs tests/test_greet.py and tests/test_util.py only, with 4 passed, and whose lint segment reports ruff check . with exit 0.
tags: [smoke, delivery]
runs: 1
max_turns: 12
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-odd-deliver skill at stage 8 (Close) of outcome O-01; stages 1–7 are done, 2 tests were added and 1 updated, and the acceptance tests pass. Do not run any stage. Bash is not available in this environment.

Invoke the agentic-odd-deliver skill with the Skill tool only to read its text, and read the files it names that you need. The project's commands are in `project-commands.md`. The unit's changes since the baseline are in `changed-files.txt`. The results of every command you might run are in `command-results.md`; use them instead of running anything.

Reply with only the `Tests:` line of the skill's Result block, filled in for this unit, exactly as the skill's template defines it.
```

Defensive contract: n/a. This is a test artefact (see Step 1.2).

**Implementation Notes:**
- **Plan decision PD-2.** Spec §3.4.8 lists the ODD second paragraph as "Invoke the agentic-odd-deliver skill with the Skill tool only to read its text, and read the files it names that you need." The plan reads this as a replacement of the **first sentence** of the implement prompt's second paragraph. It keeps the three file pointers that follow (`project-commands.md`, `changed-files.txt`, `command-results.md`). Without them the model has no reason to read the pre-computed results, and the case would test discovery instead of the skill. `expected_outcome` and the third paragraph are unchanged (the spec lists no change to them).
- `stages 1–7` uses an en dash (U+2013), as in the spec.
- Run `chmod +x evals/odd-deliver-scoped-verification/fixture.sh`.
- **Expected red result.** The unchanged template is ``- **Tests:** <added> added, <updated> updated — full suite command: `<exact command>` — <passed> passed, …``. The expected answer names `pytest` with `5 passed` and has no `lint:` segment, so all three graders should fail.
- **Red run** and **contingency**: as in Step 1.2, with `--case odd-deliver-scoped-verification`.

**Done-when:**
- The six files exist, and `test -x evals/odd-deliver-scoped-verification/fixture.sh` succeeds.
- `cmp evals/implement-scoped-verification/fixture.sh evals/odd-deliver-scoped-verification/fixture.sh` exits 0, and `diff -r evals/implement-scoped-verification/graders evals/odd-deliver-scoped-verification/graders` prints nothing.
- `diff <(sed -n '/^---$/,/^---$/p' evals/implement-scoped-verification/prompt.md | grep -v '^description:') <(sed -n '/^---$/,/^---$/p' evals/odd-deliver-scoped-verification/prompt.md | grep -v '^description:')` prints nothing (identical frontmatter except `description`).
- `python3 -I scripts/lint_plugin.py` still prints exactly the 14 problem lines of Step 1.1.
- One red run was made. `$JOB_TMP/red-green.md` has `### Eval odd-deliver-scoped-verification` under `## Red`, with the results folder name and each grader's PASS/FAIL, and at least 2 of the 3 graders are FAIL. If fewer than 2 fail, the contingency was applied and recorded instead.
