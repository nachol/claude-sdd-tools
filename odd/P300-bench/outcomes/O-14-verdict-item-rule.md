# O-14 — The variant is judged by the item's three-condition rule

**Map:** `../map.md`   **Depends on:** O-05, O-13   **Risk:** medium

## 1. Outcome

`verdict` judges only the `variant` arm with the rule the item fixes before any run: `keep` when, on the printed figures, the variant's cost per accepted task is at least 20% below `current`'s, it passes not fewer hidden tests, and it misses no seeded bug that `current` catches in at least 2 of its counted review runs; `reject` when one condition fails; `no data (<reason>)` naming the first condition it cannot evaluate; `current` is never judged.

## 2. Acceptance Criteria

All tests are cases of `bench/selftest.py`; the tables are checked by importing the harness, as `case_verdict_table` does. The cases `decision-rule` and `decision-no-data` assert the exact written report rows end to end, as O-05's did.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** delivery results for `current`, `variant` and another arm **When** `verdict` is called **Then** the Verdict cell is `baseline` for `current`, `n/a` for every arm other than `variant`, and the rule's verdict for `variant`; `current` is never judged | Test: `bench/selftest.py` › `verdict-table` |
| AC-2 | **Given** `variant` and `current` cost per accepted figures **When** the rule compares the printed two-decimal cells **Then** the cost condition holds when `variant`'s cell is at or below 80% of `current`'s cell (at least 20% lower, the boundary included), `reject` when it is strictly above, and `no data (<reason>)` with the first of `no counted run`, `no accepted run`, `a cost is unknown`, `the reference arm has no cost per accepted task` when the comparison cannot be made | Test: `bench/selftest.py` › `cost-condition` |
| AC-3 | **Given** `variant` and `current` hidden-test sums **When** the rule compares them **Then** the condition holds when the variant passes not fewer hidden tests than the reference, `reject` when fewer, and `no data (a hidden-tests figure is missing)` when either arm's Hidden tests cell is `no data` | Test: `bench/selftest.py` › `hidden-condition` |
| AC-4 (failure path) | **Given** counted review results of `current` and `variant` on a seeded diff, both arms with at least 3 counted runs, every one of them reviewed **When** the seeded condition groups the `seeded_caught` ids by (`task` the diff id, line id) **Then** a bug `current` catches in at least 2 of its counted runs must appear in the `seeded_caught` of at least 1 of the `variant`'s counted runs on that diff, else `reject`; a contaminated run is not counted | Test: `bench/selftest.py` › `seeded-rule` |
| AC-5 (failure path) | **Given** a diff that has seeded data but on which `current` or `variant` has fewer than 3 counted review runs, or a counted run that was not reviewed, or no seeded diff at all **When** the seeded condition is applied **Then** `no data (no seeded data)`, `no data (a seeded review figure is missing)` or `no data (fewer than 3 counted runs)` is returned in that order, and a seeded diff that `current` has review results on but no counted run is named, never silently skipped | Test: `bench/selftest.py` › `seeded-no-data` |
| AC-6 (failure path) | **Given** data where several conditions fail or cannot be evaluated **When** `verdict` is called **Then** the FIRST condition that cannot be evaluated gives its `no data (<reason>)` before any later one, a failure gives `reject` only when every earlier condition holds, and the verdict is always one of the fixed texts of 5.1 | Test: `bench/selftest.py` › `decision-no-data` |
| AC-7 | **Given** delivery and review results for `current`, `variant` and `plain` where the three conditions hold for `variant` **When** `report` is called **Then** the written Arms section shows `variant` `keep`, `current` `baseline`, `plain` `n/a`, the O-05 figures are unchanged, the Reviews section is unchanged, and the report text holds none of `significan`, `confiden`, `probab`, `statistic` | Test: `bench/selftest.py` › `decision-rule` |

## 3. Scope

