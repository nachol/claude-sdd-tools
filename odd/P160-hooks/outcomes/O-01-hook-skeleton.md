# O-01 — Hook walking skeleton

**Map:** `../map.md`   **Depends on:** —   **Risk:** high

## 1. Outcome

The plugin ships a `PreToolUse` hook: `hooks/hooks.json` wiring the `Bash`, `Write` and `Edit` tools to a read-only Python guard (`scripts/loop_guard.py`) that is **allow-by-default** (no rule blocks yet), reports itself active via `--status`, and hard-rejects its own malformed input (fail-loud, safe default). A self-test harness (`scripts/loop_guard_selftest.py`, with fixtures under `hooks/fixtures/cases/`) runs one allow-side case per rule family plus a malformed-input case and asserts each case's outcome; the README gains a hook section naming the four rule families and the disable path; the loop skill names the hook in its Git-policy "Forbidden, always:" section; and a new lint check (18) pins the hook files, the tool matcher coverage, the rule↔hook↔README coupling and runs the harness as a **semantic gate** (lint fails unless every per-case assertion holds). The four allow cases are regression seeds for SC-2; the block branch of the harness is implemented but not yet exercised (no rule can fire until O-02).

## 2. Acceptance Criteria

Notation:
- **Lint:** `python3 -I -B scripts/lint_plugin.py [<root>]`.
- **Guard:** `scripts/loop_guard.py`; **Harness:** `scripts/loop_guard_selftest.py <repo>`; **Fixtures:** `hooks/fixtures/cases/*.json`.
- **Four allow cases** (one per rule family, `expected: "allow"` in the fixture JSON, so the vocabulary is `allow | block`), which double as SC-2 regression seeds: `A-bash-branch` (Bash `git push -u origin agent/P160-hooks-O-04`), `A-bash-lint` (Bash `python3 -I scripts/lint_plugin.py`), `A-commit-py` (Bash `git commit -m "deliver O-01"`), `A-write-report` (Write `tool_input.file_path = "reports/O-01.md"`).
- **Malformed case** `N-malformed` is **harness-embedded, not a fixture** — its expected outcome is "the guard denies" via its own exit-code assertion, not a rule-block; it never uses the fixtures' `expected` field (so the JSON-vocabulary `allow | block` is reserved for rule cases, which start in O-02): the guard's stdin is `{}` (no `tool_name`) and `b"not json"`.
- **Runner** (SC-3 / SC-5 negations): `odd/P160-hooks/outcomes/evidence/mut_hook_contract.py`, invoked as `python3 -I -B <runner> <repo> <scratch>`. For each row it applies one mutation to a fresh copy C, runs `python3 -I -B C/scripts/lint_plugin.py C`, and requires exit 1 plus a message prefixed `hook contract: ` that identifies the defect. It prints `rows: <n>; ok: <n>; failed: <n>`.
- The test engineer writes the Harness, the Fixtures and the Runner in the red stage and saves their output as `-red.txt` / `-green.txt`. No script or output contains an absolute path of the machine it ran on.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the finished branch **When** Lint runs on the repository **Then** it prints `lint_plugin: 0 problem(s)` and exits 0, and check 18 (`hook contract: `) is green on the real tree: PreToolUse covers `Bash`, `Write` and `Edit`; the handler command resolves to `scripts/loop_guard.py`; both scripts and the four allow fixtures exist; the README hook section and the skill `loop_guard` mention are present | Test: Lint › exit 0 (check 18 passes on the unmutated copy), Runner › row `B0 baseline` |
| AC-2 | **Given** the finished tree **When** the Harness runs (`scripts/loop_guard_selftest.py <repo>`) **Then** it prints `<id>: ok` for every allow case and prints a summary with `failed: 0`; each allow case drives the guard and asserts it exits 0 with no stdout (the command is not suppressed) | Test: Harness › `A-bash-branch`, `A-bash-lint`, `A-commit-py`, `A-write-report`, summary `failed: 0` |
| AC-3 | **Given** the guard fed `{}` (no `tool_name`) and raw `not json` (**failure path: malformed input at the trust boundary**) **When** the guard runs **Then** it exits 2 with stderr `loop_guard: malformed input: …` for both, denying the call rather than silently allowing; the Harness's embedded `N-malformed` case reports ok | Test: Harness › `N-malformed` (both inputs), summary `failed: 0` |
| AC-4 | **Given** the finished tree **When** `scripts/loop_guard.py --status` runs **Then** it exits 0 and prints a line containing `loop_guard active` and `allow-by-default` (the hook's self-report), and the Harness reports each allow case's median wall-clock over 3 runs is below 50 ms (**failure path if a case exceeds the map's NFR-1 bound:** a case whose median exceeds 50 ms is reported FAILED) | Test: CLI › `--status`; Harness › per-case latency line, `all < 50 ms` |
| AC-5 | **Given** a copy where an allow case cannot actually pass (**failure path: vacuous self-test**) **When** Lint runs **Then** it exits 1 — rows: `S1` (one allow fixture's `expected` flipped to `block`) and `S2` (the guard edited to exit 2 on a valid payload, so an allow case fails) — each with a `hook contract: ` message tied to the failing case, proving lint does **not** accept a harness that merely exits 0 | Test: Runner › `S1`, `S2` |
| AC-6 | **Given** a copy with one coupling defect removed (**failure path: broken rule↔hook↔README coupling**) **When** Lint runs **Then** it exits 1 with a `hook contract: ` message: `T1` (drop `Write` from the matcher → coverage misses a required tool), `T2` (drop the `loop_guard` token from the skill's Forbidden section → skill no longer names the hook), `T3` (drop the README disable-path sentence → README no longer documents how to turn it off) | Test: Runner › `T1`, `T2`, `T3` |
| AC-7 | **Given** the finished branch **When** the Scope-Runner (`odd/P160-hooks/outcomes/evidence/scope_hook_contract.py`, same invocation) runs **Then** it prints `scope: ok` and holds: (a) `hook-check`: check 18 is the only new top-level lint function; every other check, the `_run_helper` helper and all existing checks are unchanged; (b) `ceiling`: `wc -c skills/agentic-backlog/SKILL.md ≤ CORE_CEILING_BYTES` (83952), so the net-neutral skill scaffold does not break check 17; (c) `tree-diff`: every changed/untracked path is `hooks/`, `scripts/loop_guard.py`, `scripts/loop_guard_selftest.py`, `scripts/lint_plugin.py`, `README.md`, `CLAUDE.md`, `skills/agentic-backlog/SKILL.md` or under `odd/P160-hooks/` | Test: `evidence/scope_hook_contract.py` › checks `hook-check`, `ceiling`, `tree-diff` |

**Red phase.** Before Step 1, the red runs happen against the baseline tree plus the new Harness, Fixtures and Runner:
- The Harness on the baseline fails: `A-*` cases fail (no `loop_guard.py`), `N-malformed` fails (no guard to assert against); summary `failed: 5`.
- The Runner on the baseline fails: `B0` and `T1`–`T3` fail (check 18 absent → no `hook contract: ` messages); `S1`/`S2` fail (no harness to run).
- The Scope-Runner on the baseline fails `hook-check` (no check 18) and `tree-diff`; `ceiling` holds.

**Smoke suite.** Not an acceptance criterion of this card. The outcome changes helper scripts, lint, the skill and README but no `evals/*` behavior, so the smoke suite is deferred to the gate through the project's `commands.test` (scoped verification), as in the review-only precedent (P160-context-diet O-08). A red smoke case at the gate is an unrelated failure, not a hook regression: escalate it, never edit the case.

## 3. Scope

**In:**
- `hooks/hooks.json` — one `PreToolUse` hook group, matcher `"Bash|Write|Edit"`, handler `{"type": "command", "command": "${CLAUDE_PLUGIN_ROOT}/scripts/loop_guard.py", "args": []}` (exec form). No `if`, no `Bash(...)` permission rule (the hook is unconditional-allow; rules are the guard's job from O-02).
- `scripts/loop_guard.py` — the read-only guard: `--status` self-report; default mode reads the PreToolUse JSON on stdin, validates it, exits 0 (allow, no stdout) on a valid payload, exits 2 with `loop_guard: malformed input: <reason>` on malformed input. No rule blocks yet.
- The harness infrastructure the test engineer builds in the red stage: `scripts/loop_guard_selftest.py <repo>`, fixtures `hooks/fixtures/cases/*.json` (4 allow + 1 malformed structure), the mutation Runner `evidence/mut_hook_contract.py`, the Scope-Runner `evidence/scope_hook_contract.py`, and their red/green outputs — all under `odd/P160-hooks/outcomes/evidence/` except the fixtures.
- `scripts/lint_plugin.py` — new **check 18 `hook contract`**: hooks.json parses; PreToolUse covers `Bash`/`Write`/`Edit`; the handler command resolves to an existing `scripts/loop_guard.py`; `records` the semantic gate (run the Harness in a temp dir via `_run_helper`, require exit 0 and `failed: 0` and an `<id>: ok` line per fixture); pins the skill `loop_guard` mention in the Forbidden section and the README hook section; module docstring entry 18.
- README — a hook section under `## Backlog Loop` (`### Hook`) naming the four rule families and the disable path, a clause in the **Lint** bullet, and the `Plugin Structure` tree entries for `hooks/`, `scripts/loop_guard.py`, `scripts/loop_guard_selftest.py`.
- `CLAUDE.md` — the contributor Lint note gains a clause naming check 18, kept consistent with the README **Lint** bullet (Step 4).
- `skills/agentic-backlog/SKILL.md` — a net-neutral mention of the hook (`scripts/loop_guard.py`) in the Git-policy "Forbidden, always:" section (SC-5 scaffold), staying at-or-below `CORE_CEILING_BYTES`.
- `.claude-plugin/plugin.json` version bump is **not** required (map conventions: bump once per release; the hook ships with this outcome's PR).

**Out:**
- Any rule block. The guard rejects nothing a command legitimately runs — `allow-by-default` (O-02..O-05 add and self-test the four rules).
- Live-session installation. O-01 does **not** add the hook to this repo's `.claude/settings.json`; the Harness + lint prove the payload→exit contract deterministically, and the README documents the per-project install and disable step. A real Claude Code session firing the hook is exercised at the SC-2 eval stage (O-04), not here.
- Tools other than `Bash`/`Write`/`Edit` (e.g. `NotebookEdit`, agent subprocesses). Best-effort, bounded by the documented surface (map Q-1); a later outcome may widen the matcher.
- The detection/inspection engine that reads git tree/staged content (home-path-in-file, `__pycache__`); O-02 builds it, O-03 reuses it (map R-3, R-4 deferred).
- Enforcement of every prose "never" rule beyond the four families (map §2.4 non-goal).
- Any eval case change (map NFR-3; smoke deferred to gate).

**Applies from the map:**
- R-1 (ship `hooks/` in the plugin, reference from project settings) and R-2 (hook is read-only; reject-vs-allow by exit code, never writes state).
- §2.5 conventions: Python 3, stdlib-only; `hooks/hooks.json` + `scripts/loop_guard.py`, fixtures under `hooks/fixtures/`; lint checks in `scripts/lint_plugin.py`; defensive-programming baseline (§2.5 Conventions row).
- NFR-1 (latency measured in O-01), NFR-2 (legible rejection line: `loop_guard: malformed input: …`), NFR-3 (rules/fixtures are data: one fixture row per rule family, self-tested).
- Hard constraints of §2.1 (read-only, no state mutation, PreToolUse mechanism, best-effort bounded surface) and non-goals of §2.4.
- Assumptions A-1 (JSON on stdin, exit code contract) and A-2 (the actual argument surface is pinned by O-01's cross-boundary probes — the Harness feeds the documented `tool_name`/`tool_input`/`cwd` fields). Q-1 → Bash/Write/Edit, decided below.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Configuration (matcher surface) | One `PreToolUse` group, matcher `"Bash\|Write\|Edit"`, handler `{"type": "command", "command": "${CLAUDE_PLUGIN_ROOT}/scripts/loop_guard.py", "args": []}`. No `if`/permission rule. `Bash\|Write\|Edit` is exact-name alternation (alphanumeric+`|` only), matching all three tools and no others. Exec form (`args: []`) so `${CLAUDE_PLUGIN_ROOT}` is expanded and never re-quoted through a shell | Documented hook schema (map Q-1 → the tools the loop drives); one group keeps the config minimal (map §2.1 soft "single short script/applies"). Rejected: an `if: Bash(git push*)` permission-style guard (map §2.4 non-goal: the hook is the guard, not the permission system), and a matcher omitted/`"*"` (would also fire on tools outside the coverable surface and on the Monitor tool, map Q-1) | decided |
| J-2 | Configuration (install surface) | Ship `hooks/hooks.json`; do **not** write it into this repo's `.claude/settings.json` in O-01. The Harness + check 18 prove the payload→exit contract deterministically in CI; the README's `### Hook` section documents the per-project install and the disable step. A live session firing the hook is the SC-2 verification exercised in O-04 | Keeps the walking skeleton deterministic and CI-safe (no live hook during development, before any rule exists); matches R-1 (ship in plugin, reference from project settings — the *consumer's* settings). Rejected: wiring settings.json now (makes the plugin's own owner loop run under an un-rule-guarded hook before O-02 exists; a dead hook would silently guard nothing) | decided |
| J-3 | Error model (trust boundary) | Guard default mode: validate stdin (JSON object; `tool_name` is a non-empty str; `tool_input` is a dict); valid → exit 0 allow with **no stdout**; malformed → exit 2 with stderr `loop_guard: malformed input: <reason>`. `--status` → exit 0, line `loop_guard active; allow-by-default; rules: none`. Deny-on-malformed is the safe default (DP6); it is also the one genuinely-failing path O-01 can test | DP1 validates at the entry point; DP2 fail-loud; DP6 deny on unknown/malformed. A PreToolUse exit 0 with no output means "continue normal permission flow", so allow must be silent; exit 2 is the documented hard-block (reason = stderr), which is exactly the safe outcome for a payload the guard cannot trust. Not covered by the hooks reference: Write/Edit `tool_input.content` / `old_string`/`new_string` — O-01 does not assert them (it only needs `tool_input` to be a dict; rules that inspect those live in O-05) | decided |
| J-4 | Behavioral contract (self-test harness) | `scripts/loop_guard_selftest.py <repo>` asserts each fixture's declared outcome: `expected: "allow"` → guard exits 0 with no stdout; `expected: "block"` → guard exits 2 with an stderr line naming a rule. It prints `<id>: ok\|FAILED` per fixture, a latency line per allow case, a `N-malformed` result for its embedded deny-on-malformed assertion, and `cases: <n>; ok: <n>; failed: <n>`; exit 0 iff every assertion holds. O-01 ships only the four `allow` fixtures; `N-malformed` is **harness-embedded** (its own exit-2 assertion, not a fixture and not a rule-block), so the fixture `expected` vocabulary stays `allow \| block` and is reserved for the rule cases that O-02..O-05 add | SC-1 / D-1 "one blocked + one allowed case per rule": the harness is the mechanism that declares and asserts the per-case outcome; the map assigns the harness to O-01 and the per-rule cases to O-02..O-05. The embedded malformed assertion gives O-01 a real failing path even with no rule block, without conflating "deny on malformed trust-boundary input" with a rule | decided |
| J-4a | Behavioral contract (harness/implement ordering) | test-agent builds the Harness and the four fixtures in the **red** stage to a fixed output contract (section 5.3); implement-agent builds `loop_guard.py`, `hooks.json` and check 18 against that same contract. There is no deadlock: check 18 only *runs* the Harness, and the Harness only *drives* the guard; each side implements to the shared 5.3/5.1 signatures, and both are red until Steps 1–4 land | A lint check that shells out to a test-owned harness needs a stable interop contract; fixing it in section 5.3 lets two agents implement independently (map D-1/SC-1) | decided |
| J-5 | Internal mapping (SC-5 skill scaffold) | Check 18 asserts the skill's normalized Forbidden-section text contains the token `scripts/loop_guard.py` (or `loop_guard`), and the Scope-Runner's `ceiling` check keeps the skill ≤ `CORE_CEILING_BYTES`. Implement-agent makes the scaffold **net-neutral** in bytes (add the hook name; trim an equal number of bytes from the same Git-policy paragraph) so check 17 still passes | SC-5 assigns O-01 the scaffold ("the loop skill names the hook next to the four rules"); the skill sits exactly at 83952 (map Learnings / P160-context-diet), so any net-positive edit breaks check 17 — a net-neutral edit keeps both SC-5 and the ratchet. O-02..O-05 add the per-rule mentions | decided |
| J-6 | Behavioral contract (semantic gate) | Check 18 runs the Harness in a `tempfile.TemporaryDirectory()` via the existing `_run_helper` (per Call: read fixtures from `<root>/hooks/fixtures/cases/`, run `<root>/scripts/loop_guard.py`), and fails with a `hook contract: ` message unless: the Harness exits 0, its summary shows `failed: 0`, the number of `<id>: ok` lines equals the fixture count, and one `<id>: ok` line exists per fixture id. So a vacuous/empty or silently-swallowing harness fails lint even when it exits 0 | SC-1 explicitly rejects "merely that the script exits 0" — the gate must assert per-case outcomes. Counting one ok line per fixture id and `failed: 0` makes the harness's own assertions binding (rows S1/S2) | decided |
| J-7 | Internal mapping (README + coupling pins) | Check 18 pins, in addition to the files/matcher: the README has a `### Hook` section under `## Backlog Loop` naming the four rule families and a disable path (SC-4), and the `Plugin Structure` tree lists `hooks/` and the two `scripts/` files. README's **Lint** bullet gains a clause naming check 18 (SC-5 "lint pins the coupling") | SC-4 requires the README to say what the hook rejects and how to turn it off; SC-5 requires lint to tie the rule list, the hook and the README together. Keeping the README edits minimal-but-lint-gated means lint cannot be green before the section exists (row T3) | decided |

## 5. Contract

### 5.1 `scripts/loop_guard.py` (read-only guard; exposed across the trust boundary as a PreToolUse hook and a CLI)

```python
#!/usr/bin/env python3
"""Allow-by-default read-only PreToolUse guard (O-01 walking skeleton).

CLI:
  loop_guard.py --status              print the active banner, exit 0
  loop_guard.py                       read one PreToolUse JSON payload on stdin:
                                        valid   -> exit 0, no stdout (allow)
                                        malformed -> exit 2, stderr 'loop_guard: malformed input: <reason>'
No rule blocks yet (O-02..O-05 add them). Never writes state; read-only over the payload.
"""
import json
import sys
from typing import Dict, Optional

GUARD_NAME = "loop_guard"
REQUIRED_TOOLS = ("Bash", "Write", "Edit")          # the wired matcher surface (J-1)

def main() -> int:
    if len(sys.argv) == 2 and sys.argv[1] == "--status":
        print(f"{GUARD_NAME} active; allow-by-default; rules: none")
        return 0
    if len(sys.argv) != 1:
        print(f"{GUARD_NAME}: usage: loop_guard.py [--status]", file=sys.stderr)
        return 2
    payload = sys.stdin.read()
    if not _is_valid_payload(payload):
        print(f"{GUARD_NAME}: malformed input: not a valid PreToolUse JSON object", file=sys.stderr)
        return 2                                   # deny, safe default (DP6)
    return 0                                        # allow, silent

def _is_valid_payload(raw: str) -> bool:
    """True iff raw is a JSON object with a non-empty str 'tool_name' and a dict 'tool_input'."""
    try:
        obj = json.loads(raw)
    except ValueError:
        return False
    return (isinstance(obj, dict)
            and isinstance(obj.get("tool_name"), str) and len(obj["tool_name"]) > 0
            and isinstance(obj.get("tool_input"), dict))

if __name__ == "__main__":
    sys.exit(main())
```

### 5.2 Defensive contract

```text
loop_guard.py (invoked as a PreToolUse hook: stdin = one PreToolUse JSON payload)
  Validates:  payload -> a JSON object (parse); tool_name -> a non-empty str; tool_input -> a dict;
              every other field ignored (Write/Edit content fields are not asserted, J-3)
  Fails with: unparseable or missing/empty tool_name or non-dict tool_input -> exit 2,
              stderr "loop_guard: malformed input: <reason>" (blocked, hard error, DP1/DP2/DP6)
  Invariants: read-only; never writes files or state; allow (exit 0) prints nothing to stdout;
              exit codes follow the PreToolUse contract (0 allow, 2 hard block, reason on stderr, map A-1)

loop_guard.py --status (CLI self-report)
  Validates:  none -- fixed no-argument subcommand
  Fails with: never fails (exit 0); unexpected argv (arg present but != "--status") -> exit 2 usage line
  Invariants: prints exactly one line; writes nothing else

loop_guard.py _is_valid_payload(raw: str) -> bool       # internal
  Validates:  none -- internal, called by main() on stdin text
  Fails with: never raises (json.errors caught; ValueError -> False)
  Invariants: pure; side-effect free; returns False only for malformed payloads rejectable by exit 2
```

### 5.3 `scripts/loop_guard_selftest.py <repo>` (harness)

```text
loop_guard_selftest.py(repo)
  Validates:  repo -> an existing directory that has hooks/fixtures/cases/*.json (>=1 fixture) and
              scripts/loop_guard.py; every fixture id is unique; every fixture declares id, rule,
              tool_name, tool_input and expected in {"allow","block"}
  Fails with: missing repo/fixtures/guard, a malformed fixture, or an assertion that fails ->
              it prints "<id>: FAILED <detail>" and returns exit 1; a block case whose guard prints no
              rule-naming stderr -> FAILED; an allow case whose guard exits !=0 or prints stdout -> FAILED;
              the embedded N-malformed assertion (guard fed '{}' and 'not json') whose guard does not
              exit 2 with 'malformed input' stderr -> FAILED
  Invariants: runs the guard via subprocess (never imports it); writes only inside a private
              temp dir; leaves the working tree untouched; stdout carries one "<id>: ok|FAILED" line
              per fixture, an "N-malformed: ok|FAILED" line, a latency line per allow case, the
              guard's `--status` banner (run `scripts/loop_guard.py --status`, asserting exit 0 and a
              line containing 'loop_guard active' and 'allow-by-default') echoed with a
              "--status: ok|FAILED" line, and a final "cases: <n>; ok: <n>; failed: <n>" summary
              where <n> is the fixture count and the embedded case is reflected only in failed
```

### 5.4 `scripts/lint_plugin.py` — check 18 `hook contract`

```text
check_hook_contract(root)
  Validates:  root -> an existing directory (guaranteed by main()); hooks/hooks.json and
              scripts/loop_guard.py and scripts/loop_guard_selftest.py are read if present and
              each reports hook contract deviations as report(...) lines prefixed "hook contract: "
  Fails with: never raises; each violation is one report(...) to problems:
              - hooks/hooks.json unreadable/unparseable -> "hook contract: hooks/hooks.json <err>"
              - PreToolUse absent or missing a matcher that covers one of Bash/Write/Edit ->
                "hook contract: PreToolUse matcher does not cover '<tool>'"
              - a PreToolUse handler command "${CLAUDE_PLUGIN_ROOT}/<p>" whose <p> is not an existing
                file under root -> "hook contract: handler command '<cmd>' does not resolve to <p>"
              - scripts/loop_guard.py or scripts/loop_guard_selftest.py absent ->
                "hook contract: missing <script>"
              - the skill's Forbidden section text lacks 'loop_guard' ->
                "hook contract: loop skill does not name the hook in its Forbidden section"
              - README lacks the '### Hook' section or the disable path ->
                "hook contract: README hook section missing / disable path missing"
              - the Harness fails the semantic gate (exit !=0, or failed:>0, or an ok line missing
                for a fixture id, or the ok-line count != fixture count) ->
                "hook contract: self-test gate: <first_harness_failure_line>"
  Invariants: read-only; runs the Harness via _run_helper from a TemporaryDirectory (cwd is that
              temp dir and argv carries the real root), so the Harness never writes under the repo;
              resolves ${CLAUDE_PLUGIN_ROOT}/<p> against root; appends to `problems` only
```

## 6. Steps

### Step 1 — Build the read-only guard

**Goal:** `scripts/loop_guard.py` parses the PreToolUse JSON on stdin, allows a valid payload (exit 0, silent), denies a malformed payload (exit 2, legible stderr), and reports itself active via `--status`.

**File(s):** `scripts/loop_guard.py` (new)

**Types/Signatures:**

```python
def main() -> int ...                  # section 5.1
def _is_valid_payload(raw: str) -> bool ...   # section 5.1
```

**Implementation Notes:**
- Follow section 5.1 exactly: `--status` printing `loop_guard active; allow-by-default; rules: none`; default mode `sys.stdin.read()`, `_is_valid_payload`, exit 0 allow / exit 2 deny, stderr `loop_guard: malformed input: …`; unexpected argv → usage + exit 2.
- No rule blocks (map O-01 "allow-by-default"); do not add any `tool_input.command` / `file_path` inspection.
- Keep it stdlib-only and read-only (R-2): no file writes, no logging to disk, no state.
- Root shebang (`#!/usr/bin/env python3`) so the hooks `command` can invoke it directly.

**Done-when:**
- `python3 -I -B scripts/loop_guard.py --status` prints `loop_guard active; allow-by-default; rules: none`, exit 0.
- `python3 -I -B scripts/loop_guard.py` with `{}` on stdin exits 2, stderr starts `loop_guard: malformed input:`.
- `python3 -I -B scripts/loop_guard.py` with a payload `{"tool_name": "Bash", "tool_input": {"command": "git status"}}` on stdin exits 0, no stdout.

### Step 2 — Ship `hooks/hooks.json`

**Goal:** a valid `PreToolUse` config wiring `Bash`, `Write` and `Edit` to the guard (J-1), deterministically verifiable by check 18.

**File(s):** `hooks/hooks.json` (new)

**Types/Signatures:**

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|Write|Edit",
        "hooks": [
          {"type": "command", "command": "${CLAUDE_PLUGIN_ROOT}/scripts/loop_guard.py", "args": []}
        ]
      }
    ]
  }
}
```

**Implementation Notes:**
- Exactly the schema above. `args: []` is the exec form so `${CLAUDE_PLUGIN_ROOT}` expands without a shell re-quote (J-1). No `if`, no `Bash(...)` permission rule.
- Do **not** reference this file from `./.claude/settings.json` (J-2); consuming projects reference it per README.
- The guard must stay reachable: check 18 resolves the `${CLAUDE_PLUGIN_ROOT}/` prefix to the plugin root and requires `scripts/loop_guard.py` to exist there.

**Done-when:**
- `python3 -c "import json,sys; json.load(open('hooks/hooks.json'))"` succeeds.
- Check 18's matcher-coverage requirement passes for `Bash`, `Write`, `Edit` (once Step 4 lands).

### Step 3 — Add check 18 `hook contract` and its semantic gate

**Goal:** lint pins the hook files, the tool coverage, the rule↔hook↔README coupling, and runs the Harness as a SC-1 semantic gate.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
HOOK_PREFIX     = "hook contract: "
HOOK_JSON_PATH  = "hooks/hooks.json"
HOOK_GUARD      = "scripts/loop_guard.py"
HOOK_SELFTEST   = "scripts/loop_guard_selftest.py"
HOOK_MATCHER    = "PreToolUse"
HOOK_REQUIRED   = ("Bash", "Write", "Edit")        # same surface as the guard (J-1)
HOOK_SKILL      = "skills/agentic-backlog/SKILL.md"
HOOK_SKILL_TOKEN = "loop_guard"                    # normalized, in the Forbidden section
HOOK_README     = "README.md"
HOOK_README_SECTION = "### Hook"
HOOK_DISABLE    = "disable"                        # normalized README disable-path token

def _hook_matches(tools: Set[str], matcher: str) -> bool: ...   # splits matcher on |/,; ^tokens ⊆ matcher
def check_hook_contract(root: Path) -> None: ...                # section 5.4
```

**Implementation Notes:**
- `_hook_matches(tools, "Bash|Write|Edit")`: the shipped matcher is exact-name alternation (`Bash|Write|Edit`); split on `|`, `,` and whitespace and require `HOOK_REQUIRED` ⊆ the token set. A matcher that is not a valid exact-name alternation (it carries other punctuation → a regex) is reported as `hook contract: matcher '<m>' must be exact-name alternation`, because the R-1 config is pinned to exact alternation (J-1); there is no regex fallback.
- Resolve each PreToolUse handler command: strip a leading `${CLAUDE_PLUGIN_ROOT}/` and check `(root / fragment).exists()`; a bare absolute path is accepted only if it points under `root`.
- Semantic gate: run the Harness with `_run_helper(Path("scripts/loop_guard_selftest.py"), [str(root)], "", cwd=<tmp>)` from a `TemporaryDirectory` spawned under root; a timeout returns (-1, "", "timeout"), which check 18 reports as a gate failure. Require exit 0, `failed: 0` in the summary, the count of `<id>: ok` lines == fixture count (the four `.json` fixtures in `hooks/fixtures/cases/`), and one `<id>: ok` per fixture id (J-6). The embedded `N-malformed` line must also be `ok` (its failure shows in `failed: 0`).
- Add module docstring entry `18. Hook contract: ...` (matching §2.5 convention that lint self-tests its text checks). Do not touch `_run_helper` or any other check (Scope-Runner asserts this).
- Register `check_hook_contract(root)` in `main()`.

**Done-when:**
- Lint prints `0 problem(s)` and exits 0 on the finished tree.
- The Runner's `B0`, `S1`, `S2`, `T1`, `T2`, `T3` rows pass (`rows: 6; ok: 6; failed: 0`) — built by test-agent in the red stage.

### Step 4 — Pin the coupling text: README hook section, skill mention, docstrings

**Goal:** the README and the loop skill carry the SC-4/SC-5 text that check 18 requires, so lint is green and the rule↔hook↔README coupling is documented.

**File(s):** `README.md`, `skills/agentic-backlog/SKILL.md`

**Implementation Notes:**
- README: add a `### Hook` subsection under `## Backlog Loop` that names the four rule families (force-push/history-rewrite/push-to-default; home-directory path in a commit; `scripts/__pycache__` staged; writing the human-authored backlog file or project config while a tick runs) and documents the disable path (remove the `PreToolUse` hooks reference from `.claude/settings.json`). Include the word `disable` so check 18's README token matches. Add `scripts/loop_guard.py`, `scripts/loop_guard_selftest.py` and a `hooks/` entry to the `Plugin Structure` tree, and one clause to the **Lint** bullet naming check 18.
- Skill (net-neutral, J-5): in the `Forbidden, always:` section, mention the hook (`scripts/loop_guard.py`) next to the forbidden list; trim an equal number of bytes from the same paragraph so `wc -c skills/agentic-backlog/SKILL.md` stays ≤ `CORE_CEILING_BYTES` (83952). The edit must keep the normalized token `loop_guard` present in that section.
- Do not widen the On-demand registry or README `Loop skill layout` table (the hook is not a moved section).
- Keep the README **Lint** bullet and the CLAUDE.md contributor note consistent (docs-agent finalizes prose during the contract sweep; lint must be green at close).

**Done-when:**
- Lint prints `0 problem(s)`; `wc -c skills/agentic-backlog/SKILL.md ≤ 83952` (check 17 passes); the Scope-Runner prints `scope: ok`.
- The four new allow fixtures and `N-malformed` all pass the Harness (`failed: 0`).

## 7. Delivery Record

**Delivered:** 2026-12-21   **Baseline:** `7b264ae`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | Lint › check 18 on the real tree; `evidence/mut_hook_contract.py` › `B0` | `hook contract:` check absent → lint exit 0 without it | passed — lint `0 problem(s)`, `B0` ok |
| AC-2 | `scripts/loop_guard_selftest.py` › `A-bash-branch`, `A-bash-lint`, `A-commit-py`, `A-write-report` | failed: guard missing | passed — `cases: 4; ok: 4; failed: 0` |
| AC-3 | `scripts/loop_guard_selftest.py` › `N-malformed` (failure path) | failed: guard did not exit 2 | passed — `N-malformed: ok` |
| AC-4 | CLI › `--status`; Harness › per-case latency | failed: guard missing | passed — `--status` exit 0; all cases < 50 ms (≈17 ms) |
| AC-5 | `evidence/mut_hook_contract.py` › `S1`, `S2` (failure path: vacuous self-test) | failed: lint exit 0, no `hook contract:` line | passed — `S1`, `S2` ok |
| AC-6 | `evidence/mut_hook_contract.py` › `T1`, `T2`, `T3` (failure path: broken coupling) | failed: lint exit 0, no `hook contract:` line | passed — `T1`, `T2`, `T3` ok |
| AC-7 | `evidence/scope_hook_contract.py` › `hook-check`, `ceiling`, `tree-diff` | failed: `hook-check`, `tree-diff` (`ceiling` held) | passed — `scope: ok` |

**Files changed:** `hooks/hooks.json` (PreToolUse wiring Bash/Write/Edit → guard); `hooks/fixtures/cases/*.json` (4 allow fixtures); `scripts/loop_guard.py` (read-only allow-by-default guard); `scripts/loop_guard_selftest.py` (acceptance harness + embedded N-malformed + block-branch assertion); `scripts/lint_plugin.py` (check 18 `hook contract` + semantic gate); `README.md` (`### Hook` section, Plugin Structure tree, Lint bullet); `skills/agentic-backlog/SKILL.md` (net-neutral `loop_guard` scaffold, 83952 bytes); `CLAUDE.md` (contributor Lint note names check 18); `odd/P160-hooks/map.md` (O-01 in-progress→delivered, Decision Log D-5); `odd/P160-hooks/outcomes/O-01-hook-skeleton.md` (card + Delivery Record); `odd/P160-hooks/outcomes/evidence/` (`mut_hook_contract.py`, `scope_hook_contract.py`, `*-red.txt`, `*-green.txt`)
**Tests:** 6 added (harness with 4 allow fixtures + embedded N-malformed; mutation runner 6 rows; scope runner 3 checks) — scoped command: `python3 -I -B scripts/loop_guard_selftest.py <repo>` — 4 passed, 0 failed, 0 skipped — lint: `python3 -I -B scripts/lint_plugin.py` — exit 0
**Review findings:** 1 found, 1 fixed, 0 open — harness block-branch strengthened to assert exit 2 + rule-naming stderr (per J‑4)
**Docs updated:** `README.md`, `CLAUDE.md`, `skills/agentic-backlog/SKILL.md`
**Deviations from card:** none — implementation notes: check 18 hardened defensively beyond the card's literal message list (duplicate/missing ok-line, guard-handler binding, seeded-fixture existence, outer exception guard: "never raises"); skill mention net-neutral per J‑5; `chmod +x` on the guard for the hook `command`
**Learnings:** the PreToolUse mechanism and the SC‑1 semantic gate are verified end to end; the block branch of the harness now asserts exit 2, ready for O‑02's first real block fixture; the content-inspection engine is deferred to O‑02 as planned.