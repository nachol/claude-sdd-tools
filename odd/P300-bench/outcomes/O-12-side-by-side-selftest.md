# O-12 — Lint stays fast while the self-test grows

**Map:** `../map.md`   **Depends on:** O-08   **Risk:** medium

## 1. Outcome

`python3 -I -B bench/selftest.py` runs its cases side by side, at most four at a time, and still prints the same lines in the same order; a failing or a hanging case is reported by name, an interrupted run leaves nothing behind, and `--jobs 1` or `--only` still runs the cases one after another in one process.

## 2. Acceptance Criteria

All tests are cases of `bench/selftest.py`, run with `python3 -I -B bench/selftest.py`. The cases named `parallel-*` run a wrapper (5.4) that loads `bench/selftest.py`, replaces `CASES` with fake cases, and is re-executed by the runner as each `--only` child; the fakes write their start and end times, their own PID, and the PID of a process they start, to files under the test's own folder.

Seven cases of section 5 are not acceptance criteria. `parallel-start-fails`: a start that fails with `OSError` ends the run with that error after the children already running are gone and the run's temporary folder is removed. `parallel-skipped`: a case that skips passes in the pool as in one process, and its `skipped` line is kept. `parallel-removed-cwd`: a run whose working folder is gone still starts its cases. `interrupted-start`: a signal that lands while `Case.call` starts the harness does not lose it, and in the pool the line of a child that printed none carries its cause. `call-ceiling`: a harness that runs past `BENCH_TIMEOUT_S` with a session of its own is asked to stop, so that it ends the session itself. `end-group`: a leader that ends at once on the signal, with a member of its group that ignores it; the group is gone when `_end` returns. `call-restore-window`: a signal that lands right after `Case.call` restores the handlers of its start window does not lose the harness. `parallel-skipped`, `parallel-removed-cwd` and `interrupted-start` were added at Scoped Review, `call-ceiling` and `end-group` in the gate's first fix pass and `call-restore-window` in its second; each fix has a case that fails without it.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** six fake cases that each record when they start and end **When** the wrapper is run with `--jobs 4`, with `--jobs 2`, and once more without `--jobs` (only when the machine has at least two CPUs) **Then** at most 4, at most 2 and at most 4 cases run at the same time, at least 2 in each run; the exit is 0 each time, and the temporary folder each run was given is empty afterwards | Test: `bench/selftest.py` › `parallel-concurrency` |
| AC-2 | **Given** fake cases of different durations, so that they end out of list order **When** the wrapper is run with `--jobs 4` **Then** stdout is exactly one `<case>: ok` line per fake in the order of `CASES`, then `mutant early-hidden: ok`, then `cases: <fakes + 1>; failed: 0` | Test: `bench/selftest.py` › `parallel-order` |
| AC-3 | **Given** fake cases that record their times and their own PID **When** the wrapper is run with `--jobs 1`, and with `--only <fake>` **Then** at most one case runs at a time, and every fake ran in the wrapper's own process; **Given** `--jobs 0`, `--jobs 5` and `--jobs x` **When** it is run **Then** each exits 2 and no fake has written to the log | Test: `bench/selftest.py` › `parallel-jobs` |
| AC-4 (failure path) | **Given** one fake that raises `Failed`, one that raises `ValueError`, one that ends its interpreter with `os._exit(3)` and prints nothing, one that exits 0 and prints nothing, and fakes that pass **When** the wrapper is run with `--jobs 4` **Then** the first two are reported `<case>: FAILED <detail>` and the next two `FAILED exit 3` and `FAILED exit 0` (a child that wrote to stderr adds `: <its last line>`), each at its place in the order; every other fake is reported `ok`, and the exit is 1 | Test: `bench/selftest.py` › `parallel-failure` |
| AC-5 (failure path) | **Given** a fake that blocks inside `Case.call` on a process that never ends and writes its PID, a second one whose process starts a session of its own and ends it when it is asked to stop, and `CASE_TIMEOUT_S` patched to a small value **When** the wrapper is run with `--jobs 4` **Then** each fake is reported `<case>: FAILED did not finish within <n> s`, the exit is 1, neither process nor the session is alive, and the temporary folder the run was given is empty | Test: `bench/selftest.py` › `parallel-hang` |
| AC-6 (failure path) | **Given** a run with `--jobs 4` whose fakes hang, started with `TMPDIR` set to a folder of the test **When** SIGTERM is sent to it after its fakes have written their PIDs **Then** it exits 143, none of those processes is alive, and that folder is empty. The same holds for SIGHUP (exit 129); when the signal lands in the window of J-9: with a wrapper that, in the run itself, makes the first start of a case child send SIGTERM to the run before that start returns to the pool; and when a second SIGTERM lands as the cleanup begins (the run ends 143 or by the signal) | Test: `bench/selftest.py` › `parallel-interrupt` |
| AC-7 | **Given** the real `CASES` and the mutant **When** lint runs check 24 **Then** the self-test exits 0 and prints the `ok` line of every named case and of the mutant, as before O-12; the wall time is a demo at Close, not a test: the median of three `time python3 -I -B bench/selftest.py` runs on the delivery machine is under 25 s and is written in the Delivery Record | Test: `scripts/lint_plugin.py` › `check_bench_contract`. The demo is not automated because a wall-clock figure depends on the machine and would fail on a loaded one (map D-26) |

