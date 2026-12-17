# Agent model choices

## Current setup — 2026-12-17

All model IDs use `github-copilot`. [Dotfiles](https://github.com/DanielPerezJensen/dotfiles/blob/main/opencode/opencode.json)
sets Build, General, Explore and the title model. The other choices live in
[the agent definitions](../agent/).

| Agent | Model | Variant | When to use it |
|---|---|---|---|
| build | gpt-6.3-astra | medium | Trial for ordinary tickets, from investigation through verification. |
| plan | gemini-4-neon | high | Agree scope and acceptance checks. Use explore or oracle when needed. |
| orchestrator | gemini-4-neon | high | Execute an approved plan. Delegate when separate context helps or parallel work saves time. Own integration, verification, escalation, and the decision to request review. |
| explore | gemini-4-hydrogen | medium | Locate evidence for a bounded question without editing. |
| small | claude-haiku-5.5 | medium | Make a mechanical change with an objective check. |
| medium | gemini-4-neon | medium | Own a delegated outcome that needs investigation or coordinated edits. |
| hard | gpt-6.3-astra | high | Implement a difficult change or investigate an ambiguous failure. |
| oracle | gpt-6.3-astra | xhigh | Advise the parent on a specific unresolved decision. Plan and orchestrator can consult it directly; workers report blockers to their parent. |
| reviewer | gpt-6.2-sol | high | Independently review a supplied diff before Hunk when requested, for complex or unattended changes, or when checks leave a correctness question. Report findings; the implementation owner fixes them. |
| general | gpt-6.2-sol | medium | Built-in general-purpose subagent. |
| explain | gemini-4-hydrogen | medium | Explain concepts without edits or shell commands. |
| title | claude-haiku-5.5 | default | Generate session titles (configured with `small_model`). |

### December decisions

- [Artificial Analysis](https://artificialanalysis.ai/models/comparisons/gpt-6-3-astra-vs-gemini-4-neon)
  measured 44.8% for Astra medium and 36.9% for Neon medium on FrontierCode-AA
  2.0. At high effort, the scores were closer (45.0% and 43.3%), but Astra
  finished the benchmark suite's average task faster (3.9 vs 11.5 minutes).
  That supports a Build trial and the switch to Astra high for Hard.
- [GitHub charges the same token rates](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing)
  for Astra 6.2 and 6.3. Reserve `xhigh` for Oracle's unresolved questions;
  extra reasoning can still consume more credits.
- [OpenAI recommends Sol medium](https://developers.openai.com/api/docs/guides/model-selection)
  for everyday workflows. Use it for General. Keep the Medium worker on Neon.
- Moving from low to medium improved FrontierCode-AA 2.0 scores for both
  [Hydrogen](https://artificialanalysis.ai/models/comparisons/gemini-4-neon-vs-gemini-4-hydrogen)
  and [Haiku](https://artificialanalysis.ai/models/comparisons/claude-haiku-5-5-vs-gpt-6-luna).
  Check whether Explore misses fewer references and Small needs fewer retries.
  The benchmark measures coding, so it gives only indirect evidence for search.

### One-week Build trial

Keep the global `model` on Neon during the trial. [OpenCode stores the session
model separately](https://opencode.ai/docs/agents/#model), so check the selected
model and effort before each run. Replay 15–20 representative tickets from the
same starting revisions with Astra medium and Neon medium. Keep Reviewer on
Sol high and use the same acceptance checks for each pair.

Compare first-pass correctness and human corrections first, then elapsed time
and Copilot credits per accepted change. If Astra improves quality at acceptable
cost, promote it to the global default. Otherwise restore Build to Neon medium
in dotfiles. Benchmark costs alone cannot predict the local credit bill.

## November 20 migration snapshot

The original machine kept a local backup in `backups-pre-gemini4/`. The
installer does not create that backup. The tables and notes below describe
the November rollout, not the current routing rules.

### Before and after

| Agent | Before | After | Variant |
|---|---|---|---|
| plan | opus-5.5 | gemini-4-neon | high |
| orchestrator | opus-5.5 | gemini-4-neon | high |
| oracle (new) | none | gemini-4-carbon | high |
| hard | opus-5.5 | gemini-4-neon | high |
| medium | sonnet-5.5 | gemini-4-neon | high → medium |
| build, general | sonnet-5.5 | gemini-4-neon | high → medium |
| default `model` | sonnet-5.5 | gemini-4-neon | n/a |
| explain | sonnet-5.5 | gemini-4-hydrogen | high → medium |
| explore | sonnet-5.5 | gemini-4-hydrogen | high → low |
| small | gpt-6-luna | claude-haiku-5.5 | high → low |
| small_model | haiku-4.5 | claude-haiku-5.5 | n/a |

Also changed: `experimental.subagent_depth` 1 → 2, so medium and hard can call oracle.

### Reasoning at the time

- Prices per 1M tokens (in/out): neon $3/$15, carbon and argon $2/$10,
  hydrogen $1.5/$7.5, haiku-5.5 and luna $0.1/$0.5, haiku-4.5 $1/$5.
- The Gemini 4 names show no tier. We ranked them by price and release date
  only. We did not measure quality. This is the biggest assumption.
- Neon was selected for plan, orchestrator and hard. Carbon powered the oracle.
- Carbon matches Sonnet's price. Argon has the same price but is older.
- Hydrogen is cheaper than carbon, newer, and has `xhigh`. We bet it is a
  good mid/low tier, so it takes explain and explore. (Update: build, general and medium later moved to neon at medium.)
- Small stays off Gemini: the cheapest Gemini 4 costs 15 times more than
  haiku-5.5. Haiku-5.5 and luna cost the same. Haiku-5.5 is newer and is a
  Claude model, like the model the prompts were written for.
- `small_model` on haiku-4.5 cost 10 times more than haiku-5.5.
- Variants: lower effort where the job is routing, searching or well-defined.
  Keep `high` where errors are expensive (plan, hard, build).

### Pricing note at the time

Carbon is used only by the oracle. Only carbon doubles in price after 2026-11-30
($4/$20). Neon and hydrogen keep their prices. Only the oracle is affected. Re-check
its cost after that date; consider moving it back to neon.

### Original oracle

Read-only, no delegation, carbon at high (carbon has no xhigh). Callers: plan, orchestrator, hard,
medium. Small cannot call it; small escalates. Limit: two consults per task.
The prompts forbid using it for missing requirements.

### Original rollback criteria

| Signal | Action |
|---|---|
| Plans miss requirements or trade-offs, or orchestrator mis-routes tasks | Raise orchestrator to high. If still poor, return plan/orchestrator to opus-5.5. |
| Hard workers fail where Opus succeeded | Raise hard to xhigh, or return hard to opus-5.5. |
| Medium, build or general give shallow results, skip checks, or loop | Raise the variant to high, or move to carbon. |
| Explain or explore is wrong or misses files | Move to carbon, or raise explore to medium. |
| Small fails tasks it should handle | Raise to medium variant, or try luna or hydrogen. |
| Workers call oracle too often, or oracle cost is high | Lower the consult limit in the prompts, or remove oracle from medium. |
| Worker-to-oracle calls fail, or agents call each other in loops | Set `subagent_depth` back to 1. Orchestrator then relays: the worker returns a question, the orchestrator consults oracle and resumes the worker. |
| A Gemini 4 model is removed from Copilot or its price changes | Re-check `models` and update this table. |
| Cost rises with no quality gain | Lower variants first, then move agents to cheaper tiers. |

### Original evaluation plan

Run 3 or 4 real tasks (one plan, one multi-file change, one hard bug, one small
edit) on the old and the new setup. Compare correctness, retries, time and
cost. Change one agent at a time.
