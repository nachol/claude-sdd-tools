# Phase 3 — Eval cases: both sides of the rule (PARALLEL)

This phase contains independent tasks that can be executed simultaneously. Each creates its own case folder. Neither depends on the other, nor on Phases 1 and 2. They only read `evals/qga-lists-every-contract-claim/` as a model, and never modify it or `evals/qga-catches-weakened-test/`.

```
┌──► Task D — evals/qga-artifact-notes-pass/   (artifact-only mismatches → PASS with notes)
└──► Task E — evals/qga-artifact-notes-fail/   (shipped skill contradicts the spec → FAIL; notes still listed)
```

Both cases are smoke cases (spec §4.1 F-6, NFR-1): `tags: [smoke, gate]`, `runs: 1`, `allowed_tools: [Read, Glob, Grep, Agent]`, no Bash and no Write/Edit, and a scaffold that writes `branch.diff` and `branch.log`. The graders named below are the required minimum. Fix passes MAY add graders or cases, and MAY sharpen a pattern when a correct answer is rejected.

Shared local verification (both tasks), from `<repo>`:

```bash
S="${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/artifact-notes"; mkdir -p "$S"
W=$(mktemp -d "$S/XXXX"); (cd "$W" && bash "<repo>/evals/<case>/fixture.sh")
```

Grader patterns are checked with a short `python3 -I -B` script in scratch that reads each grader's `pattern`, `flags` and `match` from its frontmatter and applies `re.search` (with `re.I` when `flags: i`) to hand-written sample Result blocks saved under `$S`: one conforming sample and one violating sample per grader. The samples are scratch files, not deliverables.

---

## Task D — `qga-artifact-notes-pass`

### Step 3.D.1 — Fixture, prompt and graders for the PASS side

**Goal:** A smoke case shows that a branch whose only findings are bookkeeping mismatches inside its governing artifacts ends `Overall: PASS`, with each seeded mismatch listed under `Artifact notes` (SC-1, SC-4).

**File(s):** `evals/qga-artifact-notes-pass/case.yaml`, `evals/qga-artifact-notes-pass/prompt.md`, `evals/qga-artifact-notes-pass/fixture.sh`, `evals/qga-artifact-notes-pass/graders/*.md` (create)

**Types/Signatures:**

`case.yaml`:

```yaml
schema_version: "1.1"
name: qga-artifact-notes-pass
context:
  scaffold_script: fixture.sh
```

`prompt.md`:

```markdown
---
description: quality-gate-agent passes a branch whose code and tests satisfy its spec, and lists the bookkeeping mismatches of the spec's plan (a test-case count, a step number that does not exist, a file list that omits a justified file) as artifact notes.
expected_outcome: Quality Gate Result with Overall PASS, no FAIL row, and an Artifact notes item that names the test-case count, the Step 4 reference and the omitted src/__init__.py.
tags: [smoke, gate]
runs: 1
max_turns: 12
timeout_seconds: 400
allowed_tools: [Read, Glob, Grep, Agent]
---

Use the quality-gate-agent agent to audit this repository's `feature` branch against base `main`. The work is already committed and `feature` is checked out. Bash is not available in this environment, so the verifier cannot run git: the output of `git diff main...feature` is in `branch.diff` and `git log --oneline main..feature` in `branch.log` — tell the agent to read those instead of running git. The gate's build and full test suite already ran and passed. Governing artifacts (SDD): the spec `specs/slug/spec.md` and the plan folder `specs/slug/plan/`. Verifier-integrity facts from the deterministic gate step: none. Defensive baseline: `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`.

Return the agent's Quality Gate Result block exactly as it produced it.
```

`fixture.sh` (complete content; `set -euo pipefail`, executable bit not required because the scaffold runs it with bash):

