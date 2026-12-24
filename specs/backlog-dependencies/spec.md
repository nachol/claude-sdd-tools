# Spec — Backlog items declare dependencies, with a live map (file source)

## 1. Problem Statement

`agentic-backlog` items cannot say what they depend on. A person holds and releases them by hand, and with `--auto-merge` the loop merges a prerequisite and then stops. An item MUST be able to declare its dependencies, the loop MUST start it only when they are all finished, and a person MUST be able to see what waits for what.

### 1.1 Constraints
- **Hard:** with a backlog file that has no `depends_on` / `depends-on` line, the same items start as today, no script runs and no map is written. The only addition is one Grep per version of the backlog file (it is repeated only if a fast-forward in the tick changes the file).
- **Hard:** the loop never writes the backlog file. No new config key. The script makes no remote call.
- **Hard:** `skills/agentic-backlog/SKILL.md` stays at or below its byte ceiling: new rules go in `references/backlog-dependencies.md`, and the stub added to the skill is paid with an equal cut that drops no rule.
- **Hard:** a failure to evaluate dependencies never reads as "no dependencies".
- **Soft:** README changes go in one new section.

Non-goals: GitHub source, triage proposing dependencies, a planning skill, parallel delivery, conflict keys. The end-to-end `--auto-merge` run of three dependent items is checked by hand.

### 1.2 Success Criteria
Each row is verified by a self-test of the script that the lint runs (**self-test**) or by a grader of the new eval case `evals/backlog-dependencies` (**grader**). The case fails before the change and passes after it.

| # | Criterion | Verification |
|---|-----------|--------------|
| SC-1 | An item is eligible only when every dependency is finished | self-test |
| SC-2 | Unknown id, cycle and bad syntax in an unfinished item are reported with exit 3 | self-test |
| SC-3 | The loop starts no item that lacks a `deps: eligible` line, and names the waiting items | grader |
| SC-4 | On a non-zero exit the tick starts no item and ends `STOPPED`; open PRs are still serviced first | grader |
| SC-5 | Without a dependency line the script is not run | grader |
| SC-6 | The map shows each item's status, its in-flight stage, its waiting reasons and PR links | self-test |
| SC-7 | The map is regenerated after a persisted status or stage change; a write failure fails no unit | grader, self-test |
| SC-8 | With an item waiting on one in review, the tick ends `WAITING_EXTERNAL`, not `IDLE` | grader |

## 2. Chosen Solution

A standard-library script, `scripts/agentic_backlog_deps.py`, does the graph work and draws the map. The loop's reference only says when to run it and what its lines mean.

### 2.1 Why This Solution
The script is deterministic and self-tested at no cost. A model deciding eligibility can miss a cycle, and every change to its wording needs paid evals.

### 2.2 Key Design Decisions
| # | Decision | Choice | Source |
|---|----------|--------|--------|
| D-1 | Who computes | Script, not the model | from-input |
| D-2 | When the loop uses it | Only when a Grep of the backlog file finds `^\s*depends[_-]on\s*:` | advisor-reviewed |
| D-3 | Effect on order | The script filters `eligible_items()`; it does not reorder it | self-decided |
| D-4 | Failure | Any non-zero exit, a timeout or no `python3`: start nothing, `STOPPED` | advisor-reviewed |
| D-5 | Archived | The state rules: an archived item keeps its `done` state entry. Fallback for an id found nowhere else (no state entry, and not listed in the backlog or among the children): a line starting `- <id> |` in `backlog-archive.md` next to the backlog file. Only that fallback misses a custom `--archive` path (the id is then `unknown`) | from-evidence |
| D-7 | No map for a backlog without the field | The map is part of the dependency feature | self-decided |
| D-6 | `IDLE` vs waiting | No new rule: Step 4 already ends `WAITING_EXTERNAL` while any item is in review | from-evidence |

## 3. Public API Contract

### 3.1 Module Structure
```
scripts/agentic_backlog_deps.py          check and self-test subcommands
references/backlog-dependencies.md       when the loop runs it, what each line means
evals/backlog-dependencies/              loop wiring, pre-computed script output, no Bash
```

### 3.2 Declaring
In the first fenced `yaml` block of a `## ` section (a `## ` line inside a fence is not a heading; a fence may open after a list marker, `-`, `*`, `+`, `1.` or `1)`, its closing fence may then be indented by the marker's width, and such a fence is never the item's block), at column 0:

```yaml
depends_on: [BL-1, BL-2]   # trailing comment: the reason
depends_on: []             # analyzed, none
depends_on:
  - BL-1   # reason
  - BL-2
```

An id matches `[A-Za-z0-9][A-Za-z0-9._-]*`, unquoted. Anything else is bad syntax: the key spelled `depends-on`, a quoted key, an indented key, a scalar value, an empty block, an inline list followed (after blank and comment lines) by an indented line or a line starting with `-`, a quoted or invalid id, the key twice in one item. The trigger Grep (4.1.1) does not match a quoted key, so a backlog whose only keys are quoted is not noticed; the README states this limit.

