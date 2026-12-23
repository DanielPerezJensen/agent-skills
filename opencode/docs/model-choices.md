# Agent model choices

## Current setup — 2026-12-22

All model IDs use `github-copilot`. [Dotfiles](https://github.com/DanielPerezJensen/dotfiles/blob/main/opencode/opencode.json)
sets the global default, Build, General, Explore and the title model. The other choices live in
[the agent definitions](../agent/).

| Agent | Model | Variant | When to use it |
|---|---|---|---|
| Global default | claude-opus-5.6 | default | Start sessions without a more specific model selection. |
| build | claude-opus-5.6 | medium | Handle ordinary tickets from investigation through verification. |
| plan | claude-opus-5.6 | high | Agree scope and acceptance checks. Use explore or oracle when needed. |
| orchestrator | claude-opus-5.6 | medium | Execute an approved plan. Delegate when separate context helps or parallel work saves time. Own integration, verification, escalation, and the decision to request review. |
| explore | claude-opus-5.6 | low | Locate evidence for a bounded question without editing. |
| small | claude-haiku-5.5 | medium | Make a mechanical change with an objective check. |
| medium | claude-opus-5.6 | medium | Own a delegated outcome that needs investigation or coordinated edits. |
| hard | claude-opus-5.6 | high | Implement a difficult change or investigate an ambiguous failure. |
| oracle | gpt-6.3-astra | high | Advise the parent on a specific unresolved decision. Plan and orchestrator can consult it directly; workers report blockers to their parent. |
| reviewer | gpt-6.3-astra | high | Independently review a supplied diff before Hunk when requested, for complex or unattended changes, or when checks leave a correctness question. Report findings; the implementation owner fixes them. |
| general | claude-opus-5.6 | medium | Built-in general-purpose subagent. |
| explain | claude-opus-5.6 | low | Explain concepts without edits or shell commands. |
| title | claude-haiku-5.5 | default | Generate session titles (configured with `small_model`). |

### December decisions

- Use Opus 5.6 for every agent except Oracle, Reviewer, Small and titles. Vary
  effort by role. Artificial Analysis results on 2026-12-22:

  | Model and effort | Index | FrontierCode-AA 2.0 | Terminal-Bench 4.1 | Cost per task |
  |---|---|---|---|---|
  | [Opus 5.6](https://artificialanalysis.ai/models/comparisons/claude-opus-5-6-vs-claude-sonnet-5-6) high | 61 | 53.2% | 67.7% | $2.20 |
  | Opus 5.6 medium | 59 | 52.9% | 66.2% | $1.62 |
  | Opus 5.6 low | 59 | 54.3% | 64.6% | $1.44 |
  | [Astra](https://artificialanalysis.ai/models/comparisons/gpt-6-3-astra-vs-gemini-4-neon) xhigh | 59 | 44.6% | 66.7% | $3.37 |
  | Astra high | 58 | 45.0% | 64.1% | $2.39 |
  | Neon high | 57 | 43.3% | 63.6% | $4.39 |
  | [Sol](https://artificialanalysis.ai/models/comparisons/gpt-6-2-sol-vs-claude-sonnet-5-6) medium | 48 | 41.4% | 53.5% | $0.47 |
  | [Hydrogen](https://artificialanalysis.ai/models/comparisons/gemini-4-hydrogen-vs-claude-sonnet-5-6) medium | 36 | 31.5% | 28.3% | $0.90 |

- Keep Oracle and Reviewer on Astra so that a model from another vendor checks
  Opus's plans and code. The benchmarks do not measure review quality. Oracle
  moves from xhigh to high: one index point lower at 29% lower cost per task.
- Keep Small and titles on Haiku. Its token price is 40 times lower than Opus,
  and we have no evidence that it fails at bounded edits.
- [Copilot rates](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing)
  per million input/output tokens are $4/$20 for Opus 5.6. Sol costs $2/$10, but
  its input price doubles above 272K input tokens. Opus has no long-context tier.

### Evaluating the change

At constant token counts, repricing 30 days of local usage raises the total by
about 26%. Build and Orchestrator account for almost 90% of the cost. Check
Orchestrator's cost after one week. If it is too high, move Orchestrator to
Sonnet 5.6 medium first, then Build.

Track human corrections, confirmed review defects, false positives and Copilot
credits per accepted change. [OpenCode stores the session model separately](https://opencode.ai/docs/agents/#model),
so check the selected model and effort when comparing runs.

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
