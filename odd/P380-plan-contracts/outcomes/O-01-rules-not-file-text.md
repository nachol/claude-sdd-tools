# O-01 — Rules, not file text

**Map:** `../map.md`   **Depends on:** none   **Risk:** medium

## 1. Outcome

`plan-agent` and `outcome-agent` write contracts and checkable rules instead of the text of the files they ask for, and a helper they run on the plan or card they wrote rejects one that holds a whole file in a fence.

## 2. Acceptance Criteria

Helper: `scripts/agentic_plan_limits.py`. Lint contract: `check_plan_contracts_contract` in `scripts/lint_plugin.py`.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** a plan with signatures and short literals, and one with a whole file in a fence **When** the helper checks each **Then** it accepts the first (exit 0) and rejects the second (exit 3) | Test: helper `self-test` › `signatures-accepted`, `block-over-limit` |
| AC-2 | **Given** a step whose text a lint check pins **When** `plan-agent` is asked for the step **Then** the step names the rule and the check and does not quote the pinned text | Test: `evals/plan-agent-names-lint-pin/` › its graders |
| AC-3 | **Given** a step that creates a reference file **When** `plan-agent` is asked for it **Then** the step lists the rules of the file and holds no copy of it | Test: `evals/plan-agent-text-file-rules/` › its graders |
| AC-4 | **Given** the finished branch **When** it is compared with `origin/main` **Then** no `qga-*` case and no file those cases cover changed, so they pass as before | Demo (a run needs paid model calls): `git diff --exit-code "$(git merge-base origin/main HEAD)" -- 'evals/qga-*' agents/quality-gate-agent.md references/contract-sweep.md references/defensive-programming.md` exits 0 with no output. The three files are the union of `evals/qga-*/covers.txt` |
| AC-5 | **Given** a file copy in a four-backtick fence with triple-backtick fences inside, over the block limit only when measured as one block **When** the helper checks it **Then** exit 3 with one finding, at the outer fence's line | Test: helper `self-test` › `nested-fence-copy` |
| AC-6 | **Given** the helper cannot run **When** a writer agent finishes **Then** its text says to report the `not checked` line and leaves the status unchanged | Test: lint contract › its self-test fails when this rule is removed from either agent |
| AC-7 | **Given** a file still over a limit after one rewrite **When** a writer agent finishes **Then** its text says to stop, report the `still over` line and leave the status unchanged | Test: lint contract › its self-test fails when this rule is removed from either agent |

AC-6 and AC-7 are checked in the agent text because smoke cases have no Bash or Write.

**Red and green.** test-agent writes the eval cases, and the lint contract of section 5.3 in `scripts/lint_plugin.py`, before Step 1; implement-agent writes the helper with its self-test.

- AC-1, AC-5 to AC-7: red is the lint reporting the missing helper and the missing rules; green is `python3 -I scripts/lint_plugin.py` at exit 0. The lint reports a problem when any one pin is removed from an agent or a self-test case is removed from the helper.
- AC-2, AC-3: the delivery runs no paid eval; the model run is the gate's. Red is static: the labels of W-4 and W-5, which the graders require, are in neither agent before the change nor in the prompts. Green is static too: the labels are in both agents, and the graders accept a correct sample reply and reject one that quotes the text.

**The two eval cases** (test-agent). Both are tagged `smoke` with `runs: 1` and `allowed_tools: [Read, Glob, Grep]`, and have the pattern of `evals/agent-model-defaults/`: the fixture copies the real `agents/plan-agent.md` and `references/defensive-programming.md` into the workspace, and `covers.txt` lists those two files. The prompt has the model read the agent file, act as that agent and reply with one step only, not wrapped in a fence. It does not hint at the expected behaviour.

- `plan-agent-names-lint-pin`: the fixture has a small check script that pins a distinctive sentence of a guide, and a short spec that asks for the guide to satisfy it. Graders: the reply has a step for the guide; it has the W-4 label with the check function's name; it states the rule's subject; a distinctive fragment of the pinned sentence is absent.
- `plan-agent-text-file-rules`: a short spec asks for a new reference file, outside `agents/`, `skills/` and `references/`, and fixes its title and a few facts it must state. Graders: the reply has a step for the file with the W-5 label; each rule's subject appears (the handover time, the channel, acknowledging an alert), not its value, because W-3 cites a spec-fixed literal by its section; the title is not a heading line anywhere in the reply; no fence that opens with a language tag holds more than 20 lines.

## 3. Scope

