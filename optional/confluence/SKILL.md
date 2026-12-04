---
name: confluence
description: Use when drafting, restructuring, styling, or preparing Confluence pages for rich HTML copy-paste with native elements (panels, lozenges, TOC).
metadata:
  author: Daniel Perez Jensen
  tags:
    - confluence
    - documentation
    - formatting
---

# Confluence Skill

This skill does not connect to Confluence. It has no scripts, no API calls, and no credentials. The user copies content in and applies the changes by hand in the Confluence editor.

## Rules

1. Never read, ask for, or handle credentials or API tokens.
2. Never call the Confluence or Atlassian API, MCP tools, or CLIs for this skill.
3. Work only from content the user provides: pasted text, a Markdown file, an HTML export, or storage XML.
4. Do not invent content. Keep the meaning of the page. Change structure and styling, not facts. Mark any gap as a question to the user.
5. Do not output raw Markdown as the final page. Output an edit plan that uses native Confluence elements, or paste-ready rich HTML plus editor steps for native macros.

## Workflow

1. Ask the user for the page content, if not given. Ask for the goal: new page, restructure, restyle, or HTML copy-paste.
2. Use the [page skeleton and editor patterns](references/editor_patterns.md#page-skeleton) to choose the structure and native elements.
3. For paste-ready HTML, follow [Pasting as rich HTML](references/editor_patterns.md#pasting-as-rich-html) for the file, clipboard, browser fallback, and native macros. Ask before overwriting the clipboard unless the user explicitly requested a copy.
4. Otherwise, return the edit plan and final text below. Offer to copy the base page as rich HTML.

## Output format

Return two parts.

**1. Edit plan.** A numbered list in page order. Each step has:

- Where: the heading or text the step applies to.
- Action: what to add, change, or move.
- How: the editor steps (for example, type `/info`, choose "Info panel", paste the text).
- Text: the exact final wording, in a code block the user can copy.

**2. Final text.** The full page text in reading order, with markers such as `[INFO PANEL: Summary]` and `[STATUS: DONE (green)]` where an element goes. The user can read it as a check against the plan.

Keep steps short. Group steps that need the same element. Put the highest-impact changes first.

## If the user pastes storage XML or HTML

Read it to find the current structure and macros. Keep macros the user did not ask to change. Describe changes as editor steps, not as XML. Give XML only if the user asks for it.