## 3. Scope

**In:**
- `bench/selftest.py`: the `--jobs` option, the per-case ceiling, the pool (`run_cases`), the release of an interrupted wait, and of an interrupted start, in `Case.call`, `default_signals()` at the start of `main()` and no `preexec_fn` (D-26); written by test-agent before Step 1: the cases of section 2 and their wrapper.
- `scripts/lint_plugin.py`: check 24, `BENCH_CASES` gains thirteen names: the six criteria, `parallel-start-fails` (test-agent, before Step 1 and at Green); at Scoped Review, `parallel-skipped`, `parallel-removed-cwd` and `interrupted-start`; in the gate's first fix pass, `call-ceiling` and `end-group`; in its second, `call-restore-window`.
- docs-agent: the README Benchmark section — the self-test line gains `[--jobs <n>]`, one bullet that the cases run side by side at most four at a time and that `--jobs 1` runs them one after another, and the sentence "No real run has been made" replaced by: the first real runs were a probe on one task (`pilot-spans`) with the `plain` and `current` arms, both finished and passed the hidden tests (map, Learnings Log, probe row).

**Out:**
- Threads. Parallelism is processes, so the hazards stay where they are: the two `preexec_fn` sites go, and the `Popen` patch, `os.chdir` and output redirect of `estimate_call` and the `threading.Timer` of `case_estimate_rejects` are isolated by each case's own interpreter. No case is special-cased out of the pool (D-35: the note of D-26 is superseded).
- A check inside the suite for the 25 s figure (a measurement at Close, map D-26); the NFR §2.2 limit and lint's `BENCH_SELFTEST_TIMEOUT_S` stay as they are.
- `bench/bench.py` and the `--only` behavior of O-08 5.4.

