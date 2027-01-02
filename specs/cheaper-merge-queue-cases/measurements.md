# Measurements — cheaper merge-queue eval cases

## Series 1 (revision 1 of the spec, closed)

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

## Series 2 (revision 2 of the spec)

Rule: mean of exactly 3 runs of `backlog-merge-queue` at most US$0.4694 (baseline mean 0.4894), each run 36/36 and with the read list of spec 3.5. Run id `2027-01-02T11-26-14-679Z`, 3 runs, content: the prompt of attempt 1.

| Run | Cost (US$) | Graders | Skill | Read list | Output tokens | Thinking tokens |
|-----|------------|---------|-------|-----------|---------------|-----------------|
| 1 | 0.4659 | 36/36 | yes | yes | 19730 | 14433 |
| 2 | 0.4619 | 36/36 | yes | yes | 21520 | 15571 |
| 3 | 0.4374 | 36/36 | yes | yes | 18651 | 13125 |

Each run also read `backlog-pr-servicing.md`, `backlog-rest-fallbacks.md` and `consultation-protocol.md`.

**Outcome: `backlog-merge-queue` is cheaper.** Mean US$0.4551, US$0.0343 below the baseline mean. `backlog-merge-queue-gitlab` is restored to `main` with no paid run. Spent on new runs: US$1.3652 of US$5.00, the gate's run not included.
