# Spec — Release 1.5.0

## 1. Problem Statement

The plugin's released version is `1.4.1` (`.claude-plugin/plugin.json`). Since the `v1.4.1` tag, PRs #16–#30 merged ten features (backlog items P150-gate-output, P150-behind, P150-rest, P150-decision-events, P150-archive, P150-cheap-gate-1, P150-cheap-gate-2, P150-text-gate-1, P150-state, P150-scan). The maintainer decided on 2026-12-13 to release them as `1.5.0` after P150-state and P150-scan; both merged on 2026-12-16.

Who is affected: users who pin the plugin by release tag, and anyone who reads the `Plugin version` field of the tick and workflow-status Results to detect a stale plugin cache. Until the version string reads `1.5.0`, those Results report `1.4.1` for text that already contains the 1.5 features. Users cannot tell a 1.5 install from a 1.4.1 install. The README also has no place that says what 1.5.0 adds.

Why now: every planned 1.5 feature is merged, and the maintainer tags `v1.5.0` on `main` once this unit merges.

### 1.1 Constraints

- **Hard:** `python3 -I scripts/lint_plugin.py` MUST exit 0 after the change. Lint check 11 (plugin-version contract) requires the following to agree:
  - `.claude-plugin/plugin.json` `version`;
  - the `- **Plugin version:** <version>` line of the Result blocks of `skills/agentic-backlog/SKILL.md` and `skills/workflow-status/SKILL.md`;
  - every `evals/*/graders/plugin-version*.md` grader.
- **Hard:** the unit MUST NOT create or push git tags. The maintainer tags `v1.5.0` on `main` after the merge.
- **Hard:** `evals/gate-cheaper-regates/fixture.sh` MUST NOT change. Its `(1.4.1)` strings are sample log text, not version pins.
- **Hard:** P160-context-diet, P160-hooks and P150-state-spec are on hold and MUST NOT be described as part of 1.5.0. P150-text-gate change 2 (text profile) was dropped and MUST NOT be described as part of 1.5.0.
- **Hard:** no skill, agent, script, template or reference behaviour changes. This unit changes version strings and README text only.
- **Soft:** keep the unit small: no closed counts of files or cases, no "only these" lists, no pinned hashes, and no numeric NFRs that the unit does not measure.
- **Soft (already met):** this item runs last among the 1.5.0 items.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | `.claude-plugin/plugin.json` `version` is `1.5.0` | exact string | inspection |
| SC-2 | Both Result blocks end with `- **Plugin version:** 1.5.0`. Every `plugin-version*.md` grader encodes `1.5.0` in its pattern and its description | exact strings | inspection; lint check 11 |
| SC-3 | Lint passes | `python3 -I scripts/lint_plugin.py` exits 0 and its summary line ends with `plugin version 1.5.0` | test (run lint) |
| SC-4 | The README has a `## What's new in 1.5.0` section. It names each merged 1.5 feature (§4.1 B) and links each to an existing README section | one bullet per feature in §4.1 B; every link resolves (lint anchor check) | inspection; lint |
| SC-5 | The README lint description names the scoped-verification contract | the phrase `scoped-verification contract` appears in the `**Lint:**` bullet of `README.md` | inspection |
| SC-6 | Fixture data is unchanged | `git diff --quiet origin/main -- evals/gate-cheaper-regates/fixture.sh` exits 0 | test (run command) |
| SC-7 | Red/green evidence: lint fails when only `plugin.json` is bumped, and passes after all pins move | the red run reports `plugin-version contract:` problems; the green run reports `0 problem(s)` | test (two lint runs, recorded in `specs/release-1-5-0/red-green.md`) |

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| Version pin | A place where the plugin's version string appears and lint check 11 compares it with `.claude-plugin/plugin.json`. The pins are the two Result-block `Plugin version` lines and the `plugin-version*.md` eval graders. |
| Fixture data | Strings in eval scaffold scripts that imitate tool output (e.g. `(1.4.1)` in `evals/gate-cheaper-regates/fixture.sh`). These strings are not version pins. |
| 1.5 feature | A change merged between the `v1.4.1` tag and this unit, listed in §4.1 B. |

## 2. Chosen Solution

The unit makes one coordinated change of every version pin from `1.4.1` to `1.5.0`. It also makes two README edits:

1. A new `## What's new in 1.5.0` section between `## Overview` and `## Installation`. It has one bullet per 1.5 feature: a one-sentence summary and a link to the README section that documents the feature in full.
2. The `**Lint:**` bullet of the README gains the missing scoped-verification contract (lint check 14), which was the only contract left out of that description.

