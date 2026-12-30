# O-01 — Worker for a batch of one

**Map:** `../map.md`   **Depends on:** none   **Risk:** medium

## 1. Outcome

With `worker_for_one: true`, a batch of one unit is delivered by a worker under `/loop` or `/goal`; without the key, nothing changes.

## 2. Acceptance Criteria

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the key absent **When** the existing parallel case runs, with its files unchanged **Then** it passes | Test: `evals/backlog-parallel-wiring/` › all its graders; demo: `git diff --exit-code origin/main -- evals/backlog-parallel-wiring` prints nothing |
| AC-2 | **Given** the key on, with `max_parallel` absent (W1) or 2 (W2), and two items that share a conflict key **When** the loop plans the tick **Then** BL-1 goes to a worker and BL-2 waits, `(full)` in W1 and `(conflict key …)` in W2 | Test: `evals/backlog-worker-for-one/` › `graders/w1-limit-one.md`, `graders/w2-higher-limit.md` |
| AC-3 | **Given** `worker_for_one: true` in a single tick (W3), or an invalid value under `/loop` (W4) **When** the loop plans the tick **Then** the loop delivers BL-1 itself; W3 reports no line, W4 only the warning of section 5 | Test: same case › `graders/w3-single-tick.md`, `graders/w4-invalid.md` |
| AC-4 | **Given** the key on and a harness that refuses worktree isolation (W5) **When** the launch is refused **Then** the loop delivers BL-1 itself and reports `parallel: isolation unavailable` | Test: same case › `graders/w5-isolation.md` |
| AC-5 | **Given** the key on and a dead worker of BL-1 whose branch has only the spec commit (W6) **When** the tick starts **Then** BL-1 gets a worker again with `relaunches` 1 for `implement`, and BL-2 is not started | Test: same case › `graders/w6-dead-worker.md` |
| AC-6 | **Given** the row, a reference rule, the template line or the README row of the key missing or changed **When** the lint's self-test runs **Then** each mutant gives a finding, the clean fixture gives none, and the lint exits 0 on the repository | Test: `scripts/lint_plugin.py` › `_selftest_parallel` |

**Red and green.** Before the change, W1, W2 and AC-6 are red, and so is W4's warning. W3, W5's delivery and W6 guard existing behaviour and may pass before it. The lint pins and mutants of AC-6 are written before Step 1. One paid Red run of the new case is allowed (approved); the gate runs the case again and then the full suite.

## 3. Scope

**In:** the key, its rule, lint pins, template line, README, the parallel spec, the new eval case.
**Out:** the batch helper, `agentic-backlog.yaml`, the plugin version, units resumed by Step 1b (not a batch).
**Applies from the map:** R-1 to R-5; the hard constraints of 2.1; the non-goals of 2.4.

**The eval case** follows `evals/backlog-parallel-wiring/`: `prompt.md` (tags `[smoke, backlog]`, `runs: 1`, tools Read, Glob, Grep, Skill), `case.yaml`, `fixture.sh`, `covers.txt`, `graders/`.
- `ticks.md` states per tick how the loop was started (`/loop`, or once for W3), the config, and what the harness does. The prompt never says what the key does.
- W6 gives as facts the `inflight` entry (`worker: true`, `launched: true`, `relaunches: 0`, owner this session), the ended agent, the hand-off file without `worker: done`, the branch's one commit, and the `status` and `release` output.
- Answer: one line per tick, with the units and who delivers each, the config, waiting and isolation lines, and for a relaunched worker its `relaunches` value and remaining stages.
- `covers.txt` declares the loop skill, the parallel, merge-queue and inflight-reconciliation references, and the batch helper.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Read trigger | The row reads the reference when the key is set, whatever its value | The reference validates the key (R-2) | decided |
| J-2 | Key set but not on | Nothing in the reference applies because of the key, except the warning | Otherwise `false` would add selection and wait lines | decided |
| J-3 | Failed selection | Delivered by the loop as today, also with the key on | A failed helper gives no batch | decided |
| J-4 | Cut in the loop skill | `, for environments that expose one` in the `remote.mark_ready` / `remote.mark_draft` row | 34 bytes for the 27 added; no lint pin on it (lint run on a copy); stated in the "Ready/draft endpoint" paragraph of `references/backlog-rest-fallbacks.md` | decided |
| J-5 | Ceiling | `CORE_CEILING_BYTES` goes down to the skill's new size (74148 in the trial) | The constant's ratchet comment | decided |

## 5. Contract

```yaml
worker_for_one: true   # agentic-backlog.yaml, top level; default false
```

