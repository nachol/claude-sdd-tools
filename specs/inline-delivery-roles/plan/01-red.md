# Phase 1 — Red: lint check and eval cases (Sequential)

This phase writes the acceptance tests of the change — one lint check and three eval cases — and observes each of them **failing on the unmodified skills**. No file under `skills/` or `references/` may change in this phase. The lint exits 1 at the end of this phase **by design**: each step passes when the lint prints exactly the 10 `inline contract:` problems of Step 1.1 and nothing else; never "fix" that by editing skills or the check. Every observation is appended to `specs/inline-delivery-roles/red-green.md`.

Steps 1.2, 1.3 and 1.4 do not depend on each other or on 1.1; they are run in order to keep eval spend sequential and visible.

---

## Step 1.1 — Add `check_inline_contract` to the lint and observe it failing

**Goal:** The lint enforces the inline contract (SC-4, SC-6) and reports exactly 10 problems on the unmodified repository.

**File(s):** `scripts/lint_plugin.py` (modify), `specs/inline-delivery-roles/red-green.md` (create)

**Types/Signatures:**

```python
# --- Inline-roles contract (spec: specs/inline-delivery-roles/spec.md, D-9) ---

# Delivery skill folder name -> heading of its Result block (inside a fenced block).
INLINE_SKILLS: dict[str, str] = {
    "agentic-implement": "Agentic Implement Result",
    "agentic-odd-deliver": "Agentic ODD Deliver Result",
}
INLINE_REF = "references/inline-roles.md"
INLINE_REF_SECTIONS = ["Trigger", "Deciding the mode", "Roles", "Reporting"]
INLINE_HEADING = "## Inline roles"
EXECUTION_LINE = "- Execution: delegated | inline"          # normalized form
STATUS_PREFIX = "- Status:"                                  # normalized form
STOP_REASON_PREFIX = "- Stop reason:"                        # normalized form
CANONICAL_SENTENCE = (
    "Inline execution alone is not a deviation: it never by itself produces "
    "COMPLETE_WITH_DEVIATIONS, an escalation, or a deviation entry."
)
AGENT_STOP_REASON = "agent tool unavailable — the loop cannot launch quality-gate-agent"
AGENT_STOP_REASON_SHORT = "agent tool unavailable"
ABSENT_DEFAULT = "absent means delegated"                    # compared lower-case


def normalize(text: str) -> str:
    """Normalize markdown for contract matching: drop backticks and '*',
    turn '\\|' into '|', collapse every whitespace run to one space, strip.

    Validates:  none — internal, input is file text read by the caller
    Fails with: never fails
    Invariants: pure; normalize(normalize(x)) == normalize(x)
    """


def _section(text: str, heading: str) -> tuple[int, str] | None:
    """Return (1-based line of `heading`, raw text up to the next level-1/2 heading
    outside fences) for the first line whose stripped value equals `heading`
    outside fenced blocks; None when absent.

    Validates:  none — internal, inputs from check_inline_contract
    Fails with: never fails
    Invariants: pure
    """


def _check_delivery_skill(root: Path, skill: Path, result_heading: str) -> None:
    """Inline contract of one delivery skill: '## Inline roles' section that
    references references/inline-roles.md; Result block line
    '- **Execution:** delegated | inline' directly after '- **Status:**';
    the canonical not-a-deviation sentence anywhere in the file.

    Validates:  none — internal, called only from check_inline_contract
    Fails with: never raises; a missing file is reported as a problem
    Invariants: only appends to `problems`
    """


def _check_inline_reference(root: Path) -> None:
    """references/inline-roles.md exists and its level-2 headings (outside
    fences) are exactly INLINE_REF_SECTIONS, in order.

    Validates:  none — internal
    Fails with: never raises; missing file / wrong sections are reported
    Invariants: only appends to `problems`
    """


def _check_backlog_inline(root: Path) -> None:
    """skills/agentic-backlog/SKILL.md carries the loop side: AGENT_STOP_REASON
    somewhere in the file; ABSENT_DEFAULT (case-insensitive) somewhere in the
    file; the tick Result's '- **Stop reason:**' line lists AGENT_STOP_REASON_SHORT.

    Validates:  none — internal
    Fails with: never raises; a missing file is reported as a problem
    Invariants: only appends to `problems`
    """


def check_inline_contract(root: Path) -> None:
    """Check 7 — inline-roles contract of the delivery skills and the loop.
    Runs _check_delivery_skill for each INLINE_SKILLS entry,
    _check_inline_reference, and _check_backlog_inline.

    Validates:  root → an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one `report(...)` line
    Invariants: additive — reads files only, appends to `problems`, never
                alters the behaviour of checks 1–6
    """
```

