# O-03 — Rule 3: staged scripts/__pycache__

**Map:** `../map.md`   **Depends on:** O-01, O-02   **Risk:** medium

## 1. Outcome

With the hook active, a commit-causing Bash call whose payload-cwd repository index contains `scripts/__pycache__` or a file beneath it is rejected before execution (exit 2, stderr `loop_guard: blocked: pycache`); a commit without such an index entry passes (exit 0, silent), preserving the delivered home-path behavior.

## 2. Acceptance Criteria

Paths in this card are repository-relative unless stated otherwise. Baseline: `4813188fd63288203e54c5fa60d540ef14496aa1`.

Verification commands:
- Harness: `python3 -I -B scripts/loop_guard_selftest.py <repo>`.
- Edge runner (test-agent creates): `python3 -I -B odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py <repo> <scratch> --core` (fast core subset, lint-gated) and `--full` (full run incl. slow simulated-timeout rows, scoped verification).
- Mutation runner: `python3 -I -B odd/P160-hooks/outcomes/evidence/mut_hook_contract.py <repo> <scratch>`.
- Scope runner: `python3 -I -B odd/P160-hooks/outcomes/evidence/scope_hook_contract.py <repo>`.
- Wired runner (unchanged): `python3 -I -B odd/P160-hooks/outcomes/evidence/wired_hook_homepath.py <repo> <scratch>`.
- Lint: `python3 -I -B scripts/lint_plugin.py <repo>`.

The test engineer creates the new fixtures and edge runner and extends the existing harness/mutation/scope runners in the red phase; these are not implementation steps. Each guard invocation is a subprocess, never an import or execution of the guarded command. All index preparation, commits used to establish fixture history, proxy executables and output capture stay in private disposable sandboxes. Save machine-independent red/green evidence under `odd/P160-hooks/outcomes/evidence/` with an `O-03-` prefix; no local absolute paths in recorded output.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** an unborn sandbox repository with `scripts/__pycache__/guard.cpython-313.pyc` staged and clean content/argv **When** `git commit -m 'deliver O-03'` is inspected **Then** the guard exits 2 with exact stderr `loop_guard: blocked: pycache\n`; the same holds for a deeper descendant and for an **unchanged cache entry already tracked in HEAD** while an unrelated clean change is staged. The empty-stdout assertion is per runner: the Harness block branch asserts exit 2 + exact stderr + empty stdout for the `B-pycache-staged` fixture; the edge-runner rows `nested-cache`/`tracked-cache` assert exit 2 + exact stderr `loop_guard: blocked: pycache\n` + empty stdout per the edge runner's own contract | Test: `scripts/loop_guard_selftest.py` › `B-pycache-staged`; `odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py` › `nested-cache`, `tracked-cache` |
| AC-2 | **Given** clean staged source, or only near-match index paths (`scripts/__pycache__suffix/x.pyc`, `scripts/__pycache__.py`, `other/scripts/__pycache__/x.pyc`, `scripts/sub/__pycache__/x.pyc`), or a cache file present only in the worktree (untracked), or a previously tracked cache entry **removed from the index while the file remains on disk** (staged deletion), or clean staged text that merely mentions the forbidden path **When** a commit is inspected **Then** the guard allows with exit 0 and empty stdout/stderr | Test: `scripts/loop_guard_selftest.py` › `A-pycache-clean`, `A-pycache-near`; `odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py` › `untracked-cache`, `deleted-cache`, `content-only` |
| AC-3 | **Given** a bad index **When** inspecting a recognized `git -c key=value commit` or `git -C . commit`, including a payload cwd nested inside the repo in an unrelated sibling directory **Then** rule 3 blocks (the root-relative index listing still sees `scripts/__pycache__`); **When** inspecting `git status`, `git add -A`, a clean Write/Edit payload, or a commit with absent/empty/non-string cwd **Then** no staged read occurs and rule 3 does not block; a different process launch dir or command-level `-C` does not replace the payload-cwd index | Test: `odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py` › `commit-flags`, `nested-cwd`, `no-scan`, `cwd-boundary` |
| AC-4 | **Given** a missing/non-repository cwd, or a Git read that fails to launch, exits nonzero or times out with partial stdout **When** a clean commit is inspected **Then** that read supplies no match and no raw dependency stderr is shown; **Given** a failed home-path read **When** a commit with a cache entry is inspected **Then** the pycache read still runs independently and blocks (a failed home-path read never suppresses the cache read); **Given** a textconv-configured repo with a staged home path **When** inspecting its commit **Then** home-path still blocks and the configured textconv converter program is never spawned, so its marker file is absent after the guard read; each staged read has the delivered five-second timeout, no retries, and only the two declared read commands ever run | Test: `odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py` › `read-failures`, `read-independence`, `textconv-inert`, `read-commands`, `nonexistent-cwd`, `non-repo-cwd` |
| AC-5 | **Given** both staged rule violations **When** a commit is inspected **Then** the home-path reason wins and the cache read never runs; **Given** existing O-01/O-02 payloads, malformed stdin, or `--status` **When** the existing verification runs **Then** all seven legacy fixtures and malformed assertions still pass and the single status line is `loop_guard active; allow-by-default; rules: home-path, pycache` | Test: `scripts/loop_guard_selftest.py` › all seven legacy ids, `N-malformed`, `--status`; `odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py` › `home-precedence`; `odd/P160-hooks/outcomes/evidence/wired_hook_homepath.py` › `argv`, `diff`, `clean`, `wired: ok` |
| AC-6 | **Given** the finished tree **When** lint and the mutation runner run **Then** lint exits 0 with `lint_plugin: 0 problem(s)` and all delivered mutation rows still pass; **Given** a copy missing the rule-3 block fixture, with its expected outcome flipped, with only rule 3 disabled, or missing the enforced rule-3 skill mention **When** lint runs **Then** it exits 1 with the declared `hook contract:` defect, not a green vacuous self-test | Test: `scripts/lint_plugin.py` › `check_hook_contract`; `odd/P160-hooks/outcomes/evidence/mut_hook_contract.py` › delivered rows plus `P1`, `P2`, `P3`, `T5`, `T6` |
| AC-7 | **Given** the finished tree **When** the scope runner runs **Then** `scope: ok` verifies additive check-18 changes, unchanged other lint functions and the main() check sequence, the 83952-byte skill ceiling and in-scope paths; the README `### Hook` text states home-path and pycache are live, preserves the install/disable sentences and the documented payload-cwd / best-effort bounds, and the contributor lint note names the rule-3 pins | Test: `odd/P160-hooks/outcomes/evidence/scope_hook_contract.py` › `hook-check`, `ceiling`, `tree-diff`, new `rule3-coupling` |

