# Phase 4: Monitor PRs and evaluate workflow changes

This draft stores the plan only. Start from `main` after [#8](https://github.com/DanielPerezJensen/agent-skills/pull/8). The verification experiments in [#9](https://github.com/DanielPerezJensen/agent-skills/pull/9) are optional evaluation cases.

## PR monitoring

1. Inspect `babysit.md` in the installed `poteto-mode/playbooks/` directory. Reuse `gh-stack` and the existing PR feedback workflow. Add an explicit monitoring request to `opencode/agent/orchestrator.md` with the PR or stack, stop condition and time limit.
2. Track the head commit, required checks, conflicts and unresolved threads for each PR. Recheck affected evidence when a head or base changes. Distinguish a failed check from an unavailable result.
3. Stop when ready, blocked or out of time. Report the affected PR, revision and action needed. Monitoring alone grants no permission to retry CI, push, reply, resolve threads or merge.

## Recurring mistakes

Use only examples the user selects. Review upstream `reflect` and `correct` for useful steps. Show the repeated failure and propose the smallest check that would catch it, such as a type constraint or regression test. Obtain approval before changing shared instructions. Keep private transcripts and project data out of the repository.

## Evaluation and acceptance

- Write anonymised scenarios for a routine edit, a missed consumer, repeated failed fixes and a PR that changes after checks pass. Include a blocked check and a timeout. Verify monitoring leaves GitHub unchanged.
- Use the existing `eval.md` playbook to compare the released baseline and proposed workflow with the same model, inputs and tool access. Hide which version produced each output during scoring. Record correctness, unnecessary worker calls, elapsed time and token use where available.
- Keep the change only if it addresses the repeated failure without losing an acceptance check or bypassing approval. Document trade-offs and how to rerun the comparison in `opencode/docs/`.
- Reuse installed files first. Pin a new upstream skill in `apm.yml` only for a demonstrated gap. Verify any added dependency in an isolated global OpenCode install and run the repository unit suite.
