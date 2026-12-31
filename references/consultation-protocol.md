# Advisor Consultation Protocol

This protocol replaces every "ask the user" step of `/spec`. Follow it exactly.

## 1. Write a Decision Brief

Write the brief **in your response text** (not only in a file) so it is part of the transcript the advisor reads:

```markdown
### Decision Brief D-<n>: <short title>
**Phase:** <1 | 2 | 3>   **Area:** <e.g., Error model>
**Question:** <the exact question /spec would have asked the user>
**Context / evidence:** <facts gathered — cite files, docs, URLs, data points>
**Options:**
1. <option A> — trade-offs: <...>
2. <option B> — trade-offs: <...>
**My recommendation:** <option> — because <reason>. **Confidence:** <high | medium | low>
**What would change my mind:** <the evidence or argument that would flip this>
```

## 2. Consult the advisor

Immediately after writing the brief, consult the advisor, asking it to challenge the recommendation: missing options, wrong trade-offs, unvalidated assumptions, failure modes under load.

## 3. Resolve

Handle the outcome:

- **Advisor reviewed and agrees** → the decision is made. Source: `advisor-reviewed`.
- **Advisor reviewed and disagrees or adds options** → re-evaluate. Adopt the advisor's position unless you have **concrete evidence** from this session that contradicts a specific claim in it. If you keep your position, state the evidence explicitly in the log. Do not fold without reason, and do not dig in without evidence. Source: `advisor-reviewed`.
- **Advisor declined, unavailable, errored, or no advisor is configured** → proceed with your own recommendation. Source: `self-decided`. Do not retry more than once for the same brief. If the advisor is unavailable on the first consultation, assume it stays unavailable for the rest of the session and keep going without it — never block on the advisor.

## 4. Record

Append the outcome to the **Decision Log** (kept in your working notes and carried into the final spec and result):

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | ... | ... | advisor-reviewed \| self-decided \| from-input \| from-evidence | ... |

Sources:
- `from-input` — the input stated it explicitly and Phase 1/2 analysis found no reason to challenge it.
- `from-evidence` — resolved directly by codebase/doc/web evidence with no real alternative (no consultation needed).
- `advisor-reviewed` — resolved through the protocol with an advisor response.
- `self-decided` — resolved through the protocol without an advisor response.

## Batching rules

`/spec` asks the user one question at a time because humans need it. The advisor reads the whole transcript on every call and each call has a cost, so batch deliberately:

- **One consultation per gate** for the bulk items of a phase (e.g., the whole Phase 1 classification, assumptions, success criteria and glossary go in one brief with numbered sub-items).
- **One consultation per key design decision** in Phase 2 (architecture, public API shape, error model, concurrency model, and any decision with more than one viable option). Minor, low-risk decisions of the same area may be grouped into one brief.
- **One consultation for the final spec review** before writing it (Phase 3).
- Decisions resolved `from-input` or `from-evidence` do not need a consultation, but MUST still be logged.