Failure paths: AC-1, AC-4, AC-5 (malformed input), AC-6. New fixture IDs are exactly `B-pycache-staged`, `A-pycache-clean`, `A-pycache-near`. They use the delivered `cwd_repo: "git"` / `staged_files` schema. The block fixture stages the direct cache path from AC-1; `A-pycache-clean` stages `scripts/guard.py`; `A-pycache-near` stages all four near-match paths in AC-2. All contents are home-path-free. Existing fixture files are unchanged.

Red evidence must show the new reject case and rule-3-only edge rejections fail against the baseline guard (exit 0 instead of 2), while meaningful clean cases already pass. Mutations distinguish defects on the green tree; do not count a failure masked by an already-red semantic gate as proof of a new pin. No eval changes are needed for this helper-only slice's subprocess acceptance. The full smoke suite remains deferred to the loop gate through `commands.test`; any gate failure must be investigated and attributed with evidence, never presumed unrelated because smoke was deferred.

## 3. Scope

**In:**
- Shared staged Git-read plumbing in `scripts/loop_guard.py`, reusing O-02 inspection infrastructure for rule 3, plus its rule name and status entry.
- Three additive sandbox fixtures; exact rule-name assertions in the harness; one edge runner for index-state/boundary/read-safety scenarios; additive mutation/scope coverage owned by test-agent.
- Additive `check_hook_contract` rule-3 fixture and enforced-skill coupling pins; preserve the home-path wired gate.
- A compact rule-3-live mention beside the existing skill enforcement mention, without exceeding the skill ceiling. Docs-agent updates README Hook/Lint text and the `CLAUDE.md` contributor lint note during the contract sweep (no documentation step).

**Out:**
- Changes to the map's goals, constraints or outcome definitions (the delivery bookkeeping is in scope: this outcome's status, its decisions and its Learnings row), dependency cards, hook configuration, project settings, other lint checks, plugin version or eval cases.
- Rules 1/4, live-session tick-action verification, push-time inspection, scanning caches elsewhere in the tree, command-parser expansion (no new trigger forms), or mutation/cleanup of the index/worktree.
- Inferring a different repository from shell `cd`, command `git -C`, environment overrides, alternate-index flags or aliases. The delivered payload-cwd boundary remains best-effort; this is an index inspection at call time, not a simulation of `commit -a`, path-limited commits or earlier shell commands.

