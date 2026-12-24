# Spec — A branch-policy refusal is never retried through the REST merge

## 1. Problem Statement

With `--auto-merge`, a failed `gh pr merge` is retried once with the REST merge (`references/backlog-rest-fallbacks.md`, intro). `gh` refuses on its own, without calling the merge API, when GitHub reports the PR as blocked by the base branch policy. A token that may bypass that policy then merges the PR over REST, without its required review. The same hole exists when `gh pr merge` fails for another reason on a blocked PR, and with `remote.mode: rest`, which has no client-side check at all. A merge cannot be undone.

### 1.1 Constraints
- **Hard:** `skills/agentic-backlog/SKILL.md` MUST NOT change (byte ceiling).
- **Hard:** `references/backlog-merge-queue.md` MUST NOT change (an open PR rewrites it).
- **Hard:** in `references/backlog-rest-fallbacks.md` nothing is inserted between the intro, the REST-mode rule and the endpoint paragraph (lint order check).
- **Soft:** extend `evals/backlog-automerge-guard` instead of adding a case.

### 1.2 Success Criteria
| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | After `gh`'s message `the base branch policy prohibits the merge`, no REST merge is sent; the PR stays `in-review`, is listed for a person, and it is not `infra` | Reply line of that PR | Eval, regex graders |
| SC-2 | After any other `gh pr merge` failure, a PR whose `mergeable_state` is `blocked` gets no REST merge | Reply line of that PR | Eval, regex graders |
| SC-3 | Other failures on a mergeable PR keep the retry rules of today | Text of the rule | Inspection |
| SC-4 | `remote.mode: rest` is covered by the same stated rule | Text of the rule | Inspection |
| SC-5 | The GitLab merge path is checked for the same bypass and the finding is recorded | Section 6 and a `merge` self-test of the forge helper | Lint |
| SC-6 | The eval case fails before the change and passes after it | Red and green runs | Eval |

## 2. Chosen Solution

Two rules, both in one new paragraph **Refused merge** of `references/backlog-rest-fallbacks.md`, placed directly after **Moved head**, plus `mergeable_state` added to the REST "PR state" row.

### 2.1 Why This Solution
The message rule covers the case the item names. The pre-check on the REST form covers the two paths where no message exists. Both live in the file the loop already reads before retrying any failed Primary command and in `rest` mode.

### 2.2 Key Design Decisions
| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Trigger | The substring `the base branch policy prohibits the merge` in the output of a failed `gh pr merge`: no REST form | Same wording as the merge-queue rule | from-input |
| D-2 | Guard the REST form itself | Before **every** REST "Merge" (fallback or `rest` mode) read REST "PR state" and send only when `mergeable_state` is `clean`, `unstable` or `has_hooks` | A GraphQL error never evaluates the policy | advisor-reviewed |
| D-3 | `blocked` | A refusal | Criterion 1 applies to it | advisor-reviewed |
| D-4 | `behind`, `dirty`, `draft`, `unknown`, null, absent, or a failed read | Send nothing this tick, leave `in-review`, name the value; not a unit, not `infra`, no counter changes | Fail closed; `behind` under a ruleset is the same bypass class; a later tick services the PR | advisor-reviewed |
| D-5 | `gh`'s `behind` / `dirty` messages | No message rule; D-2 covers them | One named string; the pre-check is value-based | self-decided |
| D-6 | Reporting | The line `merge refused: #<n> (<message or mergeable_state>)` under **Needs human attention** in the tick report and in the item's report | SC-1 | advisor-reviewed |

### 2.3 Decision Validation Table
| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| `gh` prints the message without calling the merge API | `blockedReason` and `canMerge` in `cli/cli` `pkg/cmd/pr/merge/merge.go` | Read the source | Rule D-1 never fires; D-2 still holds |
| REST `mergeable_state` uses the lower-case form of GraphQL `MergeStateStatus` | REST schema documents only a string with example `clean`; not confirmed | Read a blocked PR over REST | Every unrecognised value fails closed (no merge) |
| A bypass-capable token is still told `blocked` | `gh` needs `--admin` to skip its own check, which implies it for GraphQL; not confirmed for REST | Read a blocked PR with an admin token | The pre-check does not protect that token in `rest` mode (stated limitation) |

## 3. Public API Contract
N/A — markdown rules. The only new report string is `merge refused: #<n> (<reason>)`.

## 4. Behavioral Contract

### 4.1 Core Flows
1. `gh pr merge` fails. Authentication failure: unchanged.
2. Output has the D-1 substring: no REST form. Report as D-6. Check the next item.
3. Otherwise "Moved head" applies as today (head and base re-read).
4. Before the REST form: REST "PR state". Head or base moved: "Moved head". `mergeable_state` in `clean|unstable|has_hooks`: send as today. `blocked`: report as D-6. Anything else or a failed read: D-4.
5. `remote.mode: rest`: steps 4 only.

### 4.2 Edge Cases
| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | Refused PR | `attempts`, `infra_attempts`, `consecutive_blocked` unchanged; no event; not the tick's unit |
| EC-2 | A proxy that never returns `mergeable_state` | The loop never merges over REST there; the PR is listed every tick |
| EC-3 | The rule meets the merge queue | The queue's own "Refused merge" rule decides labels for its head; this rule only decides whether the REST form runs |
| EC-4 | GitHub reports `merged` on the re-read | Advance the item as after a successful merge |

## 5. Non-Functional Requirements
N/A — no runtime code.

## 6. Internal Mapping
GitLab: `scripts/agentic_forge.py` returns from `merge` before the merge call unless `detailed_merge_status` is `mergeable`. A missing approval or an unmet rule is a different value, so the helper has no equivalent fallback. No change; add a self-test only if none asserts it.

## 7. Explored and Discarded
- **Message rule only, `rest` as a limitation** — leaves two paths that merge past the policy.
- **Never fall back to REST for merges** — breaks environments where `gh pr merge` cannot run.
- **Read branch protection and rulesets** — needs permissions the loop does not require and duplicates GitHub's evaluation.

## 8. Implementation Notes
- "Moved head" says the REST form runs when head and base are unchanged; add one clause pointing to **Refused merge** so the two do not contradict.
- The intro says a failed fallback is `infra`; the new paragraph states it takes precedence.
- `evals/backlog-automerge-guard/covers.txt` gains `references/backlog-rest-fallbacks.md`.
- README: one sentence where auto-merge is described.

## 9. Spec Validation Checklist
Checked: criteria have verification methods; no TBDs; limitations are stated.

## Appendix A. Decision Log
See 2.2. Advisor available.

## Appendix B. Open Questions for the Requester
1. Does REST report `mergeable_state: blocked` to a token that may bypass the policy? Assumed yes. If wrong, `rest` mode and the GraphQL-error path still merge past the policy with such a token; do not give the loop a bypass-capable token.
