# Phase 4 — README and CLAUDE.md, then close (Sequential)

This phase documents the rule where the spec requires it (spec §3.4 D and E, §8.3) and adds the last pin (P-R1). After its first step the lint exits 0. Its second step carries the closing checks of the whole unit. Both steps depend on Phases 1–3: the README describes what they delivered.

---

## Step 4.1 — README: reviewer section, gate step 3 bullet, lint bullet

**Goal:** The README describes artifact notes in `### quality-gate-agent`, in the agentic-backlog quality-gate step 3 bullet and in the lint description, and carries P-R1.

**File(s):** `README.md` (modify)

**Types/Signatures:**

```text
P-R1 sentence (README)
  Validates:  n/a (prose)
  Fails with: n/a
  Invariants: README.md contains the exact string "An artifact note is not a
              FAIL." with no markup inside it, in the ### quality-gate-agent
              section
```

Required content, by location:

1. `### quality-gate-agent`, the `**Output:**` paragraph:
   - after the **Contract claims** description, replace "every non-`match` claim is a check-4 FAIL" with wording that keeps it true: every non-`match` claim is a check-4 FAIL, except an artifact note;
   - mention the **Artifact notes** item, placed before the failures list: one entry per note (the claim or check, the artifact line, what the artifact says and what the branch has), or `none`.
2. `### quality-gate-agent`, a new paragraph right after `**Output:**`, starting `**Artifact notes:**`. It contains P-R1, then:
   - the bookkeeping classes: counts of files, eval cases, graders, tests, rows or steps; plan step or phase numbers and cross-references between artifacts; lists of files to change; line references; and a file list that omits a changed file a requirement justifies;
   - the conditions: the evidence lies only in the governing artifacts (spec and plan, map and card, evidence files) and the branch's file inventory, and no shipped file contradicts a behavioural claim because of it;
   - the FAIL classes that remain: shipped text or code that contradicts the governing artifact (even when it improves on it), a declared behaviour with no test or written acceptance, a weakened verifier, scope creep, defensive-baseline violations, missing inputs and `unverifiable` claims;
   - that notes never change `Overall` and the claims table still lists every claim.
3. `### agentic-backlog`, quality-gate list item 3 (the `` **`quality-gate-agent`** `` bullet): append that its artifact notes are copied to the PR body under *Needs human attention* and never fail the gate.
4. The `- **Lint:**` bullet: append, in the same style as the other contracts, "and the artifact-notes contract (quality-gate-agent has the `## Artifact notes` section, its FAIL sentences and the `Artifact notes` Result item between the claims table and the fix list; contract-sweep names the exception; gate step 3 of the agentic-backlog skill copies each note under **Needs human attention** and the PR body bullet names them; this README states the rule; the check is self-tested on every run)". Give it no check number.

**Implementation Notes:**
- Use the same terms as the agent (Task A of Phase 2): *artifact note*, *bookkeeping claim*, *governing artifact*, *shipped file*. Do not describe the rule as covering "minor" or "cosmetic" findings.
- Do not change other README sections. Keep the Agents table row for `quality-gate-agent` as it is.
- Mention the spec's statement that this change loosens what fails only if a sentence fits naturally; it is not required in the README.

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` exits 0 from `<repo>` and prints `lint_plugin: 0 problem(s)`.
- `grep -n "An artifact note is not a FAIL." README.md` prints a line inside the `### quality-gate-agent` section (between its heading and `### agentic-backlog`).
- `grep -n "Artifact notes" README.md` shows a line inside `### agentic-backlog`'s quality-gate list and the `- **Lint:**` bullet mentions `artifact-notes contract`.

---

## Step 4.2 — CLAUDE.md lint bullet, and the closing checks

**Goal:** CLAUDE.md's "How to test a change" lint bullet names the artifact-notes contract without a check number, and the whole unit passes its closing checks.

**File(s):** `CLAUDE.md` (modify)

**Types/Signatures:**

