# O-08 — Registry-derived negative pins and marker scan

**Map:** `../map.md`   **Depends on:** O-04   **Risk:** low

## 1. Outcome

Lint fails when any file that holds text moved out of the loop's core skill (every reference registered in `OD_SECTIONS`, now and in later outcomes) names `backlog-archive`, contains a retired fix-pass handoff phrase, or carries an `event:` marker that names an unknown event type, exactly as it already fails for the core. The file list is derived from the registry, so a reference registered later is covered without another lint edit. Nothing moves, and the core-size ceiling stays at 83,952 bytes.

## 2. Acceptance Criteria

Notation:
- **Baseline:** commit `2e85f30`. The core `skills/agentic-backlog/SKILL.md` is 83,952 bytes (= `CORE_CEILING_BYTES`).
- **Lint:** `python3 -I -B scripts/lint_plugin.py [<root>]`.
- **RF / QG / IR / GS / EE:** `references/backlog-rest-fallbacks.md` (`RM_REF`), `references/backlog-quality-gate.md` (`QG_REF`), `references/backlog-inflight-reconciliation.md` (`IR_REF`, registered twice), `references/backlog-github-source.md` (`GH_REF`), `references/backlog-event-emission.md` (`EE_REF`).
- **Messages** (existing, unchanged): BA = `backlog-archive contract: names 'backlog-archive' (the loop never runs the archive skill)`; GO(x) = `gate-output contract: retired handoff wording '<x>'`; MK(t) = `event-log contract: marker 'event: <t>' names an unknown type`.
- **Runner:** `odd/P160-context-diet/outcomes/evidence/mut_registry_negative_pins.py`, invoked as `python3 -I -B <runner> <repo> <scratch>`. It follows `mut_github_emission.py` (O-04). For each row it applies one mutation to a fresh copy C of the working tree, runs `python3 -I -B C/scripts/lint_plugin.py C`, and requires exit 1 plus an output line that starts with the named file's repo-relative path followed by `:` and contains the expected message. A row marked **(once)** also requires that exactly one output line starts with that file and contains the message. It reads `OD_SECTIONS`, `RM_REF`, `QG_REF`, `IR_REF`, `GH_REF`, `EE_REF`, `BA_NAME`, `GO_HANDOFF_RETIRED` and `CORE_CEILING_BYTES` from the branch's lint module. If one of those reference constants is not a `reference` of some `OD_SECTIONS` entry, the rows that use it report `PENDING` (counted as failed). It prints `rows: <n>; ok: <n>; failed: <n>`. It has 24 rows: B0, B1, N1–N4, R1–R6, E1–E4, K1, K2, D1–D3 and M1–M3.
- **Scope script:** `odd/P160-context-diet/outcomes/evidence/scope_registry_negative_pins.py`, invoked the same way. It compares the branch with `git show 2e85f30:<path>` and prints `scope: ok` or one line per failed check.
- The test engineer writes both scripts in the red stage and saves their output next to them as `-red.txt` / `-green.txt` files. No script or output contains an absolute path of the machine it ran on (`<repo>` and `<scratch>` stand for them).

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the finished branch **When** Lint runs on the repository **Then** it prints `lint_plugin: 0 problem(s)` and exits 0, so the check-9 self-test (including the new mutant `La3-unknown-marker-other`) passes. `CORE_CEILING_BYTES` is still 83,952 and equals `wc -c < skills/agentic-backlog/SKILL.md` (nothing moved) | Test: Runner › rows `B0 baseline` (0 problems on the unmutated copy), `B1 ceiling unchanged` |
| AC-2 | **Given** a copy of the finished tree where one registered reference names the archive skill (**failure path: forbidden text in a registered reference**) **When** Lint runs **Then** it exits 1 with BA at that file:<br>• N1: the line `backlog-archive` appended to RF (the map's named row);<br>• N2 **(once)**: appended to IR (IR has two registry entries, so it is reported once);<br>• N3: appended to GS;<br>• N4: appended to EE;<br>• M1 (**failure path: file missing**, J-3): RF deleted → `backlog-archive contract: file does not exist` at RF | Test: Runner › rows `N1`…`N4`, `M1` |
| AC-3 | **Given** a copy of the finished tree where one registered reference contains a retired handoff phrase (**failure path: forbidden text in a registered reference**) **When** Lint runs **Then** it exits 1 with GO(x) at that file:<br>• R1, R2, R3: `GO_HANDOFF_RETIRED[0]`, `[1]` and `[2]`, each appended as a line to RF (the map's named row, for every entry);<br>• R4 **(once)**: `GO_HANDOFF_RETIRED[0]` appended to IR;<br>• R5: to GS;<br>• R6: to EE;<br>• M2 (**failure path: file missing**, J-3): RF deleted → `gate-output contract: file does not exist` at RF | Test: Runner › rows `R1`…`R6`, `M2` |
| AC-4 | **Given** a copy of the finished tree with one `event:` marker change in a registered reference other than EE (**failure path: unknown value**) **When** Lint runs **Then**:<br>• E1: ``See `event: pr-pushed`.`` appended to RF → exit 1, MK(pr-pushed) at RF (the map's named row);<br>• E2: the same line appended to QG → MK(pr-pushed) at QG;<br>• E3 **(once)**: appended to IR → MK(pr-pushed) at IR;<br>• E4: appended to GS → MK(pr-pushed) at GS;<br>• K1 (no false positive): ``See `event: pr-push`.`` appended to RF → exit 0 and `0 problem(s)`;<br>• K2 (binding, assertion (b) is not widened): the EE line that holds `` `event: pr-push` `` deleted from EE and appended to RF → exit 1 with `event-log contract: type 'pr-push' has no 'event: pr-push' marker in '## Emission points'` at EE;<br>• M3 (**failure path: file missing**, J-3): RF deleted → `event-log contract: references/backlog-rest-fallbacks.md does not exist` at RF | Test: Runner › rows `E1`…`E4`, `K1`, `K2`, `M3` |
| AC-5 | **Given** a copy of the finished tree with one more registry entry (**failure path: forbidden text in a newly registered reference**) **When** Lint runs **Then** the scanned files follow the registry (J-1):<br>• D1, D2, D3: in the copy's `scripts/lint_plugin.py`, one entry `OnDemandSection(heading="### Zz probe", reference="references/backlog-zz-probe.md", trigger="x", when="x")` is inserted as the last element of the `OD_SECTIONS` tuple (located with `ast`, `end_lineno` of the assignment), and `references/backlog-zz-probe.md` is created with the three lines `backlog-archive`, `GO_HANDOFF_RETIRED[1]` and ``See `event: bogus-type`.`` → exit 1, with BA (D1), GO(`GO_HANDOFF_RETIRED[1]`) (D2) and MK(bogus-type) (D3) at the probe file. The on-demand messages that the probe entry also causes are ignored | Test: Runner › rows `D1`…`D3` |
| AC-6 | **Given** the finished branch **When** the Scope script runs **Then** it prints `scope: ok`, and each check holds (map D-29, automated):<br>(a) `lint-diff`: by `ast`, against the baseline `scripts/lint_plugin.py`: the module docstring equals the baseline with entries 9 and 12 replaced by the section 5.1 text. The changed top-level functions are exactly `_event_log_compare`, `_selftest_compare`, `check_event_log_contract`, `check_gate_output_contract` and `check_backlog_archive_contract`. With docstrings removed, `check_backlog_archive_contract` equals the baseline. The new top-level assignments are exactly `OD_SCAN_FILES` and `EVENT_SELFTEST_OTHER`. `BA_NAME_FILES` and `GO_RETIRED_FILES` each have the value `Name('OD_SCAN_FILES')` and come after the `OD_SECTIONS` assignment. `EVENT_SELFTEST_MUTANTS` keeps every baseline key with its baseline value and has exactly one new key, `La3-unknown-marker-other`. Every other top-level assignment and function equals the baseline (compared by name), including `OD_SECTIONS`, `CORE_CEILING_BYTES`, `BA_NAME`, `BA_LOOP_PINS`, `GO_HANDOFF_RETIRED`, `GO_HANDOFF_ANCHORS`, `GO_HANDOFF_IN_CORE` and every `EVENT_*` constant except the two named.<br>(b) `tree-diff`: every path in `git diff --name-only 2e85f30` and in the untracked files (`git ls-files --others --exclude-standard`) is `scripts/lint_plugin.py` or under `odd/P160-context-diet/`. So `skills/`, `references/`, `README.md`, `CLAUDE.md` and `evals/` are unchanged | Test: Scope script › checks `lint-diff`, `tree-diff` |
| AC-7 | **Given** the finished branch **When** the O-01, O-02, O-03 and O-04 runners run (`python3 -I -B odd/P160-context-diet/outcomes/evidence/mut_rest_fallbacks.py <repo> <scratch>`, and likewise `mut_quality_gate.py`, `mut_inflight_reconciliation.py` and `mut_github_emission.py`) **Then** they print `rows: 93; ok: 93; failed: 0; pending: 0`, `rows: 90; ok: 90; failed: 0`, `rows: 15; ok: 15; failed: 0` and `rows: 32; ok: 32; failed: 0`. So every earlier pin, including the core and QG halves of the two negative pins (rows `G9-*`, `G9-core`, `X1`, `X2` of `mut_quality_gate.py`) and check 9's core and EE marker rows (`E2`, `E6` of `mut_github_emission.py`), still fails on the same defects. All four pass on a pristine clone of the baseline and on a dry run of Steps 1–2 built from section 5 in a scratch clone (both measured while writing this card). The earlier verbatim scripts are historical (O-02 learning) and are not rerun | Test: `evidence/mut_rest_fallbacks.py`, `evidence/mut_quality_gate.py`, `evidence/mut_inflight_reconciliation.py`, `evidence/mut_github_emission.py` › all rows; summary lines saved in `evidence/runners-regression-o08.txt` |

**Red phase.** The red runs happen before Step 1, against the baseline tree plus the two new scripts:
- **Runner on baseline:** rows N1–N4, R1–R6, E1–E4, D1–D3 and M1–M3 fail (20 rows). The map's three named mutants were measured on a pristine baseline copy while writing this card: BA on RF, `GO_HANDOFF_RETIRED[0]` on RF, and MK(pr-pushed) on RF and on QG each give lint exit 0. M1–M3 fail on baseline because lint exits 1 (check 16 and others report RF missing), but none of the three expected messages is printed (measured on a pristine copy). B0, B1, K1 and K2 are `ok` on baseline (K1: exit 0; K2: the missing-marker message at EE; both measured on a pristine copy). They are regression rows, not red evidence: they show that nothing moved, that a known marker in a reference was never a problem, and that assertion (b) stays bound to EE.
- **Scope script on baseline:** `lint-diff` fails (no `OD_SCAN_FILES`); `tree-diff` holds.
- AC-7's runners are regression checks. They pass on the baseline too: measured on a pristine clone of `2e85f30` while writing this card (93/93 with 0 pending, 90/90, 15/15, 32/32).

**Smoke suite.** It is not an acceptance criterion of this card. The outcome is review-only (map O-08 row): no loop text and no eval file changes, and AC-6(b) proves it. The quality gate runs the smoke suite once for the unit through the project's `commands.test` (scoped verification defers it to the gate, as in O-03 and O-04). The gate's result is recorded in the Delivery Record. If a smoke case is red at the gate, never edit the case (map §2.1, D-13, D-19). A lint-only change cannot change agent behaviour, so a red case means an unrelated failure: escalate it.

## 3. Scope

**In:**
- `scripts/lint_plugin.py`, exactly as section 5 lists:
  - the derived file list `OD_SCAN_FILES` (core first, then each distinct `OD_SECTIONS` reference in registry order), defined right after `OD_SECTIONS` (J-1);
  - `BA_NAME_FILES` and `GO_RETIRED_FILES` keep their names and become `OD_SCAN_FILES`. Their definitions move after `OD_SECTIONS`, and a one-line pointer comment replaces each old line (J-1);
  - `check_gate_output_contract` reads every `GO_RETIRED_FILES` file, after `GO_SKILL` and `GO_GATE` (J-3, J-4);
  - check 9: the marker scan (a) also reads every `OD_SCAN_FILES` file other than the core and `EE_REF`. Assertions (b) and (e) stay bound to EE's `## Emission points` section. The logic self-test gains the fixture `EVENT_SELFTEST_OTHER` and one mutant (J-2);
  - module docstring entries 9 and 12, the docstrings of the five changed functions, and the `Finding` file-key comment (J-5).
- Test artifacts (test engineer, red stage): the Runner, the Scope script, their red and green `.txt` outputs, and `evidence/runners-regression-o08.txt` with the summary lines of the four earlier runners (AC-7). All go under `odd/P160-context-diet/outcomes/evidence/`.

**Out:**
- Moving any section. The core, every `references/*.md` file, README and `CORE_CEILING_BYTES` stay byte-identical (AC-6). O-09, O-10 and O-11 move the remaining sections, and their references are covered automatically through the registry (AC-5 D1–D3).
- Every other assertion of check 9, check 12 and the gate-output check:
  - check 9: (b), (c1), (c2), (d), (e), the `## Event log` section, the helper self-tests and every existing self-test mutant;
  - check 12: `BA_LOOP_PINS` on the core, `BA_SKILL_PHRASES`;
  - gate-output: the span, sentences, capture line, file anchors, handoff anchors, helper and capture self-tests.
  These stay unchanged (map §2.1 "moved, never dropped"; non-goal: widening a pin's reach is not a new check, D-28, D-40).
- Logic self-tests for the two negative-pin scans (`BA_NAME`, `GO_HANDOFF_RETIRED`). Neither scan has one at the baseline (the gate-output check's helper and capture self-tests do not cover it), and the Runner covers the widened reach.
- A docstring number for the gate-output check, and the CLAUDE.md one-sentence bullet. Both are O-07's work (map A-5, R-5).
- CLAUDE.md and README **Lint** bullet edits (J-5).
- Any eval case change or new eval case (map NFR-3; review-only).
- No `plugin.json` version bump.

**Applies from the map:**
- R-3 (every existing check keeps its assertions; the registry `OD_SECTIONS` is the single source).
- Hard constraints of §2.1: lint pins moved, never dropped; existing evals not loosened; the repository rules (stdlib-only lint, lint exits 0, English).
- NFR-1 (the ceiling is unchanged, so the ratchet holds) and NFR-3.
- Non-goals of §2.4, especially "changing what the lint checks".
- Conventions of §2.5, including the D-29 reconcile rule (automated by AC-6) and mutant self-tests for checks that read skill text.
- Decisions D-28 and D-40 (the file lists are the core plus every `OD_SECTIONS` reference, derived from the registry), D-43 (O-08 is the first slice of O-05).
- Learnings Log rows O-01 to O-04: binding rows; runner rows keyed by constants or headings, never by registry index; earlier verbatim scripts are historical; two registry entries can share one reference.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping (derived file list, module order) | **Eager, at module level, right after `OD_SECTIONS`:** `OD_SCAN_FILES = (OD_CORE,) + tuple(dict.fromkeys(s.reference for s in OD_SECTIONS if s.reference != OD_CORE))`. At the baseline it is the core, RF, QG, IR, GS, EE. `BA_NAME_FILES` and `GO_RETIRED_FILES` keep their names and are defined right after it as `= OD_SCAN_FILES`. Their old lines (2404 and 3236) become one-line pointer comments. The check functions read these globals only when `main()` calls them, after the whole module has loaded, so defining them after their check functions is safe. **Invariant:** `OD_CORE`, `BA_LOOP_SKILL`, `GO_SKILL` and `EVENT_SKILL` are the same path string. The BA body (`rel == BA_LOOP_SKILL`) and the check-9 skip rely on it | The task requires a list computed after `OD_SECTIONS` exists, or computed lazily. Eager is one expression with no new function, and runners can inspect it. Keeping both names means the body of `check_backlog_archive_contract` and the retired loop of `check_gate_output_contract` keep their code, and their docstrings keep naming the constant (AC-6(a)). Rejected: a lazy `_od_scan_files()` function (one more function, called from three checks, with nothing to gain because the registry is a literal); dropping the two names (more churn in bodies and docstrings); a placeholder definition before and a reassignment after (two definitions of one constant). Measured in a scratch clone: lint `0 problem(s)` | decided |
| J-2 | Behavioral contract (check 9 reach) | Only assertion **(a)**, "every `event: <type>` marker names a known type", widens. `_event_log_compare` gains a fifth parameter `other_texts: List[Tuple[str, Optional[str]]]`, pairs of (repo-relative path, text). The path is the finding's file key, and `check_event_log_contract` adds each path to `paths`. `other_texts` holds every `OD_SCAN_FILES` file except `EVENT_SKILL` and `EE_REF`, which are already scanned as `"skill"` and `"emission"`, so no marker is reported twice. Assertions (b) and (e) stay bound to the `## Emission points` section of EE: a marker in another reference neither satisfies nor breaks them (rows K1, K2). Self-test: the fixture `EVENT_SELFTEST_OTHER` holds a known marker (L0 proves there is no false positive), and the mutant `La3-unknown-marker-other` appends `event: gamma` to it | Map D-40 names "check 9's `event:` marker scan" only. Widening (b) would let a marker outside EE satisfy the "every type has a marker" rule, which O-04 bound to EE's section (its J-6 and self-test Lb). Mutant self-tests follow §2.5 and the O-04 precedent (La2). The fourth-parameter pattern of O-04 is reused, so the pure core stays pure | decided |
| J-3 | Error model (missing or unreadable registered reference) | Each widened check reports a missing or unreadable `OD_SCAN_FILES` file with its **existing** missing-file message, at the file, line 1:<br>• backlog-archive: `backlog-archive contract: file does not exist` (`_ba_read`; `cannot read file (<Error>)` for an undecodable file);<br>• gate-output: `gate-output contract: file does not exist`;<br>• check 9: `event-log contract: <rel> does not exist`.<br>The remaining files are still scanned. This adds lines to lint output when a registered reference is deleted. Check 16 already reports the same file (`reference file '…' does not exist`) | This is how the baseline already treats `QG_REF` in checks 12 and gate-output, and `EE_REF` in check 9 (O-04 rows E10 and T9 both fire for a deleted EE). One code path for every scanned file means no file is silently skipped. Rejected: skipping only the newly covered files, with check 16 owning existence. That special-cases RF, IR, GS and EE against QG, and a later reference would be skipped when unreadable. Dry run: deleting RF printed the three messages plus the existing ones, and the earlier runners stayed green | decided |
| J-4 | Edge cases (order and de-duplication) | `OD_SCAN_FILES` lists each file once, core first, then by first registry appearance (`dict.fromkeys`), so IR, which has two entries, is scanned and reported once (rows N2, R4, E3). `check_gate_output_contract` reads `dict.fromkeys((GO_SKILL, GO_GATE) + GO_RETIRED_FILES)`, so the baseline's missing-file reports for the core and QG keep their order, and the other files follow. Report order inside each check follows `OD_SCAN_FILES` | The task asks for a de-duplicated, deterministic order. The registry order is stable because O-01 to O-04 only append entries | decided |
| J-5 | Configuration (docs) | Changed text: module docstring entries 9 and 12 (section 5.1); the docstrings of `_event_log_compare`, `_selftest_compare`, `check_event_log_contract`, `check_backlog_archive_contract` and `check_gate_output_contract`; and the `Finding` file-key comment. **No edit to CLAUDE.md or README.** CLAUDE.md's lint bullet says the agentic-backlog skill "never names `backlog-archive`", that the retired handoff wording "is absent from both" (the gate reference and the skill), and that the check reads "`event:` markers in that skill and the `## Emission points` section". README's **Lint** bullet says "every `event:` marker names a known type" and that the skill "never names `backlog-archive`". All of these stay literally true after the widening. They describe a subset of the new reach, and O-07 replaces the CLAUDE.md bullet with a pointer to `references/lint-contracts.md`. The gate-output check gets no docstring number here (O-07, map A-5). README's `Loop skill layout` table is unchanged, because no registry entry changes | The task prefers no CLAUDE.md edit when the bullet stays accurate. O-07 depends on O-08 and rewrites the bullet anyway, so editing it now would only cause a merge conflict (map §1.1, PR #14/#15). If the docs contract sweep flags a clause as `code-side`, the answer is this row: no code change | decided |
| J-6 | Edge cases (verification scope) | No eval case is added or changed. Scoped verification: lint, the Runner, the Scope script and the four earlier runners (AC-7). The smoke suite is deferred to the gate. The earlier verbatim scripts are historical: `verbatim_github_emission.py`'s `lint-diff` compares against `54ee393` and now fails by design | Map O-08 row ("Review-only (no eval change)"); O-02 learning (verbatim scripts become historical) | decided |

## 5. Contract

### 5.1 Lint changes (`scripts/lint_plugin.py`)

Module docstring, entries 9 and 12 (each replaces the baseline entry in full):

```text
  9. Event-log contract: the helper's schema, references/event-log.md and the
     agentic-backlog skill agree; event markers (every type has one in the skill's emission
     reference; every marker in the skill and every reference of its on-demand registry,
     OD_SCAN_FILES, names a known type); helper self-tests.
  12. Backlog-archive contract: the agentic-backlog skill keeps both "never writes the
      backlog file" pins; neither it nor any reference of its on-demand registry
      (OD_SCAN_FILES) names backlog-archive; skills/backlog-archive/SKILL.md
      exists and carries its five rule phrases.
```

Derived file list, right after the closing `)` of `OD_SECTIONS`:

```python
# The core plus every distinct OD_SECTIONS reference: core first, then registry order
# (map D-28, D-40). The negative pins and check 9's marker scan (a) read every file.
OD_SCAN_FILES: Tuple[str, ...] = (OD_CORE,) + tuple(
    dict.fromkeys(section.reference for section in OD_SECTIONS if section.reference != OD_CORE))
BA_NAME_FILES: Tuple[str, ...] = OD_SCAN_FILES      # BA_NAME must occur in none of these
GO_RETIRED_FILES: Tuple[str, ...] = OD_SCAN_FILES   # GO_HANDOFF_RETIRED must occur in none of these
```

At their old places:

```python
# GO_RETIRED_FILES (the files GO_HANDOFF_RETIRED must not occur in) is derived from OD_SECTIONS; defined after it.
# BA_NAME_FILES (the files BA_NAME must not occur in) is derived from OD_SECTIONS; defined after it.
```

Gate-output (only the read loop changes; the retired loop already iterates `GO_RETIRED_FILES`):

```python
def check_gate_output_contract(root: Path) -> None:
    """Gate-output contract: ... (baseline text) ... and the retired handoff wording is absent
    from the skill and every reference of its on-demand registry (GO_RETIRED_FILES =
    OD_SCAN_FILES); the helper exists and passes its self-tests; the pinned capture line works in bash.
    (Validates / Fails with / Invariants as in the Defensive contract below.)
    """
    texts: Dict[str, Optional[str]] = {}
    for rel in dict.fromkeys((GO_SKILL, GO_GATE) + GO_RETIRED_FILES):
        ...  # baseline body: read, or report GO_PREFIX + "file does not exist" at rel:1
```

Backlog-archive: only the docstring changes. "neither it nor the quality gate reference (BA_NAME_FILES) names the archive skill" becomes "neither it nor any reference of its on-demand registry (BA_NAME_FILES = OD_SCAN_FILES) names the archive skill".

Check 9:

```python
# A finding before it is reported: (file key, 1-based line, message without EVENT_PREFIX).
# File key: "skill" | "reference" | "emission" | "helper" | "lint" | the repo-relative path of
# another OD_SCAN_FILES file.
Finding = Tuple[str, int, str]

# Placed before the "# id -> (mutation description, ...)" comment of EVENT_SELFTEST_MUTANTS.
EVENT_SELFTEST_OTHER = (
    "## Other\n"
    "See `event: alpha`.\n"
)
# EVENT_SELFTEST_MUTANTS: every baseline entry kept; one key appended:
    "La3-unknown-marker-other": (
        "a marker `event: gamma` in the other-reference fixture", "names an unknown type"),


def _event_log_compare(skill_text: Optional[str], ref_text: Optional[str],
                       helper_schema: Optional[Schema],
                       emission_text: Optional[str],
                       other_texts: List[Tuple[str, Optional[str]]]) -> List[Finding]:
    """... (baseline text, with (a) and the contract lines replaced:)
      (a)  every EVENT_MARKER anywhere in skill_text, in emission_text and in each text of
           other_texts names a known type.
    Fails with: never raises; returns Findings (file key "skill" | "reference" | "emission" |
                the path of an other_texts pair)
    Invariants: pure; deterministic order (reference, skill vocab, markers of the skill, of the
                emission text, then of other_texts in order, the skill's section, the emission section)
    """
    # ... unchanged except the marker loop:
    if known is not None:
        for key, text in (("skill", skill_text), ("emission", emission_text), *other_texts):
            ...  # baseline body


def _selftest_compare(tmp: Path) -> List[str]:
    # build(case_id) returns (skill, ref, schema, emission, other); other starts from
    # EVENT_SELFTEST_OTHER; "La3-unknown-marker-other" appends "See `event: gamma`.\n" to other.
    # Each case also writes tmp/<id>/other.md, reads it back and passes [("other", <text>)] as the
    # fifth argument. The docstring names the fourth file.


def check_event_log_contract(root: Path) -> None:
    """Check 9 — ... every `event: <type>` marker in the skill, in EE_REF and in every other
    OD_SCAN_FILES file names a known type; ... (rest of the baseline docstring unchanged)
    """
    # after the emission read and its missing-file report:
    other_texts: List[Tuple[str, Optional[str]]] = []
    for rel in OD_SCAN_FILES:
        if rel in (EVENT_SKILL, EE_REF):
            continue
        paths[rel] = root / rel
        other_text = read(paths[rel])
        if other_text is None:
            report(paths[rel], 1, EVENT_PREFIX + f"{rel} does not exist", root)
        other_texts.append((rel, other_text))
    # ...
    for key, line, message in _event_log_compare(skill_text, ref_text, helper_schema,
                                                 emission_text, other_texts):
        report(paths[key], line, EVENT_PREFIX + message, root)
```

No other constant, function or docstring changes. AC-6(a) enforces this.

### 5.2 Widened pins (every assertion kept)

| Check | Assertion | Constant(s) | Files read, baseline → after |
|-------|-----------|-------------|------------------------------|
| 12 backlog-archive | Archive skill never named | `BA_NAME`, `BA_NAME_FILES` | core, QG → `OD_SCAN_FILES` (core, RF, QG, IR, GS, EE, and any later reference) |
| 12 backlog-archive | Both "never writes" pins; archive-skill phrases | `BA_LOOP_PINS`, `BA_SKILL_PHRASES` | unchanged (core; `skills/backlog-archive/SKILL.md`) |
| gate-output | Retired handoff wording absent | `GO_HANDOFF_RETIRED`, `GO_RETIRED_FILES` | core, QG → `OD_SCAN_FILES` |
| gate-output | Block, sentences, capture line, anchors, helper and capture self-tests | `GO_*` | unchanged |
| 9 event-log | (a) every marker names a known type | `EVENT_MARKER` | core, EE → `OD_SCAN_FILES` |
| 9 event-log | (b), (c1), (c2), (d), (e), `## Event log` section, self-tests | `EVENT_*` | unchanged (one self-test mutant added) |

### Defensive contract

```text
OD_SCAN_FILES (module constant, derived)
  Validates:  n/a (derived from the literal OD_SECTIONS at import); each reference fullmatches OD_REFERENCE,
              which check 16 validates at run time
  Fails with: n/a (constant; a registry reference that does not exist is reported by every reading check, J-3)
  Invariants: OD_SCAN_FILES[0] == OD_CORE; no duplicates; the other files are in first-appearance order of
              OD_SECTIONS; it contains QG_REF and EE_REF, so the baseline lists (core, QG) and (core, EE) are
              subsets (nothing dropped)

BA_NAME_FILES, GO_RETIRED_FILES (module constants)
  Validates:  n/a (aliases)
  Fails with: n/a
  Invariants: both are OD_SCAN_FILES; defined after OD_SECTIONS; read only inside check functions called by main();
              OD_CORE == BA_LOOP_SKILL == GO_SKILL == EVENT_SKILL (same path string)

check_backlog_archive_contract(root: Path) -> None
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; each BA_NAME_FILES file missing → "backlog-archive contract: file does not exist" at
              <file>:1, undecodable → "cannot read file (<Error>)"; each line holding BA_NAME → "names 'backlog-archive'
              (the loop never runs the archive skill)" at <file>:<line>; pins and phrases as at the baseline
  Invariants: body unchanged (docstring only); read-only; the core is read once; appends to `problems` only

check_gate_output_contract(root: Path) -> None
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; each file of (GO_SKILL, GO_GATE) + GO_RETIRED_FILES missing or unreadable →
              "gate-output contract: file does not exist" at <file>:1 (core and QG first, as at the baseline); the first
              line of a file holding a GO_HANDOFF_RETIRED entry → "retired handoff wording '<entry>'" at <file>:<line>;
              every other message as at the baseline
  Invariants: each file is read once; writes only inside TemporaryDirectory instances (self-tests, unchanged)

_event_log_compare(skill_text, ref_text, helper_schema, emission_text, other_texts) -> List[Finding]
  Validates:  none — internal, texts read and schema built by check_event_log_contract or _selftest_compare;
              None for any text means "absent" and skips only the comparisons that need it
  Fails with: never raises; an unknown marker in an other_texts text → Finding (its path, line,
              "marker 'event: <t>' names an unknown type"); every baseline Finding unchanged
  Invariants: pure; deterministic order; (b) and (e) still read only the emission section

check_event_log_contract(root: Path) -> None
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; an OD_SCAN_FILES file other than the core and EE missing or unreadable →
              "event-log contract: <rel> does not exist" at <rel>:1 (its marker scan skipped, every other part still runs);
              every Finding → one report(...) at paths[key]; self-test failures at the lint file
  Invariants: reads files under root, writes only inside a TemporaryDirectory, appends to `problems` only
```

## 6. Steps

### Step 1 — Derive the file list and widen the negative pins

**Goal:** `BA_NAME` and every `GO_HANDOFF_RETIRED` entry are rejected in the core and in every reference registered in `OD_SECTIONS`, through a file list derived from the registry.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
OD_SCAN_FILES: Tuple[str, ...] = (OD_CORE,) + tuple(
    dict.fromkeys(section.reference for section in OD_SECTIONS if section.reference != OD_CORE))
BA_NAME_FILES: Tuple[str, ...] = OD_SCAN_FILES
GO_RETIRED_FILES: Tuple[str, ...] = OD_SCAN_FILES
# check_backlog_archive_contract, check_gate_output_contract: signatures unchanged
```

**Implementation Notes:**
- Apply section 5.1 for these parts: the three assignments right after `OD_SECTIONS` with their comment; the two pointer comments at the old lines; the read loop of `check_gate_output_contract`; the docstrings of both functions; module docstring entry 12.
- `check_backlog_archive_contract`'s body stays unchanged. Its loop already reads non-core files with `_ba_read` (J-3).
- Change no `GO_*` or `BA_*` pin, message or order rule (J-4).

**Done-when:**
- Lint prints `0 problem(s)`.
- Runner rows B0, B1, N1–N4, R1–R6, D1, D2, M1 and M2 are `ok`.

### Step 2 — Widen check 9's marker scan, then verify

**Goal:** an `event:` marker naming an unknown type fails lint in any `OD_SCAN_FILES` file, and (b) and (e) stay bound to EE. The scoped verification shows that every earlier pin still holds.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
EVENT_SELFTEST_OTHER: str        # section 5.1
def _event_log_compare(skill_text: Optional[str], ref_text: Optional[str],
                       helper_schema: Optional[Schema],
                       emission_text: Optional[str],
                       other_texts: List[Tuple[str, Optional[str]]]) -> List[Finding]: ...
# _selftest_compare, check_event_log_contract: signatures unchanged
```

**Implementation Notes:**
- Apply section 5.1 for check 9: the `Finding` comment, `EVENT_SELFTEST_OTHER`, the `La3-unknown-marker-other` mutant, the fifth parameter and the marker loop, `_selftest_compare`'s 5-tuple `build`, the `other.md` file and its docstring, the `other_texts` read in `check_event_log_contract`, the docstrings and module docstring entry 9.
- Keep every baseline `EVENT_SELFTEST_MUTANTS` key and value (AC-6(a)). The check-9 self-test must report no failure on the real run.
- Before the Result, reconcile every card sentence about changed or unchanged code with `git diff 2e85f30 -- scripts/ skills/ references/ README.md CLAUDE.md evals/` (map §2.5, D-29). Record any mismatch as a deviation.

**Done-when:**
- Lint prints `0 problem(s)` and exits 0.
- **Scoped verification:**
  - the Runner prints `rows: 24; ok: 24; failed: 0`;
  - the Scope script prints `scope: ok`;
  - the four earlier runners print `rows: 93; ok: 93; failed: 0; pending: 0`, `rows: 90; ok: 90; failed: 0`, `rows: 15; ok: 15; failed: 0` and `rows: 32; ok: 32; failed: 0`, saved in `evidence/runners-regression-o08.txt` (AC-7).
- The full smoke suite is **deferred to gate**.

## 7. Delivery Record

**Delivered:** 2026-12-17   **Baseline:** `2e85f3042fd59b597c944091391b14f5095e97ce`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evidence/mut_registry_negative_pins.py` › `B0`, `B1` | regression rows, ok on baseline (lint 0 problems; ceiling 83,952 = core) | passed |
| AC-2 | `evidence/mut_registry_negative_pins.py` › `N1`–`N4`, `M1` | failed: lint exit 0 / no BA message at the reference (M1: exit 1 from other checks, BA missing-file message absent) | passed |
| AC-3 | `evidence/mut_registry_negative_pins.py` › `R1`–`R6`, `M2` | failed: lint exit 0 / no GO message at the reference (M2: GO missing-file message absent) | passed |
| AC-4 | `evidence/mut_registry_negative_pins.py` › `E1`–`E4`, `K1`, `K2`, `M3` | E1–E4, M3 failed: no MK / missing-file message; K1, K2 ok on baseline (regression rows) | passed |
| AC-5 | `evidence/mut_registry_negative_pins.py` › `D1`–`D3` | failed: exit 1 from on-demand probe messages only, no BA/GO/MK at the probe file | passed |
| AC-6 | `evidence/scope_registry_negative_pins.py` › `lint-diff`, `tree-diff` | failed: `lint-diff` (no `OD_SCAN_FILES`, 9 lines); `tree-diff` held | passed (`scope: ok`) |
| AC-7 | `evidence/mut_rest_fallbacks.py`, `mut_quality_gate.py`, `mut_inflight_reconciliation.py`, `mut_github_emission.py` › all rows | regression rows: 93/93, 90/90, 15/15, 32/32 on baseline | passed: same counts (`evidence/runners-regression-o08.txt`) |

Red evidence: `evidence/mut_registry_negative_pins-red.txt` (`rows: 24; ok: 4; failed: 20`), `evidence/scope_registry_negative_pins-red.txt`. Green evidence: `evidence/mut_registry_negative_pins-green.txt` (`rows: 24; ok: 24; failed: 0`), `evidence/scope_registry_negative_pins-green.txt` (`scope: ok`).

**Files changed:** `scripts/lint_plugin.py` — `OD_SCAN_FILES` derived from `OD_SECTIONS`; `BA_NAME_FILES` and `GO_RETIRED_FILES` alias it; gate-output read loop; check 9 marker scan (a) over every `OD_SCAN_FILES` file with self-test mutant `La3-unknown-marker-other`; docstrings and module docstring entries 9 and 12. `odd/P160-context-diet/outcomes/evidence/mut_registry_negative_pins.py` and `scope_registry_negative_pins.py` — acceptance runner and scope script, with red/green outputs and `runners-regression-o08.txt`. `odd/P160-context-diet/map.md` — status, D-44, D-45, Learnings row. This card.
**Tests:** 2 added (runner with 24 rows, scope script with 2 checks; plus 1 lint self-test mutant), 0 updated — scoped command: `python3 -I -B odd/P160-context-diet/outcomes/evidence/mut_registry_negative_pins.py <repo> <scratch>` and `python3 -I -B odd/P160-context-diet/outcomes/evidence/scope_registry_negative_pins.py <repo> <scratch>` — result: 24 passed, 0 failed; scope ok; earlier runners 230 rows passed, 0 failed — lint: `python3 -I -B scripts/lint_plugin.py` — exit 0. Smoke suite: deferred to gate (no eval file changed; review-only)
**Review findings:** 0 found, 0 fixed, 0 open — none (one untested corner noted by test-agent, not a defect: an undecodable registered reference uses the existing baseline read path; no AC claims it)
**Docs updated:** none (contract sweep: 26 rows, no drift; README and CLAUDE.md lint bullets stay literally true, J-5)
**Deviations from card:** none
**Learnings:** Registry-derived scan lists work: every reference that O-09 – O-11 register is covered by the archive-name, retired-phrase and marker pins with no lint edit (AC-5 D1–D3). A deleted registered reference now prints one missing-file line per widened check in addition to check 16's (J-3). README's and CLAUDE.md's lint bullets now describe only part of these pins' reach; still true, and O-07 rewrites the CLAUDE.md bullet. `verbatim_github_emission.py` is historical (its lint-diff compares against 54ee393). Ceiling unchanged at 83,952 bytes (20,594 above the target)