**Applies from the map:** D-26 (25 s is a measurement; `preexec_fn` goes; nothing is shared between cases); §2.1 hard constraints (only `bench/`, `README.md`, `CLAUDE.md`, `scripts/lint_plugin.py` change; never in the gate beyond its own self-test); §2.2 (no network); §2.5 (standard library, Python 3.8, defensive baseline); O-08 5.4 (the runner contract, kept byte for byte) and 5.6 (check 24).

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Concurrency model | Each case runs in its own interpreter (`python3 -I -B <script> --bench <bench> --only <case>`, in its own session), at most `--jobs` at a time; `--only` and `--jobs 1` run in this process, as before | The hazards are process-wide and vanish with a process per case (Out of Scope); a probe showed four one-case runs take the wall time of one (0.35 s against 0.13 to 0.33 s each) | decided |
| J-2 | Public API | `--jobs <n>`: integer 1..4, default `min(4, os.cpu_count() or 1)`; anything else exits 2 before a case runs | Map D-26; argparse `type=int, choices=range(1, 5)` refuses `0`, `5` and `x` by itself | decided |
| J-3 | Edge cases | `CASE_TIMEOUT_S = 60`: a case that has not ended by then is reported `FAILED` by name and its child is killed | The longest real case is 4.6 s (O-11 learning); at 60 s a hang is still reported inside lint's 120 s; the tests patch it small | decided |
| J-4 | Error model | The parent keeps the child's own `<case>: ` line when it is `ok` or `skipped (<reason>)` with exit 0, or a `FAILED` line with another exit. For every other child it prints `<case>: FAILED <detail>`: `did not finish within <CASE_TIMEOUT_S> s` (ceiling) or `exit <code>`, followed by `: <the last line of its stderr>` when it wrote one. A case passes when its kept line is `ok` or `skipped` | A child cut by a signal exits by signal (`-2` on SIGINT) and prints nothing — probed — so the line must come from the parent. A case that skips (as root) is not a failure, and a silent child has its cause in stderr (Scoped Review) | decided |
| J-5 | Behavioral contract | One temporary folder per run: each child's stdout and stderr go to files in it, never to pipes, and each child's `TMPDIR` is the folder; the parent removes it when the run ends or is interrupted | A pipe can block a chatty case; `tempfile.mkdtemp` honors `TMPDIR` (probed), so a child killed without its own cleanup leaves nothing the parent does not remove | decided |
| J-6 | Behavioral contract | SIGTERM, SIGINT or SIGHUP during a run with 2..4 jobs: SIGINT to each child's process group, `CHILD_GRACE_S` (5), then SIGKILL; wait for all; remove the folder; exit 128 + the signal (143, 130, 129). The cleanup cannot be interrupted: a second signal stays pending until it is done | SIGINT lets the child's `finally` blocks run — probed: a child interrupted in `wait()` killed its grandchild's separate session and exited `-2`; SIGTERM would kill it at once (`-15`) and leave the grandchild. Without a handler SIGHUP ends the run at once and its children outlive it; a second signal inside the cleanup raised `Interrupted` in the `finally` and left them behind (Scoped Review, both reproduced) | decided |
| J-7 | Internal mapping | `default_signals()` is called at the start of `main()`: SIGHUP and SIGTERM to `SIG_DFL`, SIGINT to Python's own handler (`signal.default_int_handler`); `preexec_fn=default_signals` leaves `interrupted` and `case_batch_interrupted` | Map D-26 (`preexec_fn` can hang a threaded parent, and `case_estimate_rejects` starts a thread); a caught or default disposition becomes `SIG_DFL` in a child after `exec`, only an ignored one is inherited (probed), so resetting in the parent is what the O-08 signal cases need Python's handler for SIGINT, because a case child must raise `KeyboardInterrupt` when the pool stops it (J-6); what the child starts still gets `SIG_DFL`, as a caught disposition does not survive exec. Changed at Step 3 (E-1) | decided |
| J-8 | Test mapping | The wrapper of the `parallel-*` cases replaces `CASES` with fakes, patches `CASE_TIMEOUT_S`, replaces `mutant` with a stub that prints its `ok` line, and is re-executed because the runner uses `sys.argv[0]` | The fakes must observe the pool without the real cases or the real mutant; the wrapper follows the O-08 `PATCHED` pattern | decided |
| J-9 | Edge cases | From before a child is started until the pool has recorded it, SIGINT, SIGTERM and SIGHUP are blocked (`signal.pthread_sigmask`); a signal of that window is delivered right after, when the child can be stopped | A handler that raises between the start of a child and its record would lose that child, which would then outlive the run (AC-6) | decided |
| J-10 | Internal mapping | `main()` clears the SIGINT, SIGTERM and SIGHUP mask after `default_signals()`: a pooled child inherits the block of J-9 across fork and exec, and so would everything it starts | Verified while Step 2 was built: with the clearing neutralized, the signal cases of O-08 fail in a pooled run; AC-7 runs them pooled | decided |
| J-11 | Behavioral contract | `_end(process, number)` is the one way the self-test ends a process that leads its own session: `number` to its group, up to `CHILD_GRACE_S` for it to end what it started, then SIGKILL to whatever is left of the group, and reap it. The interrupted wait of `Case.call`, a signal noted in its start (J-12), a signal that lands while its handlers are restored (also J-12), and a harness over its ceiling (`BENCH_TIMEOUT_S`) end the harness with SIGTERM; the pool ends its children with SIGINT (J-6) | SIGKILL at once ends a harness that runs its session in a session of its own, as `bench.py` does, and leaves that session behind; asked to stop, it ends the session itself. The ceiling still killed at once until the gate's fix pass (`call-ceiling` fails with SIGKILL at once). A member that ignores the signal outlives a leader that exited (`end-group` fails without the final group SIGKILL) | decided |
| J-12 | Edge cases | `Case.call` notes SIGINT, SIGTERM and SIGHUP that land between the start of the harness and the line after it, instead of raising: the harness is ended with SIGTERM, then the signal ends this process as it would have. The restore of the handlers, the noted signal and the wait are one guarded block, so a signal at any point of them ends the harness before it leaves | The start and the record of the harness are two steps, like the pool's J-9: a signal that raised between them lost the harness (Scoped Review, `interrupted-start`) | decided |
### 5.4 Self-test (extends O-08 5.4)

