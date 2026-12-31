# Escalation Brief

Use this protocol wherever this skill says **"consult"**. It replaces every "ask the user" step of `/implement`.

1. **Write an Escalation Brief in your response text** (so it is in the transcript the advisor reads):

   ```markdown
   ### Escalation E-<n>: <short title>
   **Step:** <step id and name>
   **Situation:** <what happened — error output, conflicting requirement, failing test, ambiguous plan text (quote it)>
   **Evidence:** <files, lines, commands run and their output>
   **Options:**
   1. <option> — consequence: <...>
   2. <option> — consequence: <...>
   **My recommendation:** <option> — because <reason>. **Confidence:** <high | medium | low>
   ```

2. **Consult the advisor**, asking it to challenge the recommendation.
3. **Resolve:**
   - Advisor reviewed → follow its guidance unless you have concrete evidence from this session that contradicts a specific claim in it; if so, state the evidence. Source: `advisor-reviewed`.
   - Advisor declined, unavailable, errored, or not configured → follow your own recommendation. Source: `self-decided`. Do not retry more than once per escalation. If the advisor is unavailable on the first consultation, assume it stays unavailable for the rest of the session — never block on the advisor.
4. **Record** the escalation in the **Escalation Log** (ID, step, situation, resolution, source). It is reported in the Result.

## Safe-default rule

When an escalation resolves as `self-decided`, prefer the most **conservative** option: the one that changes the least, does not deviate from the plan's contracts (types, signatures, public API), and keeps the working tree consistent. Skipping a step is preferable to inventing a design the plan did not specify.

