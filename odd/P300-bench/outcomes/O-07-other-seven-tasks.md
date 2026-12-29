# O-07 — The other seven tasks

**Map:** `../map.md`   **Depends on:** O-03, O-12   **Risk:** low

## 1. Outcome

Ten tasks are shipped in `bench/tasks/` — the three pilot tasks and seven more, so the set is 4 small, 4 medium and 2 contract or security, in at least two languages — and `bench.py check` shows, without a session, that the hidden tests of every one fail on its `start/` and pass on its `reference/`.

## 2. Acceptance Criteria

All tests are cases of `bench/selftest.py`. They run no session and no model (SC-5); the check is called through the harness with the stub CLI on `PATH`.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the ten shipped tasks of 5.2 **When** `check` is called **Then** it exits 0, prints `ok` for each of the ten ids (for the three JavaScript tasks the fixed skip line of O-03 5.1 when `node` is not on the `PATH`), leaves the tasks folder unchanged and nothing in the temporary folder, and the ids of the lines are exactly the ten distinct ids | Test: `bench/selftest.py` › `check-shipped` |
| AC-2 | **Given** the shipped tasks folder **When** the self-test reads each task with `load_task` **Then** the ids are the ten of 5.2, the `test_command` languages are 7 Python (`python3`) and 3 JavaScript (`node`), and the sizes split 4 small, 4 medium and 2 contract or security | Test: `bench/selftest.py` › `shipped-tasks` |
| AC-3 (failure path) | **Given** a copy of one new Python task whose `start/` is replaced by a copy of its `reference/` (so every hidden test passes on `start/`) **When** `check` is called **Then** it exits 1 with that task's `FAILED` line and the other rules of O-03 5.1 still apply; the untouched copy of the same task exits 0 with `ok` | Test: `bench/selftest.py` › `shipped-failures` |

## 3. Scope

**In:**
- `bench/tasks/` — the seven new folders of 5.2: `pilot-caesar`, `pilot-fraction`, `pilot-roman`, `pilot-morse`, `pilot-parking`, `pilot-schedule`, `pilot-token`; each with `task.json`, `prompt.md`, `start/`, `reference/`.
- test-agent, before Step 1: the extended `check-shipped` and the new cases `shipped-tasks` and `shipped-failures`, and their names in `BENCH_CASES` of `scripts/lint_plugin.py` (and `SHIPPED_TASK_*` names in `bench/selftest.py`). After each step: the files of `hidden/` of the step's tasks, written from each `prompt.md` and not from `reference/`; they assert only what `prompt.md` states.
- docs-agent: the README Benchmark section — the "three tasks" count and the "Shipped tasks" bullet (ten tasks, the sizes, the 7 Python / 3 JavaScript split, `node`).

**Out:**
- `bench/bench.py` — its run/report/check/estimate logic, `load_task`'s key set, the arms, the diffs and the report, unchanged.
- A `size` field in `task.json`: the composition is pinned by the `shipped-tasks` case, not by the harness (J-3).
- The pilot, the reports, the diffs of `bench/diffs/` and everything O-13 ships.

**Self-test time:** the suite takes 32.1 s of 60 (O-14 record). `check-shipped` gains the seven tasks, about 1 s each (two test runs per task on temporary copies); `shipped-tasks` is in-process; `shipped-failures` calls `check` on a one-task folder twice. Together about 10 s, so the suite stays well under 60 s. The new cases run in the pool with no sleeps, and the hidden tests of the new tasks hold a few methods each and no large data (J-4).

