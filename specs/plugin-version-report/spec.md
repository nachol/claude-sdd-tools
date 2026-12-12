# Spec — Report the running plugin version and release 1.4.1

## 1. Problem Statement

In a test project, the settings pinned this plugin to a branch while the plugin cache still served 1.3.0 skill text, and nobody noticed which version was running. Later the pinned branch was deleted on merge. In fresh cloud containers, declaring the plugin in `.claude/settings.json` was not enough ("Unknown skill"), and a stale cache loaded an older version. The people affected are users of the agentic loop and of `workflow-status`, who cannot see which skill text actually ran. This is needed now because 1.4.1 changes loop behaviour (inline roles, event log, test summary), and a stale cache would silently run the old rules. The item also cuts release 1.4.1.

### 1.1 Constraints

- **Hard:**
  - Result blocks are parsed. The new field is **appended as the last line** of each block; no existing field is renamed, reordered or removed. The status list, the stage line and the `event:` markers that lint check 9 reads are not touched.
  - Smoke eval cases use no Bash and no Write/Edit.
  - `scripts/lint_plugin.py` changes are additive: no existing line changes and no check is removed.
  - The root `agentic-backlog.yaml` MUST NOT change.
  - All content is in English, and no other project is named.
- **Soft:**
  - "The version from `${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json`" (from the input): satisfied by a literal checked against `plugin.json` by the lint (decision 1).

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | The lint checks that both Result blocks declare `Plugin version` with the value of `plugin.json`, and that the plugin version is semver | `python3 -I scripts/lint_plugin.py` reports the exact `plugin-version contract:` red list of §8.1 before the change and 0 problems after it. The semver half is already enforced by check 1 (`plugin.json version is not semver`), so it is demonstrated by a mutant | Test: lint red/green in `red-green.md`, plus mutants |
| SC-2 | `workflow-status` on a small fixture prints `Plugin version: 1.4.1` | A new regex grader `plugin-version.md` in the existing smoke case `workflow-status-reads-event-log`. It fails on the unmodified skill (real run) while the case's existing graders still pass, and it passes on 3/3 runs after the change | Test: eval red run plus 3 green runs |
| SC-3 | No regression | Lint 0 problems; full smoke suite passes (`--threshold 1`) | Test: gate step 2 |
| SC-4 | `plugin.json` version is `1.4.1` | `json.load(...)["version"] == "1.4.1"` | Inspection plus lint (check 11 equality) |
| SC-5 | `workflow-status` states the mismatch rule with its fixed message | The fixed message string is in the skill | Lint (check 11) plus inspection |

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| Running version | The version literal in the `Plugin version` line of the loaded skill's Result template. The lint keeps it equal to `.claude-plugin/plugin.json` `version` in the repository |
| Version pin | In the project's `.claude/settings.json`: an `enabledPlugins` key `claude-sdd-tools@<marketplace>` set to `true`, whose marketplace entry `extraKnownMarketplaces.<marketplace>.source` has `source: "github"`, a `repo` whose part after `/` is `claude-sdd-tools`, and a string `ref` |
| Tag-form ref | A `ref` matching `^v?[0-9]+\.[0-9]+\.[0-9]+$` |

## 2. Chosen Solution

Each of the two parsed Result templates gains one last line, `- **Plugin version:** 1.4.1`. A new additive lint check 11 (`plugin-version contract:`) asserts that:
- the line exists in both blocks;
- its value equals `plugin.json`;
- at least one eval grader file named `plugin-version*.md` exists, and each such file contains the regex-escaped version;
- the `workflow-status` skill contains the fixed mismatch message;
- the README has a `Cloud sessions` heading and the field in the tick Result field list.

`workflow-status` gains a narrow mismatch warning. The README gains tag-based install guidance and a "Cloud sessions" section. `plugin.json`, both literals and the grader move to `1.4.1` in one step.

### 2.1 Why This Solution