```text
bench/selftest.py [--bench <path>] [--only <case>] [--jobs <n>]
  --jobs <n>     1..4, default min(4, cpu_count()). 1 runs the cases one after another in this
                 process; 2..4 run each case in its own interpreter, at most <n> at a time
  --only <case>  one case and no mutant, in this process (O-08 5.4, unchanged)
  prints "<case>: ok", "<case>: skipped (<reason>)" or "<case>: FAILED <detail>" for each case
  in the order of CASES, then "mutant early-hidden: ok" or "mutant early-hidden: FAILED
  <detail>", then "cases: <n>; failed: <n>" (the mutant is one of the <n>) — the same lines as
  before O-12

  Validates:  --bench -> an existing file; --only -> a known case; --jobs -> integer 1..4
  Fails with: an invalid option -> exit 2, no case run; a failed case or mutant -> exit 1; else 0.
              An exception in a case is a FAILED line and the other cases still run. A case not
              ended within CASE_TIMEOUT_S -> "<case>: FAILED did not finish within <n> s", its
              child killed. SIGTERM, SIGINT or SIGHUP during 2..4 jobs -> exit 128 + the signal,
              after every child is gone and the run's temporary folder is removed
  Limits:     SIGKILL of the run itself cannot be handled: its children are not stopped and end
              by their own timeouts
  Invariants: at most <n> cases run at a time; the lines print in the order of CASES whatever
              order the cases end in; every subprocess has a timeout; calls no CLI but the stub;
              no network; writes only in temporary folders; the cleanup of an interrupted run
              cannot be interrupted; a healthy run stays under the NFR 2.2 limit (the 25 s figure
              is measured at Close, never asserted)
```

- **Wrapper of the `parallel-*` cases** (test-agent): a script that loads `bench/selftest.py` from its path as a module, sets `CASES` to its fakes, sets `CASE_TIMEOUT_S`, replaces `mutant` with a function that prints `mutant early-hidden: ok` and returns `True`, and calls `main()`. The fakes append `<name> start|end <time.time()>` to a log and, when they start a process, its PID to a file; both paths are literals baked by the test under its own case folder, never under a child's case folder (which `run_case` removes) nor under the run's temporary folder. The hanging fake writes a script that records its PID and sleeps, and calls `case.call(["--hang"], bench=<script>)` (one argument, because `Case.bench_command` reads `args[0]`). At Scoped Review the wrapper gained a harness with a session of its own, a skipped case, a signal in the start of a harness, a removed working folder and a second signal in the cleanup.

```python
JOBS_MAX = 4
DEFAULT_JOBS = min(JOBS_MAX, os.cpu_count() or 1)
CASE_TIMEOUT_S = 60          # the longest case is 4.6 s; a hang is named before lint's 120 s
CHILD_GRACE_S = 5            # after SIGINT to a child's group, before SIGKILL
POOL_PREFIX = "bench-selftest-par-"


class Interrupted(Exception):
    """A signal ended a run with 2..4 jobs; `number` is the signal number."""

    def __init__(self, number: int) -> None:
        super().__init__(number)
        self.number = number


def case_command(bench: Path, name: str) -> List[str]:
    """The interpreter and arguments that run `name` as one case: this program again."""

def run_cases(cases: List[Tuple[str, Callable[[Case], None]]], bench: Path,
              jobs: int) -> List[bool]:
    """Run each case in its own interpreter, at most `jobs` at a time, and print each line in
    the order of `cases`. Return a pass flag per case. On a signal: kill every child, remove the
    run's temporary folder, raise Interrupted."""

def main() -> int: ...       # O-08 5.4, plus --jobs and the exit 128 + signal of a pool run
```