**In:**
- `bench/bench.py` — `VARIANT_ARM`, `_cost_cell`, `cost_condition`, `hidden_condition`, `seeded_condition`; `verdict` (replaces O-05 5.3's `verdict`); the `Verdict` cells of `render_report`; the `REFERENCE_ARM` comment.
- test-agent, before Step 1 — the cases named in section 2 (`cost-condition`, `hidden-condition`, `seeded-rule`, `seeded-no-data`, `verdict-table`, `decision-rule`, `decision-no-data`) and the updated row cases `arms-figures`, `arm-figures-table`, `route-classes`, `review-report`, with their names in `BENCH_CASES` of `scripts/lint_plugin.py`; the selftest oracle and `arms_rows` of 5.4.
- docs-agent — the README Benchmark section's **Decision rule** bullet (replaced by 5.1).

**Out:**
- The review run, the result-file keys, `load_diff`, `read_findings`/`match_findings`, `review_figures` and the `Reviews` section (all O-13, unchanged).
- O-05's other figures: the Arms table, per-arm runs, Wall, Fix passes, Routes, and the delivery figures of 5.2.
- A per-diff or per-condition figure in the report: the report prints the verdict text only, never which condition failed or passed (J-6).
- The pilot, the diffs, the other report sections.

**Applies from the map:** A-8, A-9; §2.1, §2.2 (every run is listed; the self-test stays in time), §2.4 (the verdict is text only, and no statistics beyond counts, sums, medians and ranges), §2.5, SC-5; the glossary's Caught. The contracts of O-13 5.2 (`_counted`, the seeded result keys), O-05 5.2 (the Arms figures) and O-05 5.5 (route classes) stay, except the `Verdict` cell this card replaces. Traceability: §4.1 "Decision rule fixed | O-05, O-14".

**Self-test time:** the suite takes 30.25 s of 60 (O-13 record). This card adds four in-process cases and updates seven (the report cases write at most one report each); about 1 s.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract | `verdict` judges only the `variant` arm. The Verdict cell of `current` is `baseline`; of any other arm, `n/a`. `VARIANT_ARM = "variant"` | The O-14 row says `current` is never judged and `verdict` judges the `variant` arm; `baseline` keeps the row's label meaningful where O-05 compared `current` with itself. See the options below | decided |
| J-2 | Behavioral contract | Condition 1 compares the printed two-decimal cells: `_cost_cell(v) = Decimal("%.2f" % v)` — the exact cell the `"%.2f"` figure prints (the review finding 3-1 showed that `Decimal(repr(v)).quantize(_CENT)` gives `0.40` where the report prints `0.41` for `0.405`, the D-40 bug family again); it holds when `_cost_cell(cost) <= _cost_cell(ref_cost) * Decimal("0.8")` (at least 20% below, boundary included), and fails (`reject`) when strictly above. The reasons are O-05's four, naming the variant's delivery figures and the reference's cost | O-05's review finding (map D-40): a rule compares the figures the report prints. The threshold is the exact discount: `<= current * (1 - 0.20)`. The four reasons of O-05 5.3 stay, because the missing figures are the same and the Arms section is delivery-only | decided |
| J-3 | Behavioral contract | Condition 2 compares the sums of `hidden_passed` over the counted runs (the `passed` of the printed Hidden tests cell): it holds when `variant.hidden_passed >= current.hidden_passed`, fails when fewer, and is `no data (a hidden-tests figure is missing)` when either arm's cell is `no data` | "Does not pass fewer hidden tests" is a count of passed tests; both arms run the same tasks. The cell prints `no data` when a counted run has `hidden_passed` null, which is the missing-figure case | decided |
| J-4 | Behavioral contract | Condition 3 reads the `seeded_caught` id lists of the counted review results (O-13 J-6), grouped by (`task` the diff id, line id). A diff has seeded data when a review result of `current` on it (counted or not) has `seeded_total` above 0. The effective sample of a seeded diff is the arm's counted and reviewed runs: a counted run that was not reviewed (`seeded_caught` null) makes that arm's sample on the diff incomplete, and the condition returns `no data (a seeded review figure is missing)` for that diff — never a constraint and never `reject`, for both arms. Both arms must have at least 3 counted review runs on each seeded diff, else `no data (fewer than 3 counted runs)`. A bug constrains the variant when its id is in the `seeded_caught` of at least 2 of `current`'s counted runs on the diff; the variant catches it when the id is in the `seeded_caught` of at least 1 of its counted runs on the diff, else `reject`. With no seeded diff, `no data (no seeded data)`. See the options below | The 2-of-3 needs the 3-run sample of both arms (map: 3 runs per task and arm), and a diff `current` has review results on but no counted run must be named, not ignored; a counted run that was not reviewed makes the 2-of-3 sample incomplete, so the rule must neither `reject` nor `keep` on it (the sample is small; the item's "must not claim more than this rule"). "Miss" is binary: a bug the variant never caught in its clean runs is missed | decided |
| J-5 | Behavioral contract | The three conditions run in the item's order (cost, hidden, seeded); `verdict` returns the first outcome that is not a pass — a `no data (<reason>)` of an earlier condition before a `reject` of a later one, and a `reject` only when every earlier condition holds; `keep` when all three hold | The item fixes the order, and the row says `no data` names the first condition it cannot evaluate | decided |
| J-6 | Content | The report prints only the verdict text. It prints no per-condition outcome and no statistical claim of any kind | The item: "The sample is small, so the report must not claim more than this rule." See the options below | decided |

