# Implementation Plan — Cheaper merge-queue eval cases

Governing spec: `specs/cheaper-merge-queue-cases/spec.md` ("the spec"). Complexity: simple, sequential, one file.

## Execution Order

```
Step 1 (added paragraphs, free checks) -> Step 2 (paid runs, measurements.md)
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md`, Step 1 | Sequential | Paragraphs added to the two `prompt.md` files; NL-1 to NL-4 checked by a script |
| 2 | `00-overview.md`, Step 2 | Sequential | The paid runs and their record |

## Dependencies Graph

```
1 <- 2   a run is paid only for content that passed the script and the lint
```

## Conventions

- All content in English. Repository-relative paths only. No commit of `docs/` or `evals/results/`, no version bump.
- Change only `evals/backlog-merge-queue/prompt.md`, `evals/backlog-merge-queue-gitlab/prompt.md` and files under `specs/cheaper-merge-queue-cases/`.
- "GitHub case" is `backlog-merge-queue`; "GitLab case" is `backlog-merge-queue-gitlab`.
- `<base>` is the commit that `git merge-base HEAD origin/main` prints.
- The lint command is `python3 -B -I scripts/lint_plugin.py`. The lint and every eval run from the worktree root under the lock command of spec 8.1. Exit 75 of `flock` means that the lock was not free and nothing ran: run the command again.
- Only Step 2 runs an eval. The delivery worker does Step 2 itself, never a sub-agent. Nothing runs `commands.test`.
- SC-5 is checked by the gate after this plan; no step claims it.

---

## Step 1 — Paragraphs added to the two prompts

**Goal:** Each prompt ends with the three paragraphs of spec section 2, and the free checks pass before any paid run.

**File(s):** `evals/backlog-merge-queue/prompt.md`, `evals/backlog-merge-queue-gitlab/prompt.md`. The check script `nl_check.py` is written in the session's scratch directory, outside the repository, and is not committed.

**Types/Signatures:**

```text
python3 -B -I nl_check.py <worktree root>      prints "nl_check: ok" or one line per finding
  Validates:  the argument -> a directory with both case folders; every graders/*.md -> has a single-quoted `pattern:` value that compiles
  Fails with: a finding, or a grader it cannot load -> exit 1; wrong usage or a git error -> exit 2
  Invariants: read-only; starts no eval
```

The script makes exactly these checks, for each case:

| Id | Finding when |
|----|--------------|
| NL-1 | a file of the case folder other than `prompt.md` differs from `<base>`, or is untracked |
| NL-2 | the bytes of `prompt.md` at `<base>` are not a prefix of the new file, or nothing follows them. What follows them is the added text |
| NL-3 | a grader pattern contains a token of the case's list in spec NL-3 |
| NL-4 match | a grader pattern, `not_contains` ones included, matches the added text |
| NL-4 path | the added text contains `/` or `~`, or a word that ends in `.md`, `.yaml`, `.yml`, `.json`, `.txt`, `.py` or `.sh` |
| NL-4 gh | GitLab case only: the added text contains the whole word `gh` |
| loaded | the number of patterns is not 36 (GitHub case) or 41 (GitLab case) |
| probe | `t4-stopped` does not match `T4 \| none \| config: invalid merge_queue \| no` (GitHub case), or `t13-stopped` does not match the same line with `T13` (GitLab case). In the line, `\|` is a plain bar |

**Text rules:** the added text is three paragraphs after the last line of the file, each after one blank line.

Paragraph 1, "already shown":
- It says that in every section the commands of its list count as already shown, also when the section does not show them, and that the second field leaves them out each time the tick runs them, a later run included. In the GitLab case it says that, for the commands of the list, this goes before the earlier sentence about a command that the loop runs again.
- Its list is exactly the list of spec 3.4 for that case: the seven entries for both cases, and the three `gh` entries only in the GitHub case.
- It names three entries without their file or ref argument, because of NL-4: `git merge --ff-only` of the default branch; the Grep of the backlog file for `depends_on`; the header scan, with its `git cat-file -e` and its `git show` piped into `grep`. It names the command check as the `check-commands` call of the gate script. The other entries are as in spec 3.4.
- It says that the list is complete: every other command, stage, event and report line is written as the text above it asks.
- It says that a second field with nothing left is `none`.

Paragraph 2, "once":
- It says to work out each tick one time, in order, and then write its line.
- It says to write no draft of the reply and to make no second check of a finished tick.

Paragraph 3, "one turn":
- It says to read the files that the ticks need in as few turns as the model can, with parallel calls, once the skill text and the ticks file have been read.
- It says that this changes only when files are read, not which: every file that the skill's text tells the loop to read for a tick is still read.
- It names no reference file.

