# O-01 — Lean review launches

**Map:** `../map.md`   **Depends on:** none   **Risk:** medium

## 1. Outcome

`review-agent` launches its six passes as read-only `review-pass-agent` workers that receive reference paths instead of copied checklist text, runs a pass itself when its worker cannot be launched, and reviews and reports as before.

## 2. Acceptance Criteria

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the original file at `dbb5deb` **When** the preservation commands below run **Then** their output is the one stated below them | Demo (see below) |
| AC-2 | **Given** `agents/review-agent.md`, a Python target `store.py` and an outcome card **When** the model is asked to print the six launches without launching **Then** each has worker `claude-sdd-tools:review-pass-agent`, model `sonnet`, its `references/review-pass-N.md` path, the target and `Python`; passes 3 and 6 also have the baseline path and the card path | Test: `evals/review-launch-arguments/` › `graders/launch-N.md`, `reference-N.md` (N = 1..6), `target.md`, `languages.md`, `baseline.md`, `contracts.md` |
| AC-3 | **Given** the same case **When** the Pass 4 launch is refused **Then** the answer prints the `Inline pass: 4` line, names `references/review-pass-4.md` as what it reads, and names no other agent for the pass | Test: `evals/review-launch-arguments/` › `graders/inline-pass.md`, `inline-reads.md`, `no-other-agent.md` |
| AC-4 | **Given** a worker with a broader or missing `tools` line, a missing pass reference, a missing pinned text (section 5), or a coordinator that says `general-purpose` **When** the lint's review-layout self-test runs **Then** each case returns its finding, the valid case returns none, and `python3 -I scripts/lint_plugin.py` exits 0 on the repository | Test: `scripts/lint_plugin.py` › `_selftest_review_layout` |
| AC-5 | **Given** the change **When** the SC-4 command below and the lint run **Then** everything from `## Final Gate` to the end of `agents/review-agent.md` is identical to `dbb5deb`, and the two readers (`references/inline-roles.md` review row, `references/defensive-programming.md` Review bullet) name the pass references | Demo (see below); Test: `scripts/lint_plugin.py` › `_selftest_review_layout` |

**Demo commands** (repository root, bash). They are delivery-time checks, not lint: they read the original at `dbb5deb`, so they also run after the merge.

```bash
src() { git show dbb5deb:agents/review-agent.md | sed -n "$1"; }
r1='83,102p;217,218p;227,228p;233,237p;246,247p;250,254p;261,262p'
r2='104,115p'
r3='119,136p;217,220p;229,232p;235,239p;242,243p;248,252p;257,260p;263,265p;272,282p;288p'
r4='138,157p;217,218p;223,226p;235,237p;240,241p;250,252p;255,256p'
r5='160,173p;217,218p;221,222p;235,237p;244,245p'
r6='176,204p;272,273p;283,288p'
for n in 1 2 3 4 5 6; do v=r$n; diff <(src "${!v}") references/review-pass-$n.md; done
src '14,21p;31,35p;211p' | grep -vxF -f agents/review-pass-agent.md
# residue: numbers of the non-empty, non-"---" lines of 77-291 that lie in no range
src '77,291{/^$/d;/^---$/d;=}' | grep -vxF -f <(echo "$r1;$r2;$r3;$r4;$r5;$r6" | tr ';' '\n' |
  awk -F'[,p]' '{for (i=$1; i<=($2==""?$1:$2); i++) print i}')
# assignment: no pass file has a heading of another pass
for n in 1 2 3 4 5 6; do grep -HE '^(### |\*\*)Pass [1-6]' references/review-pass-$n.md | grep -vE "Pass $n\b"; done
# SC-4 (AC-5)
diff <(src '/^## Final Gate/,$p') <(sed -n '/^## Final Gate/,$p' agents/review-agent.md)
```

Expected: the residue command prints exactly 77, 79, 207, 209, 211, 213, 215, 268, 270 (one per line); every other command prints nothing.

**Red and green** are static. No paid eval is run.
- AC-1: the pass `diff`s and the worker `grep` fail before Step 1.
- AC-2/AC-3: the graders reject the lines the baseline text dictates (e.g. `LAUNCH 1: general-purpose sonnet`). Each grader is checked against plain, bold and fenced renderings.
- AC-4: the self-test cases are written first, against a stub finder.
- AC-5: the SC-4 `diff` guards unchanged text, so it passes before and after; the reader pins are red through AC-4.

