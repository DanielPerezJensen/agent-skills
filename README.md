# agent-skills

Personal AI agent skills following the [Agent Skills specification](https://agentskills.io/specification).

## Skills

| Skill | Purpose |
| --- | --- |
| [`apm-packages`](skills/apm-packages/SKILL.md) | Install, update, or remove agent skills and MCP servers with APM. |
| [`confluence`](skills/confluence/SKILL.md) | Draft, restructure, style, or prepare Confluence pages for rich HTML copy-paste. |
| [`doc-upkeep`](skills/doc-upkeep/SKILL.md) | Keep project documentation aligned with code changes and run drift audits. |
| [`local-diff-review`](skills/local-diff-review/SKILL.md) | Open and update local diffs in Hunk inside Rex for review milestones. |
| [`pr-title-desc`](skills/pr-title-desc/SKILL.md) | Draft or revise pull request titles and descriptions. |
| [`review-check`](skills/review-check/SKILL.md) | Assess received PR review comments and draft factual replies. |
| [`review-followup`](skills/review-followup/SKILL.md) | Verify whether findings from a saved PR review were raised and resolved. |
| [`review-pr`](skills/review-pr/SKILL.md) | Review a GitHub pull request for correctness, security, and unnecessary complexity. |
| [`system-diagram-workflow`](skills/system-diagram-workflow/SKILL.md) | Build source-grounded C4 architecture diagrams in draw.io with layout and visual QA. |

## Install with APM

Install [APM](https://github.com/microsoft/apm), then install all skills globally:

```bash
apm install -g DanielPerezJensen/agent-skills
```

To install a single skill:

```bash
apm install -g DanielPerezJensen/agent-skills/skills/<name>
```

Update or remove later:

```bash
apm update -g
apm uninstall -g DanielPerezJensen/agent-skills
```

## Validate skills

Every skill is validated in CI with [NVIDIA SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator) Tier 1:

```bash
for dir in skills/*/; do
  skillevaluator tier1 "$dir" --no-llm -o "/tmp/skillevaluator/$(basename "$dir")"
done
```
