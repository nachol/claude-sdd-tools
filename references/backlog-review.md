# Review by risk

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`): below, "this skill" means that skill, and "Step" names a step of its [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable). The loop reads this file at tick-start step 3, right after the [project config](../skills/agentic-backlog/SKILL.md#project-config), when `review` is set. The values of `review` are those of that config, already read from the up-to-date default branch: do not read them again from the working tree or from an item branch.

## Validation

`by_risk` takes the literal `true` or `false`. Any other value gets the report line `config: invalid review.by_risk (<value>); using false`, and no option is passed. A `review` that is not a mapping gets the same line, with that value. When `by_risk` is unset or `false`, the invocations of the delivery skills do not change.

The sub-keys `max_lines` and `critical_paths` are not validated by the loop: the level script of `review-agent` validates them, and an invalid value makes the review full.

## Passing the option

With `by_risk: true`, every invocation of `agentic-implement` and of `agentic-odd-deliver` gets the option `--review-by-risk '<json>'`. That includes a resumed stage, a re-run stage and the stages in the brief of a parallel worker.

`<json>` is one line: a JSON object with every other key of `review`, unknown keys included, so that the script can reject them; `{}` when there is none. The values are copied as they are. A `'` inside a value is written `\u0027`, so that it does not end the quoted argument.