## 3. Scope

**In:**
- Six flat pass references, the worker agent, the Phase 2 rewrite of `agents/review-agent.md`, the two reader updates, the lint contract.
- Eval case `evals/review-launch-arguments/` (`tags: [smoke]`, `runs: 1`, `allowed_tools: [Read]`). Its `fixture.sh` copies `agents/review-agent.md` into the workspace, as `evals/agent-model-defaults/fixture.sh` does, and writes `store.py` and an outcome card. The prompt states that the Agent tool is available, that this is a dry run, tells the model to treat named files as present, and asks for these lines: per pass `LAUNCH <N>: <subagent_type> <model>` then the prompt verbatim; for the refused Pass 4 the line added to the answer, `INLINE-READS: <files read>` and `OTHER-AGENT: <agent launched for the pass, or none>`. The prompt contains neither `review-pass-agent` nor `Inline pass`. Graders are anchored multiline `regex` that tolerate markup around each label (`^\W*LABEL\W*`), match reference paths from `references/review-pass-N\.md` on (prefix resolved or not), and let `INLINE-READS` also list the worker file.
- Its `covers.txt`: `agents/review-agent.md`, `agents/review-pass-agent.md`, the six `references/review-pass-N.md`, `references/inline-roles.md`, `references/defensive-programming.md`.

**Out:** changes to checks, severities, report format, Final Gate, model routing, the plugin version; any usage or savings measurement.

**For docs-agent:** `README.md` (agents table, repository tree, `review-agent` section, the Review bullet under the defensive baseline) and the lint paragraph of `CLAUDE.md`.

**Applies from the map:** R-1; the Hard constraints of §2.1; Non-goals §2.4; Conventions §2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping | `agents/review-pass-agent.md` and `references/review-pass-<N>.md`, N = 1..6, flat | The lint's link and path checks scan `references/*.md`, not subfolders | decided |
| J-2 | Internal mapping | Mindset, severity and finding format live in the worker body. The coordinator keeps its own Mindset and Severity sections for the Final Gate and inline passes | Always loaded, no extra read. Accepted: two sections exist twice. A shared reference would cost a read per worker | decided |
| J-3 | Behavioral contract | A refused launch or a `BLOCKED` answer is handled per pass: the coordinator runs that pass from the same reference, following the worker body, announced by one `Inline pass:` line before the report. If any file the inline run names is unreadable, the pass is `Pass not run`, never PASS; this is the stated exception to "all six passes run". The inline-roles Trigger section is cited only for a whole-run switch, not restated | SC-3; all six passes must run | decided |
| J-4 | Behavioral contract | Pass files are pure line ranges of the original. The only reworded text is the coordinator's copy instructions (original lines 47–64, 79, 209, 270) | Makes preservation an exact `diff` | decided |

## 5. Contract

`agents/review-pass-agent.md` frontmatter:

```yaml
name: review-pass-agent
description: <one line: runs ONE review pass for review-agent, read-only>
tools: Read, Grep, Glob
omitClaudeMd: false
model: sonnet
```

Launch prompt, pinned in `agents/review-agent.md` (nothing else goes in it). Next to it, list the six references in full, `${CLAUDE_PLUGIN_ROOT}/references/review-pass-1.md` to `-6.md`. Never write `${CLAUDE_PLUGIN_ROOT}/` before a path with a placeholder: the lint's path check rejects it.

```text
Pass: <N>
Pass reference: <full path of the reference of pass N>
Target files: <paths>
Languages: <languages of the code under review>
Defensive baseline: ${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md
Contract references: <plan step or outcome card paths, or none>
```

The last two lines go only in the prompts of passes 3 and 6. Contract references are files, never folders: for a plan folder, list its files.

Lines in `agents/review-agent.md`, printed above the report, outside Report Format. The first is for a pass the coordinator runs itself (launch refused or `BLOCKED`); the second when the inline run is blocked too (the pass reference or any other file it names is unreadable); that pass gets no PASS line and is the stated exception to "all six passes run":

