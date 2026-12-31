# O-03 — Shared sections in their own files

**Map:** `../map.md`   **Depends on:** none   **Risk:** medium

## 1. Outcome

A skill that needs the consultation protocol, the escalation brief or scoped verification reads only that text, from its own file in `references/`.

## 2. Acceptance Criteria

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the finished branch **When** the lint runs **Then** it exits 0 with the shared-sections check (section 5) active | Test: `scripts/lint_plugin.py` › `check_shared_sections_contract` |
| AC-2 | **Given** a valid synthetic tree with one violation of section 5 **When** the check reads it **Then** it reports that violation, on the expected file; the unchanged tree gives no finding | Test: `scripts/lint_plugin.py` › `_selftest_shared_sections`, one case per finding |
| AC-3 | **Given** the finished branch **When** `evals/` is compared with `origin/main` **Then** only `covers.txt` files changed, so the smoke cases are unchanged | Demo (their run needs paid model calls and is the gate's): `git diff --name-only "$(git merge-base origin/main HEAD)" -- evals ':!evals/*/covers.txt'` prints nothing |

**Red and green.** test-agent adds the check and its self-test and changes the pin of J-2 before Step 1. Red: the lint reports the missing files and pointers. Green: the lint exits 0.

## 3. Scope

**In:** three reference files, the pointers of five skills, the `covers.txt` entries, the lint check. `README.md` (its `references/` tree) and `CLAUDE.md` (its lint list) are updated by docs-agent.
**Out:** any change of meaning in the moved texts; new eval cases; `agentic-backlog.yaml`; the plugin version; `CORE_CEILING_BYTES`.
**Applies from the map:** 2.1, 2.5, SC-2, SC-4, D-6. Runway R-1 to R-4 no longer applies (Learnings Log).

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Kept headings | The origin skills keep the headings `## Advisor Consultation Protocol` and `## Scoped verification`, each with a short pointer | In-file anchors and check 14 need them | decided |
| J-2 | Verifier changes | In check 14, the second entry of `SV_ODD_PINS` becomes `references/scoped-verification.md`. `SV_IMPLEMENT_HEADING` stays: the heading is now a pointer, and the new check guards that the definition exists | The definition moved; no pin is dropped | decided |

## 5. Contract

| File in `references/` | Marker | Read by |
|---|---|---|
| `consultation-protocol.md` | `### Decision Brief D-<n>` | `agentic-spec`, `agentic-odd-map`, `agentic-odd-deliver`, `agentic-backlog` |
| `escalation-brief.md` | `### Escalation E-<n>` | `agentic-implement`, `agentic-odd-deliver` |
| `scoped-verification.md` | `**Scoped command.**` | `agentic-implement`, `agentic-odd-deliver` |

```python
def _shared_sections_findings(root: Path) -> List[Tuple[str, str]]: ...
    # (file relative to root, message) per violation
def _selftest_shared_sections() -> List[str]: ...
    # one text per failed case
def check_shared_sections_contract(root: Path) -> None: ...
    # called by main()
```

### Defensive contract

```text
_shared_sections_findings
  Validates:  root -> an existing directory (guaranteed by the caller)
  Fails with: never raises; one finding for each of:
              - a reference file or a reader skill is missing or unreadable
              - a reference file lacks its marker
              - a reader skill does not name ${CLAUDE_PLUGIN_ROOT}/references/<file>
              - one of the five skills holds a marker (a copy)
              - one of the five skills names skills/agentic-spec/SKILL.md or
                skills/agentic-implement/SKILL.md
              - a covers.txt declares a reader skill other than agentic-backlog but not the
                file it reads (no backlog case declares the protocol's origin today)
  Invariants: read-only

_selftest_shared_sections
  Validates:  none — internal, takes no input
  Fails with: never raises; an exception becomes a failure text
  Invariants: writes only in its temporary directory

check_shared_sections_contract
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; findings and self-test failures become lint problems
  Invariants: read-only on root
```

## 6. Steps

### Step 1 — Move the three texts

**Goal:** Each text is in its own file, and the five skills point to it.

**File(s):** the three files of section 5; `skills/{agentic-spec,agentic-implement,agentic-odd-deliver,agentic-odd-map,agentic-backlog}/SKILL.md`; `evals/*/covers.txt`

**Types/Signatures:** none; the table of section 5 is the contract.

**Text rules:**
- Each reference file is a title plus the moved section, verbatim except for heading levels and the targets of links to a moved or kept heading (`#batching-rules` in `agentic-spec`). `escalation-brief.md` includes the Safe-default rule.
- Each pointer is an instruction to read the file, with its full `${CLAUDE_PLUGIN_ROOT}/references/` path.

**Pinned by:** check 14, `SV_SENTENCE` (who runs the full suite): its only copy in `agentic-implement` opens the moved section, so it also stays under the kept heading.

**Pinned by:** check 17 (size of the backlog skill, now exactly at its ceiling): the new pointer is not longer than the old one.

**Implementation Notes:**
- `agentic-odd-deliver` has three pointers to change: two under its sources of truth, one in difference 10.
- In `agentic-spec` and `agentic-implement` the pointer is unconditional and is reached before Phase 1 and Startup.
- `covers.txt`: add the entries that section 5 requires and remove none.

**Done-when:** `python3 -I scripts/lint_plugin.py` exits 0; for each origin section, the command below prints only heading, title and link-target lines.

```bash
# s=<origin skill>, h=<section heading>, f=<reference file>
diff <(git show "$(git merge-base origin/main HEAD)":$s | awk -v h="$h" '$0==h{p=1;next} p&&/^## /{exit} p') $f
```

## 7. Delivery Record

**Delivered:** 2026-12-31   **Baseline:** `1b0fb0c`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `scripts/lint_plugin.py` › `check_shared_sections_contract` | failed: 41 findings, the texts not yet moved | passed: 0 problems |
| AC-2 | `scripts/lint_plugin.py` › `_selftest_shared_sections` | passed (tests the checker); all violation cases fail with a checker that returns nothing | passed |
| AC-3 | demo command | n/a | prints nothing |

**Files changed:** three new files in `references/` (the moved texts); five skills (pointers); seven `evals/*/covers.txt` (declare the new files); `scripts/lint_plugin.py` (new check, one pin moved); `README.md`, `CLAUDE.md`.
**Tests:** 1 lint check with its self-test added — command: `python3 -I scripts/lint_plugin.py` — result: exit 0
**Review findings:** 0 found, 0 fixed, 0 open
**Docs updated:** README.md, CLAUDE.md
**Deviations from card:** the Green stage was run by the coordinator, without test-agent, as the only new code is the tests of the red phase.
**Learnings:** the lint fails now and then with a self-test subprocess that exits -11, in `bench/selftest.py` or a hook runner that this outcome does not touch.