### 2.1 Why This Solution

- Lint check 11 already defines the pin set and fails on any disagreement, so moving all pins together is the only state that lints clean.
- The README already documents every 1.5 feature in its own section, because each feature PR ran the docs contract sweep. A summary section that links to those sections gives readers the release delta without duplicating content. The repository has no CHANGELOG, and the item links only `plugin.json` and `README.md`.
- The lint description gap is a real omission found by comparing `scripts/lint_plugin.py` `main()` (which calls `check_scoped_verification_contract`) with `README.md`.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Problem definition bundle | As in §1 | Evidence from grep and lint check 11 | self-decided |
| D-2 | README presentation of 1.5.0 | A `## What's new in 1.5.0` section of linked one-line bullets | Visible delta without duplication; no CHANGELOG in the repo | self-decided |
| D-3 | Proceed to specification | Proceed | All areas resolved or N/A | self-decided |
| D-4 | Pin set | `plugin.json`, two Result lines, and the grader pattern and description | Lint check 11 and the loop context | from-evidence |
| D-5 | README gap fix | Add the scoped-verification contract to the `**Lint:**` bullet | Check 14 exists in `main()` but is missing from the README list | from-evidence |
| D-6 | Historical mentions of `1.4.1` (existing specs, the grader `no-open-needs-human.md` description "A 1.4.1 log", fixture text, the README "(1.4.0)" note) | Unchanged | They describe past versions or data, not the current version | from-evidence |
| D-7 | Git tags and commits | None in this unit | Maintainer decision | from-input |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| The pin set is complete | `grep -rn '1\.4\.1'` over `skills agents references templates scripts evals .claude-plugin` finds only the pins, fixture text and one historical grader description; lint check 11 | Lint reports a `plugin-version contract:` problem after the change | Lint fails; add the missing pin |
| Every 1.5 feature already has a README section to link | grep of `README.md` for each feature's key term (§4.1 B column "Link target") | A link target section lacks the feature | The bullet links a section that does not explain it; add one sentence there |
| A release-notes section is welcome in the README | No CHANGELOG exists; the item asks to "update the README for the 1.5 features" | The maintainer rejects the section in review | Remove the section; the version bump still stands |
| The lint anchor check covers the new links | `check_refs_and_links` checks `#anchor` links against heading slugs | A broken link passes lint | A dead link in the README |

## 3. Public API Contract

N/A for code: the plugin has no programmatic API. The contract surface of this unit is the set of version strings and README text below.

### 3.1 Module Structure

```
.claude-plugin/plugin.json                                   — "version": "1.5.0"
skills/agentic-backlog/SKILL.md                              — tick Result block: last line "- **Plugin version:** 1.5.0"
skills/workflow-status/SKILL.md                              — Workflow Status Result block: last line "- **Plugin version:** 1.5.0"
evals/workflow-status-reads-event-log/graders/plugin-version.md — pattern and description encode 1.5.0
README.md                                                    — new "## What's new in 1.5.0" section; "**Lint:**" bullet names the scoped-verification contract
specs/release-1-5-0/red-green.md                             — red/green lint evidence (new)
```

### 3.2 Types and Enums

The exact target strings:

```text
.claude-plugin/plugin.json:   "version": "1.5.0",
both Result blocks:           - **Plugin version:** 1.5.0
grader pattern:               pattern: '(?:^|\n)[^\n]*Plugin version[:*` \t]*1\.5\.0(?![0-9]|\.[0-9])'
grader description sentence:  ... one line with `Plugin version` whose value is exactly 1.5.0.
README heading:               ## What's new in 1.5.0
```

The grader pattern MUST keep its existing structure and change only the version digits. The rest of the grader file (frontmatter keys, `match` mode) MUST NOT change.

### 3.3 Error Model

N/A as runtime errors. The failure signal is lint output: any pin disagreement is reported by check 11 with the prefix `plugin-version contract:`, and any broken README link is reported as `broken anchor #…`. Either makes lint exit non-zero, and the unit is not done until lint exits 0.

### 3.4 Primary API

N/A: no functions.

### 3.5 Configuration

N/A: no configurable parameters change.

### 3.6 Configuration Validation Rules

N/A: no configuration.

### 3.7 Configuration Logging Format

N/A: no configuration.

## 4. Behavioral Contract

### 4.1 Core Flows