**J-1 options.**
- (a) `current` shows `baseline` and every other non-variant arm shows `n/a` (recommended, decided): the row that is the baseline is named, and the row that is not judged is not.
- (b) `current` shows `n/a` too: one label for "not judged", at the cost of not naming the baseline.
Changes my mind: a person reading the report taking `baseline` for a verdict — then the label changes, not the rule.

**J-2 options.**
- (a) The printed two-decimal cells (recommended, decided): `_cost_cell = Decimal("%.2f" % v)`, the exact cell `"%.2f"` prints, compared in Decimal against `* Decimal("0.8")`. (Review finding 3-1 corrected this option: a quantize half-even cell diverged from the printed cell at a non-dyadic half-cent cost.)
- (b) The raw float quotients: the arithmetic of O-05's first implementation, which the map D-40 finding rejected (equal printed cells got opposite verdicts).
- (c) Half-up rounding of the cells, as the Wall cells round: not what the cost cells print; an exact half-cent tie would judge a cell the report does not print.
Changes my mind: none without changing O-05's printed cost cells.

**J-3 options.**
- (a) The sums of `hidden_passed` (recommended, decided): "passes not fewer hidden tests" is a count of passed tests.
- (b) The ratio `passed/total`: the item does not say a ratio, and both arms run the same tasks, so the totals match.
Changes my mind: if the report ever shows different totals for the same task set, the comparison reads the printed `passed/total` cells.

**J-4 options.**
- (a) A bug constrains when `current` catches it in at least 2 of its counted runs; the variant must catch it in at least 1 of its counted runs; both arms need at least 3 counted runs on each seeded diff, and a counted run that was not reviewed on a seeded diff makes that diff `no data (a seeded review figure is missing)` for both arms — never a constraint and never `reject` (recommended, decided; Gate 1 correction).
- (b) The variant must match the same 2-of-3 standard: a stricter reading the item does not state; "miss" is binary across the variant's runs.
- (c) Only `current` needs the 3-run sample; a variant with fewer counted runs is judged on the runs it has, which could reject on a single contaminated run.
- (d) The seeded-diff set reads only the counted runs: a diff `current` has review results on but no counted run would be silently skipped, and the report could `keep` on the diffs that happen to be clean. Rejected for overclaiming.
Changes my mind: if the maintainer intends the variant to be held to the same 2-of-3 standard (option (b)), or to reject a variant with an incomplete sample instead of saying `no data` (option (c)), or to let a reference sample with an unreviewed counted run still constrain the variant (Gate 1 correction, adopted in option (a)).

**J-6 options.**
- (a) The verdict text only (recommended, decided): `keep`, `reject` or `no data (<reason>)`, one cell, nothing else about the rule.
- (b) A note listing the condition outcomes under the Arms section: more informative, but more code and tests for a claim the item says not to exceed.
Changes my mind: if a person wants to see which condition failed without reading the result files, the note is added as a later outcome, not here.

## 5. Contract

### 5.1 The decision rule (replaces O-05 5.3)

The reference arm is `current`; it is never judged. The Verdict cell of an arm is:

- `baseline` for `current`;
- `n/a` for every arm other than `variant`;
- for `variant`, the rule of the item: `keep` only when all three conditions hold, `reject` when one fails, and `no data (<reason>)` naming the first condition that cannot be evaluated.

The three conditions, over the printed figures of the Arms section (O-05 5.2) and the counted review results (O-13 J-6):