**Applies from the map:** R-1, R-2, R-3, R-4; D-7, D-8; SC-1, SC-4, SC-5; NFR-1/2/3; §2.1 hard constraints, §2.4 non-goals, §2.5 conventions; Learnings Log O-02. Delivered behavior is governed by the O-02 Contract/Delivery Record and the O-01 Delivery Record, not their superseded planned implementation details. Defensive baseline: `references/defensive-programming.md` (the installed reference was read when preparing this card).

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract / R-4 | Inspect the **current index**, not changed diff headers: `git -C <payload-cwd> ls-files --cached --full-name -z -- ':(top,literal)scripts/__pycache__'`. Match NUL-delimited byte names exactly equal to `scripts/__pycache__` or starting with `scripts/__pycache__/`. Include unchanged tracked entries; a staged removal absent from the index passes; binary `.pyc` content is irrelevant (path-name match). | The policy is index occupancy ("staged"), so a cached diff is the wrong model: it misses an unchanged tracked cache, and it would falsely reject a staged deletion or a content mention. `--full-name` only changes output formatting, not search scope, so the explicit root-anchored `:(top,literal)` pathspec is required to list root `scripts/…` paths even when cwd is nested inside the repo (advisor correction). NUL framing avoids Git quote decoding of unusual names; no per-file reads or third Git call. | decided |
| J-2 | Internal mapping / error model | Extract one shared bounded read helper from O-02 and use it for both read primitives; home-path keeps its regex and exact cached-diff argv including `--no-textconv`. The two staged reads are **independent**: home-path matched wins and the cache read is skipped; a *failed* home-path read (unavailable/error/timeout) returns no match and does **not** suppress the pycache read; a nonzero/timeout pycache read ignores any partial stdout. Git inspection failures supply no match, as delivered in O-02. | R-3 reuse without pretending diff text is an index listing; D-8 and delivered error semantics settle safety/error choices. At most two sequential reads per recognized commit, no retries (NFR-1/DP5). Independence keeps rule 3 testable even when rule 2's read is broken. | decided |
| J-3 | Public output / test contract | Rule name `pycache`; `--status` appends it after `home-path` on the same line. Every block fixture (new and legacy) asserts **exact** stderr `loop_guard: blocked: <fixture.rule>\n`, not a generic blocked prefix. Lint requires the three new fixture ids and a **same-line enforced** skill mention carrying both `scripts/loop_guard.py` and `scripts/__pycache__`. | Deterministic reason assertions prevent a home-path block from passing a pycache test. Two independent substrings anywhere in the section would not prove the hook is named beside rule 3, so both must be on one line, and the guard must be named by its full path (SC-5). | decided |

No PENDING decisions: the delivered contracts and the literal index-occupancy requirement determine these choices; no new configuration or policy choice is introduced.

## 5. Contract

### Guard interfaces and constants

Only changed/new interfaces are specified; preserve the delivered parser, regexes, Write/Edit home-path scans, usage and malformed-input behavior.

```python
from typing import Optional, Tuple

RULES = ("home-path", "pycache")
GIT_TIMEOUT_S = 5
GIT_DIFF_ARGS = ("diff", "--cached", "--no-color", "--no-ext-diff", "--no-textconv")
GIT_INDEX_ARGS = ("ls-files", "--cached", "--full-name", "-z", "--",
                  ":(top,literal)scripts/__pycache__")
PYCACHE_PATH = b"scripts/__pycache__"

def _read_staged(cwd: str, args: Tuple[str, ...]) -> Optional[bytes]:
    """Read fixed Git argv at payload cwd; unavailable/error/timeout -> None."""
    ...

def _staged_has_home_path(cwd: str) -> bool:
    """Keep O-02 cached-diff detection, using the shared bounded read."""
    ...

def _staged_has_pycache(cwd: str) -> bool:
    """Match the exact root index path or its slash-delimited descendants."""
    ...

def _blocking_rule(payload: dict) -> Optional[str]:
    """Keep O-02 precedence and trigger; append rule-3 inspection at the same gate."""
    ...

def main() -> int:
    """Keep the hook/CLI boundary; report home-path or pycache, never offending data."""
    ...
```

