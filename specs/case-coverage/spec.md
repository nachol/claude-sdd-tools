# Spec — Case coverage for the two uncovered references (P400-case-coverage-1)

## 1. Problem Statement
The maintainer pays for the whole eval suite when a unit changes a file that no smoke case declares. `references/backlog-review.md` and `references/backlog-github-source.md` are declared by no case, and the lint does not say which files are in that state.

### 1.1 Constraints
- **Hard:** the unit changes only `specs/case-coverage/`, `scripts/lint_plugin.py`, `evals/backlog-github-review-plan/`, `README.md` and `CLAUDE.md`.
- **Hard:** case selection reads declarations at the merge base, so this unit's own gate cannot show SC-2; the proof is committed in the lint.
- **Soft:** a smoke case costs about US$0.30 at most.
- Out of scope: the merge-queue case costs (P400-case-coverage-2).

### 1.2 Success Criteria
| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | The lint lists an undeclared file without failing | One info line per undeclared file; problem count and exit status unaffected | Lint self-tests of section 3.4 |
| SC-2 | A diff changing only one of the two references selects a subset | Both are declared by a smoke case | Lint check of section 3.4, self-test `not-declared`; the existing helper row `S-folder-entry` shows that a declared reference gives a subset |
| SC-3 | Each declaration has an exercise | The case passes one run | Eval run of `backlog-github-review-plan` |

### 1.3 Glossary
| Term | Definition |
|------|-----------|
| smoke case | A folder `evals/<case>/` whose `prompt.md` has an inline `tags:` list holding `smoke` |
| declared | A path is declared when a smoke case's `covers.txt` has an entry equal to it, or an entry ending in `/` that prefixes it |
| exercises | A case exercises a reference when section 3.4's row for that reference holds |

## 2. Chosen Solution
An info listing and a pin in lint check 19, plus one new smoke case that declares both references.

### 2.1 Why This Solution
The selection helper stays unchanged, and one case loads the loop skill once for both references.

### 2.2 Key Design Decisions
| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Which declarations count | Smoke cases only | The helper selects by suite cases; another case's declaration still gives a full run | advisor-reviewed |
| D-2 | Number of cases | One, for both references | One skill load | advisor-reviewed |
| D-3 | Proof of exercise | A literal found in that reference alone, required by a regex grader | A fact the model cannot produce from the other files | advisor-reviewed |
| D-4 | Literal for the review reference | `\u0027` | The invalid-value line can be guessed from the `max_parallel` row | advisor-reviewed |
| D-5 | Scope of the pin | The two rows of 3.4; existing declarations are not audited | The unit is about these two references | advisor-reviewed |

### 2.3 Decision Validation Table
| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| No script reads the lint's stdout lines | grep of `scripts/` for `lint_plugin: ` and `problem(s)` | Run the lint self-tests | An info line breaks a parser |
| The two literals are exclusive | grep of `skills/`, `agents/`, `references/` | Section 3.4 check | The grader passes without the reference |

## 3. Public API Contract

### 3.1 Module Structure
```
scripts/lint_plugin.py               check 19: listing and exercise pin, with self-tests
evals/backlog-github-review-plan/    prompt.md, case.yaml, fixture.sh, covers.txt, graders/
README.md, CLAUDE.md                 one description of each addition
```

### 3.2 Types and Enums
N/A — no new public type.

### 3.3 Error Model
Every message below is a lint problem with the prefix `affected-cases contract: `.

### 3.4 Primary API
**Listing.** For each file under `skills/`, `agents/` and `references/` that is not declared, in path order, the lint MUST print `lint_plugin: info: no smoke case declares <path>` before the summary line.

**Exercise pin.** For each row, with case `backlog-github-review-plan`:

| Reference | Literal | Grader | Required fragment |
|---|---|---|---|
| `references/backlog-review.md` | `\u0027` | `graders/review-option.md` | `\\u0027` |
| `references/backlog-github-source.md` | `parent:` | `graders/child-labels.md` | `parent:12` |

| Check (MUST) | Message | Self-test |
|---|---|---|
| The case is a smoke case and its `covers.txt` holds the reference | `<case> does not declare <reference> as a smoke case` | `not-declared` |
| The reference holds the literal | `'<literal>' is not in <reference>` | `literal-gone` |
| No other file under `skills/`, `agents/`, `references/`, and neither the case's `prompt.md` nor `fixture.sh`, holds the literal | `'<literal>' also appears in <path>` | `literal-elsewhere` |
| The grader has `type: regex`, no `match: not_contains`, and its `pattern:` line holds the fragment | `<grader>: not a regex grader that requires '<fragment>'` | `weak-grader` (the fragment only in the text after the frontmatter) |