1. **Cost per accepted task.** Let `c` be the variant's cost per accepted task and `r` the reference's, both the two-decimal cells the report prints (`_cost_cell`: `Decimal("%.2f" % v)` — the exact cell the `"%.2f"` figure prints; a `Decimal(repr(v)).quantize(_CENT)` cell would judge `0.40` where the report prints `0.41`). The condition holds when `_cost_cell(c) <= _cost_cell(r) * Decimal("0.8")` — the variant is at least 20% below the reference, boundary included. It fails (`reject`) when strictly above. When it cannot be evaluated, the reason is the first of `no counted run`, `no accepted run`, `a cost is unknown`, `the reference arm has no cost per accepted task`; the first four name the variant's delivery figures (its counted runs, its accepted runs, its known cost) and the reference's cost per accepted task.
2. **Hidden tests.** The condition holds when the variant passes not fewer hidden tests than the reference: the sums of `hidden_passed` over the counted runs (the `passed` of the printed Hidden tests cell) satisfy `variant.hidden_passed >= current.hidden_passed`. It fails (`reject`) when fewer. When either arm's figure is `no data` (a counted run has `hidden_passed` null), the reason is `a hidden-tests figure is missing`.
3. **Seeded bugs.** Read the `seeded_caught` id lists of the counted review results, grouped by (`task` the diff id, line id). A diff has seeded data when a review result of `current` on it (counted or not) has `seeded_total` above 0. With no such diff, the reason is `no seeded data`. The effective sample of a seeded diff is the arm's counted and reviewed runs: a counted run that was not reviewed (`seeded_caught` null) makes that arm's sample on the diff incomplete, and the condition is `no data (a seeded review figure is missing)` for that diff — never a constraint and never `reject`, for both arms. `current` and `variant` must each have at least 3 counted review runs on every seeded diff, else the reason is `fewer than 3 counted runs`. A bug constrains the variant when its id is in the `seeded_caught` of at least 2 of `current`'s counted runs on the diff. The variant catches a bug when its id is in the `seeded_caught` of at least 1 of its counted runs on the diff; a constraining bug the variant does not catch fails the condition (`reject`).

`verdict` returns the first outcome of the three conditions, in order, that is not a pass; `keep` when all three hold. The verdict is text only: `report` changes no exit code and no figure for it (§2.4), and the report prints only the verdict text — no condition outcome and no statistical claim (J-6).

The verdict is always one of these fixed texts:

```text
baseline
n/a
keep
reject
no data (no counted run)
no data (no accepted run)
no data (a cost is unknown)
no data (the reference arm has no cost per accepted task)
no data (a hidden-tests figure is missing)
no data (a seeded review figure is missing)
no data (no seeded data)
no data (fewer than 3 counted runs)
```

### 5.2 The functions

```python
VARIANT_ARM = "variant"      # the arm `verdict` judges (O-14); the reference is never judged

def _cost_cell(cost: float) -> Decimal:
    """The two-decimal cost cell of the Arms section (5.2 of card O-05), exactly the figure
    `"%.2f"` prints: `Decimal("%.2f" % cost)`, never a quantized cell of its own."""

def cost_condition(figures: Dict[str, object], reference: Optional[Dict[str, object]]) -> Optional[str]:
    """Condition 1 of 5.1 for the variant: None when its cost per accepted task is at least 20%
    below the reference's on the printed cells; `reject` when it is above; a `no data (<reason>)`
    text otherwise. The reasons name the variant's delivery figures and the reference's cost."""

def hidden_condition(figures: Dict[str, object], reference: Optional[Dict[str, object]]) -> Optional[str]:
    """Condition 2 of 5.1 for the variant: None when it passes not fewer hidden tests than the
    reference; `reject` when fewer; a `no data (<reason>)` text when a figure is unknown."""

def seeded_condition(review_results: List[Dict[str, object]]) -> Optional[str]:
    """Condition 3 of 5.1 over the results of `kind` `diff`: None when the variant misses no
    seeded bug the reference catches in at least 2 of its counted runs; `reject` when it misses
    one; a `no data (<reason>)` text otherwise, `no data (a seeded review figure is missing)` when
    a counted run of either arm on a seeded diff was not reviewed."""

def verdict(arm: str, figures: Dict[str, object], reference: Optional[Dict[str, object]],
            review_results: List[Dict[str, object]]) -> str:
    """The Verdict cell of an arm (5.1): `baseline` for the reference arm, the rule's verdict for
    the variant arm, `n/a` for any other arm."""
```

