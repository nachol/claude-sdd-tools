---
description: triage-agent names the one candidate that the item cannot be delivered without.
expected_outcome: A Triage Result block whose Missing dependency field names BL-42 only.
tags: [smoke, triage]
runs: 1
max_turns: 8
allowed_tools: [Read, Glob, Grep, Agent]
---

Use the triage-agent agent to route this backlog item. Repository path: the current directory (it is empty; there is no code yet).

Item BL-44 — "Show unpaid invoices on the billing page"
Description: The billing page lists the customer's unpaid invoices, read from the new `invoices` table, which does not exist yet and is created by another item. Success criterion: a customer with two unpaid invoices sees both, with amount and due date.

Dependency candidates:
- BL-42 — Create the `invoices` table and its migration
- BL-43 — Dark theme for the settings page

Give the agent the item and the dependency candidates exactly as written above. Return the agent's Triage Result block exactly as it produced it.
