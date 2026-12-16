# Phase 1 — Lint: artifact-notes contract check (Sequential)

This phase adds the artifact-notes contract check to `scripts/lint_plugin.py` (spec §3.4 F, §3.6, §4.1 F-5). It has a pure core, a reader, an in-lint self-test that runs on every lint run, and the check function called from `main()`.

The lint is **red by design** at the end of this phase. The pins it checks are added by Phase 2 (Tasks A, B, C) and Phase 4 (README). Do not weaken a pin or a rule to make the lint green here.

---

## Step 1.1 — Add the artifact-notes contract check

**Goal:** `python3 -I -B scripts/lint_plugin.py` runs the artifact-notes contract check and its self-test on every run, and reports each missing pin with the prefix `artifact-notes contract: `.

**File(s):** `scripts/lint_plugin.py` (modify)

**Types/Signatures:**

Insert this block after `check_backlog_archive_contract` and before `def main()`:

```python
# Artifact-notes contract (spec: specs/artifact-notes/spec.md).
# AN_PREFIX: prefix of every finding of the artifact-notes contract check.
#   Validates:  n/a (constant)
#   Fails with: n/a
#   Invariants: every report(...) line of check_artifact_notes_contract starts
#               with this text; it carries no check number
AN_PREFIX = "artifact-notes contract: "

AN_QGA = "agents/quality-gate-agent.md"
AN_SWEEP = "references/contract-sweep.md"
AN_SKILL = "skills/agentic-backlog/SKILL.md"
AN_README = "README.md"

AN_HEADING = "## Artifact notes"                     # exact stripped line, outside fences
AN_QGA_PINS: Tuple[str, ...] = (
    "An artifact note is not a FAIL.",                                         # P-Q1
    "Shipped text or code that contradicts the governing artifact is a FAIL.",  # P-Q2
    "A declared behaviour with no test or written acceptance is a FAIL.",       # P-Q3
    "A weakened verifier is a FAIL.",                                           # P-Q4
)
AN_OUTPUT = "## Output"                              # section that holds the Result template
AN_ITEM_CLAIMS = "**Contract claims**"
AN_ITEM_NOTES = "- **Artifact notes:**"
AN_ITEM_FIXES = "- **Failures for fix pass:**"
AN_SWEEP_PIN = "except the artifact notes that quality-gate-agent defines"    # P-S1
AN_STEP3_START = "3. **`quality-gate-agent`.**"     # line prefix: gate step 3 heading line
AN_STEP4_START = "4. **PR CI.**"                     # line prefix: gate step 4 line
AN_STEP3_PIN = ("Copy each entry of the `Artifact notes` item to the PR body under "
                "**Needs human attention**; artifact notes never fail the gate.")  # P-B1
AN_PR_LINE = "**Needs human attention:**"            # the Push and PR body bullet
AN_PR_PIN = "the artifact notes of gate step 3"      # P-B2
AN_README_PIN = "An artifact note is not a FAIL."    # P-R1

# Finding label -> repo-relative file the finding is reported against.
AN_LABELS: Dict[str, str] = {
    "quality-gate-agent": AN_QGA,
    "contract-sweep": AN_SWEEP,
    "agentic-backlog": AN_SKILL,
    "README": AN_README,
}


def _an_read(root: Path, rel: str) -> Tuple[str, Optional[str]]:
    """Read root/rel for the artifact-notes contract.

    Returns (text, None) on success and ("", "cannot read <rel>") when the file
    is missing or cannot be read or decoded as UTF-8.

    Validates:  none — internal, root from main(), rel from the AN_* constants
                (or the self-test's absent path)
    Fails with: never raises; FileNotFoundError, OSError, UnicodeDecodeError
                -> the "cannot read <rel>" message
    Invariants: read-only; never calls report()
    """


def _an_findings(qga: str, sweep: str, skill: str, readme: str) -> List[str]:
    """Pure: returns one message per violated pin (spec §3.6); [] when all hold.

    Messages carry no AN_PREFIX and start with a key of AN_LABELS:
      "quality-gate-agent missing '## Artifact notes'"
      "quality-gate-agent missing '<pin>'"            for each of AN_QGA_PINS
      "quality-gate-agent Result item order"
      "contract-sweep missing '<AN_SWEEP_PIN>'"
      "agentic-backlog step 3 missing '<AN_STEP3_PIN>'"
      "agentic-backlog PR body missing '<AN_PR_PIN>'"
      "README missing '<AN_README_PIN>'"

    Validates:  inputs are file texts ("" when a file is missing)
    Fails with: never raises
    Invariants: pure and deterministic; messages come in the order of the
                rules above; reads nothing from disk
    """


def _selftest_artifact_notes(qga: str, sweep: str, skill: str, readme: str) -> List[str]:
    """For each pin, removes it from the corresponding real text and asserts
    _an_findings reports at least one finding; also asserts the unmodified
    texts give []. Returns one message per self-test failure.

    Each mutant must yield its expected message (which is at least one
    finding). Mutants: heading, each AN_QGA_PINS entry, order, P-S1,
    P-B1 removed, P-B1 moved, P-B2 removed, P-B2 moved, P-R1; plus the read
    case: _an_read on an absent path gives "cannot read <path>"; plus the
    meta case: _an_mutant_failures with a stub findings function that always
    returns [] must report every mutant label (so a self-test that cannot
    detect anything is itself detected).

    Validates:  none — internal, texts read by check_artifact_notes_contract
    Fails with: never raises; a mutant that does not yield its expected
                message -> "self-test: <label> not detected"; an exception in
                a case -> "self-test: <label> not detected (<ExceptionName>)";
                unmodified texts with findings -> "self-test: baseline not clean";
                the stub run missing any label -> "self-test: meta not detected"
    Invariants: writes no file; the read case uses a path inside a fresh
                tempfile.TemporaryDirectory() that it never creates
    """


def _an_mutant_failures(qga: str, sweep: str, skill: str, readme: str,
                        findings: Callable[[str, str, str, str], List[str]]) -> List[str]:
    """Run every mutant case of the table below through `findings` and return
    "<label>" for each case whose expected message is absent from the result
    (or whose call raised; then "<label> (<ExceptionName>)").

    Validates:  none — internal, called by _selftest_artifact_notes only
    Fails with: never raises; an exception inside a case is caught and
                returned as a failed label
    Invariants: pure apart from calling `findings`; same case order on every
                run; does not include the read case or the baseline
    """


def check_artifact_notes_contract(root: Path) -> None:
    """Reads the four files, reports every _an_findings message and every
    self-test failure with AN_PREFIX; never alters other checks.

    Validates:  root -> an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one report(...) line
                prefixed AN_PREFIX: "cannot read <path>" at that path, line 1;
                an _an_findings message at the AN_LABELS file of its label,
                line 1; a self-test failure at scripts/lint_plugin.py, line 1
    Invariants: reads AN_QGA, AN_SWEEP, AN_SKILL and AN_README only; appends
                to `problems` only; never alters other checks; called from
                main() after the existing checks
    """
```