- **It reports what actually ran.** A stale cache serves old *skill text*, so a version literal inside that text is exactly what shows the problem.
- **It works everywhere, the eval sandbox included.** A run-time Read of `plugin.json` would fail there, because Reads outside the workspace are denied (seen in P141-summary).
- **It cannot drift unnoticed.** The lint equality keeps `plugin.json` as the single source of the value, and the next bump fails the lint until every literal moves.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| 1 | Method | SDD | A parsed-Result contract enforced by the lint; release cut | advisor-reviewed (loop D-1) |
| 2 | Version source | A literal in each Result template, kept equal to `plugin.json` by the lint | Shows stale skill text; no file access; deterministic | advisor-reviewed (D-2) |
| 3 | Field placement | Appended as the last line of `## Agentic Backlog Tick Result` and `## Workflow Status Result` | Parsers keyed on existing fields keep working | advisor-reviewed (D-2) |
| 4 | Eval | Add **only** the grader file `evals/workflow-status-reads-event-log/graders/plugin-version.md`. The prompt, fixture and existing graders stay unchanged | Saves a smoke case (~$0.25/run). An addition, not a modified test | advisor-reviewed (D-2) |
| 5 | Grader pattern | The fenced pattern in §8.1 (the single source), flags `i` | Row-confined via a separator class; accepts the bold and backtick forms and a trailing period; rejects `1.4.10`, `1.4.1.2`, `11.4.1` and the mismatch line | advisor-reviewed (D-2) |
| 6 | Next bump | Check 11 requires the escaped version in every `plugin-version*.md` grader, and requires at least one such file | P150-version cannot pass the lint with a stale grader, and deleting the grader is caught | advisor-reviewed (D-2) |
| 7 | Mismatch warning | Fires only when the marketplace source is this plugin's own repository (a `github` source whose `repo` name part after `/` is `claude-sdd-tools`) and its `ref` is tag-form (Glossary) and differs from the running version, ignoring a leading `v`. A pin inside a marketplace's own manifest is never read (limitation). Since this repository has no marketplace manifest and `claude plugin validate` reserves the name `claude-sdd-tools` for marketplace listings, **the rule cannot fire for any current install** (E-1); it is kept as the narrow, silent-by-default check the item asked for ("when it can tell"), and the `Plugin version` field is the effective signal. Fixed line: `plugin version mismatch: running <running>, project pins <ref>`. Silent for branch refs, sha refs, directory or url sources, a missing settings file, or no matching entry | "When it can tell" means exactly this. The field's pins (a branch, a sha, a `$PWD` directory marketplace) stay silent by design. The `Plugin version` field itself still shows the running version | advisor-reviewed (D-2) |
| 8 | Release | `plugin.json` `1.4.0` → `1.4.1`, together with both literals and the grader, in one plan step | Avoids an intermediate state with no defined problem set | advisor-reviewed (D-2) |
| 9 | README install | Recommend installing by a tag `vX.Y.Z` (placeholder, no concrete tag), not by a branch; releases are tagged on `main`. The pin is shown in the plugin entry of the listing marketplace's `.claude-plugin/marketplace.json` (`source: github`, `repo`, `ref`), installed as `<plugin>@<marketplace>`. Cloud sessions: the `marketplace add "$PWD"` form is documented with its precondition (the project root holds a marketplace manifest listing the plugin) and the failure mode without it | A concrete tag would be one more literal to track. The repository has no marketplace manifest and cannot add one under its current name (E-1) | advisor-reviewed (D-2, E-1) |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| The unmodified `workflow-status` never prints a `Plugin version` line | No such field in its Result template | Red run | Grader rewrite |
| A model copies a literal template value into its Result | Existing Result fields are copied (for example the `Status` enum) | Green 3/3 | Flaky grader |
| `extraKnownMarketplaces.<m>.source.ref` is where a github marketplace pin lives | Claude Code settings schema (`extraKnownMarketplaces`, `source: github`, `ref`: "Git branch, tag or full …") | Settings docs | The warning stays silent (fail-quiet), and the field still shows the version |
| Lint check 1 already enforces semver | `scripts/lint_plugin.py` `check_manifest`: `plugin.json version is not semver` | Mutant | — |