### Defensive contract

```text
main
  Validates:  argv -> 5.4: --bench an existing file, --only a known case, --jobs an integer 1..4
  Fails with: an invalid option -> SystemExit(2) from argparse, before any case runs; a failed
              case or mutant -> 1; Interrupted from run_cases -> 128 + the signal
  Invariants: the lines of 5.4 in that order; --only and --jobs 1 run in this process

run_cases
  Validates:  none — internal, inputs validated by main
  Fails with: Interrupted, after every child is gone and the folder is removed, whatever the
              signal (SIGTERM, SIGINT, SIGHUP) and however many arrive; OSError, after the
              children already running are gone
  Invariants: at most `jobs` children alive at once, each in its own session and interpreter;
              the case lines print in the order of `cases`; a child over CASE_TIMEOUT_S is
              printed FAILED and stopped (J-11); a signal that arrives while a child is being
              started is handled after the child is recorded (J-9); the cleanup runs with the
              signals blocked; the folder of 5.4 is removed before it returns or raises

case_command
  Validates:  none — internal, inputs validated by main
  Fails with: never fails
  Invariants: [sys.executable, "-I", "-B", <sys.argv[0] resolved>, "--bench", <bench>,
              "--only", <name>] — the program that was started, so a wrapper is re-executed

_end (new)
  Validates:  none — internal, inputs validated by its callers
  Fails with: never fails on a process, or a group, that no longer exists
  Invariants: the process and its group are gone, and the process is reaped, before it returns; the signals it stops a group with stay pending while it runs

Case.call (changed)
  Validates:  none — internal, inputs validated by the cases
  Fails with: OSError; an exception that interrupts the wait is re-raised after the harness is
              stopped (J-11); a signal noted in the start of the harness ends this process after
              the harness is stopped, as that signal would have (J-12); a harness over
              BENCH_TIMEOUT_S is stopped the same way (J-11) and code is None
  Invariants: the harness's process group is gone when call returns or raises; the harness has
              CHILD_GRACE_S to end what it started in a session of its own
```

## 6. Steps

The cases of section 2, their wrapper, and the six names in `BENCH_CASES` exist and are red before Step 1. `parallel-start-fails` was added at Green, for the `OSError` of `run_cases`.

**Scoped Review (7 findings, all fixed) changed the code of the steps, not their goals:** the processes the self-test ends are asked to stop before they are killed (`_end`, J-11); the start of a harness in `Case.call` and the cleanup of `run_cases` cannot be interrupted (J-12, J-6); SIGHUP ends a pooled run like SIGTERM; a skipped case passes; `FAILED exit <code>` carries its cause; a child is started without `cwd`. The snippets below are the plan as Gate 1 approved it.
### Step 1 — The `--jobs` option, and the signal reset

**Goal:** `--jobs` is accepted (1..4) or refused with exit 2, `--only` and `--jobs 1` behave exactly as before, and the signals are reset in `main()` (J-7) so the two `preexec_fn` uses can go.

**File(s):** `bench/selftest.py`

**Types/Signatures:** `JOBS_MAX`, `DEFAULT_JOBS` (5.4), and `main()`:

```python
def main() -> int:
    parser = argparse.ArgumentParser(description="Offline self-test of bench/bench.py.",
                                     allow_abbrev=False)
    parser.add_argument("--bench", default=str(HERE / "bench.py"))
    parser.add_argument("--only", choices=[name for name, _ in CASES])
    parser.add_argument("--jobs", type=int, choices=range(1, JOBS_MAX + 1))
    options = parser.parse_args()
    bench = Path(options.bench).resolve()
    if not bench.is_file():
        parser.error("--bench is not a file")
    default_signals()
    selected = [(name, function) for name, function in CASES if options.only in (None, name)]
    jobs = DEFAULT_JOBS if options.jobs is None else options.jobs
    if options.only is not None or jobs == 1:
        results = [run_case(name, function, bench) for name, function in selected]
        if options.only is None:
            results.append(mutant(bench))
    else:
        results = run_cases(selected, bench, jobs) + [mutant(bench)]     # Step 2
    failed = results.count(False)
    print(f"cases: {len(results)}; failed: {failed}")
    return 1 if failed else 0
```