**A. Version bump.**
1. The implementer MUST set `"version": "1.5.0"` in `.claude-plugin/plugin.json` and change nothing else in that file.
2. The implementer MUST run lint and record the red output (check 11 problems) in `specs/release-1-5-0/red-green.md`.
3. The implementer MUST change the `- **Plugin version:**` line of the Result blocks of `skills/agentic-backlog/SKILL.md` and `skills/workflow-status/SKILL.md` to `1.5.0`.
4. The implementer MUST change the version in the pattern of `evals/workflow-status-reads-event-log/graders/plugin-version.md` to `1\.5\.0`, and the version in its description sentence to `1.5.0`.
5. The implementer MUST run `grep -rn '1\.4\.1'` over `.claude-plugin skills agents references templates scripts evals` (excluding `evals/results/`). Every remaining hit MUST be fixture data or a historical mention (D-6). Any other hit is a missed pin and MUST be updated.

**B. README "What's new in 1.5.0" section.**
1. The implementer MUST insert `## What's new in 1.5.0` immediately before `## Installation`.
2. The section MUST open with one sentence saying these are the changes since 1.4.1, and that the release is tagged `v1.5.0` on `main`.
3. The section MUST contain one bullet per feature below. Each bullet is one or two sentences in plain English, consistent with the linked section, and contains a Markdown link to the target anchor. The anchors listed were present at spec time. If an anchor does not resolve, the implementer MUST link the nearest heading that documents the feature and confirm it with lint.

| Feature (backlog item) | What the bullet says | Link target |
|---|---|---|
| Compact gate output with a fix-pass handoff (P150-gate-output) | Gate step 2 keeps a compact summary of the test output and hands the fix pass only what failed | `#agentic-backlog` |
| Servicing PRs that are behind or in conflict (P150-behind) | Each tick trial-merges open PRs with the default branch; a conflicted PR is merged up, re-gated and pushed, with or without `--auto-merge` | `#agentic-backlog` |
| REST-only GitHub environments (P150-rest) | `remote.mode: rest` uses `gh api` for every GitHub operation; `remote.mark_ready` / `remote.mark_draft` set the ready/draft endpoints | `#cloud-sessions` |
| Decision and needs-human events (P150-decision-events) | The event log records `decision` and `needs-human` events; workflow-status lists the open needs-human events | `#workflow-status-1` |
| backlog-archive skill (P150-archive) | An optional, human-run skill moves `done` items of a file backlog to an archive file; the loop never runs it | `#backlog-archive` |
| Cheaper re-gates (P150-cheap-gate-1) | Opt-in `commands.reuse_suite` reuses the last passing suite after a fix pass that changed only `specs/` or `odd/`; opt-in `commands.preflight` stops the gate early on an API error | `#agentic-backlog` |
| One full suite per unit (P150-cheap-gate-2) | Delivery skills run the lint plus new and changed tests (scoped verification); the quality gate keeps the only full-suite run | `#who-runs-what` |
| Artifact notes (P150-text-gate-1) | Gate step 3 reports bookkeeping mismatches inside a unit's own spec or plan as notes under *Needs human attention*, not as failures | `#quality-gate-agent` |
| Loop state in the PR (P150-state) | The loop keeps item state in a state block in the PR body, so ephemeral sessions resume from it; a trusted `/unblock <guidance>` PR comment unblocks an item | `#unblocking-and-resuming-items` |
| Backlog header scan (P150-scan) | A tick reads only the item headers of the backlog file when selecting work (best-effort) | `#backlog-sources-and-state` |

4. The section MUST NOT mention P160-context-diet, P160-hooks, P150-state-spec or a text profile for gate step 2.
5. The section MUST NOT contain counts of cases, files or graders, hashes, or numeric performance claims.

**C. README lint description gap.**
1. In the `**Lint:**` bullet of `README.md`, the implementer MUST add the scoped-verification contract clause in the same "and the … contract (…)" style. Content: both agentic delivery skills carry the scoped-verification sentence, the `scoped command:` / `lint:` `Tests:` line and `deferred to gate`, and never `full suite command`; test-agent has the Scoped verification mode; the gate says its run is the unit's only full-suite run and fails on a non-zero `lint:` exit; the README has the `Who runs what` section. The clause goes after the docs contract-sweep clause, matching the order of `main()` in `scripts/lint_plugin.py`.

