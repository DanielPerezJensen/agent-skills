# OpenCode workflow

- Keep `~/.config/opencode/commands/` thin. Put reusable workflow instructions in skills.
- Move the session with `tools.opencode.session.move` before editing a new worktree.
- When the user asks for a saved plan, write a Markdown file in the `.opencode/plan/` directory named by Plan mode and report its path.
- For repo-local, gitignored instructions that extend a repo's `AGENTS.md`, create `<repo-root>/AGENTS.local.md` and exclude it in `.git/info/exclude` (`~/.config/opencode/opencode.json` loads `AGENTS.local.md` globally and skips it when absent). If the repo also uses `.worktrees/*`, add `<repo-root>/opencode.jsonc` (also excluded in `.git/info/exclude`) referencing the absolute path to `<repo-root>/AGENTS.local.md` so worktrees inherit it too.