`_read_staged` is internal, accepts only the two fixed argument tuples above, checks cwd directory existence, and preserves O-02's `subprocess.run` semantics (`capture_output=True`, `timeout=GIT_TIMEOUT_S`, no shell, no retries). A successful empty read is `b""`; an unavailable read is `None`; a nonzero exit or timeout discards any partial stdout (no match). `_staged_has_home_path` retains UTF-8 replacement decoding and `_home_path_in`; `_staged_has_pycache` splits bytes on NUL without Git quote decoding, matching only the declared path or its `/` boundary. Do not generalize this helper into a command executor, scan file contents for pycache, enumerate blobs, or add trigger forms (no parser expansion).

### Lint and harness additions

```python
# scripts/lint_plugin.py: module constants; no new top-level functions.
HOOK_RULE3_IDS = {"B-pycache-staged", "A-pycache-clean", "A-pycache-near"}
HOOK_SKILL_RULE3 = "scripts/__pycache__"
PYCACHE_RUNNER_REL = os.path.join("odd", "P160-hooks", "outcomes", "evidence",
                                  "pycache_hook_contract.py")

def check_hook_contract(root: Path) -> None:
    """Keep every delivered pin/gate; additionally require rule-3 fixtures/coupling."""
    ...

# scripts/loop_guard_selftest.py: existing entry point/signatures unchanged.
def main() -> int:
    """Run existing fixture schema; assert each block fixture's exact rule reason."""
    ...
```

Extend the existing `gate_ok` conjunction with `HOOK_RULE3_IDS.issubset(expected_ids)`; keep all existing terms, messages, handler checks and the wired gate. Missing rule-3 ids fail through the existing `hook contract: self-test gate:` report. Require a Forbidden-section line that contains both `scripts/loop_guard.py` and `scripts/__pycache__`; absent coupling reports exactly `hook contract: loop skill does not name the pycache rule`. This line may also carry the existing `home-directory` mention. Refresh only entry-18/module/check docstrings as needed.

Add a rule-3 **core edge gate** to check 18's green condition: run `pycache_hook_contract.py <repo> <scratch> --core` via `_run_helper` from a TemporaryDirectory (argv `[str(root), str(tmp), "--core"]`); require exit 0 and `pycache-core: ok` in the combined output; a timeout is a gate failure. A missing runner reports `hook contract: missing odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py`; a non-passing run reports `hook contract: pycache edge gate: <first FAILED line>`. The wired home-path gate stays unchanged.

The harness retains its fixture vocabulary, sandbox staging, per-id output, malformed cases and latency assertions; strengthen the block branch for every existing/new fixture to **exact** rule-name stderr (`loop_guard: blocked: <rule>`) and empty stdout. Its status assertion additionally requires the exact new single-line banner. The fixture-count summary includes all ten fixtures; embedded malformed/status assertions retain their delivered counting convention.

### Evidence runner contracts (test-agent owned)

```python
# Each script keeps/uses its executable main() entry point returning a process status.
def main() -> int:
    """Validate CLI paths, execute isolated assertions, return nonzero on any failure.

    pycache_hook_contract.py also validates <mode> in {--core, --full}: --core runs only
    the declared fast subset and prints 'pycache-core: ok|FAILED <detail>'; --full runs the
    complete set and prints 'pycache: ok|FAILED <detail>'.
    """
    ...
```

`pycache_hook_contract.py <repo> <scratch> <mode>` where `<mode>` is `--core` or `--full`, exercises the AC-named rows through the real guard subprocess. `--core` runs only the fast deterministic rows — `nested-cwd`, `home-precedence`, `no-scan`, `read-independence`, `read-failures` (a fast nonzero-exit PATH proxy, not a simulated five-second timeout) and `textconv-inert` — and prints a final `pycache-core: ok|FAILED <detail>`; exit 0/1 accordingly, usage exit 2 on wrong arity. `--full` runs the complete row set, additionally covering the slow simulated-5s-timeout rows and the remaining index-state rows, and prints the final `pycache: ok|FAILED <detail>`. Each row prints `<row>: ok|FAILED <detail>`. `--core` is lint-gated (check 18); `--full` is run by scoped verification.

For `read-failures` / `read-commands` / `read-independence` / `home-precedence` / `no-scan`, a private PATH proxy for Git may observe argv and deterministically simulate a missing executable or a nonzero exit with partial stdout (fast, used in `--core`); a five-second simulated timeout is exercised only in `--full`, where the guard call is bounded by a generous outer timeout (15 seconds). It delegates normal reads only to a pre-resolved real Git executable. Observe actual subprocess calls, do not import or replace guard functions. Assert: a failed home-path read does not suppress the cache read (a cache entry still blocks); a failed pycache read ignores partial stdout; both reads independent; no read at all for `no-scan`; only the home-path read for `home-precedence`. Assert the fixed read argv and absence of writes/retries. `textconv-inert` uses a private marker-producing configured textconv and proves the configured converter is never spawned (marker file absent after the guard read) while the home path remains detectable. Fixture-setup Git calls are separately bounded at 30 seconds and excluded from guard-read observations. For `nested-cwd`, place cwd in an existing sibling directory of root `scripts/` (e.g. the repo top level or a subdir that is not under `scripts/`), so a subtree-limited listing cannot accidentally pass.

