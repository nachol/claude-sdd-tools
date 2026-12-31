# Phase 2 — Cut the Reference (Sequential)

Each step removes one block of `references/backlog-quality-gate.md` with its pins, as the Pin Map in `00-overview.md` lists them. Every step also updates the docstring entry of its check and that check's self-test mutants. Cutting in this order avoids the overlaps between checks: the gate-output span ends at the test-summary heading.

---

## Step 2.1 — Gate logs and summary

**Goal:** Leave the log and summary rules only in the script.

**File(s):** `references/backlog-quality-gate.md`, `scripts/lint_plugin.py`

**Types/Signatures:**

```text
GO_FILE_ANCHORS: Tuple[str, ...]   # now the two kept auto-detection sentences, read in the whole file
check_gate_output_contract
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; each violation is one report line with GO_PREFIX
  Invariants: still runs the gate-summary helper's self-test
```

**Implementation Notes:**
- Remove the block **Gate logs and summary** and the sentence of step 2.3 that refers to it. The two auto-detection sentences move to the command detection rule.

**Pinned by:** the gate-output contract (how an auto-detected chain is run and split).

**Done-when:** The lint exits 0; no symbol of the Pin Map's 2.1 rows marked removed is left in `scripts/lint_plugin.py`.

---

## Step 2.2 — Test summary

**Goal:** Leave the `commands.test_summary` rules only in the script and its helper.

**File(s):** `references/backlog-quality-gate.md`, `scripts/lint_plugin.py`

**Types/Signatures:**

```text
GO_HANDOFF_IN_FAILURE   # follows the new index of its anchor
check_test_summary_contract
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; each violation is one report line with TS_PREFIX
  Invariants: _ts_cases and TEST_SUMMARY_REASONS stay; only the searches in the reference go
```

**Implementation Notes:**
- Remove the block **Test summary**. The skill's part of check 10 waits for step 3.1.

**Done-when:** The lint exits 0; check 10 no longer reads the reference.

---

## Step 2.3 — Suite reuse and pre-flight

**Goal:** Leave both rules only in the script.

**File(s):** `references/backlog-quality-gate.md`, `references/backlog-failure-handling.md`, `scripts/lint_plugin.py`

**Types/Signatures:**

```text
_literal_tuple(source: str, name: str) -> Optional[Tuple[str, ...]]
  Validates:  none — internal, unreadable text arrives as ""
  Fails with: never raises; an absent name or a non-literal value -> None
  Invariants: pure; reads the source as _usage_constants does, never imports it
check_cheap_gate_contract
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; a CG_LINES entry absent from REPORT_LINES of the script is one report line with CG_PREFIX
  Invariants: the checks of the skill, template and README rows are unchanged
```

**Implementation Notes:**
- Remove the blocks **Suite reuse** and **Pre-flight**. **Writing `suite_head`** shrinks to the text rules below.
- `_cg_read`, `_cg_env`, `_cg_run`, `_cg_git` and `_cg_fill` stay where other checks use them; self-test helpers that only the removed blocks used go.

**Text rules:**
- The loop writes the verdict's `suite_head` to the item before step 3; `unchanged` writes nothing.
- The value for a new unit.
- `references/backlog-failure-handling.md`, Infra failures: the two causes that name gate step 2.4 are gone, and one sentence says that for step 2 the verdict is the classification and this list covers the other stages.

**Pinned by:** check 13 (the value of `suite_head` for a new unit).

**Done-when:** The lint exits 0.

---

## Step 2.4 — Affected cases

**Goal:** Leave the selection rules only in the script and its helper.

**File(s):** `references/backlog-quality-gate.md`, `scripts/lint_plugin.py`

**Types/Signatures:**

```text
AC_RUNNER = "scripts/agentic_gate.py"
AC_RUNNER_STRINGS: Tuple[str, ...]   # the three retargeted lines
AC_GATE_STRINGS: Tuple[str, ...]     # only the kept string
_ac_doc_findings
  Validates:  none — internal, texts read by the caller
  Fails with: never raises; one finding per missing string
  Invariants: pure; the docs self-test has one mutant per string of both tuples
```

**Implementation Notes:**
- Remove the block **Affected cases**, the bullet **Case declarations changed** and the paragraph **Order of step 2.4**.
- The retargeted strings are read from `REPORT_LINES` with `_literal_tuple`.

**Done-when:** The lint exits 0.

---

## Step 2.5 — Call the script and act on the verdict

**Goal:** Turn the rest of step 2 into the call of `run` and the actions of spec 4.2, within the limit of SC-4.

**File(s):** `references/backlog-quality-gate.md`, `scripts/lint_plugin.py`

**Types/Signatures:**

```python
GS_REFERENCE_MAX_BYTES = 14497             # spec SC-4; read by check_gate_script_contract
```

**Implementation Notes:**
- Remove what is left of steps 2.1 to 2.4. Other files name these numbers, so the call names its four parts by them: 2.1 catch-up merge, 2.2 verifier integrity, 2.3 `pre_gate`, 2.4 build, lint and tests.
- Steps 1, 3 and 4 keep their text, except references to removed blocks.

**Text rules:**
- The `run` command of spec 3.2 from the plugin's folder, with `--out .agentic-backlog/gate/<item>-verdict.json`; which value goes to each option; it runs in the background (D-6) and `heartbeat_at` is refreshed while waiting.
- `--declared-key` gets the keys that the item declares, read as the merge queue reference says. If they cannot be read, the stage fails as `infra` without a run.
- `--command` is passed only for commands that the config leaves unset and that detection finds.
- When the loop trusts a verdict, and the action for every row of the table in spec 4.2. `facts` go to the item's report as well as to step 3.
- Conflict fix pass: its agent and instructions, the marker check, the commit and the failed resolution keep today's rules (`ref:18-21`), and `run` starts again after the commit. With `on_update` listed, the commit waits for it.
- Gate cause reason: from `decided_by`; `verifier` when it is empty; `nothing-ran` for that reason text; `conflict` for `merge_conflict`.
- Fix-pass handoff as today, with `decided_by` and `logs` as its source.

**Pinned by:** check 14 (the only full-suite run; the `lint:` segment of step 1); the gate-output contract (four handoff anchors); check 7 (the `Execution` default); the artifact-notes contract (steps 3 and 4); check 19 (the subset note of step 3).

**Done-when:** The lint exits 0; `wc -c` of the reference is at most 14497; one more byte than the limit in a self-test fixture is a finding.
