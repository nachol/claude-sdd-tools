# Phase 3 — Verify: green runs and the repository gate (Sequential)

This phase observes every Phase 1 test passing against the changed skills and records it in `specs/inline-delivery-roles/red-green.md` under `## Green`. It changes no skill, reference or eval file unless a run fails (see the notes); a failing run is fixed in the skill text, never by loosening a grader.

---

## Step 3.1 — Green evidence: lint, smoke cases 3/3, needs-write run, smoke gate

**Goal:** Prove SC-1…SC-6 and NFR-1/NFR-2 with the runs named below and persist the evidence.

**File(s):** `specs/inline-delivery-roles/red-green.md` (append `## Green`)

**Types/Signatures:**

Evidence layout appended to `red-green.md`:

```markdown
## Green

### Lint
<command> — <date> — exit <code> — `lint_plugin: 0 problem(s); plugin version 1.4.0`

### agentic-implement-reports-inline (SC-1, 3 runs)
| Run | execution-inline | Status line | Cost |
|-----|------------------|-------------|------|

### agentic-implement-reports-delegated (SC-2, 3 runs)
| Run | execution-delegated | implement-agent-launched | Cost |
|-----|---------------------|--------------------------|------|

### agentic-implement-inline-status (SC-3, 1 manual run, needs-write)
| Grader | Result | Quoted Result line |
|--------|--------|--------------------|

### Smoke gate (SC-5)
<command> — <date> — <passed>/<total> cases — total cost

### Criteria
| # | Red observed | Green observed | Evidence section |
|---|--------------|----------------|------------------|
| SC-1 | ... | ... | ... |
| SC-2 | ... | ... | ... |
| SC-3 | ... | ... | ... |
| SC-4 | ... | ... | ... |
| SC-5 | n/a | ... | ... |
| SC-6 | ... | ... | ... |
```

Defensive contract: n/a — evidence file; it exposes no symbol.

**Implementation Notes:**
- Run, in this order (stop at the first unexpected failure and handle it as below):
  1. `python3 -I scripts/lint_plugin.py` → exit 0.
  2. `claude plugin eval . --case agentic-implement-reports-inline --ablation none --runs 3 --trust-plugin --no-publish --scaffold` → `execution-inline` passes in 3/3.
  3. `claude plugin eval . --case agentic-implement-reports-delegated --ablation none --runs 3 --trust-plugin --no-publish --scaffold` → both graders pass in 3/3.
  4. `claude plugin eval . --case agentic-implement-inline-status --ablation none --runs 1 --trust-plugin --no-publish --scaffold --allow-tools Write Edit --keep-temp` → all three graders pass in one run.
  5. `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` → every smoke case passes (the two existing ones plus the two new ones; the needs-write case is not selected).
- **Cost check (NFR-1):** each new smoke case's per-run cost from the report is ≤ ~$0.30. If a case is above, record it and lower `max_turns` only if the runs show wasted turns after the Result block; otherwise report it.
- **A green run fails:**
  - `execution-inline` or `execution-delegated` fails → read the transcript (`--keep-temp`); strengthen the wording in `references/inline-roles.md` "Deciding the mode" or in the skill's Startup item 1 (for example an explicit "list your tools; search for Agent with ToolSearch if available" probe). Re-run the failing case with `--runs 3`. Never edit a grader pattern to accept other output.
  - `implement-agent-launched` fails → the skill decided `inline` (or `BLOCKED`) without attempting a launch while Agent was available: strengthen "When unsure, attempt delegation" wording; re-run.
  - `escalations-zero` or `deviations-none` fails → quote the escalation/deviation. If it cites the Agent tool or inline execution, strengthen the reference's Reporting section and the skill's status rules. If it is unrelated (for example tests not runnable without a shell), it is a fixture problem: apply the fixture fix described in Step 1.4, record it, and re-run once.
  - A grader fails although the final message visibly contains the expected line (for example the regex engine rejects `(?!\s*\|)`, or the model writes `"none"` in quotes) → the pattern is the defect: fix it to match the same content with the same strictness, record the old and new pattern in `red-green.md`, and re-run the case (and re-check that the red evidence still holds for the fixed pattern by reading the red transcript).
  - An existing smoke case fails → re-run that case once to rule out flakiness (none of its files changed in this item). Record both results and report a persistent failure as a known issue; do not change existing cases in this item.
- If the executing session cannot run `claude plugin eval` (no Bash or no CLI), record each run as "not run — <reason>", list SC-1…SC-3 and SC-5 as unproven in the Criteria table, and report them as known issues. Never write a result for a run that did not happen.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `red-green.md` `## Green` contains: lint exit 0; 3/3 passes for `agentic-implement-reports-inline`; 3/3 passes for both graders of `agentic-implement-reports-delegated`; one run of `agentic-implement-inline-status` with all three graders passing; the smoke gate with every case passing; the Criteria table filled for SC-1…SC-6 (or the "not run" entries described above).
- `git status --porcelain` shows changes only in: `scripts/lint_plugin.py`, `references/inline-roles.md`, `skills/agentic-implement/SKILL.md`, `skills/agentic-odd-deliver/SKILL.md`, `skills/agentic-backlog/SKILL.md`, `README.md`, `evals/agentic-implement-reports-inline/`, `evals/agentic-implement-reports-delegated/`, `evals/agentic-implement-inline-status/`, `specs/inline-delivery-roles/` (and the ignored `evals/results/`).