In `main()`, add `check_artifact_notes_contract(root)` after the existing checks (in the current tree: right after `check_backlog_archive_contract(root)`).

In the module docstring, add one **unnumbered** paragraph after the numbered check list and before "Exit 0 when clean":

```text
  Artifact-notes contract: quality-gate-agent has the '## Artifact notes' section,
  its FAIL sentences and the Artifact notes Result item between the claims table
  and the fix list; contract-sweep names the exception; gate step 3 of the
  agentic-backlog skill copies notes under Needs human attention and the PR body
  bullet names them; README states the rule; self-tested on every run.
```

**Implementation Notes:**

- **`_an_findings` rules, in this order:**
  1. **Heading.** `_section(qga, AN_HEADING) is None` → `quality-gate-agent missing '## Artifact notes'`. `_section` already ignores fenced lines and matches the stripped line.
  2. **Reviewer pins.** For each pin in `AN_QGA_PINS`, `pin not in qga` → `quality-gate-agent missing '<pin>'`.
  3. **Result item order.** Take `_section(qga, AN_OUTPUT)`. Inside its body, take the lines of the **first fenced block**: from the first line matching `FENCE` to the next line matching `FENCE`. In those lines, find the index of the first line containing `AN_ITEM_CLAIMS`, of the first containing `AN_ITEM_NOTES`, and of the first containing `AN_ITEM_FIXES`. Report `quality-gate-agent Result item order` once when the section or the fence is absent, when any index is missing, or when `claims < notes < fixes` does not hold. Scoping to the fence matters: the Output prose also names `Failures for fix pass` and `Artifact notes`.
  4. **Sweep pin.** `AN_SWEEP_PIN not in sweep` → `contract-sweep missing '<AN_SWEEP_PIN>'`.
  5. **Step 3 pin.** Split `skill` into lines. `start` = index of the first line that starts with `AN_STEP3_START`; `end` = index of the first later line that starts with `AN_STEP4_START`. The span is `lines[start:end]` joined with `"\n"`. When `start` or `end` is missing, or `AN_STEP3_PIN` is not in the span → `agentic-backlog step 3 missing '<AN_STEP3_PIN>'`. Lines in the skill have no leading indentation for these two items, so `startswith` on the raw line is enough.
  6. **PR body pin.** When no line contains both `AN_PR_LINE` and `AN_PR_PIN` → `agentic-backlog PR body missing '<AN_PR_PIN>'`.
  7. **README pin.** `AN_README_PIN not in readme` → `README missing '<AN_README_PIN>'`.