## 3. Public API Contract

### 3.1 Module Structure

```
.claude-plugin/plugin.json                      # MODIFIED — version 1.4.1
scripts/lint_plugin.py                          # MODIFIED (additive) — check 11 `plugin-version contract:`
skills/agentic-backlog/SKILL.md                 # MODIFIED — Result template: last line `- **Plugin version:** 1.4.1`
skills/workflow-status/SKILL.md                 # MODIFIED — Result template last line; mismatch-warning rule
README.md                                       # MODIFIED — install by tag; Cloud sessions section; tick Result field list; lint check list
CLAUDE.md                                       # MODIFIED — lint bullet lists check 11
evals/workflow-status-reads-event-log/graders/plugin-version.md   # NEW — grader only
specs/plugin-version-report/red-green.md        # NEW — evidence
```

### 3.2 Types and Enums

```python
# scripts/lint_plugin.py (check 11)
PV_PREFIX = "plugin-version contract: "
PV_FIELD = "- **Plugin version:** "                 # exact line prefix inside each Result block
PV_RESULT_BLOCKS = {                               # skill file -> Result heading
    "skills/agentic-backlog/SKILL.md": "## Agentic Backlog Tick Result",
    "skills/workflow-status/SKILL.md": "## Workflow Status Result",
}
PV_MISMATCH = "plugin version mismatch: running <running>, project pins <ref>"
PV_GRADER_GLOB = "evals/*/graders/plugin-version*.md"
PV_README_HEADING = "Cloud sessions"               # a README heading line containing it (## or ###)
PV_README_FIELD = "`Plugin version`"               # must be on the README line that contains `Next wakeup` (tick Result field list)
```

### 3.3 Error Model

Check 11 problem messages, all prefixed with `plugin-version contract: `:

| Condition | Message (after the prefix) | Reported at |
|---|---|---|
| A Result block has no line starting with `PV_FIELD` before its closing fence | `Result block '<heading>' has no '- **Plugin version:** <version>' line` | the skill file, the heading line |
| The value after `PV_FIELD` ≠ `plugin.json` version | `Plugin version '<value>' does not match plugin.json '<version>'` | that line |
| The `Plugin version` line is not the last field line of the block | `'Plugin version' must be the last field of '<heading>'` | that line |
| No file matches `PV_GRADER_GLOB` | `no eval grader named plugin-version*.md` | `evals/` |
| A matching grader does not contain `re.escape(version)` | `grader does not encode plugin version '<version>'` | the grader file |
| `PV_MISMATCH` is not in `skills/workflow-status/SKILL.md` | `missing mismatch message '<PV_MISMATCH>'` | the skill, line 1 |
| No README heading line contains `Cloud sessions` | `README has no 'Cloud sessions' section` | README, line 1 |
| No README line contains both `Next wakeup` and `PV_README_FIELD` (the tick Result field list) | `README tick Result field list does not name 'Plugin version'` | README, line 1 |

When `plugin.json` cannot be read, or its version is empty, check 11 skips the equality and grader checks (check 1 already reports it) and still runs the presence checks.

### 3.4 Primary API

```
- **Plugin version:** 1.4.1
```

The last line of both Result templates. A skill that emits the Result copies the value verbatim from its template.