**Implementation Notes:**
- `default_signals()` exists (used today as a `preexec_fn`); it now runs once in `main()`, and sets SIGHUP and SIGTERM to `SIG_DFL` and SIGINT to `signal.default_int_handler`: a pooled child must raise `KeyboardInterrupt` when the pool stops it (J-6, E-1). Delete the `preexec_fn=default_signals` argument at its two call sites.
- With `choices=range(1, JOBS_MAX + 1)`, argparse exits 2 for `--jobs 0`, `--jobs 5`, `--jobs x` and `--jobs` without a value, before `run_case` is called.

**Done-when:** `--only parallel-jobs` passes; `--only selftest-options`, `--only signal-term`, `--only signal-int` and `--only signal-hup` pass; `--jobs 2` on the real suite fails with `NameError: run_cases` (the pool is Step 2); `grep -c preexec_fn bench/selftest.py` prints `0`.

### Step 2 — The pool: bounded, ordered, contained, interruptible

**Goal:** With 2..4 jobs each case runs in its own interpreter, at most `jobs` at a time; the lines print in `CASES` order whatever order the cases end in; a child over `CASE_TIMEOUT_S` is reported by name and killed; a signal ends the run with 128 + signal after every child is gone and the folder is removed.

**File(s):** `bench/selftest.py`

**Types/Signatures:** `CASE_TIMEOUT_S`, `CHILD_GRACE_S`, `POOL_PREFIX`, `Interrupted`, `case_command`, `run_cases` (5.4), and:

```python
def _stop(process: subprocess.Popen) -> None:
    """End a case child: SIGINT to its group (so its `finally` blocks run), CHILD_GRACE_S, then
    SIGKILL. A group that no longer exists is not an error."""
```

