# Editor Patterns

How to build each element by hand in the Confluence editor. Menu names can differ by editor version. If a name does not match, type `/` and search for a similar word.

## Page skeleton

1. Info panel: summarize the page in one or two sentences.
2. Add a table of contents when the page has more than four headings.
3. The title is the only h1. Start the body with h2, then h3; do not repeat the title. Use plain words and one idea per paragraph.
4. Use tables for comparisons and items with attributes, status lozenges for state, and two columns only for side-by-side content.
5. Expand sections for long detail
6. Final section: open questions or next steps

## Panels

| Goal | Steps |
|---|---|
| Info, note, warning, tip, success, error panel | Type `/`, then the panel name (for example `/info`). Type the text inside the panel. |
| Move existing text into a panel | Cut the text. Insert the panel. Paste inside it. |
| Change panel type | Click the panel. Use the icon in the panel toolbar. |

Use: info for summaries, note for caveats, warning for risk, tip for advice, success for confirmed results, error for failures.

## Status lozenge

1. Type `/status`.
2. Type the label in capitals, for example `IN PROGRESS`.
3. Choose a colour: grey (not started), blue (in progress), yellow (at risk), green (done), red (blocked).

Use one meaning per colour on the whole page.

## Table of contents

1. Place the cursor under the summary panel.
2. Type `/table of contents`.
3. In the macro options, set the heading levels to include (for example 2 to 3).

## Expand section

1. Type `/expand`.
2. Type the title. Type or paste the hidden content inside.

## Tables

1. Type `/table`, or use the table button.
2. Make the first row a header row (table options).
3. Use a status lozenge inside a cell for state columns.
4. Keep cells short. Move long text to an expand section or a paragraph under the table.

## Code

1. Type `/code`.
2. Choose the language. Paste the code.

## Layout: columns

1. Type `/layout`, or use the layout option in the toolbar.
2. Choose two or three columns.
3. Put content in each column.

Do not nest panels or expand sections inside narrow columns if they hold wide tables.

## Links and mentions

- Link to another page: type `[[` or `@` and the page name, or use Ctrl/Cmd+K.
- Mention a person: type `@` and the name.
- Jira issue: paste the issue URL or type the key. Confluence may offer a smart link.

## Images

1. Drag the image into the page, or type `/image`.
2. Add alt text. Set the width if it is too wide.
3. Add a caption as a normal paragraph under the image.

## Headings and text shortcuts

| Type | Result |
|---|---|
| `#` then space | Heading 1 (use `##` for 2, `###` for 3) |
| `-` then space | Bullet list |
| `1.` then space | Numbered list |
| `---` | Divider |
| ``` | Code block |
| `**text**` | Bold |

Use these shortcuts for fast entry. They apply while typing in the editor, not to pasted Markdown.

## Pasting as rich HTML

Pasted Markdown often breaks tables and cell line breaks in Confluence. Paste clean semantic HTML instead; Confluence converts it into native headings, tables, clickable links, lists, and inline code, leaving only macros (panels, status lozenges, TOC, expand, layouts) to add in the editor.

Include short editor steps for each native macro the page needs.

### HTML rules

- Use semantic tags only: `<h2>`, `<h3>`, `<p>`, `<table>`, `<thead>`, `<tbody>`, `<tr>`, `<th>`, `<td>`, `<a href="...">`, `<code>`, `<strong>`, `<ul>`, `<ol>`, `<li>`.
- Omit `<style>` blocks and inline `style=` attributes so foreign styling does not bleed into Confluence.
- Use `<p>` tags inside `<td>` for multi-line table cells instead of `<br>`.
- Wrap URLs in `<a href="...">...</a>` so they paste as clickable links.
- Include `<meta charset="utf-8">` in `<head>`.

### Copy to macOS clipboard as `public.html`

Write the HTML to a temporary file (use the session temp folder, for example `<tmp>/confluence-page.html`), then copy it to the pasteboard as native HTML:

```bash
osascript -l JavaScript -e '
ObjC.import("AppKit");
ObjC.import("Foundation");
const path = "/path/to/confluence-page.html";
const html = $.NSString.stringWithContentsOfFileEncodingError(path, $.NSUTF8StringEncoding, null);
const pb = $.NSPasteboard.generalPasteboard;
pb.clearContents;
pb.setStringForType(html, $.NSPasteboardTypeHTML);
'
```

Verify the pasteboard holds `public.html`. Always give the user the exact browser fallback command in a code block in your final reply:

```bash
open /path/to/confluence-page.html
```

Tell them that if their browser does not accept the clipboard HTML directly, they can run that `open` command, then press **Cmd+A**, **Cmd+C** in the browser tab, and **Cmd+V** in Confluence.