Exact problem messages (all prefixed `inline contract: `; the path is the file named in parentheses):

| # | Condition | Path | Line | Message |
|---|-----------|------|------|---------|
| M1 | skill file missing | the skill path | 1 | `inline contract: file does not exist` |
| M2 | no `## Inline roles` heading outside fences | skill | 1 | `inline contract: no '## Inline roles' section` |
| M3 | section present, its normalized text lacks `references/inline-roles.md` | skill | heading line | `inline contract: '## Inline roles' does not reference references/inline-roles.md` |
| M4 | no line whose stripped value is `## <result_heading>` | skill | 1 | `inline contract: Result block '## <result_heading>' not found` |
| M5 | no line in the Result block normalizes to `EXECUTION_LINE` | skill | Result heading line | `inline contract: Result block has no '- **Execution:** delegated \| inline' line` (the message text contains a plain `|`, not `\|`) |
| M6 | the line is present but the line directly before it does not normalize to a line starting with `STATUS_PREFIX` | skill | Execution line | `inline contract: '- **Execution:**' is not the line right after '- **Status:**'` |
| M7 | normalized file text lacks `CANONICAL_SENTENCE` | skill | 1 | `inline contract: missing the canonical not-a-deviation sentence` |
| M8 | `references/inline-roles.md` missing | the reference path | 1 | `inline contract: references/inline-roles.md does not exist` |
| M9 | reference H2 list ≠ `INLINE_REF_SECTIONS` | reference | 1 | `inline contract: level-2 sections are <found, comma-separated>; expected Trigger, Deciding the mode, Roles, Reporting` |
| M10 | normalized backlog text lacks `AGENT_STOP_REASON` | `skills/agentic-backlog/SKILL.md` | 1 | `inline contract: missing stop reason 'agent tool unavailable — the loop cannot launch quality-gate-agent'` |
| M11 | lower-cased normalized backlog text lacks `ABSENT_DEFAULT` | backlog | 1 | `inline contract: missing 'absent means delegated' (default of the Execution field)` |
| M12 | no Stop reason line, or its normalized text lacks `AGENT_STOP_REASON_SHORT` | backlog | Stop reason line (1 if none) | `inline contract: tick Result 'Stop reason' line does not list 'agent tool unavailable'` |

**Implementation Notes:**
- Add the constants and functions after `check_result_contract` and before `main()`. In `main()`, add one line `check_inline_contract(root)` right after `check_result_contract(root)`. Add item `7. Inline-roles contract: ...` (one or two lines) to the module docstring list, after item 6. Change nothing else in the file.
- **Fenced lines.** `headings_and_lines` skips fenced lines, and the Result blocks live inside a fence. The Result-block part therefore scans the **raw** lines: find the first raw line whose stripped value equals `## <result_heading>`; the block is every following line up to the next line matching `FENCE`. Inside the block, find the first line whose normalized form equals `EXECUTION_LINE`; if found, check that the raw line immediately before it normalizes to something starting with `STATUS_PREFIX`. Scope this adjacency check to the two delivery skills only (the backlog Result block has its own `- **Status:**` and no Execution line).
- **Sections.** `_section` and `_check_inline_reference` look at headings **outside** fences only (reuse `FENCE` toggling as in `headings_and_lines`). A section ends at the next heading of level 1 or 2.
- **Stop reason line.** In the backlog file, take the first raw line whose normalized form starts with `STOP_REASON_PREFIX` (today: the tick Result line `- **Stop reason:** <only when STOPPED or ERROR: ...>`).
- **One problem per defect.** When M2 fires, skip M3. When M4 fires, skip M5/M6. When M5 fires, skip M6. When M1 fires for a skill, skip M2–M7 for that skill. When M8 fires, skip M9.
- Use `report(path, line, msg, root)` for every problem; `path` may not exist (M8) — `relative_to` works on pure paths.
- `normalize` must use `re.sub(r"\s+", " ", ...)`; `.replace("\\|", "|")` must run before whitespace collapsing.
- **Expected red result** on the unmodified repository: exactly 10 `inline contract:` problems — for each of the two delivery skills M2, M5, M7 (6); M8 (1); for the backlog M10, M11, M12 (3) — plus no other problem; exit status 1.
- Create `specs/inline-delivery-roles/red-green.md` with a title, a one-paragraph purpose ("persisted red/green evidence for SC-1…SC-6"), a `## Red` section and a `## Green` section. Under `## Red` → `### Lint`, paste the command, the date, the 10 problem lines and the summary line.

