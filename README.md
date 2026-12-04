# agent-skills

Personal AI agent skills following the [Agent Skills specification](https://agentskills.io/specification).

## Skills

| Skill | Purpose |
| --- | --- |
| [`confluence`](skills/confluence/SKILL.md) | Draft, restructure, style, or prepare Confluence pages for rich HTML copy-paste. |
| [`review-followup`](skills/review-followup/SKILL.md) | Verify whether findings from a saved PR review were raised and resolved. |
| [`review-pr`](skills/review-pr/SKILL.md) | Review a GitHub pull request for correctness, security, and unnecessary complexity. |
| [`system-diagram-workflow`](skills/system-diagram-workflow/SKILL.md) | Build source-grounded C4 architecture diagrams in draw.io with layout and visual QA. |

The following skills come directly from upstream. [The manifest](apm.yml) pins
their versions; use the upstream IDs in commands and agent instructions.

| Former ID | Upstream skill |
| --- | --- |
| `apm-packages` | Microsoft [`apm-usage`](https://github.com/microsoft/apm/tree/v0.39.4/packages/apm-guide/.apm/skills/apm-usage) |
| `doc-upkeep` | GitHub [`docs-sync-audit`](https://github.com/github/awesome-copilot/tree/43a11657/skills/docs-sync-audit) |
| `local-diff-review` | Hunk [`hunk-review`](https://github.com/modem-dev/hunk/tree/v0.25.0/.agents/skills/hunk-review) |
| `pr-title-desc` | Sentry [`pr-writer`](https://github.com/getsentry/skills/tree/a582c51e/skills/pr-writer) |
| `review-check` | GitHub [`pr-address-feedback`](https://github.com/github/awesome-copilot/tree/43a11657/skills/pr-address-feedback) |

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