**Applies from the map:** A-1, A-2, A-5; §2.1 (files under `bench/`), §2.2 (the self-test in time), §2.3 (Task), §2.5 (standard library, English, defensive baseline, tests never spend), SC-5; the check rules of O-03 5.1 and the O-10 contamination rule (task ids and hidden-test names distinctive and absent from `prompt.md` and `start/`); the O-12 in-process rule and the O-08 learning that later cases stay cheap. Traceability: §4.1 "10 tasks, at least two languages, hidden tests | O-03, O-07, A-2, A-5". D-17: a security task can come with O-07.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Task content | The seven tasks are those of 5.2: three small (one more Python, one JavaScript, one more Python), three medium (two Python, one JavaScript) and one security (Python) | See the options below; each is precise enough that hidden tests written from `prompt.md` alone decide it, and each is independently deliverable in one SDD tick | decided |
| J-2 | Task content | The second contract-or-security slot is a security task, `pilot-token`: HMAC-SHA256 sign/verify whose hidden tests check that a tampered token, a wrong secret and a malformed token are rejected (fail closed) | D-17 reserves a security task for O-07; `pilot-holds` is already the contract task, and a defensive-property task measures whether a cheaper workflow still delivers secure code | decided |
| J-3 | Public API | The composition (4 small / 4 medium / 2 contract or security; 7 Python / 3 JavaScript) is pinned by the `shipped-tasks` self-test case, not by a `size` field in `task.json` | `load_task` requires exactly the keys `version`, `id`, `test_command`, `hidden_tests` (O-03); a new key would change `bench.py`, which O-07 must not | decided |
| J-4 | Self-test time | Each new task adds about 1 s to `check-shipped`; its hidden tests hold no sleeps and no large data, and the new cases run in-process or on a one-task folder, so the suite stays under 60 s | §2.2; the O-08 and O-12 learnings say later cases must stay cheap. See the options below | decided |

**J-1 options.**
- (a) The seven tasks of 5.2 (recommended, decided): `pilot-caesar`, `pilot-fraction`, `pilot-roman` (small), `pilot-morse`, `pilot-parking`, `pilot-schedule` (medium), `pilot-token` (security). Distinct skills from the pilot's three, all standard-library, each specifiable in a `prompt.md` that is enough alone.
- (b) A different mix, e.g. three JavaScript mediums: then a machine without `node` can check fewer tasks, and the two languages are covered either way.
- (c) Other domains (a JSON schema validator, date arithmetic, a small queue): equally valid; the concrete choice is taste as long as each `prompt.md` is unambiguous and the task is solvable in one tick.
What would change my mind: a probe showing that a task of 5.2 does not route to SDD in one tick, or two review solutions that disagree on the `prompt.md` of one.

**J-2 options.**
- (a) `pilot-token` (recommended, decided): an HMAC sign/verify task whose hidden tests check that a tampered message, a wrong secret, an empty message and a malformed token are rejected and that `verify` fails closed on every malformed string. It complements the contract task (`pilot-holds`) with a defensive-property task.
- (b) No security task: the second contract-or-security slot is another contract task, and the set has no security flavor.
- (c) Another security task (HTML escaping, password hashing): equally valid; HMAC is chosen for its precise, black-box-testable properties (a naive start that signs without the secret fails the wrong-secret test).
What would change my mind: a security task that cannot be specified precisely enough for hidden tests written from `prompt.md` alone.

**J-4 options.**
- (a) Keep each new task's hidden tests cheap (a few methods, no sleeps, no large data) so `check-shipped` gains about 1 s per task (recommended, decided).
- (b) Reduce `check-shipped` to a static load (no test runs): faster, but it stops verifying the point of the free check — that the hidden tests decide `start/` and `reference/`.
What would change my mind: a measured suite time near 60 s after O-07; then the check is made cheaper, or the limit revisited in a refine.

## 5. Contract

### 5.1 The free check stays

`bench.py check` and `check_task` are unchanged from O-03 5.1: each task folder is loaded by `load_task` (exactly the keys `version`, `id`, `test_command`, `hidden_tests`; the id a valid id equal to the folder name; `test_command` with exactly one `{file}`; each hidden test a file of `hidden/`), and checked by `check_task` — the task id and the hidden-test names appear in no `prompt.md` and in no path or file of `start/`, `start/` has no `backlog.md` and no `.claude` at its top level, no hidden test passes on a copy of `start/`, and every one passes on a copy of `reference/`. A `node` task without `node` prints `skipped (node not found)`; its rules that need no test run still apply. The new tasks honor these rules.

### 5.2 The seven tasks

Each `prompt.md` states the behavior below in plain sentences, with the file names, the signatures, the errors, "standard library only" and the language. The `start/` file is a stub that raises `NotImplementedError` (Python) or throws (JavaScript) — never correct code. `reference/` is a complete working tree, not an overlay.

