# OpenCode workflow

- Keep `~/.config/opencode/commands/` thin. Put reusable workflow instructions in skills.
- Move the session with `tools.opencode.session.move` before editing a new worktree.
- When the user asks for a saved plan, write a Markdown file in the `.opencode/plan/` directory named by Plan mode and report its path.
