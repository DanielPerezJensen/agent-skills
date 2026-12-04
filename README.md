# agent-skills

My portable skill collection: personal [Agent Skills](https://agentskills.io/specification) in `skills/` and pinned upstream packages in [`apm.yml`](apm.yml). Machine-specific and private packages belong in the machine's `~/.apm/apm.yml`.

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
apm install -g --target opencode DanielPerezJensen/agent-skills#v1.0.0
```

To install a personal skill directly instead of the full bundle:

```bash
apm install -g --target opencode 'DanielPerezJensen/agent-skills/skills/<name>#v1.0.0'
```

The [offline Confluence formatter](optional/confluence/SKILL.md) is optional.
It prepares rich HTML for manual paste; it does not connect to a Confluence site.
To add it separately:

```bash
apm install -g --target opencode DanielPerezJensen/agent-skills/optional/confluence#v1.0.0
```

Update or remove later:

```bash
apm update -g
apm uninstall -g DanielPerezJensen/agent-skills
```

## Validate skills

The [validation workflow](.github/workflows/validate-skills.yml) runs [NVIDIA SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator) Tier 1 on every bundled and optional skill. To check one skill locally:

```bash
skillevaluator tier1 skills/review-pr --no-llm -o /tmp/skillevaluator/review-pr
```
