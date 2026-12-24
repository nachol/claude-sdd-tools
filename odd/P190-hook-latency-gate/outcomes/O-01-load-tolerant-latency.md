# O-01 — Load-tolerant hook latency check

**Map:** `../map.md`   **Depends on:** none   **Risk:** high

## 1. Outcome

The lint's two hook latency checks pass on an unchanged tree while the CPUs are saturated, still fail when the hook is delayed by 100 ms, and take their rule from one definition.

**The rule, and what it loosens** (each change is deliberate):

| | Before | After |
|---|--------|-------|
| Measure | median of the samples | fastest sample: a row passes at the first sample under the limit, then stops sampling |
| Limit | 50 ms | **110 ms** (a sample passes when it is `< 110.0`) |
| Samples per row | always 3 | **at most 60** |
| Row that cannot be measured | passes in the harness (`None` is ignored) | fails |

## 2. Acceptance Criteria

All tests are rows of one new file, `odd/P190-hook-latency-gate/outcomes/evidence/latency_load_contract.py` (the **Runner**), written before the implementation. "Both checks" = `scripts/loop_guard_selftest.py` (the **harness**) and `odd/P160-hooks/outcomes/evidence/wired_hook_homepath.py` (the **wired runner**). Temporary copies are built from the working tree, uncommitted files included. In each row that uses copies, an unmodified copy must first pass both checks (**control**); if it does not, the row fails.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the unchanged tree and `2 * CPU count + 1` busy processes **When** both checks run 5 times in a row, each run under the 30 s timeout the lint gives it, and then `scripts/lint_plugin.py` runs once **Then** all 10 check runs exit 0, and the lint run finishes with no `self-test gate:` and no `wired gate:` finding | Test: Runner › `saturated-pass` |
| AC-2 | **Given** a temporary copy whose hook sleeps 100 ms at start **When** both checks run on it quiet **Then** each exits 1 with a line that has `FAILED` and `fastest of 60 samples <x> ms >= 110 ms`; **when** they run saturated **Then** each exits 1 with that text or hits the 30 s timeout (a failure in the lint too); **when** the lint runs on it once, quiet **Then** it exits non-zero, and its `self-test gate:` finding and its `wired gate:` finding both contain that text | Test: Runner › `slow-fails` |
| AC-3 | **Given** a temporary copy whose hook exits 0 on the first call for a payload and 3 on later calls (harness), or always exits 3 (wired runner) **When** each check runs **Then** it exits 1, no harness allow case prints `<id>: ok`, and the wired runner prints `clean: FAILED` | Test: Runner › `unmeasurable-fails` |
| AC-4 | **Given** a temporary copy in which only `LATENCY_LIMIT_MS` in the harness is changed, to `1.0` **When** both checks run **Then** both fail on latency; **and given** a copy without the harness file **When** the wired runner runs **Then** it exits non-zero and does not print `wired: ok`; **and** the harness assigns the limit and the sample count once each, and the wired runner assigns neither | Test: Runner › `one-rule` |
| AC-5 | **Given** the harness, loaded by file path, has the constants 110.0 and 60 **When** `check_latency` gets a run that takes 120 ms twice and then returns at once **Then** it passes with 3 samples; **when** every run takes 120 ms **Then** it fails after exactly 60 samples; **when** a run reports an error **Then** it fails at that sample | Test: Runner › `rule-bounds` |
| AC-6 | **Given** the Runner has its busy processes running **When** it receives SIGTERM, or a row raises **Then** it exits non-zero and none of its busy processes is alive 5 s later | Test: Runner › `busy-cleanup` |

Failure paths: AC-2 to AC-6. Before the implementation:
- AC-1, AC-3 (harness part), AC-4 and AC-5 must fail.
- AC-2 fails on the limit text only: both checks already reject the slowed hook, at the old limit.
- AC-6 passes by design: it tests the Runner itself, which is written first.

## 3. Scope

**In:**
- The rule, defined in `scripts/loop_guard_selftest.py`; the wired runner loads it from there.
- The Runner, with its busy-process handling.
- Text of both checks that states the old rule (docstrings, comments, failure messages).

**Out:**
- The hook `scripts/loop_guard.py`, its fixtures and `scripts/lint_plugin.py`: unchanged. The Runner is **not** added to the lint.
- A new file under `scripts/` (J-5).
- `agentic-backlog.yaml`, the plugin version, the delivered cards and map of `odd/P160-hooks`.
- A guarantee above 2x saturation: 3x passed in the measurement, but it is not an acceptance criterion.

