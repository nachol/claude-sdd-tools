# Scoped verification

The delivery never runs the full test suite: it runs the lint plus the tests that are new or changed in the unit, and the loop's quality gate runs the only full suite.

- **Baseline.** The pre-flight check records `git rev-parse HEAD` as the baseline.
- **New or changed tests.** The test files or test cases that `git diff --name-only <baseline>` lists as added or modified, plus untracked test files this run created, excluding the pre-existing uncommitted changes noted at pre-flight. A file is a test by the project's own test layout and naming (for example `*_test.go`, `test_*.py`, `*.test.*`, `*.spec.*`, a test directory, or one case folder under `evals/`).
- **Scoped command.** The project's test command restricted to those tests. When there are none, the scoped command is `none` and its counts are `0 passed, 0 failed, 0 skipped`.
- **Lint.** The project's static-analysis or lint command, detected as `implement-agent` step 4 detects it; `none` when the project has none.
- **Plan items that ask for the full suite.** A Done-when or Delivery Checklist item that asks for the full test suite is verified with the scoped verification instead and reported as `deferred to gate`: never as passed, never as failed.
- **Every test-agent launch.** Every launch of test-agent in the delivery (per step or at Green, for review fixes, and for Agent Failure re-runs) requests Scoped verification mode with this baseline.
- **Outside the loop.** When no loop quality gate follows (a human or another agent invoked this skill directly), the invoker runs the full suite; this skill still does not.