**Implementation Notes:**
- `run_cases` makes one folder with `tempfile.mkdtemp(prefix=POOL_PREFIX)`. Each child's environment is `os.environ` with `TMPDIR` set to that folder, so the `bench-selftest-*` folder a child's `run_case` makes lands under it. Each child's stdout and stderr are files `<name>.out` and `<name>.err` in the folder, opened by the parent — never pipes.
- `case_command` returns the list of 5.4; the child is started with `start_new_session=True`, `stdin=DEVNULL`, and the parent's current folder.
- Loop: fill up to `jobs` children from `cases` in order; `poll()` each; a finished child is recorded and the next case is started; from before a child is started until it is recorded, SIGINT and SIGTERM are blocked with `signal.pthread_sigmask` and unblocked after (J-9). A child whose age passed `CASE_TIMEOUT_S` is killed with `_stop(process)`. The `finally` stops every child still recorded, whatever ended the loop (an `OSError` from a start included): `os.killpg(pid, SIGINT)`, `wait(timeout=CHILD_GRACE_S)`, on `TimeoutExpired` `os.killpg(pid, SIGKILL)` and `wait()`. Sleep about 0.05 s between polls.
- Record: the line is the first line of `<name>.out` (at most 64 KiB read) that starts with `<name>: `. It is kept when it is `<name>: ok` and the exit is 0, or a `FAILED` line and the exit is not 0; otherwise it is the line of J-4. A case passes when the exit is 0 and its line is `<name>: ok`.
- After the line of a failed child, write its `<name>.err` to the parent's stderr: a diagnostic, on which no rule of section 5 depends; at most 64 KiB of it are read. Print all lines in the order of `cases` after the last child is done.
- Before the first child, install for SIGTERM a handler that raises `Interrupted(signum)`, keeping the previous disposition; restore it in a `finally`. Install the same handler for SIGINT, so Ctrl-C cleans up the same way (not a criterion). `except Interrupted`: `_stop` every running child, wait for all, re-raise. `finally`: `unlock(folder)`, then `shutil.rmtree(folder, ignore_errors=True)`, as `run_case` removes its own folder (a child killed before its cleanup can leave a folder without write permission). `main` catches `Interrupted` and returns `128 + stop.number` (Step 1's `main` gains the `try`).

**Done-when:** `--only parallel-concurrency`, `--only parallel-order`, `--only parallel-failure` and `--only parallel-interrupt` pass; `--only parallel-hang` fails only with the process still alive; `python3 -I -B bench/selftest.py` prints the same lines as `python3 -I -B bench/selftest.py --jobs 1`, in the same order (at this step both fail on `parallel-hang` alone; Step 3 makes both exit 0).

### Step 3 — An interrupted wait releases the harness

**Goal:** `Case.call` kills and reaps the harness's process group when its wait is interrupted, so a case cut by the ceiling or by a signal leaves no process behind.

**File(s):** `bench/selftest.py`

**Types/Signatures:**

```python
            try:
                code: Optional[int] = process.wait(timeout=BENCH_TIMEOUT_S)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=10)
                code = None
            except BaseException:
                # The wait was interrupted (a ceiling or a signal): the harness must not outlive
                # the case. The exception goes on: it is what ends the case.
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=10)
                raise
```

**Implementation Notes:**
- Only the wait is wrapped; `BaseException` is what catches `KeyboardInterrupt`: the child gets SIGINT with Python's own handler (J-7), so the wait is interrupted and not ended. With `SIG_DFL` for SIGINT the child dies at once, this branch never runs, and the harness outlives it, which is how E-1 was found. A group that no longer exists is not an error: catch `ProcessLookupError` around the `killpg`, as `bench.py` does when it kills a group.
- The two other `Popen` sites, `interrupted` and `case_batch_interrupted`, already kill their group in a `finally`; they are unchanged.

**Done-when:** `--only parallel-hang` passes; `--only signal-term`, `--only batch-interrupted` and `--only kill-after-grace` pass; `python3 -I scripts/lint_plugin.py` exits 0.

## 7. Delivery Record

**Delivered:** 2026-12-28   **Baseline:** `04eda1fe09df2d49734971790b25d9123cbbf3bf`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `bench/selftest.py` › `parallel-concurrency` | failed: `--jobs 4: exit 2, want 0: wrapper.py: error: unrecognized arguments: --jobs 4` | passed |
| AC-2 | `bench/selftest.py` › `parallel-order` | failed: `--jobs 4: exit 2, want 0: … unrecognized arguments: --jobs 4` | passed |
| AC-3 | `bench/selftest.py` › `parallel-jobs` | failed: `--jobs 1: exit 2, want 0: jobs-1.py: error: unrecognized arguments: --jobs 1` | passed |
| AC-4 | `bench/selftest.py` › `parallel-failure` | failed: `--jobs 4: exit 2, want 1: … unrecognized arguments: --jobs 4` | passed |
| AC-5 | `bench/selftest.py` › `parallel-hang` | failed: `--jobs 4: exit 2, want 1: … unrecognized arguments: --jobs 4` | passed |
| AC-6 | `bench/selftest.py` › `parallel-interrupt` | failed: `sigterm: exit: got 2, want 143` | passed (four scenarios) |
| AC-7 | `scripts/lint_plugin.py` › `check_bench_contract` | not run at red: the six cases it names were red | lint exit 0; demo: 24.39, 24.28 and 24.08 s, median 24.28 s |

**Files changed:**
- `bench/selftest.py` — `--jobs` and the pool (`run_cases`, `case_command`, `_start_child`, `_end`, `_stop`, `_record`, `_last_line`, `_write_err`, `Interrupted`), `default_signals()` in `main()`, the interrupted wait and the interrupted start of `Case.call`, no `preexec_fn`; thirteen cases and their wrapper (`PAR_WRAPPER`, the `par_*` helpers).
- `scripts/lint_plugin.py` — `BENCH_CASES` gains thirteen names.
- `README.md` — Benchmark: `[--jobs <n>]` on the self-test line, one bullet on the self-test, the probe sentence.
- `odd/P300-bench/outcomes/O-12-side-by-side-selftest.md` — this card.
- `odd/P300-bench/map.md` — status of O-12, Learnings Log, Decision Log D-28 to D-38.

**Tests:** 13 added, 0 updated — command: `for c in parallel-concurrency parallel-order parallel-jobs parallel-failure parallel-hang parallel-interrupt parallel-start-fails parallel-skipped interrupted-start parallel-removed-cwd call-ceiling end-group call-restore-window; do python3 -I -B bench/selftest.py --only $c; done` — result: 13 passed, 0 failed. On the same tree: `python3 -I -B bench/selftest.py` 121 passed in 24.28 s (median of 24.39, 24.28 and 24.08 s); `--jobs 1` prints the same 122 lines in 70.67 s; `python3 -I scripts/lint_plugin.py` exits 0. Eleven mutants — eight review fixes, the ceiling, a member that outlives its leader, and the restore window — are each detected by the case that names them.

**Review findings:** 11 found, 11 fixed, 0 open —
1. high: a second SIGINT or SIGTERM inside the cleanup of `run_cases` raised `Interrupted` in the `finally` and left the children alive. The cleanup runs with the signals blocked.
2. high: a case that skips (`skipped (…)`, exit 0) was reported `FAILED exit 0`. Its line is kept and it passes.
3. medium: a signal between the start of the harness in `Case.call` and the line after it lost the harness. It is noted and goes on after the harness is stopped (J-12).
4. medium: the interrupted wait SIGKILLed a harness that runs a session of its own and left that session behind. Every process is asked to stop first (`_end`, J-11).
5. low: SIGHUP killed the run at once and its children outlived it. SIGHUP ends the run like SIGTERM, with 129.
6. low: `FAILED exit <code>` had no cause. The last line of the child's stderr follows it.
7. low: a child was started with `cwd=os.getcwd()`, which fails once that folder is gone. No `cwd` is passed.
8. the card cited D-26 for "no case is special-cased out of the pool", which the note of D-26 contradicts (docs sweep). It cites D-35.
9. high (gate step 3): `Case.call` over `BENCH_TIMEOUT_S` still SIGKILLed at once, so a harness with a session of its own left that session behind. It is stopped with `_end(process, SIGTERM)`; `call-ceiling` fails with SIGKILL at once.
10. medium (gate step 3, first pass): `_end` waited for the leader only, so a member of the group that ignored the signal outlived it. The group is SIGKILLed after the leader; `end-group` fails without it.
11. medium (gate step 3, second pass): a SIGINT that lands right after `Case.call` restores the handlers of its start window raised out of the call with the harness alive. The restore, the noted signal and the wait are one guarded block and `_end` blocks the signals while it ends a group; `call-restore-window` fails without the guard.

**Docs updated:** `README.md` (three edits), the module docstring of `bench/selftest.py`.

**Deviations from card:**
- J-7 (Step 1, E-1): SIGINT is reset to Python's own handler, not to `SIG_DFL`, because a case child must raise `KeyboardInterrupt` to run its cleanup.
- Step 2: its Done-when asked both whole-suite runs to exit 0, which `parallel-hang` cannot before Step 3. The lines are compared at Step 2 and the exit at Step 3.
- J-11 (Steps 2 and 3): processes are asked to stop before SIGKILL, where the card said SIGKILL at once.
- J-12 (Step 3): a signal in the start of the harness is noted. The card had no rule for it.
- J-4: a skipped case passes, and `FAILED exit <code>` carries its cause.
- J-6: SIGHUP ends a pooled run with 129, and the cleanup cannot be interrupted.
- Scope: three cases more than planned (`parallel-skipped`, `interrupted-start`, `parallel-removed-cwd`), `parallel-start-fails` added at Green, and `call-ceiling` and `end-group` in the gate's fix pass.
- The gate's fix pass (D-37): the ceiling of `Case.call` stops the harness with `_end(process, SIGTERM)`, where the Step 3 snippet showed SIGKILL at once, and `_end` kills the group after the leader. Both follow J-11 as the card stated it.

**Learnings:** the pool is bound by work, not by start-up: the four slots were busy about 95% of the run when it was measured at Green, so on a machine with more CPUs the next lever is the job bound (four in the map and in README), not the lint limit. The margin is thin under the 25 s figure (0.8 s) and wide under the NFR's 60 s. A signal has three windows in which it can lose a process — the start of a child, the start of a harness, the cleanup — and each needs its own test with a mutant, because a fake that signals "at some point" almost never lands in the window. SIGKILL at once is wrong for a harness that owns a session. Not reproduced: a `FAILED exit 1` without a cause that the review saw once under load; 20 pooled runs five at a time were clean, and the line carries its cause now. The gate's two fix passes covered the paths the review missed: the ceiling of `Case.call`, a member of a group that outlives its leader, and the restore window of `Case.call`. Each of the three has a case that fails without its fix.
