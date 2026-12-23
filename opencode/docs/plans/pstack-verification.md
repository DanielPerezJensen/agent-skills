# Phase 3: Verify disputed designs and review findings

This draft stores the plan only. Start from the merged investigation and execution workflow in [#8](https://github.com/DanielPerezJensen/agent-skills/pull/8). Update this branch from `main` before implementation.

## When to use each method

- Use `interrogate` on request or when ordinary checks and review leave a specific, consequential risk. For example, can a retry after a timeout process an event twice?
- Use `arena` when a small experiment can resolve a material trade-off between credible alternatives. Agree on the comparison criteria first. If the result would change the approved design, return it for a decision.
- Keep routine changes on the existing path. Plan stays read-only. Reviewer identifies risks and never runs commands.

## Implementation

1. Check the pinned upstream `interrogate` and `arena` files and their references, including `in-your-own-words`. Add only required dependencies to `apm.yml`. Verify their files in an isolated global APM install for OpenCode. Do not copy skills or import Cursor's model settings.
2. Update `opencode/agent/orchestrator.md` to give each worker an isolated experiment, the same revision and clear acceptance checks. Respect existing delegation and worktree permissions. Use separate failure hypotheses for review and identical inputs for competing designs.
3. Have Orchestrator rerun each proposed reproduction against the integrated change. Report expected and actual behaviour, command and revision. Combine duplicate causes. Label unverified concerns separately. Return confirmed defects to their owner and recheck the fix.
4. For competing designs, compare correctness first, then measured cost and complexity. Keep prototypes outside the delivery diff. Document the triggers and limitations in `README.md`.

## Acceptance checks

Write repeatable scenarios for a duplicate delivery, a false alarm, two designs with different outcomes and a mechanical edit. Confirm the first reproduces before the fix and passes after it. The false alarm must not become a confirmed finding. The comparison must use the same workload. The mechanical edit must start no extra workers.

Check that unavailable tools produce an explicit evidence gap. Verify that review alone cannot publish, change the approved scope or edit the user's checkout. Run the repository unit suite and inspect the final diff.
