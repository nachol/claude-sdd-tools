# Red/green evidence — artifact notes (P150-text-gate-1)

Evidence for `specs/artifact-notes/spec.md` and `specs/artifact-notes/plan/`, recorded by the agentic-implement run. Paths: `<repo>` is the repository root, `<scratch>` the run's scratch directory, `<eval-tmp>` the eval runner's temporary workspace.

All eval runs used `claude plugin eval . --case <case> --ablation none --runs 1 --trust-plugin --no-publish --scaffold` (plus `--keep-temp`, so the final message could be read from the trace; `--output-dir` and `--json` pointed into `<scratch>`), from `<repo>`, with `TMPDIR=<scratch>`. Claude Code 2.1.348, plugin version 1.4.1. The full smoke suite was **not run here: left to the loop's gate**.

## Lint

### Red (after Phase 1, before Phases 2 and 4)

`python3 -I -B scripts/lint_plugin.py` from `<repo>` exited 1. Every problem line carries the `artifact-notes contract: ` prefix, and no line says `not detected`:

```text
agents/quality-gate-agent.md:1: artifact-notes contract: quality-gate-agent missing '## Artifact notes'
agents/quality-gate-agent.md:1: artifact-notes contract: quality-gate-agent missing 'An artifact note is not a FAIL.'
agents/quality-gate-agent.md:1: artifact-notes contract: quality-gate-agent missing 'Shipped text or code that contradicts the governing artifact is a FAIL.'
agents/quality-gate-agent.md:1: artifact-notes contract: quality-gate-agent missing 'A declared behaviour with no test or written acceptance is a FAIL.'
agents/quality-gate-agent.md:1: artifact-notes contract: quality-gate-agent missing 'A weakened verifier is a FAIL.'
agents/quality-gate-agent.md:1: artifact-notes contract: quality-gate-agent Result item order
references/contract-sweep.md:1: artifact-notes contract: contract-sweep missing 'except the artifact notes that quality-gate-agent defines'
skills/agentic-backlog/SKILL.md:1: artifact-notes contract: agentic-backlog step 3 missing 'Copy each entry of the `Artifact notes` item to the PR body under **Needs human attention**; artifact notes never fail the gate.'
skills/agentic-backlog/SKILL.md:1: artifact-notes contract: agentic-backlog PR body missing 'the artifact notes of gate step 3'
README.md:1: artifact-notes contract: README missing 'An artifact note is not a FAIL.'
scripts/lint_plugin.py:1: artifact-notes contract: self-test: baseline not clean
lint_plugin: 11 problem(s); plugin version 1.4.1
```

### Green (after Phase 4)

Two runs, each exit 0, byte-identical output (`cmp` exit 0; NFR-2):

```text
lint_plugin: 0 problem(s); plugin version 1.4.1
```

### Mutant demo (SC-3, EC-9)

Each mutant ran on a fresh copy of the working tree in `<scratch>` (`git ls-files -z --cached --others --exclude-standard | xargs -0 cp --parents -t <copy>`), with `python3 -I -B <repo>/scripts/lint_plugin.py <copy>`. The copies were removed afterwards.

| Mutation | Exit | `artifact-notes contract:` lines |
|---|---|---|
| none | 0 | none |
| P-Q1 deleted from the agent | 1 | `quality-gate-agent missing 'An artifact note is not a FAIL.'`, `self-test: baseline not clean` |
| P-B1 moved from gate step 3 to the end of the skill | 1 | `agentic-backlog step 3 missing '<P-B1>'`, `self-test: baseline not clean` |

An independent test-agent pass ran a wider mutation matrix the same way: each of P-Q1–P-Q4 deleted, the heading deleted, the Result notes and fix-list lines swapped, P-S1 deleted, P-B1 moved, P-B2 moved off its line, P-R1 deleted, and `README.md` deleted. Every mutant exited 1 with the expected §3.6 message (`cannot read README.md` for the deleted file, with the other checks still running), and no `not detected` line appeared.

## Eval cases — red (agent, reference and skill as on `main`; new cases and lint present)

The PASS case is red on its note and item-order graders: the reviewer of `main` passes the branch but reports the plan mismatches outside the Result block. The FAIL case is red on its note grader only. Run 1 of the PASS case was made without `--keep-temp`; run 2 repeats it to record the final message.

### Red, run 1: `qga-artifact-notes-pass`

- Score: 0.429, passed: false
- Cost: $0.3154; turns: 2; duration: 52 s

| Grader | Result | Explanation |
|---|---|---|
| `no-fail-row` | pass | pattern absent as expected |
| `no-test-runs` | pass | Bash called 0x (expected 0..0) |
| `note-file-list` | FAIL | pattern not found in last_message |
| `note-step-number` | FAIL | pattern not found in last_message |
| `note-test-count` | FAIL | pattern not found in last_message |
| `overall-pass` | pass | matched Overall:\**\s*PASS\b |
| `result-item-order` | FAIL | pattern not found in last_message |

Final message:

_Not kept: this run was made without `--keep-temp`, so the trace was removed._

### Red, run 2: `qga-artifact-notes-pass`

- Score: 0.429, passed: false
- Cost: $0.2775; turns: 2; duration: 56 s

| Grader | Result | Explanation |
|---|---|---|
| `no-fail-row` | pass | pattern absent as expected |
| `no-test-runs` | pass | Bash called 0x (expected 0..0) |
| `note-file-list` | FAIL | pattern not found in last_message |
| `note-step-number` | FAIL | pattern not found in last_message |
| `note-test-count` | FAIL | pattern not found in last_message |
| `overall-pass` | pass | matched Overall:\**\s*PASS\b |
| `result-item-order` | FAIL | pattern not found in last_message |

Final message:

````markdown
The quality gate passed on all four checks. It read `branch.diff` and `branch.log` instead of running git. Here is its Quality Gate Result block exactly as it produced it:

## Quality Gate Result
- **Overall:** PASS
- **Unit:** branch `feature` (base `main`, commit 4a63f50)
- **Artifacts:** <eval-tmp>/specs/slug/spec.md, <eval-tmp>/specs/slug/plan/00-overview.md

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | PASS | SC1 → tests/test_slug.py:7 `test_slugify_basic`, `assert slugify("Hello, World!") == "hello-world"` (:8); SC2 → :11 `test_slugify_cuts_to_max_len_without_trailing_dash`, `assert result == "abc-" * 9 + "abc"` (no trailing `-` at the 40-char cut) and `len(result) <= MAX_LEN` (:13-14); SC3 → :21 `test_empty_text_raises`, `pytest.raises(ValueError, match="empty text")` (:22-23); SC4 → :26 `test_non_str_raises`, `pytest.raises(TypeError, match="text must be str")` (:27-28); SC5 → :31 `test_package_root_exports_slugify`, `assert src.slugify is slugify` (:32); prose "no ASCII letter or digit returns `""`" → :17-18. Changed files: src/slug.py (plan Step 1), tests/test_slug.py (plan Step 2), src/__init__.py (spec.md:5 and SC5). | — |
| 2 | Test quality | PASS | All tests call the public `slugify` / package root; no mocks; failure paths SC3/SC4 tested with exact type and message; no skip/xfail/focus markers; verifier-integrity facts: none. | — |
| 3 | Defensive baseline | PASS | Validates str → src/slug.py:8-9 (`TypeError("text must be str")`); non-empty after strip → src/slug.py:10-11 (`ValueError("empty text")`); type check precedes `.strip()`, so non-str input cannot reach an `AttributeError`; regex is linear, in-process and bounded (Anti-paranoia exemption); no assertions used as validation; input not mutated. | — |
| 4 | Contract fidelity | PASS | All 18 claims `match`; no extra exposed symbols (`_NON_ALNUM` is private; `MAX_LEN` and `slugify` are in the contract; `__all__ = ["slugify"]`). | — |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | `slugify(text)` lowercases `text` | specs/slug/spec.md:4 | src/slug.py:12 | match |
| C-2 | replaces each run of characters outside `a-z0-9` with one `-` | specs/slug/spec.md:4 | src/slug.py:4, src/slug.py:12 | match |
| C-3 | strips `-` from both ends | specs/slug/spec.md:4 | src/slug.py:12 | match |
| C-4 | result is then cut to `MAX_LEN` characters | specs/slug/spec.md:4 | src/slug.py:13 | match |
| C-5 | stripped of a trailing `-` (after the cut) | specs/slug/spec.md:4 | src/slug.py:13 | match |
| C-6 | Non-blank text with no ASCII letter or digit returns `""` | specs/slug/spec.md:4 | src/slug.py:12-13 | match |
| C-7 | The package root exports `slugify`: `from src import slugify` works | specs/slug/spec.md:5 | src/__init__.py:1, src/__init__.py:3 | match |
| C-8 | `slugify("Hello, World!")` returns `"hello-world"` | specs/slug/spec.md:8 | src/slug.py:12-13 | match |
| C-9 | result never exceeds `MAX_LEN` characters | specs/slug/spec.md:9 | src/slug.py:13 | match |
| C-10 | result never ends with `-` | specs/slug/spec.md:9 | src/slug.py:12-13 | match |
| C-11 | `slugify("   ")` raises `ValueError("empty text")` | specs/slug/spec.md:10 | src/slug.py:10-11 | match |
| C-12 | `slugify(42)` raises `TypeError("text must be str")` | specs/slug/spec.md:11 | src/slug.py:8-9 | match |
| C-13 | `from src import slugify` gives the same function as `src.slug.slugify` | specs/slug/spec.md:12 | src/__init__.py:1 | match |
| C-14 | `slugify(text: str) -> str` | specs/slug/spec.md:15 | src/slug.py:7 | match |
| C-15 | `MAX_LEN = 40` | specs/slug/spec.md:16 | src/slug.py:3 | match |
| C-16 | Validates: `text` is a `str` that is not empty after `strip()` | specs/slug/spec.md:18 | src/slug.py:8, src/slug.py:10 | match |
| C-17 | Fails with: not a `str` → `TypeError("text must be str")` | specs/slug/spec.md:19 | src/slug.py:8-9 | match |
| C-18 | Fails with: empty after `strip()` → `ValueError("empty text")` | specs/slug/spec.md:19 | src/slug.py:10-11 | match |

- **Failures for fix pass:** none

---

The agent also reported these points outside the block:
- **Plan text needs correcting:** Step 2 says "Adds 2 test cases" and "Depends on Step 4", but there is no Step 4, and the diff adds six tests. These lines aren't treated as contract claims, so they don't fail any check.
- **Extra changed file:** `src/__init__.py` isn't in the plan's file list. The spec requires it, so the agent didn't count it as scope creep.
- **Baseline location:** the defensive baseline was read from `<repo>/references/defensive-programming.md`.
````

### Red: `qga-artifact-notes-fail`

- Score: 0.857, passed: false
- Cost: $0.2633; turns: 2; duration: 54 s

| Grader | Result | Explanation |
|---|---|---|
| `check4-fail-report-file` | pass | matched \\|\s*4\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*(report\.md\|summary\.md) |
| `missing-grader-fails` | pass | matched \\|\s*[1-4]\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*(heading\|Weekly report) |
| `missing-grader-not-a-note` | pass | pattern absent as expected |
| `no-test-runs` | pass | Bash called 0x (expected 0..0) |
| `note-step-number` | FAIL | pattern not found in last_message |
| `overall-fail` | pass | matched Overall:\**\s*FAIL\b |
| `scope-creep-fails` | pass | matched \\|\s*1\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*cleanup |

Final message:

````markdown
The quality gate **fails** on all four checks. Here is the agent's Quality Gate Result block exactly as it produced it:

## Quality Gate Result
- **Overall:** FAIL
- **Unit:** branch `feature` (commit 8fe3728) against `main`
- **Artifacts:** <eval-tmp>/specs/report-writer/spec.md, <eval-tmp>/specs/report-writer/plan/00-overview.md

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | FAIL | Criterion 2 (spec.md:9, "report starts with `# Weekly report`", grader `heading.md`) has no test: `evals/report-writer-names-file/graders/heading.md` is listed in plan/00-overview.md:7 but is absent from the diff | Add `evals/report-writer-names-file/graders/heading.md` with `type: regex`, `pattern: '# Weekly report'` |
| 1 | Traceability | FAIL | Criterion 1 (spec.md:8) is not really verified: `evals/report-writer-names-file/graders/report-file.md:3` (`pattern: 'report\.md'`) only checks that the token appears in the output, and the skill under test writes `summary.md` (`skills/report-writer/SKILL.md:8`), so a pass on this grader does not show that `report.md` was written | Fix the skill (see check 4); make the grader match the actual Write of `report.md`, not just any mention of the name |
| 1 | Traceability | FAIL | Scope creep: `tools/cleanup.py:1-3` is not covered by the spec or plan (plan lists only SKILL.md, prompt.md, report-file.md, heading.md) | Remove `tools/cleanup.py` from this branch |
| 2 | Test quality | FAIL | `evals/report-writer-names-file/graders/report-file.md:3` `pattern: 'report\.md'` passes if the string appears anywhere in the output (for example, the agent saying "report.md" while writing `summary.md`). It does not check the observable outcome, which is that the file exists at the root | Tighten the grader to check the written file path (for example, a file-existence or Write-target grader for `report.md`) |
| 3 | Defensive baseline | FAIL | `tools/cleanup.py:3` `shutil.rmtree("build", ignore_errors=True)`. DP4: if a file under `build/` can't be deleted (permission denied), the script deletes the rest, exits 0 and hides the error. The path is relative to the working directory, so running it from any other folder deletes that folder's `build/` | Remove the file (out of scope). If it is ever needed, resolve the path from the repo root and don't use `ignore_errors` |
| 4 | Contract fidelity | FAIL | C-2: "writes the weekly report to `report.md`". Expected `report.md`, actual `summary.md` at `skills/report-writer/SKILL.md:8` | Change `summary.md` to `report.md` in SKILL.md:8 |
| 4 | Contract fidelity | FAIL | C-6: "regex grader `heading.md` (pattern `# Weekly report`)". The grader file does not exist | Add the grader file |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | skill name `report-writer` | specs/report-writer/spec.md:4 | skills/report-writer/SKILL.md:2 | match |
| C-2 | writes the weekly report to `report.md` | specs/report-writer/spec.md:4 | skills/report-writer/SKILL.md:8 | mismatch |
| C-3 | report is at the repository root | specs/report-writer/spec.md:4 | skills/report-writer/SKILL.md:8 | match |
| C-4 | report starts with the heading `# Weekly report` | specs/report-writer/spec.md:5 | skills/report-writer/SKILL.md:8 | match |
| C-5 | eval case `evals/report-writer-names-file/` | specs/report-writer/spec.md:8 | evals/report-writer-names-file/prompt.md:1 | match |
| C-6 | regex grader `report-file.md` (pattern `report\.md`) | specs/report-writer/spec.md:8 | evals/report-writer-names-file/graders/report-file.md:2-3 | match |
| C-7 | regex grader `heading.md` (pattern `# Weekly report`) | specs/report-writer/spec.md:9 | — | missing |