### 3.3 Command

`timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_backlog_deps.py" check --backlog "<path>" --state .agentic-backlog/state.json [--map .agentic-backlog/map.md]`

A missing state file means no item has state. `self-test` runs the built-in tests in a temporary directory and exits 0 only when all pass.

### 3.4 Output
Lines on stdout, items in backlog-file order, split children after their parent:

| Line | Meaning |
|------|---------|
| `deps: eligible <id>` | `status` ready or absent (a `status:` with no value is not absent; a child: always), no state entry, every dependency finished |
| `deps: waiting <id> on <dep> (<status>)[, …]` | `status` ready, absent or hold, no state entry, at least one dependency unfinished. `<status>` is the state status, else `hold`, else `not started` |
| (no line) | Any other `status` value, when the item has no error: it is neither eligible nor waiting |
| `deps: error unknown <id> depends on <dep>` | `<dep>` is no backlog item, child, state item or archived id |
| `deps: error cycle <a> -> <b> -> <a>` | A cycle, self-dependency included; a split item also depends on its children |
| `deps: error syntax <id> (line <n>)` | Bad syntax (3.2) |
| `deps: map not written (<reason>)` | The map could not be written; the exit status does not change |

Exit status: 0 no error line; 3 at least one `deps: error` line (no `eligible` or `waiting` lines are printed); 4 the backlog or state file cannot be read or parsed, one line `deps: error read <reason>`; 2 usage.

**Finished:** state status `done`, or archived (only for an id found nowhere else: no state entry and not listed in the backlog or children), or state status `split` with at least one child and every child finished. Errors are reported only for unfinished items. A split child inherits its parent's dependencies, at any depth.

### 3.5 Map
With `--map`, the script writes a Markdown file atomically: a first line saying it is generated and never read as input, a Mermaid `graph LR` with one node per item (id, status, `stage: <stage>` when the state `inflight` names the item, and `waits: <ids>` when waiting), one edge `dependency --> item`, one class per status with a `classDef`, and after the graph one line `- <id>: <url>` for each item whose whole state `pr` value matches `https://\S+` (no whitespace). A status shown is the state status, else `hold`, else `not-ready` (any `status` other than absent, `ready` or `hold`), else `waiting` or `ready`. On exit 3 the map is still written, without waiting reasons. On exit 4 it is not written.

## 4. Behavioral Contract

### 4.1 Loop rules (file source)
1. **Trigger.** Grep the backlog file for `^\s*depends[_-]on\s*:`. No match: nothing below applies. A match: read `references/backlog-dependencies.md`.
2. **Step 3.** Whenever the tick reaches Step 3, run `check` (without `--map`), even when the header scan gives no item. The header scan and `state.json` stay authoritative for eligibility; this rule only removes items. Exit 0: take the first item of `eligible_items()` that has a `deps: eligible` line; copy every `deps: waiting` line into the response text before the Result block; with no such item, go to Step 4. Before the check the loop first writes to `state.json` every status this tick has changed.
3. **Errors, the Step 3 run only.** Any other exit, a timeout or no `python3`: start no item, copy the `deps:` lines (or `dependency check failed (exit <n>)`) into the response text, and end `STOPPED` with that first line as the stop reason. Steps 1, 1b and 2 have already run as today.
4. **Map.** After every write of `state.json` that changes an item's status or the `inflight` stage, and at End of tick, run `check … --map .agentic-backlog/map.md`. A tick that relaunches a dead stage makes no map run until a later write. Any result of this run other than exit 0 without `deps: map not written` is noted in the tick report and never fails, blocks or retries a unit, nor stops the loop.
5. Dependencies gate only the start of an item: Steps 1, 1b and 2 are not re-checked.

### 4.2 Edge Cases
Covered in 3.2 to 3.5.

## 5. Non-Functional Requirements
N/A — a small file-reading script.

## 6. Internal Mapping
N/A.

## 7. Explored and Discarded
- **The model computes eligibility and draws the map** — cycles and redraws can be wrong, and each change costs paid evals.
- **Run the script on every backlog** — changes behaviour for backlogs that do not use the field.

## 8. Implementation Notes
- The trigger sentence goes in the File source section of the skill, right after the pinned Header scan and Invalid item lines, naming the reference; Step 3 and End of tick need no text of their own. The plan names its byte cost and the exact clauses cut to pay for it.
- The lint gains a check that runs `self-test` and pins the trigger sentence. If the on-demand registry (check 16) must list the reference, its README table row is the one README edit outside the new section. CLAUDE.md lists the new check.
- The lint pins the header-scan rule lines of the File source section: do not edit them.
- The skill must not name the archive skill; refer to the file `backlog-archive.md` only from the reference or the script. If the lint forbids the string in the skill, keep it out of the skill.
- README: one new section; document that a custom archive path is not seen.

## 9. Spec Validation Checklist
Every criterion has a self-test or a grader; no open markers.

## Appendix A. Decision Log
See 2.2.

## Appendix B. Open Questions for the Requester
None.
