# Spec — Untracked Python bytecode does not block the gate

## 1. Problem Statement
`scripts/agentic_gate.py run` refuses any change outside `.agentic-backlog/` with exit 4, which the loop counts as `infra` and retries unchanged. In the benchmark pilot of 2027-01-02 (version 1.10.0, task `pilot-holds`) an untracked `__pycache__/` in a project that does not ignore it did this three times and blocked a finished unit with no verdict.

### 1.1 Constraints
- **Hard:** a modified tracked file and an untracked source file MUST still fail the gate.
- **Hard:** `references/backlog-quality-gate.md` stays at or below 14497 bytes; `skills/agentic-backlog/SKILL.md` stays below the core ceiling. This change only removes the words "(the tree is clean)" from the exit 3 row of the reference, because a bad config with a dirty tree is now exit 3.
- **Soft:** reuse the loop's existing verdicts.

### 1.2 Success Criteria
| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | Untracked bytecode does not stop a run | verdict `pass` on a temporary repository | test: self-test `f19-build-cache` |
| SC-2 | Untracked source and modified tracked files fail | verdict `code_failure` | test: self-test `f19-dirty-tree` |
| SC-3 | A dirty tree is reported with the paths and is not `infra` | exit 1 and not `infra`, so no unchanged infra retry applies; one `reason` line names the paths; no project command runs | test: self-test `f19-dirty-tree` |

### 1.3 Glossary
| Term | Definition |
|------|-----------|
| build cache | a file that matches `**/__pycache__/*.pyc`; no other file |

## 2. Chosen Solution
`run` adds the line `**/__pycache__/*.pyc` to the repository's git exclude file before it checks the tree. git then treats untracked build caches as ignored. A tree that is still dirty gives a `code_failure` verdict instead of exit 4.

### 2.1 Why This Solution
One exclude line covers the gate's tree check and every other git command of the loop that reads or stages untracked files, with no new loop text. `code_failure` already leads to one fix pass and then a block, so the same tree is not retried as an environment failure.

### 2.2 Key Design Decisions
| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Which files are caches | `**/__pycache__/*.pyc` only | the one observed case; a source file in that folder still fails | advisor-reviewed |
| D-2 | Mechanism | git exclude file | also covers `git add -A` and the tick-start clean-tree check | advisor-reviewed |
| D-3 | Dirty tree result | `code_failure`, empty `decided_by` | existing fix-pass path; no new verdict | advisor-reviewed |
| D-4 | Merge in progress | stays exit 4 | salvage-and-restore clears it, so a retry helps | from-evidence |

### 2.3 Decision Validation Table
| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| Bytecode is the only cache that blocked a run | the pilot report in the input | a gate reason that names another cache | that cache fails the gate with its path in the reason |

## 3. Public API Contract
### 3.1 Module Structure
- `scripts/agentic_gate.py` — the change and its self-tests.
- `scripts/lint_plugin.py` — the new case name in the pinned case list, and the pinned reference line "With `decided_by` empty, hand over the verdict's `reason` and `report` lines."
- `specs/gate-script/spec.md` — amended where it states the old behaviour.
- `references/usage-log.md` — the `verifier` row of Gate causes.
- `references/backlog-quality-gate.md` — the exit 3 row.
- `README.md` — what the gate does with the tree.

### 3.2 Types and Enums
N/A — no new type, verdict or exit code.

### 3.3 Error Model
| Condition | Result |
|-----------|--------|
| a merge in progress | exit 4, as before |
| a change outside `.agentic-backlog/` that git does not ignore | exit 1, verdict `code_failure`, reason `the tree is not clean: <entries>` |
| the exclude file cannot be read or written | the run goes on without the line; the tree check decides |

`<entries>` are the first 20 `git status --porcelain` entries (status code and path), joined with `, `. More entries add ` and <n> more`.

### 3.4 Primary API
The command line does not change. `check-commands` MUST NOT write the exclude file.

### 3.5 Configuration
N/A — no new key.

### 3.6 Configuration Validation Rules
N/A — no new key.

### 3.7 Configuration Logging Format
N/A — no new key.

