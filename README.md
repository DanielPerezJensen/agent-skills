# agent-skills

This repository has two layers. Install the skills on their own, or use my OpenCode setup with them.

* **Portable skills.** [`skills/`](skills/) contains my [Agent Skills](https://agentskills.io/specification). [`apm.yml`](apm.yml) pins the upstream packages. Keep private and machine-specific dependencies in `~/.apm/apm.yml`.
* **OpenCode workflow.** [`opencode/`](opencode/) contains my agents, instructions and `/orchestrate` command. The [dotfiles installer](https://github.com/DanielPerezJensen/dotfiles) links these files from the installed bundle. Installing skills alone leaves your agent definitions in place.

The Plannotator extras (`plannotator-compound`, `plannotator-setup-goal`,
`plannotator-visual-explainer`) and the Skills CLI's `find-skills` are installed separately.

## Skills

| Skill | Purpose |
| --- | --- |
| [`mutation-review`](skills/mutation-review/SKILL.md) | Run local deterministic mutation testing on changed business logic in a disposable scratch copy. |
| [`review-followup`](skills/review-followup/SKILL.md) | Verify whether findings from a saved PR review were raised and resolved. |
| [`review-pr`](skills/review-pr/SKILL.md) | Review a GitHub pull request for correctness, security, and unnecessary complexity. |
| [`system-diagram-workflow`](skills/system-diagram-workflow/SKILL.md) | Build source-grounded C4 architecture diagrams in draw.io with layout and visual QA. |

## Install with APM

Install [APM](https://github.com/microsoft/apm), then install the collection globally for OpenCode. APM resolves the upstream packages from this bundle's `dependencies.apm` list:

```bash
apm install -g --target opencode DanielPerezJensen/agent-skills#v3.1.0
```

To install a personal skill directly instead of the full bundle:

```bash
apm install -g --target opencode 'DanielPerezJensen/agent-skills/skills/<name>#v3.1.0'
```

If you installed the full OpenCode setup, remove or restore its links before uninstalling the bundle. Otherwise they will point to missing files.

```bash
apm update -g
apm uninstall -g DanielPerezJensen/agent-skills
```

## OpenCode workflow

Run `./install.sh --apply` in the [dotfiles checkout](https://github.com/DanielPerezJensen/dotfiles). It installs a specific release and links the OpenCode files from that same release. Dotfiles supplies the runtime settings, including the Plannotator plugin. Check [model choices](opencode/docs/model-choices.md) for the GitHub Copilot models the agents use.

Start in [Plan](opencode/agent/plan.md) to agree on scope and acceptance checks. In Plannotator, approve with [Orchestrator](opencode/agent/orchestrator.md) selected to start work. Choose **No switch** to stay in Plan and run [`/orchestrate`](opencode/commands/orchestrate.md) later. Orchestrator assigns independent work to [workers](opencode/agent/), checks the combined result and requests review when needed.

Plan reads `blast-radius` from [pstack](https://github.com/cursor/plugins/tree/main/pstack) before it plans a change to a contract, stored data or asynchronous behaviour. It consults `why` for decision history and `architect` for interface design when a question calls for them. Orchestrator reads individual playbooks from `poteto-mode` for non-trivial changes. APM ships the playbooks together. Keep all four pins in `apm.yml` on the same revision. The OpenCode agents retain control of delegation, approval and publishing.

Edit the [personal instructions](opencode/instructions/AGENTS.md) and [OpenCode rules](opencode/AGENTS.md) here. APM can replace the installed files on update. We keep the command in OpenCode's own format because APM 0.40.3 strips `agent: orchestrator` when it converts a prompt to a command.

## Validate skills

The [validation workflow](.github/workflows/validate-skills.yml) runs [NVIDIA SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator) Tier 1 on every bundled and optional skill. To check one skill locally:

```bash
skillevaluator tier1 skills/review-pr --no-llm -o /tmp/skillevaluator/review-pr
```