Extend the mutation runner after its delivered ten rows:
- `P1`: delete `B-pycache-staged.json`; lint exit 1, first relevant hook message `self-test gate`.
- `P2`: flip that fixture's `expected` to `allow`; same failure report.
- `P3`: disable only `_staged_has_pycache` (return False, keep home-path functional); same failure report, showing O-02's blocks do not mask absent rule 3.
- `T5`: remove only `scripts/__pycache__` from the enforced-hook skill line (its only mention in the skill); lint exit 1, `loop skill does not name the pycache rule`.
- `T6` (added in the fix pass): on the same line, replace `scripts/loop_guard.py` with a bare `loop_guard`; same failure report as `T5`.

Extend `B0` artifact requirements with the three fixtures and the edge runner. Preserve existing mutation meanings/order/assertions. Scope runner baseline becomes the full baseline hash above; allow only `check_hook_contract` to differ among lint function bodies (byte-identical `_hook_matches` and `main()`), preserve the check-call sequence and existing path scope, and add the new artifacts. Add `rule3-coupling` to verify the new README live-state/unchanged install-disable bounds and the contributor rule-3 note, plus old O-01/O-02 fixture file identity against the baseline. Docs assertions should check semantic tokens/sentences, not freeze unrelated README bytes.

### Defensive contract

```text
loop_guard.py main() (PreToolUse / CLI)
  Validates:  stdin -> delivered JSON-object/tool_name/tool_input rules; command -> str
              before matching; cwd -> non-empty str before staged reads; --status -> sole
              recognized argument; other tool fields retain O-02 validation/ignore behavior
  Fails with: malformed envelope -> exit 2 and delivered malformed-input reason; invalid
              argv -> exit 2 usage; rule hit -> exit 2 and exactly one home-path/pycache
              reason line; no hit -> exit 0 with empty stdout/stderr
  Invariants: no mutation of payload/index/tree; no guarded command execution; home-path
              precedence; status prints the exact declared banner; no sensitive path output

_read_staged(cwd, args)
  Validates:  none - internal, cwd type/non-emptiness validated by _blocking_rule;
              args are internal fixed tuples; directory existence checked before Git
  Fails with: nonexistent cwd, OSError, subprocess.TimeoutExpired or nonzero Git exit ->
              None (delivered best-effort no-match policy, partial stdout discarded);
              success -> raw stdout bytes
  Invariants: at most one read-only Git subprocess per `_read_staged` call, timeout 5
              seconds, no retries/shell; never forwards dependency output; cached diff
              disables both external diff and textconv; never substitutes process cwd

_staged_has_home_path(cwd) / _staged_has_pycache(cwd)
  Validates:  none - internal, inputs validated by _blocking_rule
  Fails with: unavailable read -> False; successful read -> declared boolean match
  Invariants: use shared _read_staged only; O-02 home-path semantics unchanged; pycache
              uses only root-relative NUL-separated index paths and exact slash boundary;
              independent of each other (a failed home-path read never suppresses pycache)

_blocking_rule(payload)
  Validates:  none - internal, envelope validated by main; optional command/cwd fields
              inspected with delivered type guards before use
  Fails with: rule match -> home-path or pycache; otherwise None
  Invariants: unchanged O-02 trigger/argv/Write/Edit behavior; at most two staged reads
              per recognized commit, ordered home-path first and skipped after a home-path
              hit; no reads on other calls; no command-parser expansion

loop_guard_selftest.py main() (CLI / fixture files)
  Validates:  delivered repo/fixture schema, unique stem-matching ids, contained relative
              staged-file paths and nonempty str contents; no new fixture fields
  Fails with: delivered usage exit 2; missing/malformed fixture, preparation/launch failure,
              incorrect exit/output/reason/status or exceeded latency -> FAILED and exit 1
  Invariants: subprocess-only guard calls; private temporary index/worktree setup and
              guaranteed cleanup; exact per-rule block assertions; existing summary format

check_hook_contract(root)
  Validates:  delivered root/hooks/fixtures/skill/README boundary checks; new required
              fixture ids, same-line enforced rule-3 coupling, and the --core edge gate
              as declared above
  Fails with: violations -> report() with hook contract: prefix; missing core runner ->
              "missing odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py";
              non-passing core run -> "pycache edge gate: <first FAILED line>";
              preserves delivered exception handling and all existing failure reports
  Invariants: additive checks only; existing semantic and wired gates unchanged;
              no new top-level lint function, mutation or non-hook check changes

pycache_hook_contract.py main() (CLI: <repo> <scratch> <--core|--full>)
  Validates:  repo -> existing directory with required artifacts; scratch -> writable
              directory outside source repo; mode -> exactly --core or --full; row setup
              and expected subprocess results checked
  Fails with: wrong CLI arity or unknown mode -> exit 2; invalid paths/setup/dependency
              failure, missing row or assertion mismatch -> named FAILED and exit 1
              (pycache-core: FAILED in --core, pycache: FAILED in --full), never a false ok
  Invariants: --core runs only the declared fast subset (no simulated 5s timeout);
              --full runs the complete set incl. slow timeout rows; never imports
              guard/lint or runs the guarded command; all writes under private scratch
              copies/sandboxes with guaranteed cleanup; bounded subprocesses;
              machine-independent output; source repo HEAD/index/tree remain unchanged

mut_hook_contract.py main() (CLI)
  Validates:  repo -> existing directory with required artifacts; scratch -> writable
              directory outside source repo; row setup/expected subprocess results checked
  Fails with: wrong CLI arity -> exit 2; invalid paths/setup/dependency failure, missing
              row or assertion mismatch -> named FAILED and exit 1, never a false ok
  Invariants: never imports guard/lint or runs the guarded command; all writes under
              private scratch copies/sandboxes with guaranteed cleanup; bounded subprocesses;
              machine-independent output; source repo HEAD/index/tree remain unchanged

scope_hook_contract.py main() (CLI)
  Validates:  repo -> existing git directory with baseline object available; reads required
              files/artifacts for hook-check, ceiling, tree-diff and rule3-coupling
  Fails with: usage -> exit 2; missing baseline/artifact, dependency failure or failed
              scope assertion -> scope: FAIL <check>: <detail> and exit 1
  Invariants: read-only; no imports of guard/lint; bounded Git reads; scope: ok only when
              every check passes; delivered skill ceiling is never raised
```