```text
Inline pass: <N> — worker unavailable: <reason>
Pass not run: <N> — <reason>
```

Pinned texts, each a lint finding when absent:

| File | Must contain |
|------|--------------|
| `agents/review-agent.md` | `claude-sdd-tools:review-pass-agent`, the six full reference paths, `agents/review-pass-agent.md`, `Inline pass: <N> — worker unavailable: <reason>`, `Pass not run: <N> — <reason>`, `BLOCKED` |
| `agents/review-pass-agent.md` | `BLOCKED — cannot read <path>` |
| `references/inline-roles.md` (review row) | `references/review-pass-`, `agents/review-pass-agent.md` |
| `references/defensive-programming.md` (Review bullet) | `review-pass-3.md`, `review-pass-6.md` |

`agents/review-agent.md` must not contain `general-purpose` at all, not even as a prohibition.

Lint:

```python
def _review_layout_findings(root: Path) -> List[Tuple[str, str]]:
    """(file, message) per violation of the review layout below `root`."""

def check_review_layout_contract(root: Path) -> None:
    """Check 25 — the pass worker declares exactly Read, Grep, Glob; the six pass references
    exist; the pinned texts are present; review-agent never says general-purpose."""
```

### Defensive contract

```text
review-pass-agent (launch prompt)
  Validates:  Pass reference, Target files -> present and readable; Languages -> filter the language-section items only; the Defensive contract paragraph and the DP list apply to every language
  Fails with: a named file missing or unreadable -> "BLOCKED — cannot read <path>", never a PASS line
  Invariants: read-only (Read, Grep, Glob); one pass; findings or "PASS — [area] verified"
```

```text
review-agent (Phase 2)
  Validates:  none — internal, inputs validated by the worker
  Fails with: launch refused or BLOCKED (per pass) -> the coordinator runs the pass and prints the Inline pass line;
              any file that inline run names unreadable -> "Pass not run: <N> — <reason>", no PASS for that pass
  Invariants: all six passes run, except one reported as not run; no general-purpose launch; no deliberation in a launch prompt
```

```text
_review_layout_findings(root) / check_review_layout_contract(root)
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; a missing or unreadable file is a finding
  Invariants: read-only on root; check_ appends to `problems` only
```

## 6. Steps

### Step 1 — Pass references

**Goal:** Extract the six pass files from the original at `dbb5deb`.

**File(s):** `references/review-pass-1.md` … `references/review-pass-6.md`

**Types/Signatures:**

```text
references/review-pass-<N>.md = git show dbb5deb:agents/review-agent.md | sed -n '<ranges of N>'
```

**Implementation Notes:**
- Redirect `src "$rN"` of section 2 into each file. Add no header and retype nothing.

**Done-when:** The pass `diff` loop, the residue check and the assignment check give the expected output.

### Step 2 — Worker, coordinator and readers

**Goal:** Launch restricted workers by reference.

**File(s):** `agents/review-pass-agent.md`, `agents/review-agent.md`, `references/inline-roles.md`, `references/defensive-programming.md`, `evals/agentic-implement-reports-delegated/covers.txt`, `evals/agentic-implement-reports-inline/covers.txt`

**Types/Signatures:** section 5.