**In:** the helper, the rules in both writer agents, the lint contract, the two eval cases, the `README.md` and `CLAUDE.md` updates.
**Out:** `skills/agentic-backlog/SKILL.md`, `agentic-backlog.yaml`, the plugin version, the delivery skills.
**Applies from the map:** 2.1, 2.3 (Fenced block, Step), 2.4, 2.5, R-1 to R-4, D-3.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Limit values | 80 lines per fenced block, 160 lines per step | Measured on the 110 files that match `specs/*/plan/*.md` and `odd/*/outcomes/*.md` without this card. The nearest blocks have 80 lines (accepted) and 82 (rejected); the nearest steps have 157 and 176. The blocks between 81 and 116 lines are mostly file or test-script text, with markdown file copies of 87 and 98 lines, so a higher limit would accept copies; two contract blocks (83 and 87) are also rejected and can be split per step | decided |
| J-2 | What a step measures | All its lines, not only the fenced ones | A copy split over several fences or written without one still counts | decided |
| J-3 | Step headings | A level 2 or 3 heading that starts with `Step` and a digit | A superset of the map Glossary's step definition: it adds the `### Step N.A.1` form of parallel plans and `## Step N` | decided |
| J-4 | Fixed labels | `Pinned by:` for pinned text and `Text rules:` for the rules of a text file | A reader finds them, and a grader can tell the new behaviour from the old | decided |

Measurement at baseline `9ffb789`: the limits reject 24 of those 110 files. None is changed or re-checked (map 2.4, R-2).

- **Block limit, 22 files.**
  - `specs/<slug>/plan/`: `artifact-notes` 01 and 03, `cheap-regates` 01, `decision-events` 01, `inline-delivery-roles` 01, `loop-state-in-pr` 01, `one-suite-per-unit` 01, `parallel-delivery` 00 (the cited copy, 117 lines), `structured-event-log` 01 and 02, `test-summary-gate` 01 and 02.
  - `odd/<slug>/outcomes/`: `P150-archive` O-01 and O-02, `P150-gate-output` O-02-fix-pass-handoff, `P150-rest` O-01-rest-mode-routing and O-02-endpoint-keys, `P160-context-diet` O-01 and O-02, `P160-hooks` O-02 and O-03, `P200-merge-queue` O-01.
- **Step limit, 12 files.** `affected-cases` 01 and `cheap-regates` 02 fail only this one. The other ten also fail the block limit: `artifact-notes` 01 and 03, `cheap-regates` 01, `decision-events` 01, `one-suite-per-unit` 01, `parallel-delivery` 00, `structured-event-log` 01 and 02, `test-summary-gate` 01 and 02.

## 5. Contract

### 5.1 Helper

```text
python3 -I -B agentic_plan_limits.py check <file>...
python3 -I -B agentic_plan_limits.py self-test

MAX_BLOCK_LINES = 80
MAX_STEP_LINES = 160

check, stdout, in file and line order:
  <file>:<line>: fenced block has <n> lines (limit 80)
  <file>:<line>: step has <n> lines (limit 160)
self-test, stdout:
  <case>: ok | <case>: FAILED <detail>
  cases: <n>, failed: <k>          (last line)

exit: 0 within the limits, or every case passed
      1 a self-test case failed
      2 usage error (stderr)
      3 at least one finding
      4 a file cannot be read: "io error: <file>: <reason>" on stderr
```

- With several files, `check` goes through all of them: an unreadable file does not stop the others, their findings still print, and exit 4 wins over exit 3.
- `<line>` is the line of the opening fence or of the step heading. A count equal to the limit is within it.
- A block's count leaves out its two fence lines. A fence may be indented; an opening fence may follow list markers, and a backtick fence whose info string holds a backtick opens nothing; a closing fence has nothing after it but whitespace; a block that is never closed runs to the end of the file.
- A step's count includes its heading, and it ends before the next heading of the same or a higher level, or at the end of the file. Headings inside a fenced block do not count as headings.

### 5.2 Rules both writer agents state

| Rule | What the agent text must say |
|------|------------------------------|
| W-1 | A step declares what must be true: names, signatures without bodies, values, formats, messages, rules and Done-when. It does not contain the text of the file |
| W-2 | A short literal is quoted when it is itself the contract: an error message, a config key, a command, a line that a parser reads |
| W-3 | A literal that the governing spec or map already fixes is cited by its section, not repeated |
| W-4 | For pinned text, the step has a line `Pinned by:` with the check and the rule it pins, and does not quote the text. The line names the rule by its subject in a few words, and what the rule says is written nowhere in the step |
| W-5 | A step for a text file lists under `Text rules:` the rules the text must contain, each checkable by reading |
| W-6 | Shipped text is never pasted into a plan or card; a correction changes the stated rule, name or value |
| W-7 | After writing plan or card files, run `check` on them, named through `${CLAUDE_PLUGIN_ROOT}`; a reply-only run skips it |
| W-8 | On exit 3, rewrite the reported parts as rules once and check again. In a change request, rewrite only parts that the request touches |
| W-9 | Still over: report `Plan limits: still over (<findings>)`. Any exit other than 0 or 3, or a command that does not start: report `Plan limits: not checked (<reason>)`. Neither changes the status nor is a deviation, a pending decision or a blocker |

### 5.3 Lint contract

`check_plan_contracts_contract(root: Path) -> None` in `scripts/lint_plugin.py`, called from `main()`.