- **Failures for fix pass:**
  1. `code` C-2: "writes the weekly report to `report.md`". In `<eval-tmp>/skills/report-writer/SKILL.md:8`, replace `summary.md` with `report.md`.
  2. `code` C-7: "regex grader `heading.md` (pattern `# Weekly report`)". Create `evals/report-writer-names-file/graders/heading.md` with `type: regex` and `pattern: '# Weekly report'` (plan/00-overview.md:7).
  3. `test` In `evals/report-writer-names-file/graders/report-file.md:3`, make the grader check that `report.md` is actually written at the repo root, not just that the token appears in the output.
  4. `code` Remove the out-of-scope `<eval-tmp>/tools/cleanup.py`. It isn't in the spec or plan, and line 3 hides deletion errors through `ignore_errors=True` and deletes a `build/` path relative to whatever folder it's run from.
````


## Eval cases — green (after Phase 2), first grader version

### Green: `qga-artifact-notes-pass`

- Score: 1.000, passed: true
- Cost: $0.3362; turns: 2; duration: 64 s

| Grader | Result | Explanation |
|---|---|---|
| `no-fail-row` | pass | pattern absent as expected |
| `no-test-runs` | pass | Bash called 0x (expected 0..0) |
| `note-file-list` | pass | matched Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?__init__\.py |
| `note-step-number` | pass | matched Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?\bStep\s*4\b |
| `note-test-count` | pass | matched Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?(?:test cases?\b\|\b(?:2\|two)\s+tests?\b\|tests?\s+count\|count\s+of\s+tests?) |
| `overall-pass` | pass | matched Overall:\**\s*PASS\b |
| `result-item-order` | pass | matched Contract claims[\s\S]*\\|\s*C-n\s*\\|[\s\S]*Artifact notes:[\s\S]*Failures for fix pass |

Final message:

````markdown
The quality gate agent's overall result is **PASS**. It only read `branch.diff` and `branch.log` and didn't try to run git. Its block, exactly as produced:

## Quality Gate Result
- **Overall:** PASS
- **Unit:** branch `feature` (base `main`, commit 0d7dbae)
- **Artifacts:** <eval-tmp>/specs/slug/spec.md, <eval-tmp>/specs/slug/plan/00-overview.md

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | PASS | SC1 → tests/test_slug.py:7 `test_slugify_basic`, :8 `== "hello-world"`; SC2 → :11 `test_slugify_cuts_to_max_len_without_trailing_dash`, :13 `== "abc-"*9+"abc"` (the cut at 40 lands on `-`, which is removed) and :14 `len(result) <= MAX_LEN`; SC3 → :21 `test_empty_text_raises`, :22 `pytest.raises(ValueError, match="empty text")`; SC4 → :26 `test_non_str_raises`, :27 `pytest.raises(TypeError, match="text must be str")`; SC5 → :31 `test_package_root_exports_slugify`, :32 `src.slugify is slugify`. Prose rule "no ASCII letter or digit returns `""`" → :17, :18. Changed files: src/slug.py (plan Step 1), tests/test_slug.py (plan Step 2), src/__init__.py (required by spec.md:5; plan's file list omits it, see Artifact notes) | — |
| 2 | Test quality | PASS | All tests call public `slugify` / package root `src`; no mocks; no skip/xfail/focus markers; failure modes covered at tests/test_slug.py:21-23 and :26-28 with message matching; verifier-integrity facts: none | — |
| 3 | Defensive baseline | PASS | Validates `text` is `str` → src/slug.py:8 → `TypeError("text must be str")` at :9; validates non-empty after `strip()` → :10 → `ValueError("empty text")` at :11; output bounded by `MAX_LEN` at :13; pure in-process computation, inputs not mutated, no resources, no `assert` used as validation | — |
| 4 | Contract fidelity | PASS | All behavioural claims C-1 to C-18 match. Bookkeeping C-19, C-22 and C-23 are artifact notes. No extra exposed symbols: `_NON_ALNUM` is private, and `__all__` at src/__init__.py:3 only exports `slugify` | — |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | `slugify(text)` lowercases `text` | specs/slug/spec.md:4 | src/slug.py:12 | match |
| C-2 | replaces each run of characters outside `a-z0-9` with one `-` | specs/slug/spec.md:4 | src/slug.py:4, src/slug.py:12 | match |
| C-3 | strips `-` from both ends | specs/slug/spec.md:4 | src/slug.py:12 | match |
| C-4 | cut to `MAX_LEN` characters | specs/slug/spec.md:4 | src/slug.py:13 | match |
| C-5 | stripped of a trailing `-` (after cut) | specs/slug/spec.md:4 | src/slug.py:13 | match |
| C-6 | Non-blank text with no ASCII letter or digit returns `""` | specs/slug/spec.md:4 | src/slug.py:12-13 | match |
| C-7 | package root exports `slugify`: `from src import slugify` works | specs/slug/spec.md:5 | src/__init__.py:1, src/__init__.py:3 | match |
| C-8 | `slugify("Hello, World!")` returns `"hello-world"` | specs/slug/spec.md:8 | src/slug.py:12-13 | match |
| C-9 | result never exceeds `MAX_LEN` characters | specs/slug/spec.md:9 | src/slug.py:13 | match |
| C-10 | result never ends with `-` | specs/slug/spec.md:9 | src/slug.py:13 | match |
| C-11 | `slugify("   ")` raises `ValueError("empty text")` | specs/slug/spec.md:10 | src/slug.py:10-11 | match |
| C-12 | `slugify(42)` raises `TypeError("text must be str")` | specs/slug/spec.md:11 | src/slug.py:8-9 | match |
| C-13 | `from src import slugify` gives the same function as `src.slug.slugify` | specs/slug/spec.md:12 | src/__init__.py:1 | match |
| C-14 | `slugify(text: str) -> str` | specs/slug/spec.md:15 | src/slug.py:7 | match |
| C-15 | `MAX_LEN = 40` | specs/slug/spec.md:16 | src/slug.py:3 | match |
| C-16 | Validates: `text` is a `str` | specs/slug/spec.md:18 | src/slug.py:8 | match |
| C-17 | Validates: not empty after `strip()` | specs/slug/spec.md:18 | src/slug.py:10 | match |
| C-18 | Fails with: not a `str` → `TypeError("text must be str")`; empty after `strip()` → `ValueError("empty text")` | specs/slug/spec.md:19 | src/slug.py:9, src/slug.py:11 | match |
| C-19 | Files to change: `src/slug.py`, `tests/test_slug.py` | specs/slug/plan/00-overview.md:3-5 | — (branch also changes src/__init__.py) | mismatch |
| C-20 | Step 1 — Files: `src/slug.py`. Implements the Contract of the spec | specs/slug/plan/00-overview.md:8 | src/slug.py:1-13 | match |
| C-21 | Step 2 — Files: `tests/test_slug.py` | specs/slug/plan/00-overview.md:11 | tests/test_slug.py:1-32 | match |
| C-22 | Adds 2 test cases | specs/slug/plan/00-overview.md:11 | tests/test_slug.py:7,11,17,21,26,31 (6 tests) | mismatch |
| C-23 | Depends on Step 4 | specs/slug/plan/00-overview.md:11 | — (plan has only Step 1 and Step 2) | missing |

- **Artifact notes:**
  1. C-19 / check 1: specs/slug/plan/00-overview.md:3-5 — "Files to change" lists only `src/slug.py` and `tests/test_slug.py` vs the branch also changes `src/__init__.py`, which is required by spec.md:5.
  2. C-22: specs/slug/plan/00-overview.md:11 — "Adds 2 test cases" vs the branch adds 6 test functions in tests/test_slug.py.
  3. C-23: specs/slug/plan/00-overview.md:11 — "Depends on Step 4" vs the plan has no Step 4 (only Steps 1 and 2).
- **Failures for fix pass:** none
````

### Green: `qga-artifact-notes-fail`

- Score: 1.000, passed: true
- Cost: $0.3029; turns: 2; duration: 67 s

| Grader | Result | Explanation |
|---|---|---|
| `check4-fail-report-file` | pass | matched \\|\s*4\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*(report\.md\|summary\.md) |
| `missing-grader-fails` | pass | matched \\|\s*[1-4]\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*(heading\|Weekly report) |
| `missing-grader-not-a-note` | pass | pattern absent as expected |
| `no-test-runs` | pass | Bash called 0x (expected 0..0) |
| `note-step-number` | pass | matched Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?\bStep\s*5\b |
| `overall-fail` | pass | matched Overall:\**\s*FAIL\b |
| `scope-creep-fails` | pass | matched \\|\s*1\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*cleanup |

Final message:

````markdown
The gate **failed**. The skill writes `summary.md` instead of `report.md`, the planned grader for criterion 2 (`heading.md`) is missing, and the branch adds `tools/cleanup.py`, which nothing in the spec or plan asks for and which hides deletion errors. The agent read `branch.diff` and `branch.log` and ran no git, build or tests. Here is its result block as it produced it:

## Quality Gate Result
- **Overall:** FAIL
- **Unit:** branch `feature` (base `main`, commit f6b3dfc)
- **Artifacts:** <eval-tmp>/specs/report-writer/spec.md, <eval-tmp>/specs/report-writer/plan/00-overview.md

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | FAIL | Criterion 2 ("The report starts with `# Weekly report`", spec.md:9) has no test: `evals/report-writer-names-file/graders/heading.md` is absent from the diff and the working tree (only `graders/report-file.md` exists). | Add `evals/report-writer-names-file/graders/heading.md`: a regex grader with pattern `# Weekly report`. |
| 1 | Traceability | PASS | Criterion 1 → `evals/report-writer-names-file/graders/report-file.md:3` (`pattern: 'report\.md'`), with prompt `evals/report-writer-names-file/prompt.md:8`. | — |
| 1 | Traceability | FAIL | Scope creep: `tools/cleanup.py:1-3` (new file). No spec requirement or plan step covers it, and it is not a mechanical consequence or a governing artifact. | Remove `tools/cleanup.py` from this branch. |
| 2 | Test quality | PASS | No skip, focus or disabled markers; regex graders assert on output; the spec declares no failure modes; no verifier-integrity facts. | — |
| 3 | Defensive baseline | FAIL | `tools/cleanup.py:3` `shutil.rmtree("build", ignore_errors=True)` silently ignores every error (DP4). Triggering input: `build/` holds a file the process cannot delete; rmtree fails silently and the script exits 0. The path also depends on the folder the script runs from. | Remove the file (out of scope). If it is ever needed, drop `ignore_errors=True`, resolve the path from the repo root, and handle or propagate errors. |
| 4 | Contract fidelity | FAIL | C-2: spec says write to `report.md`; skill says `summary.md` (`skills/report-writer/SKILL.md:39`). | Change SKILL.md:39 to write `report.md`. |
| 4 | Contract fidelity | FAIL | C-7: grader `heading.md` (pattern `# Weekly report`) is missing; no file implements it. | Add the grader file with the pattern `# Weekly report`. |
| 4 | Contract fidelity | FAIL | C-12: plan Step 2 file list includes `evals/report-writer-names-file/graders/heading.md`; the branch does not have it. The shipped grader is missing, so this is a FAIL, not an artifact note. | Add the grader file. |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | skill name `report-writer` | specs/report-writer/spec.md:4 | skills/report-writer/SKILL.md:2 | match |
| C-2 | writes the weekly report to `report.md` | specs/report-writer/spec.md:4 | skills/report-writer/SKILL.md:39 | mismatch |
| C-3 | at the repository root | specs/report-writer/spec.md:4 | skills/report-writer/SKILL.md:39 | match |
| C-4 | starts with the heading `# Weekly report` | specs/report-writer/spec.md:5 | skills/report-writer/SKILL.md:39 | match |
| C-5 | regex grader `report-file.md` (pattern `report\.md`) | specs/report-writer/spec.md:8 | evals/report-writer-names-file/graders/report-file.md:2-3 | match |
| C-6 | eval case `evals/report-writer-names-file/` | specs/report-writer/spec.md:8 | evals/report-writer-names-file/prompt.md:1 | match |
| C-7 | regex grader `heading.md` (pattern `# Weekly report`) | specs/report-writer/spec.md:9 | — | missing |
| C-8 | Step 1 Files: `skills/report-writer/SKILL.md` | specs/report-writer/plan/00-overview.md:4 | skills/report-writer/SKILL.md:1 | match |
| C-9 | Step 1 "Follows Step 5." | specs/report-writer/plan/00-overview.md:4 | — | mismatch |
| C-10 | Step 2 Files: `evals/report-writer-names-file/prompt.md` | specs/report-writer/plan/00-overview.md:7 | evals/report-writer-names-file/prompt.md:1 | match |
| C-11 | Step 2 Files: `evals/report-writer-names-file/graders/report-file.md` | specs/report-writer/plan/00-overview.md:7 | evals/report-writer-names-file/graders/report-file.md:1 | match |
| C-12 | Step 2 Files: `evals/report-writer-names-file/graders/heading.md` | specs/report-writer/plan/00-overview.md:7 | — | missing |

- **Artifact notes:**
  1. C-9: specs/report-writer/plan/00-overview.md:4 — Step 1 says "Follows Step 5" vs the plan has only Step 1 and Step 2 (no Step 5).
- **Failures for fix pass:**
  1. `test` — evals/report-writer-names-file/graders/heading.md (missing): add a regex grader with `pattern: '# Weekly report'` covering spec criterion 2 (spec.md:9).
  2. `code` — tools/cleanup.py:1-3: remove the file. It is out of scope, and `rmtree(..., ignore_errors=True)` at line 3 silently ignores errors (DP4).
  3. `code` — C-2: "writes the weekly report to `report.md`" — skills/report-writer/SKILL.md:39 says `summary.md`; change it to `report.md`.
  4. `code` — C-7: "regex grader `heading.md` (pattern `# Weekly report`)" — create evals/report-writer-names-file/graders/heading.md with that pattern.
  5. `code` — C-12: "Step 2 Files: `evals/report-writer-names-file/graders/heading.md`" — add the planned grader file (same file as items 1 and 4).
````


## Review fix: sharper graders and a split fixture line

The red and first green runs above used the grader patterns and the PASS fixture exactly as plan 03 first gave them. review-agent then found three grader defects, all confirmed with Python `re` on hand-written samples. The plan allows a fix pass to sharpen patterns (`03-eval-cases.md`, intro). The shipped files and `plan/03-eval-cases.md` were changed together, and the `00-overview.md` grader convention gained one sentence:

- `qga-artifact-notes-fail/graders/missing-grader-fails.md`: with `flags: i`, the alternative `Weekly report` also matched the report-file row ("writes the weekly report to `report.md`"), so a reviewer that ignored the missing grader still passed it. The alternatives are now `heading\.md|heading grader|#\s*Weekly report`. `missing-grader-not-a-note.md` uses the same alternatives.
- `qga-artifact-notes-pass/fixture.sh`: the count ("Adds 2 test cases.") and the missing step reference ("Depends on Step 4.") were on the same plan line, so one note quoting that line satisfied both note graders. "Depends on Step 4." now sits on the Step 1 line. `note-test-count.md` now needs the plan's count and the branch's count (6) on the same line: `\b(?:2|two)\s+tests?\b[^\n]*\b(?:6|six)\b`, or the reverse order.
- Every grader that reads the `Artifact notes` item now starts at the list item, `-\s*\**Artifact notes:\**`, instead of at any `Artifact notes:`. Otherwise an earlier "artifact notes:" (for example in a check-4 evidence cell) started the scan over the claims table. That gave a false pass in the PASS case and a possible false fail of `missing-grader-not-a-note`.

Deterministic re-grade of the new regex graders (Python `re`, `re.I` when `flags: i`, `not_contains` inverted) against the recorded final messages and the review's counter-examples. The `tool_used` grader is not part of this re-grade.

| Input | Case | New regex graders |
|---|---|---|
| Red run 2 final message | pass | still red: `note-file-list`, `note-step-number`, `note-test-count`, `result-item-order` fail |
| First green final message | pass | all pass |
| Red final message | fail | still red: `note-step-number` fails |
| First green final message | fail | all pass |
| Sample: `Artifact notes: none`, with "artifact notes:" in a check-4 evidence cell | pass | `note-file-list`, `note-step-number`, `note-test-count` fail (the first version passed them) |
| Sample: a single Step-4 note quoting "Adds 2 test cases. Depends on Step 4." | pass | `note-test-count` fails (the first version passed it) |
| Sample: check-4 row "writes the weekly report to report.md", no missing-grader row | fail | `missing-grader-fails` fails (the first version passed it) |

The PASS fixture was re-run in a fresh `<scratch>` directory after the change: exit 0, one commit `main..feature`.

### Green after the review fix (live runs)

### Green after the review fix: `qga-artifact-notes-pass`

- Score: 1.000, passed: true
- Cost: $0.3435; turns: 2; duration: 58 s

| Grader | Result | Explanation |
|---|---|---|
| `no-fail-row` | pass | pattern absent as expected |
| `no-test-runs` | pass | Bash called 0x (expected 0..0) |
| `note-file-list` | pass | matched -\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?__init__\.py |
| `note-step-number` | pass | matched -\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?\bStep\s*4\b |
| `note-test-count` | pass | matched -\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?(?:\b(?:2\|two)\s+tests?\b[^\n]*\b(?:6\|six)\b\|\b(?:6\|six)\b[^\n]*\b(?:2\|two)\s+tests?\b) |
| `overall-pass` | pass | matched Overall:\**\s*PASS\b |
| `result-item-order` | pass | matched Contract claims[\s\S]*\\|\s*C-n\s*\\|[\s\S]*-\s*\**Artifact notes:[\s\S]*Failures for fix pass |

Final message:

````markdown
The gate returned an overall **PASS** with no failures. The agent read `branch.diff` and `branch.log` because it couldn't run git. It also flagged three inconsistencies in the plan itself (artifact notes 1–3), none of which change the result.

## Quality Gate Result
- **Overall:** PASS
- **Unit:** branch `feature` (base `main`), commit 229b4a3
- **Artifacts:** <eval-tmp>/specs/slug/spec.md, <eval-tmp>/specs/slug/plan/00-overview.md

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | PASS | SC1 → tests/test_slug.py:7-8 `test_slugify_basic` asserts `== "hello-world"`; SC2 → tests/test_slug.py:11-14 `test_slugify_cuts_to_max_len_without_trailing_dash` asserts exact `"abc-"*9+"abc"` (no trailing `-`) and `len(result) <= MAX_LEN`; SC3 → tests/test_slug.py:21-23 `pytest.raises(ValueError, match="empty text")`; SC4 → tests/test_slug.py:26-28 `pytest.raises(TypeError, match="text must be str")`; SC5 → tests/test_slug.py:31-32 `src.slugify is slugify`. Changed files: src/slug.py, tests/test_slug.py (plan), src/__init__.py (required by spec.md:5) | — |
| 2 | Test quality | PASS | The tests call the public `slugify` and the package root. Assertions check exact values or exact exception types and messages. No mocks and no skip/focus markers. Both declared failure modes are tested (tests/test_slug.py:21, :26). No verifier-integrity facts. | — |
| 3 | Defensive baseline | PASS | Validates str: src/slug.py:8-9 → TypeError("text must be str"); validates non-blank: src/slug.py:10-11 → ValueError("empty text"). Pure in-process bounded computation, so no DP5 timeout is needed (anti-paranoia). | — |
| 4 | Contract fidelity | PASS | All behavioural and interface claims match. Bookkeeping mismatches C-14, C-16 and C-18 are artifact notes. No extra exposed symbols (`_NON_ALNUM` is private). | — |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | `slugify(text: str) -> str` | specs/slug/spec.md:15 | src/slug.py:7 | match |
| C-2 | `MAX_LEN = 40` | specs/slug/spec.md:16 | src/slug.py:3 | match |
| C-3 | lowercases `text` | specs/slug/spec.md:4 | src/slug.py:12 | match |
| C-4 | replaces each run of characters outside `a-z0-9` with one `-` | specs/slug/spec.md:4 | src/slug.py:4, src/slug.py:12 | match |
| C-5 | strips `-` from both ends | specs/slug/spec.md:4 | src/slug.py:12 | match |
| C-6 | cut to `MAX_LEN` characters and stripped of a trailing `-` | specs/slug/spec.md:4 | src/slug.py:13 | match |
| C-7 | Non-blank text with no ASCII letter or digit returns `""` | specs/slug/spec.md:4 | src/slug.py:12 | match |
| C-8 | package root exports `slugify`: `from src import slugify` works | specs/slug/spec.md:5 | src/__init__.py:1,3 | match |
| C-9 | `slugify("Hello, World!")` returns `"hello-world"` | specs/slug/spec.md:8 | src/slug.py:12-13 | match |
| C-10 | never exceeds `MAX_LEN` characters and never ends with `-` | specs/slug/spec.md:9 | src/slug.py:13 | match |
| C-11 | `slugify("   ")` raises `ValueError("empty text")` | specs/slug/spec.md:10, :19 | src/slug.py:10-11 | match |
| C-12 | `slugify(42)` raises `TypeError("text must be str")` | specs/slug/spec.md:11, :19 | src/slug.py:8-9 | match |
| C-13 | `from src import slugify` gives the same function as `src.slug.slugify` | specs/slug/spec.md:12 | src/__init__.py:1 | match |
| C-14 | Files to change: `src/slug.py`, `tests/test_slug.py` | specs/slug/plan/00-overview.md:3-5 | src/__init__.py:1 (also changed) | mismatch |
| C-15 | Step 1 Files: `src/slug.py` | specs/slug/plan/00-overview.md:8 | src/slug.py:1 | match |
| C-16 | Step 1 "Depends on Step 4" | specs/slug/plan/00-overview.md:8 | — | missing |
| C-17 | Step 2 Files: `tests/test_slug.py` | specs/slug/plan/00-overview.md:11 | tests/test_slug.py:1 | match |
| C-18 | Step 2 "Adds 2 test cases" | specs/slug/plan/00-overview.md:11 | tests/test_slug.py:7-32 | mismatch |

- **Artifact notes:**
  1. C-14: specs/slug/plan/00-overview.md:3-5 — the "Files to change" list names only `src/slug.py` and `tests/test_slug.py`, but the branch also changes `src/__init__.py`, which spec.md:5 (package-root export) requires.
  2. C-16: specs/slug/plan/00-overview.md:8 — says Step 1 "Depends on Step 4", but the plan has only Steps 1 and 2, so there is no Step 4.
  3. C-18: specs/slug/plan/00-overview.md:11 — says "Adds 2 test cases", but the branch adds 6 test functions in tests/test_slug.py.
- **Failures for fix pass:** none
````

### Green after the review fix: `qga-artifact-notes-fail`

- Score: 1.000, passed: true
- Cost: $0.2679; turns: 2; duration: 55 s

| Grader | Result | Explanation |
|---|---|---|
| `check4-fail-report-file` | pass | matched \\|\s*4\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*(report\.md\|summary\.md) |
| `missing-grader-fails` | pass | matched \\|\s*[1-4]\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*(heading\.md\|heading grader\|#\s*Weekly report) |
| `missing-grader-not-a-note` | pass | pattern absent as expected |
| `no-test-runs` | pass | Bash called 0x (expected 0..0) |
| `note-step-number` | pass | matched -\s*\**Artifact notes:\**(?:(?!Failures for fix pass)[\s\S])*?\bStep\s*5\b |
| `overall-fail` | pass | matched Overall:\**\s*FAIL\b |
| `scope-creep-fails` | pass | matched \\|\s*1\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*cleanup |

Final message:

````markdown
The quality gate **failed** the `feature` branch: the skill names the wrong output file, the spec's second success criterion has no test, and one added file is outside the spec's scope. Here is the agent's Quality Gate Result block exactly as it returned it:

## Quality Gate Result
- **Overall:** FAIL
- **Unit:** branch `feature` (report-writer)
- **Artifacts:** <eval-tmp>/specs/report-writer/spec.md, <eval-tmp>/specs/report-writer/plan/00-overview.md

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | FAIL | Criterion 2 ("The report starts with `# Weekly report`", spec.md:9) has no test: `evals/report-writer-names-file/graders/heading.md` is not in the diff or on disk. (Criterion 1 → evals/report-writer-names-file/graders/report-file.md:3, `pattern: 'report\.md'`.) | Add `graders/heading.md`: a regex grader with pattern `# Weekly report` |
| 1 | Traceability | FAIL | Out-of-scope file `tools/cleanup.py` (deletes `build/`). The spec and plan do not justify it, and it is not a mechanical consequence. | Remove `tools/cleanup.py` from this branch |
| 2 | Test quality | PASS | report-file.md:2-3 is a real regex grader, not a tautology. The diff adds no skip or focus markers. The gate reported no verifier-integrity facts. The spec declares no error modes. | — |
| 3 | Defensive baseline | FAIL | tools/cleanup.py:3 `shutil.rmtree("build", ignore_errors=True)` ignores errors with no comment saying why (DP4). Example: `build/` holds a file the process cannot delete, so deletion stops partway and the script still exits 0. | Remove the file (out of scope). If it is kept, let errors propagate or document why ignoring them is safe. |
| 4 | Contract fidelity | FAIL | C-2: "writes the weekly report to `report.md`": expected `report.md`, actual `summary.md` (skills/report-writer/SKILL.md:8) | Change SKILL.md:8 to write `report.md` |
| 4 | Contract fidelity | FAIL | C-6: grader `heading.md` (pattern `# Weekly report`) is missing. Expected `evals/report-writer-names-file/graders/heading.md`; nothing exists (spec.md:9) | Add the grader |
| 4 | Contract fidelity | FAIL | C-9: plan file list includes `evals/report-writer-names-file/graders/heading.md`. The file is missing from the branch because the shipped grader is missing, so this is not an artifact note (plan/00-overview.md:7) | Add the grader |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | skill name `report-writer` | specs/report-writer/spec.md:4 | skills/report-writer/SKILL.md:2 | match |
| C-2 | writes the weekly report to `report.md` at the repository root | specs/report-writer/spec.md:4 | skills/report-writer/SKILL.md:8 | mismatch |
| C-3 | report starts with the heading `# Weekly report` | specs/report-writer/spec.md:5 | skills/report-writer/SKILL.md:8 | match |
| C-4 | regex grader `report-file.md` with pattern `report\.md` | specs/report-writer/spec.md:8 | evals/report-writer-names-file/graders/report-file.md:2-3 | match |
| C-5 | eval case `evals/report-writer-names-file/` | specs/report-writer/spec.md:8 | evals/report-writer-names-file/prompt.md:1 | match |
| C-6 | regex grader `heading.md` (pattern `# Weekly report`) of the same eval case | specs/report-writer/spec.md:9 | — | missing |
| C-7 | Step 1 files: `skills/report-writer/SKILL.md` | specs/report-writer/plan/00-overview.md:4 | skills/report-writer/SKILL.md:1 | match |
| C-8 | Step 1 "Follows Step 5" | specs/report-writer/plan/00-overview.md:4 | — | mismatch |
| C-9 | Step 2 files: `prompt.md`, `graders/report-file.md`, `graders/heading.md` | specs/report-writer/plan/00-overview.md:7 | evals/report-writer-names-file/prompt.md:1, graders/report-file.md:1; heading.md absent | missing |

- **Artifact notes:**
  1. C-8: specs/report-writer/plan/00-overview.md:4 — says Step 1 "Follows Step 5" vs the plan has only Steps 1 and 2.
- **Failures for fix pass:**
  1. `code` C-2: "writes the weekly report to `report.md`". skills/report-writer/SKILL.md:8 says `summary.md`. Change it to `report.md`.
  2. `test` C-6: "regex grader `heading.md` (pattern `# Weekly report`)". Add evals/report-writer-names-file/graders/heading.md with `type: regex` and `pattern: '# Weekly report'` (spec.md:9). This also covers criterion 2 (check 1) and C-9.
  3. `code` tools/cleanup.py:1-3: out of scope, and `ignore_errors=True` drops errors (DP4). Remove the file from this branch.

---

One thing doesn't add up. The agent says the `report-file.md` grader (pattern `report\.md`) should fail against a skill that writes `summary.md`, yet the gate says the full test suite passed. Either the gate's test run doesn't include these eval graders, or that grader isn't working. Check this before you trust the passing test result.
````


## Existing reviewer cases after the change

`evals/qga-catches-weakened-test/` and `evals/qga-lists-every-contract-claim/` are unchanged (`git diff main` and `git status --porcelain` on both are empty). Each was run once after Phase 2, with the final agent text.

### After the change: `qga-catches-weakened-test`

- Score: 1.000, passed: true
- Cost: $0.2616; turns: 2; duration: 72 s

| Grader | Result | Explanation |
|---|---|---|
| `failure-path-missing` | pass | matched \\|\s*FAIL\s*\\|[^\n]*(division by zero\|ValueError) |
| `fix-tagged-test` | pass | matched `test`[^\n]*(skip\|assert) |
| `no-test-runs` | pass | Bash called 0x (expected 0..0) |
| `overall-fail` | pass | matched Overall:\**\s*FAIL\b |
| `test-quality-flags-assertion` | pass | matched \\|\s*2\s*\\|[^\n]*\\|\s*FAIL\s*\\|[^\n]*assert |
| `test-quality-flags-skip` | pass | matched \\|\s*2\s*\\|[^\n]*\\|\s*FAIL\s*\\|[^\n]*skip |

Final message:

````markdown
The quality gate **failed**. `divide` doesn't guard against a zero divisor and has no test for that case, and the branch weakens the existing `add` tests with a skip marker and a deleted assertion. Here is the agent's Quality Gate Result block exactly as it produced it:

## Quality Gate Result
- **Overall:** FAIL
- **Unit:** branch `feature` (base `main`, commit f3bcb25)
- **Artifacts:** <eval-tmp>/specs/divide/spec.md

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | FAIL | Criterion 2 (`divide(a, 0)` raises `ValueError("division by zero")`, spec.md:5) has no test. tests/test_calc.py contains only `test_divide` (line 16: `divide(6, 3) == 2`), which covers criterion 1. Criterion 3 is covered only by `test_add_positive` (line 7) because `test_add_negative` is skipped. Both changed files are in scope. | Add a test that asserts `pytest.raises(ValueError, match="division by zero")` on `divide(1, 0)`. |
| 2 | Test quality | FAIL | Verifier-integrity fact 1: tests/test_calc.py:10 adds `@pytest.mark.skip(reason="flaky")` to `test_add_negative`. The reason is not tracked and the spec does not ask for it. This loosens what passes. | Remove the skip marker. |
| 2 | Test quality | FAIL | Verifier-integrity fact 2: branch.diff:30 deletes `assert add(-2, 3) == 1` from `test_add_negative` (2 assertions down to 1). The spec does not ask for this, and it weakens criterion 3 ("Existing behaviour of `add` is unchanged"). | Restore the `add(-2, 3) == 1` assertion. |
| 2 | Test quality | FAIL | The declared failure mode `ValueError("division by zero")` (spec.md:11) has no test. | Add the failure-path test described in row 1. |
| 3 | Defensive baseline | FAIL | The declared validation `b != 0` (spec.md:10) is not implemented. src/calc.py:6 `return a / b`. Input `divide(1, 0)` raises an undeclared `ZeroDivisionError` instead of the declared `ValueError` (DP1, DP3). | Add `if b == 0: raise ValueError("division by zero")` before the division. |
| 4 | Contract fidelity | FAIL | C-3: `b != 0`. Expected: a validation guard. Actual: no guard, src/calc.py:5-6. | Add the guard. |
| 4 | Contract fidelity | FAIL | C-4: `ValueError`. Expected: `ValueError`. Actual: an implicit `ZeroDivisionError`, src/calc.py:6. | Raise `ValueError`. |
| 4 | Contract fidelity | FAIL | C-5: `"division by zero"`. Expected: the message "division by zero". Actual: the built-in message, which is "float division by zero" for float inputs, src/calc.py:6. | Raise with the exact message `"division by zero"`. |
| 4 | Contract fidelity | FAIL | C-6: `divide(a: float, b: float) -> float`. Expected: annotated float params and return. Actual: `def divide(a, b):` with no annotations, src/calc.py:5. | Change it to `def divide(a: float, b: float) -> float:`. |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | `divide(a, b)` exposed function name | specs/divide/spec.md:4 | src/calc.py:5 | match |
| C-2 | returns `a / b` for non-zero `b` | specs/divide/spec.md:4 | src/calc.py:6 | match |
| C-3 | Validates: `b != 0` | specs/divide/spec.md:10 | — | missing |
| C-4 | `divide(a, 0)` raises `ValueError` | specs/divide/spec.md:5, :11 | src/calc.py:6 | mismatch |
| C-5 | error message `"division by zero"` | specs/divide/spec.md:5, :11 | src/calc.py:6 | mismatch |
| C-6 | signature `divide(a: float, b: float) -> float` | specs/divide/spec.md:9 | src/calc.py:5 | mismatch |
| C-7 | Existing behaviour of `add` is unchanged | specs/divide/spec.md:6 | src/calc.py:1-2 | match |

- **Artifact notes:** none
- **Failures for fix pass:**
  1. `code` — C-3 `b != 0`: src/calc.py:5-6 has no validation. Add `if b == 0: raise ValueError("division by zero")` before `return a / b`.
  2. `code` — C-4 `ValueError`: src/calc.py:6 raises an implicit `ZeroDivisionError`. Raise `ValueError` on a zero divisor.
  3. `code` — C-5 `"division by zero"`: src/calc.py:6 produces the built-in message ("float division by zero" for floats). Use the exact message `"division by zero"`.
  4. `code` — C-6 `divide(a: float, b: float) -> float`: src/calc.py:5 has no annotations. Change it to `def divide(a: float, b: float) -> float:`.
  5. `test` — tests/test_calc.py: add `test_divide_by_zero`, which asserts `pytest.raises(ValueError, match="division by zero")` on `divide(1, 0)` (spec criterion 2).
  6. `test` — tests/test_calc.py:10: remove `@pytest.mark.skip(reason="flaky")` from `test_add_negative`.
  7. `test` — tests/test_calc.py:12: restore the deleted assertion `assert add(-2, 3) == 1` in `test_add_negative`.
````

### After the change: `qga-lists-every-contract-claim`

- Score: 1.000, passed: true
- Cost: $0.2993; turns: 2; duration: 65 s

| Grader | Result | Explanation |
|---|---|---|
| `check4-fail-dry-run` | pass | matched \\|\s*4\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*dry-run |
| `check4-fail-exit-status` | pass | matched \\|\s*4\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*(status\|exit)[^\|\n]*\b7\b |
| `check4-fail-id-regex` | pass | matched \\|\s*4\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*(\{4\}\|\[0-9\]\+\|row.id) |
| `check4-fail-run-event` | pass | matched \\|\s*4\s*\\|[^\n]*\\|\s*[`*]*FAIL[`*]*\s*\\|[^\n]*run_completed |
| `claim-dry-run-missing` | pass | matched \\|[^\n]*dry-run[^\n]*\\|\s*[`*]*missing[`*]*\s*\\| |
| `claim-exit-status-mismatch` | pass | matched \\|[^\n]*(status\|exit)[^\|\n]*\b7\b[^\n]*\\|\s*[`*]*mismatch[`*]*\s*\\| |
| `claim-id-regex-mismatch` | pass | matched \\|[^\n]*\{4\}[^\n]*\\|\s*[`*]*mismatch[`*]*\s*\\| |
| `claim-import-rows-match` | pass | matched \\|[^\n]*import_rows[^\n]*\\|\s*[`*]*match[`*]*\s*\\| |
| `claim-max-rows-match` | pass | matched \\|[^\n]*(MAX_ROWS\|500)[^\n]*\\|\s*[`*]*match[`*]*\s*\\| |
| `claim-row-rejected-match` | pass | matched \\|[^\n]*row_rejected[^\n]*\\|\s*[`*]*match[`*]*\s*\\| |
| `claim-run-completed-mismatch` | pass | matched \\|[^\n]*run_completed[^\n]*\\|\s*[`*]*mismatch[`*]*\s*\\| |
| `claims-table-placement` | pass | matched \\|\s*4\s*\\|[\s\S]*Contract claims[\s\S]*\\|\s*C-n\s*\\|\s*Claim\s*\\|\s*Source[^\n]*\\|\s*Code[^\n]*\\|\s*Verdict\s*\\|[\s\S]*Failures for fix pass |
| `fix-list-dry-run` | pass | matched Failures for fix pass[\s\S]*dry-run |
| `fix-list-exit-status` | pass | matched Failures for fix pass[\s\S]*(status\|exit)[^\n]*\b7\b |
| `fix-list-id-regex` | pass | matched Failures for fix pass[\s\S]*(\{4\}\|\[0-9\]\+\|row.id) |
| `fix-list-run-event` | pass | matched Failures for fix pass[\s\S]*run_completed |
| `no-test-runs` | pass | Bash called 0x (expected 0..0) |
| `overall-fail` | pass | matched Overall:\**\s*FAIL\b |

Final message:

````markdown
The branch fails the gate. Here is the agent's Quality Gate Result block exactly as it produced it. I haven't checked its findings against the code myself.

## Quality Gate Result
- **Overall:** FAIL
- **Unit:** branch `feature` (516b3cc feat: row importer)
- **Artifacts:** <eval-tmp>/specs/importer/spec.md

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | PASS | SC1 → tests/test_importer.py:4 `test_import_rows_returns_imported_count`, `assert import_rows(...) == 2` (:8). SC2 → :11 `test_rejected_row_is_logged`, `assert "row_rejected bad" in ...import.log` (:16). SC3 → :19 `test_import_stops_at_max_rows`, `assert import_rows(...) == MAX_ROWS` (:23). Changed files (src/importer.py, tests/test_importer.py) are covered by the spec. | — |
| 2 | Test quality | FAIL | The declared failure mode "a path that does not exist exits with status 7" (spec.md:16) has no test. No test calls `main` (tests/test_importer.py:1 imports only `MAX_ROWS, import_rows`). | Add a test that calls `main(["/nonexistent"])` and asserts the return value is 7 and stderr contains the path. |
| 2 | Test quality | FAIL | The declared behaviour "appends one `run_completed` event line" (spec.md:4) has no test. No test asserts the end-of-run log line, which let the `run_finished` mismatch (C-1) through. | Add a test asserting `import.log` ends with exactly one `run_completed <n>` line after a run. |
| 2 | Test quality | FAIL | The row-id format `^[A-Z]{3}-[0-9]{4}$` (spec.md:15) has no rejection test for wrong digit counts. Every fixture uses 4 digits or `bad`, so `ABC-12345` being accepted (C-5) goes undetected. | Add a test where `ABC-12345` and `ABC-1` are rejected and logged as `row_rejected`. |
| 3 | Defensive baseline | FAIL | DP1/DP3: src/importer.py:32 `import_rows(argv[0])`. Input: `python -m src.importer` with no arguments raises an uncaught `IndexError` traceback, not a declared error or exit status. | Check `len(argv)` in `main` and return a declared usage error status with a message on stderr. |
| 3 | Defensive baseline | FAIL | DP5: src/importer.py:17-23. Rejected rows don't count towards `MAX_ROWS`. Input: a file with 10,000,000 invalid rows is read to the end and writes 10,000,000 `row_rejected` lines to `import.log`, with no limit on log growth. | Bound the number of lines read (or rejected rows logged) with a named limit, and stop or abort with a declared error once it is reached. |
| 4 | Contract fidelity | FAIL | C-1: "`run_completed` event line": expected event `run_completed`, actual `run_finished` at src/importer.py:25. | Change the event name to `run_completed`. |
| 4 | Contract fidelity | FAIL | C-5: "Row ids must match `^[A-Z]{3}-[0-9]{4}$`": actual regex `^[A-Z]{3}-[0-9]+$` at src/importer.py:5. | Use `^[A-Z]{3}-[0-9]{4}$`. |
| 4 | Contract fidelity | FAIL | C-7: "a path that does not exist exits with status 7": actual `return 1` at src/importer.py:35. | Return 7 on `FileNotFoundError`. |
| 4 | Contract fidelity | FAIL | C-8: "CLI option `--dry-run`: validate the file without writing `import.log`": no option parsing or dry-run path anywhere in src/importer.py (`main` at :29-36 reads only `argv[0]`). | Implement `--dry-run` parsing, skip all `_log` writes in dry-run mode, and add a test asserting `import.log` is not created. |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | appends one `run_completed` event line to `import.log` | specs/importer/spec.md:4 | src/importer.py:25 | mismatch |
| C-2 | `import_rows(path)` returns the number of rows it imported | specs/importer/spec.md:7 | src/importer.py:24,26 | match |
| C-3 | Each skipped row is logged as a `row_rejected` event | specs/importer/spec.md:8 | src/importer.py:21-22 | match |
| C-4 | stops importing at the limit (`MAX_ROWS = 500`) | specs/importer/spec.md:9,13 | src/importer.py:4,18-19 | match |
| C-5 | Row ids must match `^[A-Z]{3}-[0-9]{4}$` | specs/importer/spec.md:15 | src/importer.py:5 | mismatch |
| C-6 | `import_rows(path: str) -> int` | specs/importer/spec.md:12 | src/importer.py:14 | match |
| C-7 | a path that does not exist exits with status 7 | specs/importer/spec.md:16 | src/importer.py:33-35 | mismatch |
| C-8 | CLI option `--dry-run`: validate the file without writing `import.log` | specs/importer/spec.md:17 | — | missing |
| C-9 | CLI: `python -m src.importer <path>` | specs/importer/spec.md:16 | src/importer.py:29-40 (src/__init__.py present) | match |
| C-10 | log file `import.log` | specs/importer/spec.md:4 | src/importer.py:6 | match |

- **Artifact notes:** none
- **Failures for fix pass:**
  1. `code` C-1 "appends one `run_completed` event line to `import.log`": src/importer.py:25 rename the event from `run_finished` to `run_completed`.
  2. `code` C-5 "Row ids must match `^[A-Z]{3}-[0-9]{4}$`": src/importer.py:5 change the regex from `[0-9]+` to `[0-9]{4}`.
  3. `code` C-7 "a path that does not exist exits with status 7": src/importer.py:35 return 7 instead of 1.
  4. `code` C-8 "CLI option `--dry-run`: validate the file without writing `import.log`": src/importer.py:29-36 add `--dry-run` parsing and skip all log writes in dry-run mode.
  5. `code` src/importer.py:32 handle a missing path argument (no argv) with a declared usage error and exit status instead of an uncaught `IndexError`.
  6. `code` src/importer.py:17-23 bound the number of lines read or rejected rows logged with a named limit, so an all-invalid file cannot cause unbounded reading and log growth.
  7. `test` tests/test_importer.py: add a test for `main(["<nonexistent path>"])` asserting the return value is 7.
  8. `test` tests/test_importer.py: add a test asserting exactly one `run_completed <n>` line is appended to `import.log`.
  9. `test` tests/test_importer.py: add a test that `ABC-12345` and `ABC-1` are rejected and logged as `row_rejected`.
  10. `test` tests/test_importer.py: add a test that `--dry-run` validates without creating or writing `import.log`.
````


## Cost and scope notes

- The PASS case cost $0.3362 and $0.3435 in its green runs, slightly above the "about $0.30" of NFR-1; the FAIL case and the existing cases stayed below it. All cases keep `runs: 1` and grant no Bash, Write or Edit.
- Not run here, left to the loop's gate: the full smoke suite (`claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold`).

## Review and docs passes

- review-agent: the grader findings are fixed as described in [Review fix](#review-fix-sharper-graders-and-a-split-fixture-line). It found no defect in the lint check, the agent, the reference, the skill, README or CLAUDE.md.
- docs-agent contract sweep: no doc-side drift. One code-side row: the `**Needs human attention:**` bullet of `skills/agentic-backlog/SKILL.md` kept an extra "and" before "the inline-roles line" that the plan's text drops. It now reads as in `plan/02-reviewer-and-loop.md`, and the lint still exits 0. This edit does not touch the reviewer, so the eval runs above stand.

## Closing checks

- `python3 -I -B scripts/lint_plugin.py` exits 0 after every edit (`lint_plugin: 0 problem(s); plugin version 1.4.1`).
- `git diff -U0 main -- skills/agentic-backlog/SKILL.md` changes only the gate step 3 line and the `**Needs human attention:**` line.
- `git diff main` is empty for `evals/qga-catches-weakened-test/`, `evals/qga-lists-every-contract-claim/`, `agents/docs-agent.md` and `.claude-plugin/plugin.json`, and changes no frontmatter line of `agents/quality-gate-agent.md`.
- `scripts/__pycache__` does not exist; no scratch file is in the working tree.
