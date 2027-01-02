# Measurements — cheaper merge-queue eval cases

## Baseline and bounds

Per case: the last 14 runs before this change, 13 of them passed.

| Case | Lowest passing (US$) | Highest passing (US$) | Bound (US$) | Read list |
|------|----------------------|-----------------------|-------------|-----------|
| `backlog-merge-queue` | 0.4666 | 0.5178 | 0.44 | `backlog-merge-queue.md`, `backlog-quality-gate.md`, `backlog-failure-handling.md`, `backlog-event-emission.md` |
| `backlog-merge-queue-gitlab` | 0.4517 | 0.5153 | 0.43 | `backlog-merge-queue.md`, `backlog-gitlab.md`, `backlog-event-emission.md` |

## Runs

| Run id | Case | Attempt | Cost (US$) | Graders | Skill | Files read | Output tokens | Thinking tokens | Meets the rule |
|--------|------|---------|------------|---------|-------|------------|---------------|-----------------|----------------|
| 2027-01-02T06-56-51-570Z | `backlog-merge-queue` | 1 | 0.4600 | 36/36 | yes | `backlog-event-emission.md`, `backlog-failure-handling.md`, `backlog-merge-queue.md`, `backlog-pr-servicing.md`, `backlog-quality-gate.md`, `backlog-rest-fallbacks.md`, `consultation-protocol.md` | 20227 | 14672 | no — the bound |
| 2027-01-02T06-58-55-543Z | `backlog-merge-queue-gitlab` | 1 | 0.4828 | 41/41 | yes | `backlog-event-emission.md`, `backlog-failure-handling.md`, `backlog-gitlab.md`, `backlog-merge-queue.md`, `backlog-pr-servicing.md`, `backlog-quality-gate.md`, `backlog-rest-fallbacks.md` | 18920 | 13792 | no — the bound |

## Total

US$0.9428 of US$6.

## Attempts

| Attempt | Change in the prompts | Result |
|---------|-----------------------|--------|
| 1 | The three added paragraphs in each `prompt.md` | failed: both cases over their bound |
| 2 | not run | see below |

Attempt 2 was not run. It may change only the second and third added paragraphs and the wording around the command list. The GitLab run is US$0.0528 over its bound and above that case's baseline mean of US$0.4787. In the two baseline traces read for this unit, thinking was about 15k tokens per run; in attempt 1 it was 14672 and 13792. The reply was shorter than in those traces, and each run still took 12 turns.

## Outcome

`BLOCKED`. Neither case met its bound, so the added paragraphs are not shown to make a case cheaper. SC-5 is shown by the gate's cost lines, not here.