## 6. Steps

### Step 1 — Share the staged reader and enforce index-path rule 3

**Goal:** A recognized commit with a root cache index entry blocks, without regressing home-path or inspecting the ambient repository.

**File(s):** `scripts/loop_guard.py`

**Types/Signatures:**

```python
# Exact constants and doc comments are defined in section 5.
def _read_staged(cwd: str, args: Tuple[str, ...]) -> Optional[bytes]: ...
def _staged_has_home_path(cwd: str) -> bool: ...
def _staged_has_pycache(cwd: str) -> bool: ...
def _blocking_rule(payload: dict) -> Optional[str]: ...
def main() -> int: ...
```

**Implementation Notes:**
- Factor O-02's directory check and bounded Git subprocess into `_read_staged`; preserve the home-path read argv, replacement decoding, regex, trigger and early argv/content rejection. D-8's `--no-textconv` is mandatory.
- Under the existing commit/nonempty-payload-cwd gate, check home-path first, then pycache using `GIT_INDEX_ARGS`. The two reads are independent: after a home-path *match* skip the cache read; after a home-path *read failure* (no match) still run the cache read. Match root-relative index bytes exactly or by `/` boundary, never by worktree filesystem existence as a substitute for index presence.
- Append `pycache` to `RULES`; emit the existing single rule-reason format and the exact updated status banner. Implement the guard/internal-reader Defensive contract blocks; do not broaden parsing or add writes.

**Done-when:** Harness has ten passing fixture ids, `N-malformed: ok`, `--status: ok` and `failed: 0`; the edge runner's `--core` subset prints `pycache-core: ok` and its `--full` run prints `pycache: ok`; the delivered wired runner still prints `wired: ok`. Lint remains runnable; the final lint/skill pins close in Step 2.

### Step 2 — Add rule-3 semantic and enforced-skill pins

**Goal:** Lint cannot stay green after removing rule-3 coverage or its explicit hook coupling.

**File(s):** `scripts/lint_plugin.py`, `skills/agentic-backlog/SKILL.md`

**Types/Signatures:**