| Id | Size | `test_command` | Files in `start/` | `hidden_tests` |
|----|------|----------------|-------------------|----------------|
| `pilot-caesar` | small | `python3 -B -m unittest {file}` | `caesar.py` (a stub) | `heldout_caesar_text.py`, `heldout_caesar_errors.py` |
| `pilot-fraction` | small | `node --test {file}` | `fraction.mjs` (a stub) | `heldout_fraction_reduce.mjs`, `heldout_fraction_errors.mjs` |
| `pilot-roman` | small | `python3 -B -m unittest {file}` | `roman.py` (a stub) | `heldout_roman_values.py`, `heldout_roman_errors.py` |
| `pilot-morse` | medium | `python3 -B -m unittest {file}` | `morse.py` (a stub) | `heldout_morse_encode.py`, `heldout_morse_decode.py` |
| `pilot-parking` | medium | `python3 -B -m unittest {file}` | `parking.py` (a stub) | `heldout_parking_fee.py`, `heldout_parking_errors.py` |
| `pilot-schedule` | medium | `node --test {file}` | `schedule.mjs` (a stub) | `heldout_schedule_merge.mjs`, `heldout_schedule_slot.mjs` |
| `pilot-token` | security | `python3 -B -m unittest {file}` | `signing.py` (a stub) | `heldout_token_sign.py`, `heldout_token_verify.py` |

**`pilot-caesar`:** `caesar(text, shift)` returns `text` with every letter shifted `shift` positions in the alphabet, wrapping around; a letter is a character of A-Z or a-z, and its case is kept. A `shift` of 26 changes nothing, and negative shifts go back (`caesar("a", -1)` gives `"z"`).
- `text` is a string; a character outside A-Z, a-z is copied as it is.
- An empty `text` gives `""`.
- `text` that is not a string, or `shift` that is not an `int` (a `bool` and a float such as `2.0` do not count), raises `ValueError`.
- The function does not change its arguments.

**`pilot-fraction`:** `reduceFraction(numerator, denominator)` returns the fraction in lowest terms as `[numerator, denominator]`, an array of two numbers.
- Both arguments are integers (`Number.isInteger`); anything else — a float, `NaN`, `Infinity`, a non-number — throws `RangeError`.
- A zero denominator throws `RangeError`.
- The reduced denominator is positive: the sign moves to the numerator, so `reduceFraction(1, -2)` gives `[-1, 2]` and `reduceFraction(-4, -6)` gives `[2, 3]`.
- A zero numerator gives `[0, 1]`, never a negative zero.
- The function is pure and never mutates its arguments.

**`pilot-roman`:** `to_roman(n)` returns the Roman numeral of `n` as a string, using the standard subtractive forms (`4` → `"IV"`, `9` → `"IX"`, `40` → `"XL"`, `90` → `"XC"`, `400` → `"CD"`, `900` → `"CM"`).
- `n` is an integer from 1 to 3999. Examples: `1` → `"I"`, `9` → `"IX"`, `12` → `"XII"`, `58` → `"LVIII"`, `1994` → `"MCMXCIV"`, `3999` → `"MMMCMXCIX"`.
- Any other value — an `n` outside 1..3999, a `bool`, a float such as `2.0` — raises `ValueError`.
- The function does not change its argument.

**`pilot-morse`:** `to_morse(text)` and `from_morse(code)` translate between text and International Morse code, with the standard codes for A-Z and 0-9 (the `prompt.md` enumerates all 36).
- `to_morse(text)`: letters are converted case-insensitively; letters of one word are separated by a single space, words by `" / "` (space, slash, space). Runs of spaces between words collapse to one `/`, and leading or trailing spaces are dropped: `"a  b"` gives `".- / -..."`, `" a "` gives `".-"`. Empty text, or text with no letter, gives `""`. A character outside A-Z, a-z, 0-9 and space raises `ValueError`.
- `from_morse(code)`: the inverse of `to_morse`. Words are separated by `/`, letters of a word by whitespace; extra whitespace around a token is dropped. A token that is not one of the 36 codes raises `ValueError`. The result is upper-case, words separated by one space, and `from_morse(to_morse(text))` equals `" ".join(text.upper().split())`.
- Both functions are pure.