**Applies from the map:** R-1, R-2, NFR-1, A-2, A-3, Q-1, all non-goals, conventions 2.5 (fail closed; `-I -B`; standard library only).

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Configuration: limit | 110 ms | A hook delayed 100 ms costs 100 ms plus its own start, so it cannot get under 110 ms unless it runs in under 10 ms; a bare interpreter start alone took 12 ms. Lowest delayed sample measured: 137 ms. 120 ms would leave little or no margin on a machine twice as fast | decided |
| J-2 | Configuration: maximum samples | 60 | 15 is not enough. In a larger run at 3x, 15 samples left an unchanged row at a 202 ms minimum. With limit 110 and cap 60, a prototype of both checks passed 6 of 6 runs at 2x and 6 of 6 at 3x; the slowest row needed 12 and 30 samples. More samples cannot let a constant 100 ms delay through (J-1) | decided |
| J-3 | Behavior: many slow rows | After one row uses all its samples, the harness samples no further row; each later allow case is `FAILED latency not measured` | 14 rows of 60 slow samples would take minutes, and the lint stops a check at 30 s. In the prototype the slowed harness took 12 s quiet and at most 23 s saturated | decided |
| J-4 | Error model | `check_latency` decides pass or fail, and "could not measure" is a failure there | The harness ignores an unmeasurable row today; one place decides for both checks | decided |
| J-5 | Internal mapping | The one definition lives in `scripts/loop_guard_selftest.py`, not in a new module. The wired runner loads that file by path with `importlib.util`, relative to its own `__file__`; the load does not run `main` | R-2 asks for one module that both checks use, and the harness is one. A new `scripts/` path that no eval case declares would force a full paid gate run. Loading by path is needed because `-I` keeps the script's directory off `sys.path` | decided |
| J-6 | Test design: load | `2 * CPU count + 1` processes | Above 2x as required; the prototype harness took at most 10 s there, but up to 22 s of the lint's 30 s at 3x | decided |

The R-1 fallback (subtracting a bare start) was measured and is not used: the fastest bare start stays at 12 to 13 ms under load, so it discounts nothing.

## 5. Contract

```python
# scripts/loop_guard_selftest.py
# The latency rule of the hook checks: the only place that states it.
# Load only adds time, so the fastest sample is the closest to the hook's own cost. A row passes
# at the first sample under LATENCY_LIMIT_MS and fails after LATENCY_MAX_SAMPLES samples.
LATENCY_LIMIT_MS = 110.0
LATENCY_MAX_SAMPLES = 60


class LatencyResult(NamedTuple):
    ok: bool
    detail: str                  # "<x> ms", or why the row failed
    fastest_ms: Optional[float]  # None when a run failed: nothing was measured
    samples: int                 # runs made, the last one included


def check_latency(run: Callable[[], Optional[str]]) -> LatencyResult:
    """Time `run` until one sample is under the limit. `run` makes one guard call and returns
    None when the call was correct, or a short reason when it was not."""
```

`detail` values:
- pass: `<x.x> ms` (the passing sample)
- limit: `fastest of 60 samples <x.x> ms >= 110 ms`, both numbers formatted from the constants
- error: `not measured: <reason>`

### Defensive contract

```text
check_latency
  Validates:  none — internal, `run` is supplied by the two checks
  Fails with: a run that returns a reason -> ok=False, fastest_ms=None, at that sample, whatever
              earlier samples were; no sample under the limit -> ok=False after
              LATENCY_MAX_SAMPLES samples. Never returns ok=True without a correct run under
              the limit. An exception from `run` propagates
  Invariants: 1 <= samples <= LATENCY_MAX_SAMPLES; no sampling after a pass; writes nothing

loop_guard_selftest.py <repo>   (changed behavior only)
  Validates:  as before
  Fails with: a latency row that is not ok -> '<id>: FAILED latency <detail>'; allow cases after
              a row that used all its samples -> '<id>: FAILED latency not measured (an earlier
              case exceeded the limit)'; exit 1 on any FAILED
  Invariants: every allow case is measured or FAILED; exit, stdout, stderr and rule assertions
              of every case are unchanged; importing the file
              runs no check and prints nothing

wired_hook_homepath.py <repo> <scratch>   (changed behavior only)
  Validates:  as before
  Fails with: a wrong guard exit or stdout while sampling -> 'clean: FAILED <detail>'; over the
              limit -> 'clean-latency: FAILED <detail>'; harness file missing or not
              loadable -> non-zero exit; exit 1 on any FAILED
  Invariants: prints 'wired: ok' only when `clean` was measured under the limit; `argv` and
              `diff` are unchanged

latency_load_contract.py <repo> <scratch> [<row> ...]   (the Runner)
  Validates:  repo -> a directory with both checks; scratch -> an existing directory outside
              repo; row -> one of the six names (default: all)
  Fails with: bad arguments -> usage on stderr, exit 2; a failed row -> '<row>: FAILED <detail>',
              exit 1; a slowed copy whose edit did not apply exactly once -> that row FAILED;
              a control copy that fails a check -> that row FAILED; a check or lint run that times
              out -> that row FAILED, except a saturated check of `slow-fails` (AC-2)
  Invariants: repo is read-only; every guard call and check has a timeout; busy processes are
              killed and reaped in `finally`, SIGTERM and SIGINT included, and each one also ends
              by itself when its parent is gone or after a fixed deadline; output has no
              absolute path, host name or CPU count; prints 'latency-load: ok' only if every
              requested row passed
```

