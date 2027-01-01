# Inline roles

Shared by `agentic-implement` and `agentic-odd-deliver`; this is the single definition, and the skills point here instead of copying it. **Delegated execution** means every role is performed by its plugin agent, launched with the Agent tool. **Inline execution** means the delivering skill performs the roles itself, in its own thread, following each role's agent file as the procedure.

## Trigger

The run switches to inline execution only on one of these inline triggers:
1. **Agent tool absent.** The Agent tool is not in the session's tools and cannot be loaded (for example, ToolSearch does not find it).
2. **First launch refused.** The run's first agent launch is refused because the tool is unavailable or nested launches are not permitted.

These are never triggers; handle them as the skill already does:
- a launch that fails after an earlier launch in the same run succeeded (Agent Failure; the run stays `delegated`);
- an agent that ran and failed — a blocker report, bad output, an error inside the agent (Agent Failure or Step Failure).

## Deciding the mode

- Decide once per run, at the first point a trigger can be evaluated: at startup when trigger 1 holds; otherwise at the first launch attempt.
- Write one transcript line: `Execution mode: <delegated | inline> — <evidence: the tools checked, or the refusal message>`.
- When unsure, attempt delegation. Once a launch has succeeded, the run stays `delegated`.
- Agent tool present and the run ends before any launch (for example `BLOCKED` at startup) → `delegated`.
- One mode for the whole run, also with `--all` in agentic-odd-deliver.

## Roles

Before acting as a role, write the role switch line:
`Inline role: <role> — following agents/<agent>.md`
Then follow that agent's file as the procedure, with the same input the launch prompt would have carried (step or card, conventions, the unattended instruction, the contract to check).

| Role | Procedure | Rules that stay in force |
|------|-----------|--------------------------|
| card (ODD only) | `${CLAUDE_PLUGIN_ROOT}/agents/outcome-agent.md` | card template, card self-check, split rule |
| implement | `${CLAUDE_PLUGIN_ROOT}/agents/implement-agent.md` | no scope creep; Done-when verified; never commits |
| test | `${CLAUDE_PLUGIN_ROOT}/agents/test-agent.md` | FixTests constraints; Acceptance-first mode when the skill asks for it (ODD red phase) |
| review | `${CLAUDE_PLUGIN_ROOT}/agents/review-agent.md` | full checklist; it runs the passes of the level that `review-agent.md` decides, and all six without the `Review by risk:` line; its passes run in sequence in this thread instead of parallel sub-agents, each inline pass following `${CLAUDE_PLUGIN_ROOT}/agents/review-pass-agent.md` with its pass reference (`references/review-pass-1.md` to `-6.md`); skeptical validation of every finding before it is reported |
| docs | `${CLAUDE_PLUGIN_ROOT}/agents/docs-agent.md` | its documentation scope only |

Never weaken a rule because the role is inline. Write the role's result block (blocker report, review findings, card result) into the transcript and continue the skill's flow with it, exactly as if the agent had returned it.

## Reporting

- Print `- **Execution:** inline` (or `delegated`) as the line right after `- **Status:**` in the Result block, in every status including `BLOCKED`.
- Inline execution alone is not a deviation: it never by itself produces `COMPLETE_WITH_DEVIATIONS`, an escalation, or a deviation entry.
- Never list the missing Agent tool or inline execution under Escalations or Deviations.
- Anything else that goes wrong — a role that cannot perform a required action (no Write, no shell to run tests) — is handled and reported exactly as in delegated mode.