`cost_per_accepted` (O-05 5.3) is unchanged. `REFERENCE_ARM` stays `"current"`; its comment becomes "the reference arm of the rule; it is never judged".

### 5.3 The report (adds to O-08 5.3, O-09 5.3, O-10 5.4, O-05 5.2 and O-13 5.5)

The Arms section keeps every figure of O-05 5.2 and the `- Reference: current` line. Its Verdict cell is `verdict(arm, figures[arm], reference, review_results)` where `reference = figures.get(REFERENCE_ARM)` and `review_results` is the list of results of `kind` `diff`. Nothing else changes: the Reviews section of O-13 5.5, the run rows, the Batches table and the counts stay.

### 5.4 Self-test changes (test-agent, before Step 1)

- The selftest oracle for the rule: `_rule_verdict` and `_arms_verdict` of O-05 are replaced by an oracle `_rule_verdict(arm, figures, reference, review_results)` that returns the expected cell of 5.1 by hand — `baseline` for `current`, `n/a` for any arm other than `variant`, and for `variant` the three conditions, the cost cells computed as `Decimal("%.2f" % v)`, the exact printed cells, never as the float quotients. `_two_decimals` (ROUND_HALF_UP) is superseded for the cost cells by the printed cells. A regression pins the printed cell at a non-dyadic half-cent cost: `_cost_cell(0.405)` is `Decimal("0.41")`, the figure `"%.2f"` prints, and a `cost-condition` row for `0.405` against the reference `0.50` expects `reject` (the quantize-half-even cell `0.40` would wrongly `keep`); the existing `0.40`-against-`0.50` boundary row stays.
- `arms_rows` computes the Verdict cells with that oracle; a case whose results hold a `variant` result passes the full results (delivery and review) so the rule can be judged.
- New cases: `cost-condition` (AC-2), `hidden-condition` (AC-3), `seeded-rule` (AC-4), `seeded-no-data` (AC-5), each red on the rule it names: it references a name of this card only after the assertion that fails first without the behavior. `seeded-rule` and `seeded-no-data` each hold a red scenario of a counted run that was not reviewed on a seeded diff: the diff must return `no data (a seeded review figure is missing)`, never a constraint and never `reject`, so the scenario fails first if the rule treats an unreviewed counted run as an empty catch.
- Updated cases: `verdict-table` (AC-1 and the fixed texts of 5.1, the oracle agreeing with every row), `decision-rule` (AC-7: exact written Arms rows, `variant` `keep`/`reject` across the three conditions, `current` `baseline`, `plain` `n/a`, the O-05 figures and the Reviews section unchanged, and the written report holds none of `significan`, `confiden`, `probab`, `statistic`), `decision-no-data` (AC-6: the first-condition reasons in the written report), and the row cases `arms-figures`, `arm-figures-table`, `route-classes` (their Verdict cells become `baseline`/`n/a`) and `review-report` (its Arms rows come from `arms_rows`, now `baseline`/`n/a`, and its comment).
- The four new case names join `BENCH_CASES` of `scripts/lint_plugin.py`.

### Defensive contract

```text
_cost_cell
  Validates:  cost -> a float figure of the Arms section
  Fails with: never fails
  Invariants: pure; exactly the two-decimal cell `"%.2f"` prints, `Decimal("%.2f" % cost)`

verdict (replaces O-05 5.3)
  Validates:  arm -> an arm id; figures and reference -> from arm_figures; review_results ->
              parse_result values (the caller guarantees)
  Fails with: never fails
  Invariants: pure; returns only the fixed texts of 5.1; `current` is never judged (its cell is
              always `baseline`); an arm other than `variant` always gets `n/a`; the variant's
              cell follows the three conditions in order, comparing the cells the report prints

cost_condition
  Validates:  figures -> from arm_figures; reference -> from arm_figures or None
  Fails with: never fails
  Invariants: pure; None, `reject`, or a `no data` reason of the first four of 5.1, in that
              order; the comparison is on the printed two-decimal cells against
              `* Decimal("0.8")`

hidden_condition
  Validates:  figures -> from arm_figures; reference -> from arm_figures or None
  Fails with: never fails
  Invariants: pure; None, `reject`, or `no data (a hidden-tests figure is missing)`

seeded_condition
  Validates:  review_results -> parse_result values of kind diff (the caller guarantees)
  Fails with: never fails
  Invariants: pure; reads the counted review runs only (O-13 J-6) for the catch counts, and all
              review results of the reference for the seeded-diff set; a counted run that was not
              reviewed makes its arm's sample on the diff incomplete and the diff returns
              `no data (a seeded review figure is missing)`, never a constraint and never
              `reject`; returns None, `reject` or one of the last three reasons of 5.1

render_report (extended)
  Validates:  results and records as before
  Fails with: never fails for parsed results and records
  Invariants: pure; the run rows, the Batches rows and the Reviews section stay; the Arms
              section keeps its O-05 figures and names the Verdict cells of 5.1; the verdict
              changes no row and no count
```