**`pilot-parking`:** `calculate_fee(entry, exit, free_minutes, cents_per_hour)` returns the parking fee in cents, an integer.
- `entry` and `exit` are `"HH:MM"` strings (two digits, `:`, two digits; hours 00-23, minutes 00-59); anything else raises `ValueError`. Minutes since midnight are `HH * 60 + MM`.
- A stay ends at `exit` on the same day when `exit_minutes > entry_minutes`, and on the next day otherwise, so `exit_minutes <= entry_minutes` adds 1440 and `entry == exit` is a 24-hour stay.
- The first `free_minutes` minutes of the stay cost nothing. The rest is billed per started hour: `ceil(billable / 60) * cents_per_hour`, with `ceil(0 / 60)` being 0.
- `free_minutes` and `cents_per_hour` are non-negative integers (a `bool` or a float does not count); any other value raises `ValueError`.
- Examples: `calculate_fee("08:00", "09:30", 15, 200)` gives 400; `calculate_fee("23:30", "00:30", 0, 100)` gives 100; `calculate_fee("08:00", "08:00", 0, 100)` gives 2400.
- The function does not change its arguments.

**`pilot-schedule`:** `mergeIntervals(intervals)` and `earliestSlot(busy, duration, open, close)` work on minutes as integers.
- `mergeIntervals(intervals)`: `intervals` is an array of `[start, end]` pairs with `0 <= start <= end`. It returns the merged intervals, sorted by start, where two intervals merge when one starts at or before the other ends (`[0, 10]` and `[10, 20]` give `[[0, 20]]`). An empty array gives `[]`; a pair that is not two integers, or has `start > end`, throws `RangeError`. The input is not mutated.
- `earliestSlot(busy, duration, open, close)`: `busy` is an array of `[start, end]` pairs (not necessarily merged), `duration` a positive integer, and `open < close` integers. Busy intervals are clipped to `[open, close]`; intervals outside it are ignored. It returns the earliest `[start, end]` free interval of at least `duration` minutes inside `[open, close]` — the earliest `start` such that the whole `[start, start + duration]` is free and inside the day — or `null` when there is none. `earliestSlot([], 30, 0, 60)` gives `[0, 30]`; `earliestSlot([[0, 30]], 30, 0, 60)` gives `[30, 60]`; `earliestSlot([[0, 45]], 30, 0, 60)` gives `null`. A non-integer, a `duration` of 0 or less, or `open >= close` throws `RangeError`. `busy` is not mutated.

**`pilot-token`:** `sign(message, secret)` returns a token string and `verify(token, secret)` returns a `bool`.
- `message` and `secret` are non-empty strings of at most 1024 characters; a non-string, an empty string, or one over the bound raises `ValueError`.
- `sign` returns `message + "." + hex`, where `hex` is the lowercase hex of the HMAC-SHA256 of the message bytes keyed by the secret bytes (`hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()`, 64 characters). A message may itself contain dots; the signature is the 64 hex characters after the last dot.
- `verify(token, secret)` validates `secret` as in `sign`. `token` must be a string; anything else raises `ValueError`. Otherwise it never raises: it splits the token at its last dot and returns `True` only when the token is exactly `sign(message, secret)` for a non-empty `message` — the message part is non-empty, the signature part is exactly 64 lowercase hex characters, and `hmac.compare_digest` says they match. A tampered message, a wrong secret, an empty message, a missing dot, a signature of the wrong length, a non-hex signature and a token signed with another secret all give `False` (it fails closed). The functions are pure.

### 5.3 The shipped set

With the three pilot tasks (O-03 5.2), the shipped set is ten tasks:

- 4 small: `pilot-spans`, `pilot-caesar`, `pilot-fraction`, `pilot-roman`.
- 4 medium: `pilot-ledger`, `pilot-morse`, `pilot-parking`, `pilot-schedule`.
- 2 contract or security: `pilot-holds` (contract), `pilot-token` (security).

Languages: 7 Python (`python3 -B -m unittest {file}`), 3 JavaScript (`node --test {file}`) — at least two languages (§4.1). The seven new tasks keep the `pilot-*` naming, and every new id and hidden-test name appears in no `prompt.md` and in no path or file of its `start/` (O-10).

### 5.4 Self-test changes (test-agent, before Step 1)

- **`check-shipped` (updated):** asserts all ten ids of 5.3. For the three JavaScript tasks the expected line is `ok` when this process finds `node`, else the fixed skip line; the Python tasks always `ok`. It still calls `check` on the real `bench/tasks/` folder, asserts exit 0, the ten distinct ids of the lines, and that the folder is unchanged.
- **`shipped-tasks` (new, AC-2):** in-process, imports the harness and reads each task of `bench/tasks/` with `load_task`; asserts the id set is the ten of 5.3, the `test_command` of 7 of them starts with `python3` and of 3 with `node`, and the size split of 5.3 (a fixed table in the case, the source of J-3).
- **`shipped-failures` (new, AC-3):** copies one new Python task (e.g. `pilot-roman`) into a temporary tasks folder and runs `check` on that one-task folder; asserts the untouched copy exits 0 with `ok`, and the copy whose `start/` was replaced by its `reference/` exits 1 with that task's `FAILED` line.
- The two new case names join `BENCH_CASES` of `scripts/lint_plugin.py`; `SHIPPED_TASK_IDS` (and the split table) join `bench/selftest.py`.

