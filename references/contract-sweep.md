# Contract sweep

Shared procedure for verifying code against the contract claims of its governing artifact.
Terms (*contract claim*, *claim inventory*, *verdict*) are used as defined below. Any verifying agent can read this file.

## Sources
- SDD: the spec (every section, including prose and success criteria) and the plan's Types/Signatures.
- ODD: the outcome card (Outcome, Acceptance Criteria, Contract, Steps' Types/Signatures), plus map Framing items the card cites.
- Never README, comments or code: they are what is checked, not the contract.

## Claim categories
A contract claim is any checkable statement about observable behavior or interface in the governing artifact:
exposed names and signatures · parameter/return types · constants and limits · error kinds and messages ·
exit codes · event/log types and fields · output formats · regexes and validation rules ·
config fields and defaults · CLI commands and options.

## Procedure
1. Read the whole artifact top to bottom; extract every checkable statement in any category above, from any section.
2. Split compound statements: one claim = one observable fact (one name, value, event type, regex, exit code or option).
3. For each claim, locate the implementing code (Grep the token, then read the code path) and compare literally.
4. Assign a verdict; record the source as `<artifact>:<line>` and the code as `<file>:<line>` (`—` when missing).
5. Do not stop at the first mismatch, and set no cap on rows: the inventory is complete only when every extracted claim has a row.

## Verdicts
- `match` — the code does what the claim says.
- `mismatch` — the code implements the behavior with a different name, value, type or format; state expected vs actual.
- `missing` — no code implements the behavior at all. A failed token grep is not enough: look for the behavior under other names first.
- `unverifiable` — cannot be decided from the code (counts as a failure).

## Inventory format
| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|

One row per claim, `match` rows included. The Claim cell quotes the governing artifact's literal token or value (names, numbers, regexes, options) verbatim, with any `|` escaped as `\|`. The Verdict cell holds only the verdict token; expected vs actual goes in the check-4 FAIL row.
The inventory is never empty: an unreadable artifact (`could not sweep: <reason>`) or zero claims (`no checkable claims found`) is a single `unverifiable` row stating why.
Each `mismatch`, `missing` or `unverifiable` row is a failure of the contract check.
Gate-specific (quality-gate-agent check 4): every such row fails the check, except the artifact notes that quality-gate-agent defines (bookkeeping claims of the unit's governing artifacts; an `unverifiable` row is never a note).