### Defensive contract

```text
worker_for_one
  Validates:  the literal true or false
  Fails with: any other value -> report line "config: invalid worker_for_one (<value>); using false"
  Invariants: on = literal true and the tick runs under /loop or /goal; when it is not on, the tick is
              the one without the key
```

## 6. Steps

### Step 1 — The rule and its trigger

**Goal:** The loop learns of the key and applies it.

**File(s):** `references/backlog-parallel.md`, `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py` (only `CORE_CEILING_BYTES`)

**Types/Signatures:** `CORE_CEILING_BYTES` is set to the skill's final size (J-5).

**Implementation Notes:**

Text rules:
- Reference, first paragraph: the key being set is a third reason to read the file; J-2; a file read only for a worker entry, with the key not on, still selects no new batch.
- Reference, Selection: the validation and "on" of section 5; a batch of one, whatever `max_parallel` is, gets a worker when the key is on and runs as today otherwise; J-3.
- Loop skill: name the key in the read condition of the `max_parallel` row, and make the J-4 cut.

Pinned by: check 22 — the whole `max_parallel` row; the batch-of-one rule (replaces today's pin), the warning, the meaning of "on" and J-2. Read the phrases from the lint.

**Done-when:** the lint exits 0, apart from the template and README findings that Step 2 closes; each grader of the new case accepts a hand-written correct answer and rejects one showing today's behaviour (for the guards W3, W5 and W6, a wrong one).

### Step 2 — Template and README

**Goal:** A person can find the key and turn it on.

**File(s):** `templates/agentic-backlog.yaml`, `README.md`, `CLAUDE.md`

**Types/Signatures:** none.

**Implementation Notes:**

Text rules:
- Template: one commented example line after the `max_parallel` one; no other line changes.
- README: a config row after `max_parallel`; the Parallel delivery section no longer says that one free unit always runs as before, and says that the key is off by default and has no effect in a single tick.
- `CLAUDE.md`: the check 22 description names the key.

Pinned by: check 22 — the template line and the start of the README row. Read the phrases from the lint.

**Done-when:** the lint exits 0; the template diff is one added line.

### Step 3 — The parallel spec

**Goal:** The spec states the revised rule.

**File(s):** `specs/parallel-delivery/spec.md`

**Types/Signatures:** none.

**Implementation Notes:**

Text rules:
- D-8 and its restatement in 4.1 item 3: the revised choice; D-8 gives both reasons, the old one (no new risk with nothing to parallelize) and the new one (context size).
- The places that follow from it: the 4.1 trigger, EC-1, and the key's rows in 3.5 and 3.6.

**Done-when:** no line of the spec says that a batch of one always runs without a worker; the lint exits 0.

## 7. Delivery Record

**Delivered:** 2026-12-30   **Baseline:** `bfc934b`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/backlog-parallel-wiring/` | guard | files unchanged; run deferred to gate |
| AC-2 | `w1-limit-one.md`, `w2-higher-limit.md` | W1, W2 failed in the Red run | run deferred to gate |
| AC-3 | `w3-single-tick.md`, `w4-invalid.md` | W3, W4 failed in the Red run | run deferred to gate |
| AC-4 | `w5-isolation.md` | W5 failed in the Red run | run deferred to gate |
| AC-5 | `w6-dead-worker.md` | guard: passed in the Red run | run deferred to gate |
| AC-6 | `scripts/lint_plugin.py` › `_selftest_parallel` | lint failed with 7 findings | lint exits 0 |

**Files changed:** `references/backlog-parallel.md` (the rule); `skills/agentic-backlog/SKILL.md` (read trigger, one cut); `scripts/lint_plugin.py` (pins, ceiling); `templates/agentic-backlog.yaml`, `README.md`, `CLAUDE.md` (the key); `specs/parallel-delivery/spec.md` (revised D-8 and dependent statements); `evals/backlog-worker-for-one/` (new case)
**Tests:** 1 case added — scoped command: `none` (eval runs cost money and are the gate's) — lint: `python3 -I scripts/lint_plugin.py` — exit 0
**Review findings:** 3 found, 3 fixed, 0 open
**Docs updated:** `README.md`, `specs/parallel-delivery/spec.md`
**Deviations from card:** one paid Red run of the new case before the change (approved; section 2 amended). The W3 and W6 graders and the prompt wording changed after it; their Red results were checked against the kept reply, not by a second run. No run of the new case against the changed text yet, and `/goal` is not exercised.
**Learnings:** turning the key on also changes when a unit blocked with a kept worktree can be resumed; the docs that state that limit had to change too.