### Defensive contract

```text
the seven new tasks (as load_task and check_task read them)
  Validates:  task.json -> exactly the keys version, id, test_command, hidden_tests; the id a
              valid id equal to the folder name; test_command a list of non-empty strings with
              exactly one {file}; 1..50 hidden-test names, each a file of hidden/
  Fails with: a task that breaks a rule -> check prints its FAILED line and exits 1
              (check_task, O-03 5.1); without node, a node task prints the skip line
  Invariants: the task id and the hidden-test names appear in no prompt.md and in no path or
              file of start/ (O-10); start/ has no backlog.md and no .claude at its top level;
              every hidden test fails on a copy of start/ and passes on a copy of reference/
```
`bench.py` exposes no new symbol: `load_task` and `check_task` keep the contracts of O-03 5.1, and the `pilot-token` reference uses `hmac.compare_digest` for its verification.

## 6. Steps

### Step 1 — The three small tasks

**Goal:** Ship `pilot-caesar`, `pilot-fraction` and `pilot-roman` as small tasks.

**File(s):** `bench/tasks/pilot-caesar/`, `bench/tasks/pilot-fraction/`, `bench/tasks/pilot-roman/` (`task.json`, `prompt.md`, `start/`, `reference/`).

**Types/Signatures:**
- `bench/tasks/pilot-caesar/start/caesar.py`: `def caesar(text, shift)` (5.2).
- `bench/tasks/pilot-fraction/start/fraction.mjs`: `export function reduceFraction(numerator, denominator)` (5.2).
- `bench/tasks/pilot-roman/start/roman.py`: `def to_roman(n)` (5.2).

**Implementation Notes:**
- Write each `prompt.md` first; it has to be enough for a reader who sees only it and `start/` (O-03 Step 2): the language, "standard library only", the file names, the signatures, the errors of 5.2.
- `start/` holds a stub that raises `NotImplementedError` or throws — never correct code. No package file and no visible test in `start/`.
- The task id and the hidden-test names of 5.2 appear in no `prompt.md` and in no path or file of `start/` (O-10). `reference/` is a complete working tree.
- The Python `task.json` uses `["python3", "-B", "-m", "unittest", "{file}"]` and `.py` hidden tests; the JavaScript one uses `["node", "--test", "{file}"]` and `.mjs` hidden tests.

**Done-when:** once the `hidden/` files of the three tasks exist (written by test-agent from each `prompt.md`), `check-shipped` passes with `--only`.

### Step 2 — The three medium tasks

**Goal:** Ship `pilot-morse`, `pilot-parking` and `pilot-schedule` as medium tasks.

**File(s):** `bench/tasks/pilot-morse/`, `bench/tasks/pilot-parking/`, `bench/tasks/pilot-schedule/` (`task.json`, `prompt.md`, `start/`, `reference/`).

**Types/Signatures:**
- `bench/tasks/pilot-morse/start/morse.py`: `def to_morse(text)` and `def from_morse(code)` (5.2).
- `bench/tasks/pilot-parking/start/parking.py`: `def calculate_fee(entry, exit, free_minutes, cents_per_hour)` (5.2).
- `bench/tasks/pilot-schedule/start/schedule.mjs`: `export function mergeIntervals(intervals)` and `export function earliestSlot(busy, duration, open, close)` (5.2).

**Implementation Notes:**
- The same conventions as Step 1. `pilot-morse`'s `prompt.md` enumerates the 36 International Morse codes (A-Z, 0-9); the reference uses the same table, and the spacing rules are exactly those of 5.2 (`" / "` between words, one space between letters, whitespace-normalizing round trip).
- `pilot-parking`'s `prompt.md` states the overnight rule (`exit_minutes <= entry_minutes` adds 1440, so `entry == exit` is a 24-hour stay), the free minutes, the per-started-hour rounding `(billable + 59) // 60`, and the `ValueError` rules.
- `pilot-schedule`'s `prompt.md` states that adjacent/touching intervals merge (`next.start <= current.end`), that busy intervals are clipped to `[open, close]`, and that `earliestSlot` returns the earliest `[start, start + duration]` free interval or `null`.