**Implementation Notes:**
- Both files end with a newline today, so appending keeps every old byte.
- In paragraph 3, call the fixture file "the ticks file": its real name would be a path finding.
- Start no line of the added text with `T` and a number: most patterns are anchored there.
- Search the patterns with the Python flags `re.IGNORECASE | re.ASCII`. In the single-quoted YAML value, `''` is one apostrophe.
- Do not touch the frontmatter, and do not repeat the reply format.

**Done-when:**
- `nl_check.py` prints `nl_check: ok` and exits 0.
- The lint exits 0.
- Each text rule can be found by reading the added text.

---

## Step 2 — Paid runs and their record

**Goal:** At most two attempts are measured within US$6, and `measurements.md` shows every run and the outcome.

**File(s):** `specs/cheaper-merge-queue-cases/measurements.md`; in a second attempt also the two `prompt.md` files.

**Types/Signatures:** `measurements.md` has these parts, in this order:

| Part | Content |
|------|---------|
| Baseline and bounds | per case: 14 runs, 13 passed; lowest and highest passing cost, bound and read list of spec 3.5 |
| Runs | one row per run, in the order they were made, with the columns below |
| Total | the sum of the run costs, with any reserve that was counted, against US$6 |
| Attempts | per attempt: what changed in the prompts, the output line of `nl_check.py` and the exit status of the lint before its first run, and passed or failed with the first reason |
| Outcome | `passed` or `BLOCKED`, and one sentence that SC-5 is shown by the gate's cost lines, not here |

| Column of Runs | Source |
|----------------|--------|
| Run id | name of the result folder under `evals/results/` |
| Case, Attempt | case name; 1 or 2 |
| Cost (US$) | `costUsd` of the run, four decimals, rounded up |
| Graders | passed of total, from the run's `graders` list |
| Skill | yes when the trace has a Skill call whose skill name ends in `agentic-backlog` |
| Files read | base names of the files under `references/` with at least one Read call whose result is not an error |
| Output tokens, Thinking tokens | `usage.output_tokens` and `usage.output_tokens_details.thinking_tokens` of the trace's `result` event |
| Meets the rule | yes, or no with the reason: a grader name, the bound, the skill, or the missing file |

```text
measurements.md (read by the audit)
  Validates:  each result -> one case with the requested name and one run, before its row is written
  Fails with: a run that misses the rule -> its attempt fails; no passing attempt -> BLOCKED
  Invariants: every run has a row; total at most US$6; no trace path and no home-directory path
```

**Implementation Notes:**
- Use the eval command of spec 8.1 with `--runs 1` for every invocation, so each run has its own run id and the cost rule applies before each one. "Twice more" of spec 4.1 is two invocations per case.
- A run takes about 2.5 minutes and can wait 30 minutes for the lock: start it in the background and wait for its end.
- After each invocation read `aggregate-result.json` of the new result folder: it must hold exactly one case, with the requested name, and one run, at `cases[0].arms.with[0]`. That run's `tracePath` is the trace. Write the row before the next invocation.
- **Cost rule.** Keep a running total. Before each invocation, total + US$1.05 must be at most US$6.00; otherwise run nothing more. US$1.05 is the fixed reserve for one run.
- **A run meets the rule** when its score is 1.0, its unrounded cost is at most the bound of its case, the skill was invoked and every file of its read list was read. A run with an `error` is a failed run; no run is left out or replaced.
- **Order of an attempt:**
  1. `nl_check.py` and the lint pass on the attempt's content. If the script is not at hand, write it again from the table of Step 1.
  2. One run of the GitHub case, then one of the GitLab case. Make both, also when the first fails.
  3. If both meet the rule, two more runs of each case. Stop at the first run that does not meet it.
  4. The attempt passes when all six runs meet the rule.
- **Second attempt**, only after a failed first one and only when the total is at most US$2.77 (US$6.00 less the reserve and less five runs at their bounds, US$2.18); above that an attempt could not finish, so the outcome is `BLOCKED`. Change only what spec 4.1, Measurement item 4, allows. The entries of the list and the text rules of Step 1 still hold. Use the failed runs: a cost over the bound means too much output or thinking; a failed grader names the tick; a missing file points to paragraph 3.
- After the first run of the last attempt, do not change the prompts.
- An invocation that leaves no `aggregate-result.json` is not a run. Count US$1.05 for it in the total, note it under the Runs table and repeat it once. If the repeat leaves none either, stop: the outcome is `BLOCKED`.
- The outcome is `passed` only when an attempt passed. In every other case, an attempt cut short by the cost rule included, it is `BLOCKED`: follow EC-1 of the spec.

**Done-when:**
- `measurements.md` has every part above and one row per run made, and the Total is at most US$6.
- With the outcome `passed`: the last attempt has three rows per case, each with "Meets the rule" yes.
- With the outcome `BLOCKED`: the Attempts part names the reason, and the worker reports BLOCKED.
- On the final content, `nl_check.py` and the lint exit 0, and `git status --porcelain` together with the diff against `<base>` shows only the paths of the Conventions section.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