## 4. Behavioral Contract
### 4.1 Core Flows
1. `run` refuses a merge in progress (exit 4).
2. `run` appends `**/__pycache__/*.pyc` as its own line to the file `git rev-parse --git-path info/exclude` names, creating the file and its folder when absent. When the file already has that line, `run` does not change it. The line stays after the run. The file can lack a final newline; the pattern still gets its own line.
3. `run` fetches and reads the config as before.
4. A dirty tree ends the run with the `code_failure` verdict before the catch-up merge and before any project command.

The loop handles that verdict as every `code_failure` with an empty `decided_by`: the fix agent gets `reason` and `report`, and the gate cause reason is `verifier`. A dirty tree therefore uses the unit's one fix pass, and a second dirty tree blocks the unit.

### 4.2 Edge Cases
| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | `__pycache__/*.pyc` at the root or nested in an untracked folder that holds nothing else | the run goes on |
| EC-2 | another file inside `__pycache__/` | `code_failure` |
| EC-3 | a tracked `.pyc` under `__pycache__/` is modified | `code_failure` |
| EC-4 | a `.pyc` outside `__pycache__/` | `code_failure` |
| EC-5 | the exclude file and its folder are absent | both are created |
| EC-6 | the exclude file has no final newline | the pattern is a line of its own |
| EC-7 | a second run | the exclude file does not change |
| EC-8 | `check-commands` | the exclude file does not change |
| EC-9 | the exclude file is read-only and holds no such line | the run goes on; bytecode is a dirty tree |

Self-test `f19-build-cache` asserts EC-1 and EC-5 to EC-9; `f19-dirty-tree` asserts EC-2 to EC-4. EC-9 is skipped when the user can write a read-only file.

### 4.3 Concurrency and Thread Safety
N/A — a second run that appends the same line twice changes no result.

### 4.4 Shutdown and Lifecycle
N/A — no new process or resource.

## 5. Non-Functional Requirements
N/A — no threshold applies.

## 6. Internal Mapping
N/A — git's own ignore rules.

## 7. Explored and Discarded
- **Filtering `git status` entries in the script** — discarded because the loop's `git add -A` would still stage the caches.
- **A new `dirty_tree` verdict, or exit 3** — discarded because both need new loop text.
- **A longer cache list** — discarded because no other cache has blocked a run.

## 8. Implementation Notes
### 8.1 Critical Behaviors
- The pattern needs the `**/` prefix: without it git anchors it to the repository root.
- Use `--no-renames` in the status call, so that each NUL-terminated entry is one status code and one path.

### 8.2 Dependency Initialization
N/A — standard library and git.

### 8.3 Documentation Deliverables
| Document | Content | Location |
|----------|---------|----------|
| README | the exclude line and the dirty-tree verdict | `README.md` |
| gate-script spec | the order of the 4.1 steps, row F-19, and what `run` writes | `specs/gate-script/spec.md` |
| usage log | `verifier` row names the dirty tree | `references/usage-log.md` |
| quality gate reference | the exit 3 row does not claim a clean tree | `references/backlog-quality-gate.md` |

## 9. Spec Validation Checklist
- [x] Requirements use MUST/SHOULD/MAY where they prohibit or oblige
- [x] Every success criterion has a verification method
- [x] Every error condition states its result
- [x] No TBDs, no contradictions, alternatives have rejection reasons

## Appendix A. Decision Log
| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 2 | which files are caches | `**/__pycache__/*.pyc` | advisor-reviewed | one brief covered D-1 to D-3 |
| D-2 | 2 | how they are tolerated | git exclude file | advisor-reviewed | the advisor named one shared mechanism as one of two choices |
| D-3 | 2 | how a dirty tree ends | `code_failure` | advisor-reviewed | costs: the one fix pass, cause `verifier` |
| D-4 | 2 | merge in progress | exit 4 | from-evidence | no alternative |
| D-5 | 3 | unwritable exclude file | go on without the line | advisor-reviewed | exit 4 would be retried with no change |

## Appendix B. Open Questions for the Requester
1. Should other caches count? Assumed no. If wrong, such a file fails the gate with its path in the reason.
2. A tick that finds bytecode in a repository where `run` never ran still stops at tick start as a dirty tree. Assumed acceptable: the item asks about blocking the gate.