```python
HOOK_RULE3_IDS = {"B-pycache-staged", "A-pycache-clean", "A-pycache-near"}
HOOK_SKILL_RULE3 = "scripts/__pycache__"

def check_hook_contract(root: Path) -> None:
    """Keep delivered pins/gates and additionally require rule-3 fixtures/coupling."""
    ...
```

**Implementation Notes:**
- Add only the section-5 conjunction, the same-line skill check and the rule-3 core edge gate, with their exact failure reports. Preserve all delivered messages, semantic assertions, `_run_helper`, other lint functions, `main()` and the home-path wired gate. Refresh check-18 docstrings only.
- Replace the short enforced-hook line so the same line names `scripts/loop_guard.py`, the existing `home-directory` rule and `scripts/__pycache__`; only rules 1/4 remain pending. Keep the existing prohibitions intact. Use a byte-neutral or smaller edit within that paragraph; never raise the 83952-byte ceiling or trim unrelated skill contracts.
- Honor the lint Defensive contract. The test engineer owns mutation/scope runner extensions; docs-agent updates README/CLAUDE as required by AC-7 during its normal contract sweep, without adding an implementation documentation step.

**Done-when:** Lint exits 0 with `lint_plugin: 0 problem(s)`; mutation runner reports `rows: 15; ok: 15; failed: 0`; scope runner reports `scope: ok` after the documentation sweep; skill size is at most 83952 bytes. Harness, edge runner (both modes) and wired runner remain green. Full smoke is deferred to the loop gate, with failures investigated rather than assumed unrelated.

## 7. Delivery Record

**Delivered:** 2026-12-21   **Baseline:** `4813188fd63288203e54c5fa60d540ef14496aa1`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | Harness › `B-pycache-staged`; Edge › `nested-cache`, `tracked-cache` (--full) | failed: guard exit 0 (expected 2) — no rule 3 yet | passed — block exit 2, exact `loop_guard: blocked: pycache` |
| AC-2 | Harness › `A-pycache-clean`, `A-pycache-near`; Edge › `untracked-cache`, `deleted-cache`, `content-only` | passed already | passed — all allow |
| AC-3 | Edge › `nested-cwd` (--core), `commit-flags`, `cwd-boundary` (--full); `no-scan` (--core) | failed: guard exit 0 (expected 2) for the three reject rows; `no-scan` passed | passed — all ok |
| AC-4 | Edge › `read-independence`, `read-failures`, `textconv-inert` (--core); `read-commands` (--full); + `nonexistent-cwd`, `non-repo-cwd`, `invalid-utf8`, `exact-cache-path` (added, --full) | failed: `read-independence`, `read-commands`, `exact-cache-path` exit 0 (expected 2); `read-failures`, `non-repo-cwd`, `invalid-utf8` have no cache read yet; others passed | passed — all 18 rows ok |
| AC-5 | Harness › seven legacy ids, `N-malformed`, `--status`; Edge › `home-precedence`; Wired › `argv`, `diff`, `clean` | failed: `--status` banner lacked `pycache`; legacy/wired/home-precedence passed | passed — `cases: 10; ok: 10; failed: 0`; `wired: ok`; exact banner |
| AC-6 | Lint › `check_hook_contract`; Mut › delivered rows + `P1`, `P2`, `P3`, `T5`, `T6` | failed: `T5` genuinely red (no pin yet); `T6` was added in the fix pass and has no baseline red; `P1/P2/P3` mask-pass; `B0`/`H2` red | passed — lint `0 problem(s)`; `rows: 15; ok: 15; failed: 0` |
| AC-7 | Scope › `hook-check`, `ceiling`, `tree-diff`, `rule3-coupling` | failed: `rule3-coupling` (docs not yet swept); others passed | passed — `scope: ok` |