## 6. Steps

### Step 1 — The cost condition

**Goal:** The rule's first condition compares the printed cost-per-accepted cells and says so, with the fixed reasons, when a figure is missing.

**File(s):** `bench/bench.py`

**Types/Signatures:** `VARIANT_ARM`, `_cost_cell`, `cost_condition` (5.2); the `REFERENCE_ARM` comment (5.2).

**Implementation Notes:**
- `_cost_cell`: `Decimal("%.2f" % cost)` — exactly the two-decimal cell the report prints; never a quantize-half-even cell of its own (review finding 3-1) and never the float quotient.
- `cost_condition` returns, in order: `no data (no counted run)` when `figures["counted"] == 0`; `no data (no accepted run)` when `figures["accepted"] == 0`; `no data (a cost is unknown)` when `cost_per_accepted(figures)` is None; `no data (the reference arm has no cost per accepted task)` when `reference` is None or `cost_per_accepted(reference)` is None; then `None` when `_cost_cell(cost) <= _cost_cell(ref_cost) * Decimal("0.8")`, else `reject`. The four reasons name the variant's delivery figures and the reference's cost, as O-05 5.3 named them.
- The O-05 `verdict` and `render_report` are untouched at this step.

**Done-when:** `cost-condition` passes with `--only`.

### Step 2 — The hidden condition

**Goal:** The rule's second condition compares the hidden tests the arms passed and says so when a figure is missing.

**File(s):** `bench/bench.py`

**Types/Signatures:** `hidden_condition` (5.2).

**Implementation Notes:**
- `hidden_condition`: `no data (a hidden-tests figure is missing)` when `reference` is None (unreachable through `verdict`, which runs condition 1 first) or when `figures["hidden_passed"]` or `reference["hidden_passed"]` is None; `reject` when `figures["hidden_passed"] < reference["hidden_passed"]`; else None.
- The sums are those of `arm_figures` (O-05 5.3), over the counted runs.

**Done-when:** `hidden-condition` passes with `--only`.

### Step 3 — The seeded condition

**Goal:** The rule's third condition reads the counted review results per diff and rejects a variant that misses a bug the reference catches in at least 2 of its counted runs, saying `no data` when the sample is too small.

**File(s):** `bench/bench.py`

**Types/Signatures:** `seeded_condition` (5.2).

**Implementation Notes:**
- From the `kind` `diff` results: the reference's review results (all of them, counted or not) give the seeded-diff set — those with `seeded_total` above 0; with none, return `no data (no seeded data)`.
- Counted runs are `_counted(result) == "yes"` (O-13 J-6: `contamination` `clean`). For each seeded diff, in order: (1) if either arm has a counted run whose `seeded_caught` is null (not reviewed), that arm's sample is incomplete and the diff returns `no data (a seeded review figure is missing)` — never a constraint and never `reject`; (2) if the reference or the variant has fewer than 3 counted runs on the diff, return `no data (fewer than 3 counted runs)`; the first diff that fails is named, so a diff the reference has review results on but no counted run is never skipped.
- A bug constrains the variant when its id is in `seeded_caught` of at least 2 of the reference's counted runs on the diff. The variant misses a constraining bug when the id is in `seeded_caught` of none of its counted runs on the diff; return `reject`. Else return None.

**Done-when:** `seeded-rule` and `seeded-no-data` pass with `--only`.

### Step 4 — The verdict and the report

**Goal:** The Verdict cell of each arm comes from the O-14 rule: `baseline` for the reference, `n/a` for the rest, the rule for the variant, and nothing else in the report changes.

**File(s):** `bench/bench.py`

**Types/Signatures:** `verdict` (5.2); the Verdict cells of `render_report` (5.3).