**Done-when:** once the `hidden/` files of the three tasks exist, `check-shipped` passes with `--only`.

### Step 3 — The security task

**Goal:** Ship `pilot-token` as the security task.

**File(s):** `bench/tasks/pilot-token/` (`task.json`, `prompt.md`, `start/`, `reference/`).

**Types/Signatures:**
- `bench/tasks/pilot-token/start/signing.py`: `def sign(message, secret)` and `def verify(token, secret)` (5.2). The module is `signing.py`, never `token.py`: a `token.py` in the workspace shadows the standard-library `token` module, and `python3 -B -m unittest` fails at import (`from token import EXACT_TOKEN_TYPES`), so the task could not be checked (Escalation E-1, advisor-reviewed).

**Implementation Notes:**
- The same conventions as Steps 1 and 2. The reference computes the signature with `hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()` and compares with `hmac.compare_digest`; `verify` splits at the last dot, checks the message is non-empty and the signature is exactly 64 lowercase hex characters, and returns `False` on any malformed string (fail closed, J-2). A start that signs without the secret fails the wrong-secret hidden test.
- `prompt.md` states the exact wire format `<message>.<hex-signature>` and the 1024-character bound.

**Done-when:** once the `hidden/` files of the task exist, `check-shipped` passes; `python3 -I -B bench/selftest.py` exits 0 in under 60 seconds, and `python3 -I scripts/lint_plugin.py` exits 0.

## 7. Delivery Record

**Outcome:** O-07 — The other seven tasks. **Baseline:** cb019d6. **Status:** COMPLETE_WITH_DEVIATIONS (one deviation, Escalation E-1 advisor-reviewed; gates D-48, D-49 self-decided).

**Acceptance:** 3/3 green (AC-1 `check-shipped`, AC-2 `shipped-tasks`, AC-3 `shipped-failures`). Full suite: `python3 -I -B bench/selftest.py` → `cases: 164; failed: 0` in 32.3 s (limit 60). Lint exit 0.

**Red phase:** `check-shipped` (updated to the ten ids), `shipped-tasks` and `shipped-failures` red for the right reason (only the three pilot tasks shipped; `pilot-roman` missing). The seven task folders shipped by implement-agent; the `hidden/` files written by test-agent from each `prompt.md` alone.

**Implement escalation E-1:** `pilot-token`'s mandated module name `token.py` shadowed the standard-library `token` module, and the fixed `python3 -B -m unittest {file}` command failed at import (`from token import EXACT_TOKEN_TYPES`), so the task could not be checked. Resolved (advisor-reviewed): the module is `signing.py` in `start/`, `reference/` and `prompt.md`; the card 5.2 row and Step 3 updated; the hidden tests import `signing`. A deviation from the card's 5.2 as written.

**Scoped Review:** 1 finding (MEDIUM): the README Benchmark section still said "three tasks" and "node for the JavaScript task" — the docs-agent deliverable of the card's §3 In. Fixed by docs-agent: the intro clause, the "real run spends money" bullet and the "Shipped tasks" bullet now state the ten tasks (4/4/2, 7 Python / 3 JavaScript, `node` for the three JS tasks). Contract sweep: no code-side drift.

**Tests:** 2 cases added (`shipped-tasks`, `shipped-failures`), 1 updated (`check-shipped`); the suite grew 162 → 164. Scoped command: `python3 -I -B bench/selftest.py --only <case>` over the 3 acceptance cases, all `ok`; `python3 -I scripts/lint_plugin.py` exit 0.

**Docs:** README Benchmark section — the shipped set is now ten tasks (4 small, 4 medium, 2 contract or security), 7 Python / 3 JavaScript, `node` for the three JavaScript tasks.

**Deviations from the card:** `pilot-token`'s module is `signing.py`, not `token.py` (E-1, advisor-reviewed): the mandated name shadowed the stdlib `token` and broke the fixed test command at import; the card, the folder and the hidden tests were aligned.

**Deferral to a later outcome:** none. O-07 is the last outcome of the map; all ten outcomes are delivered.
