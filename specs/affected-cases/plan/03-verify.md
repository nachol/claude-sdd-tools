# Phase 3 — Verify (Sequential)

No plugin file changes here, except fixes for a failed check. Results go to `specs/affected-cases/red-green.md`.

---

## Step 3.1 — Lint, mutants and non-functional checks

**Goal:** The self-tests catch the faults they exist for, and the helper meets spec 5.

**File(s):** `specs/affected-cases/red-green.md` (modify: `## Green`, `### Lint green`, `### Mutants`, `### NFR`)

**Types/Signatures:** none — no symbol changes.

Mutants. Each runs on a temporary copy of the working tree outside the repository, with `python3 -I -B <copy>/scripts/lint_plugin.py <copy>`, and must make the lint exit 1:

| Id | Mutation | Must name |
|----|----------|-----------|
| M1 | helper: read the declarations at `HEAD` | `S-shrink` and `S-widen` |
| M2 | helper: replace `--no-renames` with `--find-renames` | `S-rename-out` |
| M3 | helper: test `no_case_paths` before the declarations | `S-declared-wins` |
| M4 | helper: `BUILTIN_FULL_PATHS = ()` | `S-config` and `S-release` |
| M5 | helper: drop reason 2 | `S-delete-case` and `S-untag` |
| M6 | helper: the script ends with `exit 0` | `X-status` |
| M7 | helper: drop the overlap check | the `protected path` rows |
| M8 | `evals/agent-model-defaults/covers.txt`: replace an entry with `agents/none.md` | `'agents/none.md' does not exist` (SC-5) |
| M9 | gate reference: remove ``leaves `suite_head` unchanged`` | `missing fixed string` (SC-9) |

**Implementation Notes:**

- NFR-1: time one `select` run on this repository, with `--base origin/main --cases-dir evals --tag smoke` and a `--script` path in a temporary folder. The changes must be committed for a real diff; if they are not, use a temporary clone with one commit.
- NFR-2: inspect the helper's imports. NFR-3 is part of every self-test row.
- SC-4: inspect `git diff -- references/backlog-quality-gate.md`. Each added paragraph states its condition on the key, and no existing sentence changed.

**Done-when:** the lint prints 0 problems and exits 0 in under 60 s; the nine mutants fail as listed; the timed run takes under 5 s; `git status --porcelain` is the same before and after a lint run; no `scripts/__pycache__` folder exists.

---

## Step 3.2 — Green run of the new smoke case

**Goal:** The final gate text leads a session to the five right answers.

**File(s):** `specs/affected-cases/red-green.md` (modify: `### Eval green`, `### Criteria`)

**Types/Signatures:** none — no symbol changes.

**Implementation Notes:**

- Run it once, after the review fixes and the docs pass, so that it judges the final text. Use the command of Step 1.2.
- If a grader fails, read the final message. Wrong answer: make the gate text clearer. Right answer that the pattern misses: fix the pattern with equal strictness and record both versions. Then run the case again.
- `### Criteria` maps SC-1 to SC-9 to the self-test rows, the lint messages and the graders that prove them.
- Do not run the smoke suite. This unit changes `references/` and `skills/`, and the option is off in this repository, so the gate runs the full suite once.

**Done-when:** the run exits 0 with all five graders passing; the result and the cost are recorded; the lint prints 0 problems.