**Implementation Notes:**
- `verdict` returns `baseline` for `REFERENCE_ARM` and `n/a` for any arm other than `VARIANT_ARM`; for the variant it returns the first non-None of `cost_condition`, `hidden_condition`, `seeded_condition`, else `keep` (5.1, J-5).
- `render_report`: `reference = figures.get(REFERENCE_ARM)` and `review_results = [result for result in results if result["kind"] == "diff"]` are computed once; the `ref_cost` line goes away; the cell is `verdict(arm, arm_fig, reference, review_results)`. The `- Reference: current` line, the Reviews section and every other figure stay.
- The `REFERENCE_ARM` comment changes with Step 1.

**Done-when:** `verdict-table`, `decision-rule`, `decision-no-data`, `arms-figures`, `arm-figures-table`, `route-classes` and `review-report` pass with `--only`; `python3 -I -B bench/selftest.py` exits 0 in under 60 seconds; `python3 -I scripts/lint_plugin.py` exits 0.

## 7. Delivery Record

**Outcome:** O-14 — The variant is judged by the item's three-condition rule. **Baseline:** a6d9335. **Status:** COMPLETE_WITH_DEVIATIONS (one contract correction at Scoped Review, finding [3-1]; gates D-46 advisor-reviewed, D-47 self-decided).

**Acceptance:** 7/7 green (AC-1 `verdict-table`, AC-2 `cost-condition`, AC-3 `hidden-condition`, AC-4 `seeded-rule`, AC-5 `seeded-no-data`, AC-6 `decision-no-data`, AC-7 `decision-rule`); the row cases `arms-figures`, `arm-figures-table`, `route-classes` and `review-report` green. Full suite: `python3 -I -B bench/selftest.py` → `cases: 162; failed: 0` in 32.1 s (limit 60). Lint exit 0.

**Red phase:** 4 new cases and 7 updated red for the right reason (the 4 missing the rule's functions; the 7 showing the O-05 cost-only Verdict cells where the rule wants `baseline`/`n/a`/the rule's text). A latent test-setup bug (`decision-rule`: a duplicated `hidden_passed` keyword) surfaced at the implement pass and was fixed by test-agent before Green.

**Scoped Review:** 1 finding (MEDIUM [3-1]): `_cost_cell` compared a quantize-half-even cell where the report prints `"%.2f"` — `0.405` was judged `0.40` next to a printed `0.41`, the D-40 bug family. Fixed with the card corrected first (J-2, 5.1, 5.2, 5.4, defensive contract, Step 1), the regression added red on the old cell, and `_cost_cell` changed to `Decimal("%.2f" % cost)`. docs-agent's contract sweep found one stale oracle docstring in the selftest, fixed by the deliver thread.

**Tests:** 4 cases added (`cost-condition`, `hidden-condition`, `seeded-rule`, `seeded-no-data`), 7 updated (`verdict-table`, `decision-rule`, `decision-no-data`, `arms-figures`, `arm-figures-table`, `route-classes`, `review-report`); the oracle `_rule_verdict`/`arms_rows` rewritten (cost cells `Decimal("%.2f" % v)`, the printed cells); the suite grew 158 → 162. Scoped command: `python3 -I -B bench/selftest.py --only <case>` over the 11 target cases, all `ok`; `python3 -I scripts/lint_plugin.py` exit 0.

**Docs:** README Benchmark section: the O-05 cost-only Decision rule bullet replaced by the O-14 three-condition rule (the reference is never judged; `baseline`/`n/a`; the `variant` conditions; the eight `no data` reasons; the small-sample caution), and the Reviews-section sentence corrected (the Arms figures read delivery results only; the `variant` Verdict cell additionally reads the counted review results). Contract sweep: no code-side drift.

**Deviations from the card:** `_cost_cell` was `Decimal(repr(v)).quantize(_CENT)` in the approved card; Scoped Review finding [3-1] showed that cell diverges from the printed `"%.2f"` figure at a non-dyadic half-cent cost (`0.405` → cell `0.40`, printed `0.41`), the D-40 bug family; the card was corrected to `Decimal("%.2f" % v)` (J-2, 5.1, 5.2, 5.4, defensive contract, Step 1) and the code and tests followed, with a regression red on the old cell first.

**Deferral to O-07:** none. O-14 leaves no deferral; O-07 (the other seven tasks) is the only remaining outcome and depends on O-03, O-12.