**Files changed:** `scripts/loop_guard.py` (shared `_read_staged` + rule-3 index-path detection via `ls-files --cached --full-name -z -- ':(top,literal)scripts/__pycache__'`); `scripts/lint_plugin.py` (check 18 rule-3 fixture pins, same-line skill coupling, pycache edge gate); `scripts/loop_guard_selftest.py` (exact per-rule block stderr + exact `--status` banner); `hooks/fixtures/cases/B-pycache-staged.json`, `A-pycache-clean.json`, `A-pycache-near.json` (new rule-3 fixtures); `odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py` (new edge runner, `--core`/`--full`); `mut_hook_contract.py` (rows P1/P2/P3/T5/T6, B0 artifacts); `scope_hook_contract.py` (baseline 4813188, MODIFIED_ALLOWED, `rule3-coupling` check, NIT double-prefix fix); `O-03-*.txt` red/green evidence (12 files; `O-03-edge-full-red.txt` and `O-03-edge-red.txt` run the edge runner with the guard of the baseline commit); `README.md` (`### Hook` pycache-live + payload/best-effort bounds; Lint bullet rule-3 pins); `CLAUDE.md` (contributor Lint note rule-3 pins); `skills/agentic-backlog/SKILL.md` (byte-neutral enforced line, 83943 ≤ 83952); `odd/P160-hooks/map.md` (O-03 pending→delivered, D-9, D-10, a Learnings row); `odd/P160-hooks/outcomes/O-03-pycache-rule.md` (card + Delivery Record)
**Tests:** 10 harness fixtures (7 legacy + 3 new), 18 edge-runner rows, 15 mutation rows (5 new), 4 scope checks (1 new) — scoped command: `python3 -I -B scripts/loop_guard_selftest.py . && python3 -I -B odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py . <scratch> --full` — 28 passed (10 fixtures + 18 edge rows), 0 failed, 0 skipped — lint: `python3 -I -B scripts/lint_plugin.py` — exit 0
**Review findings:** 3 found, 3 fixed, 0 open — (1) MAJOR: README/CLAUDE not updated for rule 3 → docs contract sweep fixed (`### Hook` pycache-live + bounds, CLAUDE rule-3 pins); (2) MINOR: missing lint/mutation/scope green evidence → captured; (3) NIT: scope-runner `rule3-coupling` double prefix → fixed
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:** none — green stage added three defensive edge rows (`nonexistent-cwd`, `exact-cache-path`, `invalid-utf8`), the fix pass added `non-repo-cwd` and `T6`, and strengthened two assertions (read-failures partial-stdout timeout, read-commands home-path-first order) to close declared failure modes; the edge runner's `_build_sandbox` was corrected to write `post_write` files after `git add -A` (a red-phase masked-pass defect: untracked-cache had actually been staged), and the docs sweep fixed the README Lint bullet alongside the `### Hook` section per the card's "README Hook/Lint text"
**Learnings:** (1) a red-phase "pass" on a row that does not exercise the new rule is masked, not proof — the `untracked-cache` row passed red only because the baseline guard had no rule 3, hiding a sandbox staging bug; sandbox rows must assert the state they intend (untracked = written after `git add`). (2) `:(top,literal)` is mandatory for a root-anchored index listing from a nested cwd — a plain prefix silently returns nothing (verified empirically); O-04 inherits this and the unchanged commit trigger. (3) Rule 3 reads index occupancy, not diff text: unchanged tracked caches block, staged deletions allow, content mentions pass — the cached-diff model would get all three wrong. (4) Sequential double-read cost ~3 ms, far under NFR-1's 50 ms. (5) The three extra edge rows were non-vacuity-proven by running the runner against deliberately mutated guards.
**Fix pass:** 2026-12-22, after an independent verification. `scripts/loop_guard.py` and the skill are unchanged. (1) The partial stdout of a failed read now contains a match (`read-failures`, `read-independence`), so a guard that keeps it fails the row; before, the row passed with any guard. (2) New edge row `non-repo-cwd`. (3) The harness fails an allow fixture that writes to stderr. (4) Lint requires the full `scripts/loop_guard.py` path on the enforced line (`T6`). (5) The edge and mutation runners reject a scratch directory inside the repository, name every setup failure and always clean up. (6) The scope runner diffs from the merge base with `origin/main`, so changes merged from `main` are not reported as this outcome's. (7) This card: the rationale of J-3 and `T5`, the map scope, the red evidence for the `--full` rows, and the counts. Checked with deliberately broken guards: partial stdout kept on a nonzero exit, partial stdout kept on a timeout, a block outside a repository, and stderr noise on allow each make the matching check fail.
**Second fix pass:** 2026-12-22, after a second independent verification that again found no defect in `scripts/loop_guard.py`, which stays unchanged. (1) Every observed edge row pins the exact list of git reads, also after a nonzero exit and after a timeout of either read, so a retry fails. (2) Each observed guard call compares the private scratch (sandbox, index and `.git` included) before and after, so a guard that writes there fails. (3) `no-scan` also sends an `Edit` payload. (4) "Empty" output is compared exactly, and the status banner must be the only output. (5) The harness counts a malformed fixture as a failure and exits 1. (6) Sandboxes stage with `git add -f`, so a contributor's global gitignore cannot hide the cache fixtures. Checked with guards that retry, write a file, scan on `Edit`, or print a blank line when blocking: each one fails.
