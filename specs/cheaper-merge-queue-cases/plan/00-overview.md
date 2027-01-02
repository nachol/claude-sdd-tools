# Plan — cheaper merge-queue cases, revision 2

Spec: `../spec.md`.

1. Restore `evals/backlog-merge-queue-gitlab/prompt.md` from `main`. Done when `git diff main -- evals/backlog-merge-queue-gitlab` is empty.
2. Run the command of spec 8.1 under the gate lock and add the series to `../measurements.md`. Done when 3 runs are recorded with cost, graders, files read and output tokens.
3. Apply spec 4.1 step 4 if the series fails. Done when the outcome is in `measurements.md`.