**D. Verification.**
1. Run `python3 -I -B scripts/lint_plugin.py`. It MUST exit 0 with a summary ending `plugin version 1.5.0`.
2. Run `git diff --quiet origin/main -- evals/gate-cheaper-regates/fixture.sh`. It MUST exit 0.
3. Record the red run (A.2) and the green run (D.1), with commands and output, in `specs/release-1-5-0/red-green.md`. Absolute paths MUST be written as `<repo>`.
4. The README change is reviewed by inspection. No eval run is required: the only eval change is the version digits of an existing grader, which lint check 11 verifies.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | A `plugin-version*.md` grader other than the known one exists at implementation time | It MUST also be updated to `1.5.0` (check 11 covers every match of the glob) |
| EC-2 | `grep` finds `1.4.1` in fixture data or a historical description | Left unchanged (D-6) |
| EC-3 | A README anchor in §4.1 B does not resolve | Link the nearest documenting heading; lint MUST pass |
| EC-4 | The default branch moved and added a new pin before this unit merges | The gate's merge-up plus lint check 11 reveal it; update that pin in the fix pass |
| EC-5 | A held or dropped item's text ends up in the What's new section | That is a defect; remove it (§4.1 B.4) |

### 4.3 Concurrency and Thread Safety

N/A: static files.

### 4.4 Shutdown and Lifecycle

N/A: static files.

## 5. Non-Functional Requirements

N/A: no NFRs specified. The maintainer asked for no numeric NFR that the unit does not measure.

## 6. Internal Mapping

N/A: no dependency mapping.

## 7. Explored and Discarded

- **CHANGELOG.md** — a separate changelog file. Discarded because the repository has none, the item links only `plugin.json` and `README.md`, and adding a new release artifact convention is outside the item's scope.
- **No README section, gap fix only** — Discarded because the item asks to update the README for the 1.5 features, and without a section a reader cannot see what 1.5.0 adds.
- **Rewriting historical `1.4.1` mentions** — Discarded because they describe past versions (specs, the "1.4.1 log" grader description, the "(1.4.0)" README note) or fixture data. Rewriting them would make them false.
- **A new eval case for the README section** — Discarded because README text is reviewed by inspection (maintainer context), and the version pin already has an eval grader.

## 8. Implementation Notes

### 8.1 Critical Behaviors

- Do not touch `evals/gate-cheaper-regates/fixture.sh`.
- Do not create tags, commits or branches.
- The grader pattern is a YAML single-quoted regex. Change only `1\.4\.1` to `1\.5\.0` and keep the escaping and the negative lookahead.
- The README heading `## What's new in 1.5.0` produces the slug `whats-new-in-150`. Nothing needs to link to it.
- `#workflow-status` resolves to the `## Workflow Status` heading and `#workflow-status-1` to the `### workflow-status` heading (lint slug rule with duplicate suffixes).

### 8.2 Dependency Initialization

N/A.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| README release section | §4.1 B | `README.md`, before `## Installation` |
| README lint description | §4.1 C | `README.md`, `**Lint:**` bullet |
| Red/green evidence | §4.1 D.3 | `specs/release-1-5-0/red-green.md` |

## 9. Spec Validation Checklist

- [x] Every requirement uses RFC 2119 keywords (MUST/SHOULD/MAY)
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range (N/A — none)
- [x] Every error type specifies when it is returned (lint problem prefixes, §3.3)
- [x] Every public function specifies its error conditions (N/A — none)
- [x] No vague qualifiers remain
- [x] No undefined terms — all domain terms are in the Glossary
- [x] No TBDs or [NEEDS CLARIFICATION] markers remain
- [x] No contradictions between sections
- [x] The spec is self-contained
- [x] All edge cases are explicitly addressed
- [x] All explored alternatives are documented with rejection reasons

## Appendix A. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Problem definition, assumptions, classification, constraints, SC, glossary, NFRs | As in §1 | self-decided | No advisor configured |
| D-2 | 2 | How the README presents 1.5.0 | `## What's new in 1.5.0` with linked one-line bullets | self-decided | No CHANGELOG; avoids duplication; no advisor configured |
| D-3 | 2 | Proceed to specification? | Proceed | self-decided | All checklist areas resolved or N/A; no advisor configured |
| D-4 | 2 | Pin set | plugin.json, two Result lines, grader pattern and description | from-evidence | Lint check 11, grep |
| D-5 | 2 | README gap | Add the scoped-verification contract to the `**Lint:**` bullet | from-evidence | Check 14 in `main()`, missing from the README |
| D-6 | 2 | Historical `1.4.1` mentions and fixture data | Unchanged | from-evidence | Not version pins |
| D-7 | 1 | Tags and commits | None in this unit | from-input | Maintainer decision |

## Appendix B. Open Questions for the Requester

1. **Is a `## What's new in 1.5.0` section in the README wanted?** Assumption adopted: yes, as a short section of linked bullets. Impact if wrong: the section is removed in review, and the version bump and lint gap fix still stand.