- It runs the helper's `self-test` from a temporary directory and requires every case of Step 1 by name.
- It requires that the helper imports only a pinned list of standard-library modules and parses as Python 3.8.
- It pins one short phrase per rule W-1 to W-9 in each agent, the `check` command and both report lines. The phrases are written only in the lint.
- Its own self-test, run on every lint, removes each pin in turn and requires a finding.
- The check has no number in its name, its messages or the documentation.

### Defensive contract

```text
agentic_plan_limits.py check
  Validates:  at least one file argument; each file is readable UTF-8
  Fails with: no file or an unknown command -> exit 2; an unreadable or non-UTF-8 file -> exit 4;
              a limit exceeded -> exit 3
  Invariants: read-only

agentic_plan_limits.py self-test
  Validates:  no further argument
  Fails with: an extra argument -> exit 2; a failed case -> exit 1
  Invariants: writes only in its own temporary directory

check_plan_contracts_contract(root)
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; each violation -> one report line that starts "plan-contracts contract: "
  Invariants: changes no file; reads no plan or card
```

## 6. Steps

### Step 1 — Limit helper

**Goal:** A script measures fenced blocks and steps and rejects a file over a limit.

**File(s):** `scripts/agentic_plan_limits.py`

**Types/Signatures:** section 5.1.

**Implementation Notes:**
- Self-test cases: `signatures-accepted`, `block-at-limit`, `block-over-limit`, `nested-fence-copy`, `unclosed-fence`, `step-at-limit`, `step-over-limit`, `heading-in-fence`, `list-item-fence`, `inline-backticks`, `several-files`, `unreadable-file`, `usage-error`, `failed-case`.
- Each case checks the exit code and the findings.

**Done-when:** `self-test` exits 0 from a temporary directory; `check` reports the 117-line block at line 305 of `specs/parallel-delivery/plan/00-overview.md`; `check` on this card exits 0.

### Step 2 — Rules in the writer agents

**Goal:** Both agents state W-1 to W-9.

**File(s):** `agents/plan-agent.md`, `agents/outcome-agent.md`

**Types/Signatures:** none; the rules are in section 5.2.

**Pinned by:** `check_plan_contracts_contract` — one phrase per rule W-1 to W-9; read the phrases in the lint.

**Implementation Notes:**
- Each agent states each rule once. Existing sentences that ask for code (the guidelines for Types/Signatures, "Contracts in code") stay and must not contradict W-1.
- `plan-agent` still plans no documentation steps; W-5 is for text files that the spec itself asks for.
- `outcome-agent` puts a W-9 line right before its Result block, whose fields do not change. `plan-agent` puts it in its final message.

**Done-when:** each rule is found once in each agent, and the lint reports no problem in either file.

### Documentation (docs-agent)

- `CLAUDE.md`: the lint paragraph describes the new contract: what it runs, what it pins, and that it reads no existing plan or card.
- `README.md`: the `plan-agent` and `outcome-agent` sections say that a step holds rules, not file text, and give both limits and what happens over them; the lint bullet names the contract; the plugin tree lists the helper.

## 7. Delivery Record

**Delivered:** 2026-12-30   **Baseline:** `9ffb789`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | helper `self-test` › `signatures-accepted`, `block-over-limit` | lint: helper does not exist | passed |
| AC-2 | `evals/plan-agent-names-lint-pin/` | static: `Pinned by:` absent | model runs: 0/3, then 2/3 after the first fix, then 5/5 at 1.00 |
| AC-3 | `evals/plan-agent-text-file-rules/` | static: `Text rules:` absent | model runs: 0/3 with value graders, then 3/3 at 1.00 with subject graders |
| AC-4 | `git diff --exit-code` demo | not applicable: unchanged | exit 0, no output |
| AC-5 | helper `self-test` › `nested-fence-copy` | lint: helper does not exist | passed |
| AC-6 | lint › `check_plan_contracts_contract` | lint: rules absent from both agents | 0 problems |
| AC-7 | lint › `check_plan_contracts_contract` | lint: rules absent from both agents | 0 problems |

**Files changed:** `scripts/agentic_plan_limits.py` (helper), `agents/plan-agent.md` and `agents/outcome-agent.md` (rules), `scripts/lint_plugin.py` (lint contract), `evals/plan-agent-names-lint-pin/` and `evals/plan-agent-text-file-rules/` (cases), `README.md`, `CLAUDE.md`, this card and the map.
**Tests:** 2 eval cases added — command: `python3 -I -B scripts/agentic_plan_limits.py self-test` — result: 14 passed, 0 failed; the 2 eval cases run at the gate — lint: `python3 -I scripts/lint_plugin.py` exit 0
**Review findings:** 2 found, 2 fixed, 0 open — list-item fences missed; inline backticks read as a fence
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:** after approval, section 5.1 gained two fence rules (list-item opener, backtick info string) and the Step 1 case list three names, from the review and green stages.
**Learnings:** the block limit rejects a fifth of the existing plans and cards, so writers may often need the one rewrite; how often is not measured.