Append to the `- **Lint (deterministic, free):**` bullet, before its final "Must exit 0.", a clause in the same style as the other contracts:

```markdown
, and the artifact-notes contract (`agents/quality-gate-agent.md` has the `## Artifact notes` section, its FAIL sentences and the `Artifact notes` Result item between the `Contract claims` table and `Failures for fix pass`; `references/contract-sweep.md` names the exception; gate step 3 of `skills/agentic-backlog/SKILL.md` copies each note under **Needs human attention** and its Push and PR body bullet names the notes; README states the rule; the check is self-tested on every run)
```

```text
CLAUDE.md lint description
  Validates:  n/a (prose)
  Fails with: n/a
  Invariants: names the artifact-notes contract; carries no check number for it
```

**Implementation Notes:**
- Keep the existing clauses of the bullet untouched; only append the new clause. Do not add "(check N)" for the new check, even though other clauses name numbers.
- The closing checks below cover the whole unit; run them after this edit.

**Done-when:**
- `grep -c "artifact-notes contract" CLAUDE.md` prints a non-zero count.
- **Lint and determinism (SC-3, NFR-2):** `python3 -I -B scripts/lint_plugin.py > "$S/lint1.txt"; echo $?` prints `0`; a second run into `"$S/lint2.txt"` also exits 0 and `cmp "$S/lint1.txt" "$S/lint2.txt"` exits 0 (`S="${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/artifact-notes"`).
- **Mutant demo (SC-3, EC-9):** copy the working tree to a fresh scratch directory, `W=$(mktemp -d "$S/XXXX")`, with `git ls-files -z --cached --others --exclude-standard | xargs -0 cp --parents -t "$W"` run from `<repo>`. In the copy, delete P-Q1 from `agents/quality-gate-agent.md`, then run `python3 -I -B <repo>/scripts/lint_plugin.py "$W"`: it exits 1 and prints a line containing `artifact-notes contract: quality-gate-agent missing 'An artifact note is not a FAIL.'`. Repeat on a fresh copy where P-B1 is deleted from gate step 3 of `skills/agentic-backlog/SKILL.md` and appended as the last line of that file (below the `4. **PR CI.**` line): it prints a line containing `artifact-notes contract: agentic-backlog step 3 missing`. Then delete `$W`.
- **Existing qga cases untouched (spec §1.1):** `git status --porcelain -- evals/qga-catches-weakened-test evals/qga-lists-every-contract-claim` prints nothing and `git diff main -- evals/qga-catches-weakened-test evals/qga-lists-every-contract-claim` is empty.
- **Reviewer stays read-only (spec §1.1):** the frontmatter of `agents/quality-gate-agent.md` still has `tools: Read, Grep, Glob, Bash` and `omitClaudeMd: true` (`git diff main -- agents/quality-gate-agent.md` changes no frontmatter line).
- **Local skill edits (spec §1.1 soft):** every changed line of `git diff -U0 main -- skills/agentic-backlog/SKILL.md` lies inside gate step 3 or on the `**Needs human attention:**` line of `## Push and PR`.
- **docs-agent untouched (spec §1.1):** `git diff main -- agents/docs-agent.md` is empty.
- **No stray files:** `git status --porcelain` shows no `scripts/__pycache__/`, no scratch file and no file under `evals/results/` or `docs/`.
- **Live evals:** the maintainer runs `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold` (costs money); `qga-artifact-notes-pass`, `qga-artifact-notes-fail`, `qga-catches-weakened-test` and `qga-lists-every-contract-claim` pass their graders. A fix pass may add eval cases or graders, or sharpen a pattern or the agent wording.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors (`python3 -I -B scripts/lint_plugin.py` exits 0)
- [ ] All exported symbols have doc comments (each new lint function has a Validates / Fails with / Invariants docstring)
- [ ] No internal types leaked through public API (new lint helpers are underscore-private; the Result block keeps its tokens; no `note` verdict)
- [ ] Code follows project conventions defined in `00-overview.md`