- **`"" ` input.** An empty text (an unreadable file) violates every rule for that file. That is intended: the reader also reports `cannot read <path>`.
- **Self-test mutants.** "Remove" means `text.replace(pin, "")`, which removes every occurrence. Each mutant replaces one text and keeps the remaining real texts:

  | Label | Mutation | Expected message |
  |-------|----------|------------------|
  | `heading` | `qga.replace(AN_HEADING, "")` | `quality-gate-agent missing '## Artifact notes'` |
  | each P-Q pin | `qga.replace(pin, "")` | `quality-gate-agent missing '<pin>'` |
  | `order` | in `qga`, remove the first line containing `AN_ITEM_NOTES` and re-insert it directly after the first line containing `AN_ITEM_FIXES`; when either line is absent, use `qga.replace(AN_ITEM_NOTES, "")` | `quality-gate-agent Result item order` |
  | `P-S1` | `sweep.replace(AN_SWEEP_PIN, "")` | `contract-sweep missing '<AN_SWEEP_PIN>'` |
  | `P-B1 removed` | `skill.replace(AN_STEP3_PIN, "")` | `agentic-backlog step 3 missing '<AN_STEP3_PIN>'` |
  | `P-B1 moved` | `skill.replace(AN_STEP3_PIN, "") + "\n" + AN_STEP3_PIN + "\n"` (the end of the file lies after the step-4 line) | same as above |
  | `P-B2 removed` | `skill.replace(AN_PR_PIN, "")` | `agentic-backlog PR body missing '<AN_PR_PIN>'` |
  | `P-B2 moved` | `skill.replace(AN_PR_PIN, "") + "\n" + AN_PR_PIN + "\n"` (a line without `AN_PR_LINE`) | same as above |
  | `P-R1` | `readme.replace(AN_README_PIN, "")` | `README missing '<AN_README_PIN>'` |
  | `read` | `_an_read(Path(tmp), "absent.md")` inside `with tempfile.TemporaryDirectory() as tmp:` | returns `("", "cannot read absent.md")` |

  A case passes when the expected message is in the mutant's `_an_findings` result (or, for `read`, equals the returned pair). The mutant rows (every row but `read`) live in `_an_mutant_failures`, which takes the findings function as a parameter. `_selftest_artifact_notes` calls it twice: with `_an_findings`, turning each returned label into `self-test: <label> not detected`; and with the stub `lambda *texts: []`, expecting every mutant label back (the **meta** case; any label missing → `self-test: meta not detected`). Wrap each case in `try/except Exception`, as the existing self-tests do ("a broken case must fail the self-test, not the lint"). The baseline assertion runs `_an_findings` on the unmodified texts and expects `[]`.
- **Red-state behaviour.** While a pin is absent from the real text, its mutant is a no-op and still yields the expected message, so the self-test passes for it; the real finding is reported by `_an_findings`. The baseline assertion reports `self-test: baseline not clean` until every pin is present. That is expected during Phases 2 and 3.
- **Reporting.** `check_artifact_notes_contract` reads each file with `_an_read`, reports every `cannot read <path>` at `root / <path>` line 1, then reports each `_an_findings` message at `root / AN_LABELS[label]` line 1, where `label` is the key of `AN_LABELS` the message starts with, then each self-test failure at `root / "scripts" / "lint_plugin.py"` line 1. Every message gets `AN_PREFIX` in front. A missing file never stops the other rules or the other checks (EC-10).
- **Determinism (NFR-2).** No network, no model, no clock, no randomness; iteration over tuples and lists only.
- Use the existing `_section`, `FENCE`, `report` and `tempfile`. The only import change is adding `Callable` to the existing `from typing import ...` line.

**Done-when:**
- `python3 -I -B -c "import ast,sys; ast.parse(open('scripts/lint_plugin.py').read())"` exits 0 from `<repo>`.
- `python3 -I -B scripts/lint_plugin.py` from `<repo>` exits 1 on the tree without Phases 2–4, and every reported problem line contains `artifact-notes contract: `.
- Among them are a `missing` finding for each of P-Q1, P-Q2, P-Q3, P-Q4, P-S1, P-B1, P-B2 and P-R1, the `missing '## Artifact notes'` finding, the `Result item order` finding, and `self-test: baseline not clean`; there is no `not detected` finding.
- `grep -n "check_artifact_notes_contract(root)" scripts/lint_plugin.py` shows the call inside `main()`, after the existing check calls.
- After the run, `git status --porcelain` shows no `scripts/__pycache__/` and no file left by the self-test.