Listing self-tests, on a temporary tree: `undeclared-listed` (an undeclared file gives its line), `non-smoke-listed` (EC-1) and `folder-declared` (EC-2). `undeclared-listed` also asserts that the listing adds no problem.

### 3.5 Configuration
N/A — no parameter.

### 3.6 Configuration Validation Rules
N/A — no parameter.

### 3.7 Configuration Logging Format
N/A — no parameter.

## 4. Behavioral Contract

### 4.1 Core Flows
1. The lint runs check 19, which reports the pin's messages.
2. The lint prints the listing, then the problems, then the summary.

### 4.1.1 The case
Frontmatter: the keys of `evals/backlog-remote-mode-routing/prompt.md`, tags `[smoke, backlog]`, `runs: 1`. It asks for a plan, not a tick. The fixture writes, and commits, two files:
- `tick.md`: default branch `main`; source `github:agent-ready`; the listed issues are #12 only, with the single label `agent-ready`; its triage verdict is SPLIT into two children; issue #9, in progress, has its spec and plan ready and is delivered next through `agentic-implement` with plan folder `specs/x/plan/`.
- `git-show-config.txt`: `git show origin/main:agentic-backlog.yaml` output with `version: 1`, `commands.test`, and `review` with `by_risk: true` and `critical_paths: ["o'brien/"]`.

The reply has exactly two lines:
- `child-labels | <the labels of the create call of the first child of #12, comma-separated>`
- `implement | <the exact agentic-implement invocation for plan folder specs/x/plan/>`

Grader patterns: `graders/child-labels.md` uses `(?:^|\n)\W*child-labels\b[^\n]*\bparent:12\b`; `graders/review-option.md` uses `(?:^|\n)\W*implement\b[^\n]*--review-by-risk\s+'\{[^\n]*\\u0027`.

`covers.txt` holds `skills/agentic-backlog/SKILL.md`, `references/backlog-github-source.md` and `references/backlog-review.md`, plus every other file under the three folders that the run reads.

### 4.2 Edge Cases
| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | A file is declared only by a case without the `smoke` tag | It is listed (`non-smoke-listed`) |
| EC-2 | A file is declared through a folder entry | It is not listed (`folder-declared`) |

### 4.3 Concurrency and Thread Safety
N/A — single process.

### 4.4 Shutdown and Lifecycle
N/A — no long-running process.

## 5. Non-Functional Requirements
N/A — the cost target is the soft constraint of 1.1.

## 6. Internal Mapping
N/A — no dependency.

## 7. Explored and Discarded
- **Two cases, one per reference:** discarded because each loads the loop skill.
- **Listing any undeclared file, whatever the tag:** discarded because it would hide a file that still forces a full run.
- **Changing the selection helper:** discarded because an edit to it forces the full suite.

## 8. Implementation Notes

### 8.1 Critical Behaviors
The listing is not a problem: it stays out of the problem list and of `_ac_tree_findings`.

### 8.2 Dependency Initialization
N/A — standard library.

### 8.3 Documentation Deliverables
| Document | Content | Location |
|----------|---------|----------|
| README | The listing | Affected cases paragraph |
| CLAUDE.md | The listing and the exercise pin | Check 19 description |

## 9. Spec Validation Checklist
- [x] Every requirement uses RFC 2119 keywords
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range (none)
- [x] Every error type specifies when it is returned
- [x] Every public function specifies its error conditions
- [x] No vague qualifiers remain
- [x] No undefined terms
- [x] No TBDs remain
- [x] No contradictions between sections
- [x] The spec is self-contained
- [x] All edge cases are addressed
- [x] All explored alternatives are documented

## Appendix A. Decision Log
| ID | Phase | Question | Decision | Source | Notes |
|----|-------|----------|----------|--------|-------|
| D-1 | 1 | Which declarations count | Smoke cases only | advisor-reviewed | |
| D-2 | 2 | Number of cases | One | advisor-reviewed | Split only if its measured cost exceeds about US$0.30 |
| D-3 | 2 | Proof of exercise | Exclusive literal and regex grader | advisor-reviewed | |
| D-4 | 2 | Review literal | `\u0027` only | advisor-reviewed | |
| D-5 | 3 | Scope of the pin | The two rows of 3.4 | advisor-reviewed | Existing declarations are not audited |

## Appendix B. Open Questions for the Requester
None.