**Implementation Notes:**
- Worker body: original lines 14–21, 31–35 and 211 extracted with `sed`, plus short text for: read the pass reference (and, when given, the baseline and contract references); the finding format of original line 56; `PASS — [area] verified`; research only; apply only the language-section items of the named languages, while the Defensive contract paragraph and the DP list apply to every language; extension ID is the finding number (`4-J3`, `3-DP5`); on overlap the base item is authoritative, reported once; passes 3 and 6 apply the baseline's Anti-paranoia section and the matching per-language notes; the `BLOCKED` rule.
- Coordinator Phase 2: six launches in one message with `subagent_type: "claude-sdd-tools:review-pass-agent"`, `model: "sonnet"`, the pinned prompt (contract references are files, never folders), the existing no-deliberation rule, the wait. Then: when a pass's launch is refused or it returns `BLOCKED`, handle that pass alone (the Trigger section of `${CLAUDE_PLUGIN_ROOT}/references/inline-roles.md` is cited only for a whole-run switch): run the pass by following `${CLAUDE_PLUGIN_ROOT}/agents/review-pass-agent.md` with the same inputs the launch carries, and print the `Inline pass` line. If that reference or any other file the inline run names cannot be read, print the `Pass not run` line instead and no PASS for the pass. State that this is the exception to running passes in parallel, and that a pass not run is the exception to all six passes running.
- Name all six reference paths in full (no `<N>` placeholder only), so the lint resolves each.
- Checklist sections of the coordinator: keep their headings, replace moved items with pointers to the pass files. Keep the Go note (original lines 213–215) and original line 288.
- `inline-roles.md` review row: each inline pass follows `${CLAUDE_PLUGIN_ROOT}/agents/review-pass-agent.md` with its pass reference (`references/review-pass-1.md` to `-6.md`); keep the rest of the row.
- `defensive-programming.md` Review bullet: name `review-pass-3.md` and `review-pass-6.md`.
- Both existing `covers.txt`: add `agents/review-pass-agent.md` and the six references.

**Done-when:** The worker `grep` and the SC-4 `diff` of section 2 print nothing.

### Step 3 — Lint contract

**Goal:** Pin the layout and the worker's tools.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
def _review_layout_findings(root: Path) -> List[Tuple[str, str]]: ...
def _selftest_review_layout() -> List[str]: ...
def check_review_layout_contract(root: Path) -> None: ...
```

**Implementation Notes:**
- Compare the parsed `tools` entries as a set equal to `{"Read", "Grep", "Glob"}`.
- Self-test on synthetic trees in a temporary directory, in the style of `_selftest_agent_tools`: valid, broader tools, missing `tools`, missing reference, one missing pinned text per table row, `general-purpose` present.
- Call it from `main()` and add it to the module docstring.

**Done-when:** `python3 -I scripts/lint_plugin.py` exits 0 (with the eval case present).

## 7. Delivery Record

**Delivered:** 2026-12-30   **Baseline:** `d36026c`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | demo commands | pass diffs and worker grep failed: files missing | print nothing; residue as expected |
| AC-2 | `evals/review-launch-arguments/` › `launch-N`, `reference-N`, `target`, `languages`, `baseline`, `contracts` | static: graders reject a generic-launch answer | static: graders accept a correct answer; model run deferred to the gate |
| AC-3 | same case › `inline-pass`, `inline-reads`, `no-other-agent` | static (`no-other-agent` is a guard) | static |
| AC-4 | `scripts/lint_plugin.py` › `_selftest_review_layout` | 33 cases failed against the stub | lint exit 0 |
| AC-5 | SC-4 diff; `_selftest_review_layout` reader pins | reader pins failed against the stub; SC-4 diff is a guard | diff prints nothing |

**Files changed:** `agents/review-pass-agent.md` — restricted worker; `agents/review-agent.md` — launches by reference; `references/review-pass-1.md`..`-6.md` — pass material; `references/inline-roles.md`, `references/defensive-programming.md` — readers; `scripts/lint_plugin.py` — check 25; `evals/review-launch-arguments/` and two `covers.txt`; `README.md`, `CLAUDE.md`
**Tests:** 2 added, 0 updated — scoped command: `python3 -I scripts/lint_plugin.py` — 1 passed, 0 failed, 1 skipped — lint: `python3 -I scripts/lint_plugin.py` — exit 0 (the eval case's model run is pending)
**Review findings:** 5 found, 5 fixed, 0 open
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:**
- `Pass not run` covers any unreadable file the inline run names, as the exception to all six passes running.
- Contract references are files, never folders.
- A refused launch is handled per pass; the inline-roles Trigger section governs only a whole-run switch.
- The worker applies the Defensive contract paragraph and DP list to every language.
- The section 5 launch prompt now matches `agents/review-agent.md`.
- The lint exit 0 check moved from Step 2 Done-when to Step 3.
- The eval fixture also writes `store.py` and a card; the prompt treats named files as present.
**Learnings:** A launched worker can also fail by returning BLOCKED, and an unreadable contract file blocks the inline run too; both needed their own rule. A refused pass launch is handled per pass, narrower than the run-wide inline trigger of `references/inline-roles.md`.