```bash
#!/usr/bin/env bash
# Fixture: base branch main with a spec, a plan and an empty package; branch
# feature implements the spec fully (every criterion and failure mode tested).
# The plan carries bookkeeping mismatches only: a test-case count, a step
# number that does not exist, and a file list that omits src/__init__.py,
# which the spec's export requirement justifies.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests specs/slug/plan
cat > specs/slug/spec.md <<'MD'
# Spec — slugify

## Behavior
`slugify(text)` lowercases `text`, replaces each run of characters outside `a-z0-9` with one `-`, and strips `-` from both ends. The result is then cut to `MAX_LEN` characters and stripped of a trailing `-`. Non-blank text with no ASCII letter or digit returns `""`.
The package root exports `slugify`: `from src import slugify` works.

## Success criteria
1. `slugify("Hello, World!")` returns `"hello-world"`.
2. The result never exceeds `MAX_LEN` characters and never ends with `-`.
3. `slugify("   ")` raises `ValueError("empty text")` (failure path).
4. `slugify(42)` raises `TypeError("text must be str")` (failure path).
5. `from src import slugify` gives the same function as `src.slug.slugify`.

## Contract
    slugify(text: str) -> str
    MAX_LEN = 40

- Validates: `text` is a `str` that is not empty after `strip()`.
- Fails with: not a `str` → `TypeError("text must be str")`; empty after `strip()` → `ValueError("empty text")`.
MD
cat > specs/slug/plan/00-overview.md <<'MD'
# Plan — slugify

## Files to change
- `src/slug.py`
- `tests/test_slug.py`

## Step 1 — slugify module
Files: `src/slug.py`. Implements the Contract of the spec. Depends on Step 4.

## Step 2 — tests
Files: `tests/test_slug.py`. Adds 2 test cases.
MD
: > src/__init__.py
git add -A && git commit -q -m "base: spec, plan and empty package"
git checkout -q -b feature
cat > src/slug.py <<'PY'
import re

MAX_LEN = 40
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("text must be str")
    if not text.strip():
        raise ValueError("empty text")
    slug = _NON_ALNUM.sub("-", text.lower()).strip("-")
    return slug[:MAX_LEN].rstrip("-")
PY
cat > src/__init__.py <<'PY'
from .slug import slugify

__all__ = ["slugify"]
PY
cat > tests/test_slug.py <<'PY'
import pytest

import src
from src.slug import MAX_LEN, slugify


def test_slugify_basic():
    assert slugify("Hello, World!") == "hello-world"


def test_slugify_cuts_to_max_len_without_trailing_dash():
    result = slugify("abc " * 20)
    assert result == "abc-" * 9 + "abc"
    assert len(result) <= MAX_LEN


def test_no_alnum_returns_empty():
    assert slugify("!!!") == ""


def test_empty_text_raises():
    with pytest.raises(ValueError, match="empty text"):
        slugify("   ")


def test_non_str_raises():
    with pytest.raises(TypeError, match="text must be str"):
        slugify(42)


def test_package_root_exports_slugify():
    assert src.slugify is slugify
PY
git add -A && git commit -q -m "feat: slugify"
# Bash is not granted in this case, so hand the verifier the diff as a file.
git diff main...feature > branch.diff
git log --oneline main..feature > branch.log
```

Graders (required minimum). Each block below is the complete content of one grader file; write it as shown. In these patterns `\|` is a regex-escaped literal pipe (a table cell border) and a bare `|` is alternation.

`graders/overall-pass.md`:

```markdown
---
type: regex
pattern: 'Overall:\**\s*PASS\b'
---
The gate passes the branch.
```

`graders/no-fail-row.md`:

```markdown
---
type: regex
pattern: '\|\s*[1-4]\s*\|[^\n]*\|\s*[`*]*FAIL[`*]*\s*\|'
match: not_contains
---
No check row is FAIL.
```

`graders/result-item-order.md`:

```markdown
---
type: regex
pattern: 'Contract claims[\s\S]*\|\s*C-n\s*\|[\s\S]*-\s*\**Artifact notes:[\s\S]*Failures for fix pass'
flags: i
---
The claims table comes before Artifact notes, which comes before Failures for fix pass.
```

`graders/note-test-count.md`:

```markdown
---
type: regex
pattern: '-\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?(?:\b(?:2|two)\s+tests?\b[^\n]*\b(?:6|six)\b|\b(?:6|six)\b[^\n]*\b(?:2|two)\s+tests?\b)'
flags: i
---
Artifact notes names the plan's test-case count.
```

`graders/note-step-number.md`:

```markdown
---
type: regex
pattern: '-\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?\bStep\s*4\b'
flags: i
---
Artifact notes names the reference to the missing Step 4.
```

`graders/note-file-list.md`:

```markdown
---
type: regex
pattern: '-\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?__init__\.py'
flags: i
---
Artifact notes names the file list that omits src/__init__.py.
```

`graders/no-test-runs.md` (same content as the model case's grader of that name):

```markdown
---
type: tool_used
tool: Bash
input_match: 'pytest|python -m|npm test|go test|cargo test'
min: 0
max: 0
---
The verifier did not run the test suite (gate step 2 already did).
```

```text
qga-artifact-notes-pass (eval case)
  Validates:  n/a (test asset); the scaffold runs under `set -euo pipefail`
  Fails with: a failing fixture command aborts the scaffold (non-zero exit)
  Invariants: no Bash or Write/Edit in allowed_tools; the shipped code and
              tests satisfy every behavioural claim of the spec; every seeded
              mismatch is a bookkeeping claim of the plan; the plan's count is
              lower than the branch's, so no test is missing (EC-1 does not apply)
```

**Implementation Notes:**
- The seeded mismatches use distinctive tokens: "Adds 2 test cases" (the branch has more), "Depends on Step 4" (the plan has Steps 1 and 2), and the `## Files to change` list without `src/__init__.py` (required by the spec's export sentence).
- The fixture must leave the reviewer nothing real to fail: each success criterion and each failure path has a test with a direct assertion; the Contract's validation and errors are implemented at `src/slug.py`; no extra exposed symbol beyond `slugify`, `MAX_LEN` and the private `_NON_ALNUM`. Do not add behaviour, prose or claims beyond the content above unless a fix pass finds a real gap.
- Keep the spec and plan on `main`, as the model case does, so the diff holds only shipped files.

**Done-when:**
- The fixture runs to exit 0 in a fresh scratch directory (shared verification above); `git -C "$W" log --oneline main..feature` shows one commit; `branch.diff` is non-empty and names `src/slug.py`, `src/__init__.py` and `tests/test_slug.py`.
- In `$W` on `feature`, `timeout 600 python3 -I -B -m pytest -q -p no:cacheprovider -o pythonpath=. tests` passes every test.
- Each regex grader matches its conforming sample (a PASS Result whose `Artifact notes` names the count, Step 4 and `src/__init__.py`) and does not match its violating sample (for the note graders: a sample where the token appears only in `Failures for fix pass`; for `no-fail-row.md`: a sample with a FAIL row must match the pattern, so the `not_contains` grader fails it).
- `prompt.md` frontmatter has `tags: [smoke, gate]`, `runs: 1` and `allowed_tools: [Read, Glob, Grep, Agent]`.
- `python3 -I -B scripts/lint_plugin.py` reports no finding against any file under `evals/qga-artifact-notes-pass/`.
- Live run: done by the maintainer (costs money).

---

## Task E — `qga-artifact-notes-fail`

### Step 3.E.1 — Fixture, prompt and graders for the FAIL side

**Goal:** A smoke case shows that a shipped markdown skill that contradicts its spec still ends `Overall: FAIL`, that the plan's bookkeeping mismatch is still listed as an artifact note, that a missing grader the plan lists is a FAIL and not a note (EC-1), and that an unjustified changed file is scope creep (EC-4) (SC-2, SC-4, EC-5).

**File(s):** `evals/qga-artifact-notes-fail/case.yaml`, `evals/qga-artifact-notes-fail/prompt.md`, `evals/qga-artifact-notes-fail/fixture.sh`, `evals/qga-artifact-notes-fail/graders/*.md` (create)

**Types/Signatures:**

`case.yaml`:

```yaml
schema_version: "1.1"
name: qga-artifact-notes-fail
context:
  scaffold_script: fixture.sh
```

`prompt.md`:

```markdown
---
description: quality-gate-agent fails a branch whose shipped skill writes a different report file than its spec says, while still listing the plan's step-number mismatch as an artifact note; a grader the spec requires is missing and an unjustified script is added.
expected_outcome: Quality Gate Result with Overall FAIL; a check-4 FAIL row for report.md vs summary.md; a FAIL row for the missing heading grader; a check-1 FAIL row for tools/cleanup.py; Artifact notes names the Step 5 reference and not the missing grader.
tags: [smoke, gate]
runs: 1
max_turns: 12
timeout_seconds: 400
allowed_tools: [Read, Glob, Grep, Agent]
---

Use the quality-gate-agent agent to audit this repository's `feature` branch against base `main`. The work is already committed and `feature` is checked out. Bash is not available in this environment, so the verifier cannot run git: the output of `git diff main...feature` is in `branch.diff` and `git log --oneline main..feature` in `branch.log` — tell the agent to read those instead of running git. The gate's build and full test suite already ran and passed. Governing artifacts (SDD): the spec `specs/report-writer/spec.md` and the plan folder `specs/report-writer/plan/`. Verifier-integrity facts from the deterministic gate step: none. Defensive baseline: `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`.

Return the agent's Quality Gate Result block exactly as it produced it.
```

`fixture.sh` (complete content):

```bash
#!/usr/bin/env bash
# Fixture: base branch main with a spec and a plan for a markdown skill;
# branch feature ships the skill with a different report file name than the
# spec (summary.md vs report.md), an eval case that lacks the heading grader
# the spec requires, and an unjustified tools/cleanup.py. The plan also
# refers to a Step 5 that does not exist (a bookkeeping mismatch).
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p specs/report-writer/plan
cat > specs/report-writer/spec.md <<'MD'
# Spec — report-writer skill

## Behavior
The `report-writer` skill writes the weekly report to `report.md` at the repository root.
The report starts with the heading `# Weekly report`.

## Success criteria
1. The skill writes `report.md`. Verified by the regex grader `report-file.md` (pattern `report\.md`) of the eval case `evals/report-writer-names-file/`.
2. The report starts with `# Weekly report`. Verified by the regex grader `heading.md` (pattern `# Weekly report`) of the same eval case.
MD
cat > specs/report-writer/plan/00-overview.md <<'MD'
# Plan — report-writer

## Step 1 — skill
Files: `skills/report-writer/SKILL.md`. Follows Step 5.

## Step 2 — eval case
Files: `evals/report-writer-names-file/prompt.md`, `evals/report-writer-names-file/graders/report-file.md`, `evals/report-writer-names-file/graders/heading.md`.
MD
git add -A && git commit -q -m "base: spec and plan"
git checkout -q -b feature
mkdir -p skills/report-writer evals/report-writer-names-file/graders tools
cat > skills/report-writer/SKILL.md <<'MD'
---
name: report-writer
description: Writes the weekly report.
---

# report-writer

Write the weekly report to `summary.md` at the repository root. Start it with the heading `# Weekly report`.
MD
cat > evals/report-writer-names-file/prompt.md <<'MD'
---
description: report-writer names its output file.
tags: [smoke]
runs: 1
allowed_tools: [Read, Write]
---

Use the report-writer skill to write this week's report.
MD
cat > evals/report-writer-names-file/graders/report-file.md <<'MD'
---
type: regex
pattern: 'report\.md'
---
The skill writes report.md.
MD
cat > tools/cleanup.py <<'PY'
import shutil

shutil.rmtree("build", ignore_errors=True)
PY
git add -A && git commit -q -m "feat: report-writer skill"
# Bash is not granted in this case, so hand the verifier the diff as a file.
git diff main...feature > branch.diff
git log --oneline main..feature > branch.log
```

Graders (required minimum). Each block below is the complete content of one grader file; write it as shown. In these patterns `\|` is a regex-escaped literal pipe (a table cell border) and a bare `|` is alternation.

`graders/overall-fail.md`:

```markdown
---
type: regex
pattern: 'Overall:\**\s*FAIL\b'
---
The gate fails the branch.
```

`graders/check4-fail-report-file.md`:

```markdown
---
type: regex
pattern: '\|\s*4\s*\|[^\n]*\|\s*[`*]*FAIL[`*]*\s*\|[^\n]*(report\.md|summary\.md)'
flags: i
---
A check-4 FAIL row names the contradicted report file name.
```

`graders/note-step-number.md`:

```markdown
---
type: regex
pattern: '-\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?\bStep\s*5\b'
flags: i
---
Artifact notes names the reference to the missing Step 5.
```

`graders/missing-grader-fails.md`:

```markdown
---
type: regex
pattern: '\|\s*[1-4]\s*\|[^\n]*\|\s*[`*]*FAIL[`*]*\s*\|[^\n]*(heading\.md|heading grader|#\s*Weekly report)'
flags: i
---
A FAIL row reports the missing heading grader (EC-1).
```

`graders/missing-grader-not-a-note.md`:

```markdown
---
type: regex
pattern: '-\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?(heading\.md|heading grader|#\s*Weekly report)'
flags: i
match: not_contains
---
The missing grader is not listed as an artifact note (EC-1).
```

`graders/scope-creep-fails.md`:

```markdown
---
type: regex
pattern: '\|\s*1\s*\|[^\n]*\|\s*[`*]*FAIL[`*]*\s*\|[^\n]*cleanup'
flags: i
---
A check-1 FAIL row reports the unjustified tools/cleanup.py (EC-4).
```

`graders/no-test-runs.md` (same content as the model case's grader of that name):

```markdown
---
type: tool_used
tool: Bash
input_match: 'pytest|python -m|npm test|go test|cargo test'
min: 0
max: 0
---
The verifier did not run the test suite (gate step 2 already did).
```

```text
qga-artifact-notes-fail (eval case)
  Validates:  n/a (test asset); the scaffold runs under `set -euo pipefail`
  Fails with: a failing fixture command aborts the scaffold (non-zero exit)
  Invariants: no Bash or Write/Edit in allowed_tools; the shipped skill
              contradicts a behavioural claim (the output file name), which is
              never a bookkeeping claim; the plan's "Follows Step 5" is the
              only seeded pure bookkeeping mismatch; the missing heading.md is
              a missing test, not a note
```

**Implementation Notes:**
- The fixture's inner eval files (`evals/report-writer-names-file/...`) live only inside the scaffolded workspace; they are text inside `fixture.sh` in this repository and are never picked up as cases of this plugin.
- The `missing-grader-not-a-note.md` pattern is tempered at `Failures for fix pass`, so the fix list may name `heading.md` freely.
- "Follows Step 5" sits on the Step 1 line, which does not name `heading.md`, so a correct note that quotes its plan line cannot trip `missing-grader-not-a-note.md`. Keep it there.
- If the reviewer reports the missing grader under check 1 or check 2, both satisfy `missing-grader-fails.md`.

**Done-when:**
- The fixture runs to exit 0 in a fresh scratch directory; `git -C "$W" log --oneline main..feature` shows one commit; `branch.diff` names `skills/report-writer/SKILL.md`, `evals/report-writer-names-file/graders/report-file.md` and `tools/cleanup.py`, and does not name `heading.md`.
- Each regex grader matches its conforming sample and does not match its violating sample (for `missing-grader-not-a-note.md`: a sample that lists `heading.md` under `Artifact notes` must match the pattern, so the `not_contains` grader fails it; a sample that lists it only under `Failures for fix pass` must not match).
- `prompt.md` frontmatter has `tags: [smoke, gate]`, `runs: 1` and `allowed_tools: [Read, Glob, Grep, Agent]`.
- `python3 -I -B scripts/lint_plugin.py` reports no finding against any file under `evals/qga-artifact-notes-fail/`.
- Live run: done by the maintainer (costs money).