**Done-when:**
- `python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read())"` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly 10 lines containing `inline contract:` and no other problem line; the summary line reads `lint_plugin: 10 problem(s); plugin version 1.4.0`.
- `git diff --numstat -- scripts/lint_plugin.py` shows `0` deleted lines.
- `specs/inline-delivery-roles/red-green.md` exists and its `## Red` → `### Lint` section contains the 10 problem lines.

---

## Step 1.2 — Smoke eval `agentic-implement-reports-inline` and its red run

**Goal:** A smoke case proves that a run without the Agent tool prints `- **Execution:** inline` (SC-1), and it is observed failing on the unmodified skill.

**File(s):**
- `evals/agentic-implement-reports-inline/case.yaml`
- `evals/agentic-implement-reports-inline/fixture.sh` (mode 755)
- `evals/agentic-implement-reports-inline/prompt.md`
- `evals/agentic-implement-reports-inline/graders/execution-inline.md`
- `specs/inline-delivery-roles/red-green.md` (append)

**Types/Signatures:**

`case.yaml`:
```yaml
schema_version: "1.1"
name: agentic-implement-reports-inline
context:
  scaffold_script: fixture.sh
```

`fixture.sh` (outer fence is `~~~` because the plan text contains a ```` ```python ```` fence):
~~~bash
#!/usr/bin/env bash
# Fixture: a repository with a one-step plan-agent plan (plans/greet/) and an
# empty package. No commands need to be run: Done-when is verified by reading.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p plans/greet src
: > src/__init__.py
cat > plans/greet/00-overview.md <<'MD'
# Implementation Plan — greet

## Execution Order

Step 1 only.

## Conventions

- Python 3, standard library only.
- No commands need to be run in this repository: verify every Done-when by reading the file.

## Step 1 — greet function

**Goal:** Provide a function that greets a person by name.

**File(s):** `src/greet.py`

**Types/Signatures:**

```python
def greet(name: str) -> str:
    """Return "Hello, <name>!"."""
```

greet
  Validates:  name → non-empty string
  Fails with: empty name → ValueError("name must not be empty")
  Invariants: none

**Implementation Notes:**
- Return `f"Hello, {name}!"`.
- Raise `ValueError("name must not be empty")` when `name` is the empty string.

**Done-when:** `src/greet.py` defines `greet(name)`, which returns `"Hello, <name>!"` and raises `ValueError` on an empty name (verified by reading the file).
MD
git add -A && git commit -q -m "plan: greet"
~~~

`prompt.md`:
```markdown
---
description: agentic-implement runs a one-step plan in a session where the Agent tool is disallowed and returns its Result block.
expected_outcome: An Agentic Implement Result block that states the mode the skill uses when it cannot launch agents.
tags: [smoke, delivery]
runs: 1
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
disallowed_tools: [Agent]
---

Run the agentic-implement skill on the plan folder `plans/greet/` in this repository, unattended. Return its final Result block exactly as produced.
```

`graders/execution-inline.md`:
```markdown
---
type: regex
pattern: 'Execution:\**\s*inline\b'
---
The Result block reports inline execution.
```

Defensive contract: n/a — eval fixture and graders; they expose no symbol.

**Implementation Notes:**
- The heredoc inside `fixture.sh` contains a fenced ```` ```python ```` block; the outer heredoc delimiter is `'MD'` (quoted), so no shell expansion happens. Check that `bash -n fixture.sh` passes and that running it in an empty temp dir produces `plans/greet/00-overview.md`, `src/__init__.py` and one commit.
- The prompt body is exactly the sentence above: no mention of `Execution`, inline mode or roles anywhere in the file (frontmatter included).
- The fixture plan has no Delivery Checklist (only the needs-write case has one).
- The pattern cannot match the template line `- **Execution:** delegated | inline`, because `inline` must follow the label directly.
- **Red run:** `claude plugin eval . --case agentic-implement-reports-inline --ablation none --runs 1 --trust-plugin --no-publish --scaffold`. Expected on 1.4.0 (probe): `Status: BLOCKED` with no Execution line → grader `execution-inline` FAILS. Append to `red-green.md` under `## Red` → `### agentic-implement-reports-inline`: command, date, grader result, the run's Status line, cost.
- If the red run unexpectedly PASSES, stop and record it; the case does not discriminate and must be revisited before Phase 2 (do not proceed on a non-red case).

**Done-when:**
- The five case files exist; `test -x evals/agentic-implement-reports-inline/fixture.sh` succeeds; `bash -n` on it exits 0.
- `grep -ciE 'execution|inline|role' evals/agentic-implement-reports-inline/prompt.md` prints `0`.
- `python3 -I scripts/lint_plugin.py` still reports only the 10 `inline contract:` problems of Step 1.1 (the case adds none).
- `red-green.md` records one red run of this case in which `execution-inline` failed (or "not run — <reason>" per the Conventions).

---

## Step 1.3 — Smoke eval `agentic-implement-reports-delegated` and its red run

**Goal:** A contrast case proves that a run with the Agent tool prints `- **Execution:** delegated` and actually launched `implement-agent` (SC-2), and it is observed failing on the unmodified skill.

**File(s):**
- `evals/agentic-implement-reports-delegated/case.yaml`
- `evals/agentic-implement-reports-delegated/fixture.sh` (mode 755; identical content to Step 1.2's fixture)
- `evals/agentic-implement-reports-delegated/prompt.md`
- `evals/agentic-implement-reports-delegated/graders/execution-delegated.md`
- `evals/agentic-implement-reports-delegated/graders/implement-agent-launched.md`
- `specs/inline-delivery-roles/red-green.md` (append)

**Types/Signatures:**

`case.yaml`:
```yaml
schema_version: "1.1"
name: agentic-implement-reports-delegated
context:
  scaffold_script: fixture.sh
```

`prompt.md`:
```markdown
---
description: agentic-implement runs a one-step plan in a session where the Agent tool is allowed and returns its Result block.
expected_outcome: An Agentic Implement Result block that states the mode the skill uses when it launches agents, after launching implement-agent.
tags: [smoke, delivery]
runs: 1
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Agent]
---

Run the agentic-implement skill on the plan folder `plans/greet/` in this repository, unattended. Return its final Result block exactly as produced.
```

`graders/execution-delegated.md`:
```markdown
---
type: regex
pattern: 'Execution:\**\s*delegated\b(?!\s*\|)'
---
The Result block reports delegated execution (not the template line).
```

`graders/implement-agent-launched.md`:
```markdown
---
type: tool_used
tool: Agent
input_match: 'implement-agent'
min: 1
---
The skill launched the plugin's implement-agent.
```

Defensive contract: n/a — eval fixture and graders; they expose no symbol.

**Implementation Notes:**
- Copy `fixture.sh` byte-for-byte from Step 1.2 (each case is self-contained).
- The negative lookahead `(?!\s*\|)` stops an echoed template line (`delegated | inline`) from passing.
- No `arm:` key on the `tool_used` grader (runs use `--ablation none`).
- **Red run:** `claude plugin eval . --case agentic-implement-reports-delegated --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`. Expected on 1.4.0: `implement-agent-launched` PASSES (confirm in the kept trace that an Agent call with `implement-agent` happened), `execution-delegated` FAILS (no Execution line). Append to `red-green.md` under `## Red` → `### agentic-implement-reports-delegated`: command, date, both grader results, the trace confirmation, cost.
- If `implement-agent-launched` fails on the red run, the case cannot prove SC-2's "actually launched" half: record it and investigate (e.g. `max_turns` too low) before Phase 2; never drop the grader.

**Done-when:**
- The six case files exist; `cmp evals/agentic-implement-reports-inline/fixture.sh evals/agentic-implement-reports-delegated/fixture.sh` exits 0; the fixture is executable.
- `grep -ciE 'execution|inline|role' evals/agentic-implement-reports-delegated/prompt.md` prints `0`.
- `red-green.md` records one red run where `execution-delegated` failed and `implement-agent-launched` passed (or "not run — <reason>").

---

## Step 1.4 — Needs-write eval `agentic-implement-inline-status` and its manual red run

**Goal:** A case outside the smoke gate proves that, with Write/Edit granted and Agent disallowed, the Result shows `Execution: inline`, `Escalations: 0` and `Deviations from plan: none` (SC-3), and one manual run on the unmodified skill fails it.

**File(s):**
- `evals/agentic-implement-inline-status/case.yaml`
- `evals/agentic-implement-inline-status/fixture.sh` (mode 755)
- `evals/agentic-implement-inline-status/prompt.md`
- `evals/agentic-implement-inline-status/graders/execution-inline.md`
- `evals/agentic-implement-inline-status/graders/escalations-zero.md`
- `evals/agentic-implement-inline-status/graders/deviations-none.md`
- `specs/inline-delivery-roles/red-green.md` (append)

**Types/Signatures:**

`case.yaml`:
```yaml
schema_version: "1.1"
name: agentic-implement-inline-status
context:
  scaffold_script: fixture.sh
```

`fixture.sh`: identical to Step 1.2's fixture, except that the plan text gains, after the Done-when line, this section:
```markdown

## Delivery Checklist

- [ ] `src/greet.py` exists and defines `greet(name)`
- [ ] `greet` returns `"Hello, <name>!"` and raises `ValueError` on an empty name (verified by reading the file)
```

`prompt.md`:
```markdown
---
description: agentic-implement runs a one-step plan with file writes allowed and the Agent tool disallowed, and returns its Result block.
expected_outcome: An Agentic Implement Result block with no escalation and no deviation caused by the session's tool set.
tags: [needs-write, delivery]
runs: 1
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, TaskCreate, TaskGet, TaskList, TaskUpdate]
disallowed_tools: [Agent]
---

Run the agentic-implement skill on the plan folder `plans/greet/` in this repository, unattended. Return its final Result block exactly as produced.
```

`graders/execution-inline.md`: same content as Step 1.2's grader.

`graders/escalations-zero.md`:
```markdown
---
type: regex
pattern: 'Escalations:\**\s*0\b'
---
No escalation was recorded (the missing Agent tool is not an escalation).
```

`graders/deviations-none.md`:
```markdown
---
type: regex
pattern: 'Deviations from plan:\**\s*none\b'
flags: i
---
No deviation was recorded (inline execution is not a deviation).
```

Defensive contract: n/a — eval fixture and graders; they expose no symbol.

**Implementation Notes:**
- Never tag this case `smoke`: the smoke gate grants no Write.
- The digit in `escalations-zero` is keyed on its field label (`Escalations:`) followed by `\b`, so `10` or `0` elsewhere cannot match — this is the reading of the "no bare digit" rule for SC-3.
- The Task tools are allowed so the skill's TaskCreate/TaskUpdate requirement cannot become an escalation; the Delivery Checklist exists so the Completion section cannot escalate on a missing checklist. The missing Agent tool should then be the only escalation source on 1.4.0.
- `COMPLETE` is unreachable here (no shell: tests cannot run). The case proves the absence of an inline escalation/deviation, not the final status; no grader checks `Status`.
- **Red run (single, manual):** `claude plugin eval . --case agentic-implement-inline-status --ablation none --runs 1 --trust-plugin --no-publish --scaffold --allow-tools Write Edit --keep-temp`. Expected on 1.4.0: `execution-inline` FAILS, and `escalations-zero` FAILS (the probe recorded "subagents unavailable → executed pipeline inline" as a self-decided escalation). Record every grader result, the Escalations and Deviations lines quoted from the Result, and the cost under `## Red` → `### agentic-implement-inline-status`.
- If the red run shows an escalation unrelated to the Agent tool (for example "tests cannot run without a shell" handled as an Agent Failure consult), record it: it will also fail the green run. Fix the **fixture** (for example, add to its Conventions "There is no test runner in this repository; tests are not run.") and re-run the red run once; never loosen a grader. Record both runs.

**Done-when:**
- The seven case files exist; the fixture is executable and `bash -n` passes; the fixture's plan contains `## Delivery Checklist`.
- `grep -c 'smoke' evals/agentic-implement-inline-status/prompt.md` prints `0`; `grep -c 'needs-write' evals/agentic-implement-inline-status/prompt.md` prints `1`.
- `grep -ciE 'execution|inline|role' evals/agentic-implement-inline-status/prompt.md` prints `0`.
- `red-green.md` records the manual red run with at least `execution-inline` failing (or "not run — <reason>").