## 6. Steps

### Step 1 — The rule, used by the harness

**Goal:** State the measure, the limit and the sample count once, and apply them in the harness.

**File(s):** `scripts/loop_guard_selftest.py`

**Types/Signatures:** the code block of section 5, plus:

```python
# replaces _median_ms
def _latency(guard: Path, payload: str, cwd: Optional[Path]) -> LatencyResult: ...
```

**Implementation Notes:**
- Time each `run()` with `time.perf_counter()`. Check the returned reason before the elapsed time, so a wrong run never passes for being fast.
- Remove `LATENCY_MAX_MS` and `_median_ms`.
- A missing result or a non-zero guard exit is a reason. Keep the `latency <id>: <x.x> ms` line for a pass.
- Implement J-3 with state local to one harness run; only a row that reached the sample cap triggers it.
- Update the docstrings and comments that say median, 3 runs or 50 ms: point to the constants and repeat no number.

**Done-when:** Runner row `rule-bounds` passes, and the harness exits 0 on the quiet tree.

### Step 2 — The wired runner uses the same rule

**Goal:** Replace the wired runner's own median and limit with the harness's `check_latency`.

**File(s):** `odd/P160-hooks/outcomes/evidence/wired_hook_homepath.py`

**Types/Signatures:**

```python
# `path` is Path(__file__).resolve().parents[4] / "scripts" / "loop_guard_selftest.py"
def _load_latency_rule(path: Path) -> ModuleType: ...
```

**Implementation Notes:**
- Remove `LATENCY_MAX_MS` and the 3-sample loop.
- A non-zero guard exit or any stdout is a reason. Keep `clean-latency: <n> ms` for a pass.
- Update the docstrings and comments that say median, 3 runs or 50 ms: point to the harness and repeat no number.

**Done-when:** all six Runner rows pass; `python3 -I scripts/lint_plugin.py` exits 0; a search of both files for `median`, `50 ms` and `LATENCY_MAX_MS` finds nothing.

## 7. Delivery Record

**Delivered:** 2026-12-24   **Baseline:** `39842d1`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evidence/latency_load_contract.py` › `saturated-pass` | failed: both checks over the 50 ms limit | passed |
| AC-2 | same › `slow-fails` | failed: limit text only | passed |
| AC-3 | same › `unmeasurable-fails` | failed: harness passed rows it could not measure | passed |
| AC-4 | same › `one-rule` | failed: no shared constants | passed |
| AC-5 | same › `rule-bounds` | failed: no `check_latency` | passed |
| AC-6 | same › `busy-cleanup` | passed by design (tests the Runner) | passed |

**Files changed:** `scripts/loop_guard_selftest.py` — the latency rule and its use; `odd/P160-hooks/outcomes/evidence/wired_hook_homepath.py` — loads that rule; `evidence/latency_load_contract.py`, `evidence/red.txt`, `evidence/green.txt` — the Runner and its output.
**Tests:** 6 rows added — command: `python3 -I -B odd/P190-hook-latency-gate/outcomes/evidence/latency_load_contract.py . <scratch>` — result: 6 passed, 0 failed
**Review findings:** 3 found, 3 fixed, 0 open (all LOW, in the Runner)
**Docs updated:** none
**Deviations from card:** none
**Learnings:** 15 samples did not separate at 3x saturation (the map's validation row), so the cap is 60; the bare-start control of R-1 does not discount load. Above 3x the lint may hit its own 30 s timeout.