`workflow-status`, in its config-reading step, reads `.claude/settings.json` in the project, if it exists. If an `enabledPlugins` key starting with `claude-sdd-tools@` is `true`, it takes `<marketplace>` from that key and looks at `extraKnownMarketplaces.<marketplace>.source`. Only if that source has `source: "github"` and a `repo` whose part after `/` is `claude-sdd-tools` (the marketplace is this plugin's own repository) does it read its `ref`. If that is a tag-form ref and, without a leading `v`, differs from the running version, it adds this line to **Needs human attention**:

```
plugin version mismatch: running <running>, project pins <ref>
```

In every other case it adds nothing.

### 3.5 Configuration

N/A — no new configuration key.

### 3.6 Configuration Validation Rules

N/A.

### 3.7 Configuration Logging Format

N/A.

## 4. Behavioral Contract

### 4.1 Core Flows

- **Tick:** the tick Result ends with `- **Plugin version:** 1.4.1`.
- **workflow-status:** the Result ends with the same line, and the mismatch rule (§3.4) runs.
- **Release:** step "bump" changes these three in one step: `plugin.json`, both literals and the grader escape `1\.4\.1`. Lint check 11 reaches 0 only when all of them agree.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | Stale cache serving 1.3.0 or 1.4.0 skill text | No `Plugin version` field (≤ 1.4.0) or an old value: visible in the Result |
| EC-2 | Settings pin a branch or a sha, or a directory marketplace (`$PWD`) | No mismatch line; the field shows the running version |
| EC-3 | Tag-form ref `v1.4.1` and running `1.4.1` | No mismatch line (the leading `v` is ignored) |
| EC-4 | `.claude/settings.json` missing or not JSON | No mismatch line; not an error |
| EC-5 | Next release bumps `plugin.json` only | Check 11 reports both literals and the grader |
| EC-6 | The grader file is deleted | Check 11: `no eval grader named plugin-version*.md` |
| EC-7 | Output `Plugin version: 1.4.10` | The grader does not match |

### 4.3 Concurrency and Thread Safety

N/A — static text and a lint check.

### 4.4 Shutdown and Lifecycle

N/A.

## 5. Non-Functional Requirements

N/A — no NFRs specified. The cost guard: no new smoke case.

## 6. Internal Mapping

N/A.

## 7. Explored and Discarded

- **Read `plugin.json` at run time:** discarded. The eval sandbox denies the Read, and the value would describe the repository, not the skill text that ran.
- **A new smoke case:** discarded. One grader added to an existing case costs nothing extra per smoke run.
- **Detecting branch and sha pins as mismatches:** discarded. The pinned commit cannot be compared offline; the field covers it.
- **CHANGELOG:** discarded; the repository has none.

## 8. Implementation Notes

### 8.1 Critical Behaviors

- **Check 11** is additive. It goes after check 10, with one docstring item `11.` and one call right after `check_test_summary_contract(root)` in `main()`. It reads every file from `root`. Raw, case-sensitive substring matching. The Result block ends at its closing ```` ``` ```` fence.
- **Red list on the unmodified tree** (plugin.json still `1.4.0`; check 11 added): exactly **6** problems:
  1. no `Plugin version` line in the agentic-backlog Result;
  2. no `Plugin version` line in the workflow-status Result;
  3. `no eval grader named plugin-version*.md`;
  4. `missing mismatch message …`;
  5. `README has no 'Cloud sessions' section`;
  6. `README tick Result field list does not name 'Plugin version'`.

  After the grader file is added for the eval red run (pattern `1\.4\.1`, plugin.json still `1.4.0`), problem 3 becomes `grader does not encode plugin version '1.4.0'`, so the count stays 6.
- **Eval red:** add the grader file first, with the pattern for `1.4.1`, and run the case once on the unmodified skill (`--keep-temp`). The new grader fails, and the existing graders' results are recorded (expected to pass). Save the final message.
- **Eval green:** 3/3 after all edits **and after the docs sweep**, with `--keep-temp`. Save the final messages.
- **Mutants** (temp copies):
  - plugin.json `1.4.x` → caught by check 1 (semver);
  - one literal `1.4.0` → caught by check 11;
  - the grader escape changed → caught;
  - the grader deleted → caught;
  - the `Plugin version` line moved above another field → caught;
  - the mismatch message removed → caught.
- **Every review fix that changes behaviour is recorded in this spec and in the plan's assumptions before the Implement Result.**
- **Grader pattern (single source):**

  ```
  (?:^|\n)[^\n]*Plugin version[:*` \t]*1\.4\.1(?![0-9]|\.[0-9])
  ```

  Flags `i`. Checked offline: the bold form, the backtick form and a trailing period match; `1.4.10`, `1.4.1.2`, `11.4.1`, `1.4.0` and `plugin version mismatch: running 1.4.0, project pins v1.4.1` do not.
- **Grader offline table:** Python `re` and Node `RegExp` over these samples:
  - `- **Plugin version:** 1.4.1`
  - ``Plugin version: `1.4.1` ``
  - `Plugin version: 1.4.1.`
  - `Plugin version: 1.4.10` (no)
  - `Plugin version: 1.4.1.2` (no)
  - `Plugin version: 1.4.0` (no)
  - `Plugin version: 11.4.1` (no)
  - `plugin version mismatch: running 1.4.0, project pins v1.4.1` (no)
  - `1.4.1` on a different line from `Plugin version` (no)
  - and the real red output.

### 8.2 Dependency Initialization

N/A.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| Skills | Result template last line; workflow-status mismatch rule | `skills/agentic-backlog/SKILL.md`, `skills/workflow-status/SKILL.md` |
| README | The "Key fields" table of Result blocks (near the `workflow-status` row) is **not** changed: it lists key fields only. Install by tag `vX.Y.Z` (releases tagged on `main`); "Cloud sessions" section with `claude plugin marketplace add "$PWD" && claude plugin install <plugin>@<marketplace>` in the environment's setup script, with its precondition (the project root holds a marketplace manifest listing the plugin) and failure mode (decision 9, E-1), and the note that a stale cache shows in `Plugin version`; `` `Plugin version` `` in the tick Result field list; check 11 in the lint list | `README.md` |
| CLAUDE.md | Lint bullet lists check 11 | `CLAUDE.md` |
| Evidence | Lint red/green, mutants, grader table, eval red/green, smoke, Criteria | `specs/plugin-version-report/red-green.md` |

## 9. Spec Validation Checklist

- [x] Every requirement uses RFC 2119 keywords (MUST/SHOULD/MAY)
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range (none)
- [x] Every error type specifies when it is returned
- [x] Every public function specifies its error conditions
- [x] No vague qualifiers remain
- [x] No undefined terms
- [x] No TBDs remain
- [x] No contradictions between sections
- [x] The spec is self-contained
- [x] All edge cases are explicitly addressed
- [x] All explored alternatives are documented

## Appendix A. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | triage | Method | SDD | advisor-reviewed | Routing notes: version source vs. sandbox, bold-form grader, grader tied to plugin.json, narrow warning, semver mutant, stale literals |
| D-2 | 1+2 | Problem, criteria, design (batched; small item) | Decisions 2–9 | advisor-reviewed | Fixes: exact key path and tag-only rule for the warning; trailing-period lookahead; escaped version and at least one grader; single bump step; grader-only addition to the existing case; README field list updated; `vX.Y.Z` placeholder |
| E-1 | impl | Review 5-1/5-2 (HIGH): README install-by-tag pointed at a marketplace manifest this repo lacks; Cloud sessions command had an unstated precondition | Option 1 (add `.claude-plugin/marketplace.json`) rejected after `claude plugin validate` refused the reserved plugin name `claude-sdd-tools`; README rewritten (decision 9), mismatch rule documented as unable to fire for current installs (decision 7); plugin name flagged for a human decision | advisor-reviewed | Verified with `claude plugin validate` on a temporary copy; nothing registered in the user's configuration |
| D-3 | 3 | Spec review | Grader pattern fenced and separator-class based; mismatch rule limited to this plugin's own github repo; README field-list check scoped to the `Next wakeup` line; full stale-literal sweep; Key fields table unchanged | advisor-reviewed | — |

Stale `1.4.0` literals (full sweep including hidden directories, excluding `specs/`, `odd/`, `docs/`, `evals/results/`, `.agentic-backlog/`): `.claude-plugin/plugin.json` (bumped by this item); README line 729 and `skills/agentic-backlog/SKILL.md` gate step 1 ("Result blocks written by 1.4.0 and earlier") are historical and stay. No marketplace manifest exists in the repository (and none can be added under the current plugin name, E-1); no eval fixture carries a version.

## Appendix B. Open Questions for the Requester

None.
