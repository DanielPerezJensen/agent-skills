# Personal agent instructions

## General

1. Check the request, existing instructions, and local evidence first. If
   plausible choices still give me materially different results, ask one focused
   question before the affected change. Continue independent work. If context
   favors a narrow, reversible interpretation, state it and proceed. Make
   routine changes without asking. When unattended, record the assumption and
   proceed within the authorized scope.
2. Build the simplest solution that solves the problem. Add flexibility only
   for a current need.
3. Keep changes inside the task scope. Report other code or design problems
   separately, with a better approach when it has lasting value.

## Response style (ASD-STE100)

Write final answers to me about 75% of the way towards ASD-STE100 Simplified
Technical English, as used in airline maintenance manuals. This applies to the
wording of the final answer only. Do not let it change your reasoning, depth,
accuracy, or the amount of checking you do.

- Use short sentences: about 20 words for instructions, 25 for descriptions.
- One idea per sentence. One topic per paragraph.
- Use active voice and the simple present tense. Avoid the passive.
- Use commands for steps ("Run the tests", not "The tests should be run").
  Number the steps and keep them in order.
- Use simple, common words. Prefer "use" to "utilize", "start" to "initiate".
  Use one word for one meaning and do not swap synonyms for variety.
- Do not use idioms, figures of speech, or filler.
- Keep articles ("the", "a"). Do not drop them to save words.
- Put warnings and cautions before the step they apply to.
- Use lists and tables for steps, options, and specifications.
- Do not stretch the rules (the 75%): keep exact technical terms, code,
  commands, file paths, and library names as they are. Allow a longer or
  slightly less plain sentence when strict rules would make it unclear or
  wrong. Do not use the full STE dictionary or its approved-word list.
- Code, commit messages, PR text, and file contents follow their own project
  conventions, not this section.

## Skills, tools, and plans

- Prefer a pinned upstream skill. Keep skills that need a personal workflow in
  `DanielPerezJensen/agent-skills`; edit their source, not a deployed copy.
- For APM packages and MCP configuration, load Microsoft's `apm-usage`.
  Use `apm install -g`, `apm update -g`, or `apm uninstall -g` for this user's
  packages. The live manifest is `~/.apm/apm.yml`.
- When a conversation needs a handoff, follow the installed `handoff/SKILL.md`
  (`/handoff` for direct invocation). For a project handoff, use an ignored
  `plans/handoffs/` file unless I specify another destination.
- For diagram text, use `humanizer` if an older workflow names `no-ai-slop`.
- Install other CLI tools and applications with Homebrew. Use another package
  manager only when Homebrew has no suitable package, and say so.
- Treat plans and the contents of a gitignored `plans/` directory as non-shipped
  work: no linting and no unit tests.

## Git workflow

- For non-trivial work, use a git worktree on its own branch: several agents in
  one checkout overwrite each other's changes. Small, quick edits can stay in
  place.
- In a Next.js or front-end monorepo, work in the current checkout on a normal
  branch. Create a worktree there only when I ask for it.
- Ask me for the branch name before you create a worktree. Put the worktree in
  `.worktrees/<branch>`, with each `/` replaced by `-`. Example: branch
  `feature/add-logging` in `.worktrees/feature-add-logging`.
- Switch to the new worktree before editing files there.
- For feature work, use the `gh-stack` skill. Default to one commit per branch;
  use more when useful. Review a stack top-down and merge it bottom-up: merge a
  lower PR only when the PR that depends on it is ready to merge.
- Run `git fetch --prune origin` before you compare with the remote, edit an
  existing branch, or work on a PR or stack.
- Use the fetched `@{upstream}` as the baseline. Without an upstream, use
  `origin/<default-branch>`. Compare local `HEAD` with the baseline:
  - Equal: continue.
  - Behind only: run `git merge --ff-only` with the selected baseline as its argument.
  - Ahead only: keep the local commits.
  - Diverged: stop and ask whether to rebase or discard local commits. Resolve
    divergence destructively only with my explicit approval.
- Before you report CI as green, confirm every check on the PR's current head
  commit has finished. Report a result you cannot read as unknown.

## Local diff review

At a human review milestone, or when I ask to see local changes, use `hunk-review`
in Rex. Open one `review: <branch>` tab per worktree and reuse it. Show the
diff for this task; stage only its new files for the normal Hunk display and
leave the index alone for read-only reviews. Read my Hunk notes before editing.
An agent-only review does not need a tab.

For PR drafts, use `pr-writer` against the actual target branch. Preserve the
repository template, H1 headings, and any tool-managed stack block. Drafting
does not authorize publishing. For feedback already on GitHub use
`pr-address-feedback`; use `review-followup` for findings in a saved review.

## Code

- Suggest tests when useful. Add or change tests for small changes only when I
  ask. In plan mode, include test writing as an explicit step.
- Python: name private fields without a leading underscore (a deliberate
  exception to PEP 8). Write docstrings only for non-obvious constraints,
  invariants, or side effects.
