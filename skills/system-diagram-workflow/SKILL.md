---
name: system-diagram-workflow
description: Use when creating or revising editable draw.io architecture pages from repository evidence, including C4 context, container, component, or combined views. For a requested HTML diagram, use Archify directly.
metadata:
  author: Daniel Perez Jensen
  tags:
    - diagrams
    - drawio
    - architecture
    - c4
---

# System diagram workflow

For new architecture or a change to the system boundary, nodes, or relationships, start at step 1. For a label or layout correction on an approved page, start at step 5 with the existing structure. Check the source if a label changes a factual claim.

- **Evidence**: a fact backed by a pinned commit and a `file:line` range, or a fact the user stated.
- **Green**: a page where every check in step 6 passes.

## Steps

1. **Gather evidence.** For each repository, run `git fetch --prune origin` and record `HEAD`, the origin URL, and dirty files. Read the entry points, configuration, deployment files, and call sites behind every element and arrow you plan to draw.
   Done when every planned element and arrow has evidence, and every gap is written down as a question.

2. **Interview.** Load the `grilling` skill. Ask the decision frontier in rounds, with a recommended answer for each question. Look facts up yourself; put decisions to the user.
   Done when the frontier is empty and the user has confirmed the summary.

3. **Archify check.** Load `archify`. Draw the agreed views, with sources and the pinned commit. Run `finalize` for each.
   Done when each requested view passes `finalize` and the user has confirmed its structure.

4. **Sketch.** For each draw.io page, write a text sketch: elements by position, frames, arrows with their labels, legend, and notes.
   Done when the user has approved the sketch for that page.

5. **Build.** Locate the `drawio-skill` package installed with this bundle (on OpenCode, normally `~/.config/opencode/skills/drawio-skill`). Set `drawio_skill` to that directory. Use its `references/xml-authoring.md` for XML and the **Export invariants** section of its `SKILL.md` for the desktop CLI path and export settings. Hand-place the approved sketch on a planned grid, styled per [DRAWIO-STYLE.md](references/DRAWIO-STYLE.md). Use automatic layout only above about 15 nodes. For an existing file, save a backup outside the commit, edit only the pages in scope, and preserve the user's other text and layout.
   Done when the page is green (step 6).

6. **QA to green.** Validate the file and inspect each changed page:
   - `python3 "$drawio_skill/scripts/validate.py" FILE --score`: 0 errors. Score 0, or each remaining crossing is approved by the user and drawn with `jumpStyle=arc`.
   - `uv run scripts/layout_qa.py FILE --page N` (from this skill's directory): 0 errors, or each finding is checked in the PNG and dismissed with a reason.
   - Use the resolved CLI to export the same page: `drawio -x -f png --page-index N --width 2000 -b 10 -o PAGE.png FILE`. Use a separate temporary PNG for each page (N starts at 1). Read it against [VISUAL-QA.md](references/VISUAL-QA.md).

   Fix findings with [LAYOUT-FIXES.md](references/LAYOUT-FIXES.md), then run all three checks again.
   Done when the page is green.

7. **Text.** Use `humanizer` in embedded mode on changed titles, labels, and notes. Preserve system names, protocols, and approved wording. If the text changes, repeat step 6 for the affected pages.
   Done when every page is green after the edits.

8. **Handoff.** Deliver the editable `.drawio` file. Include exports only when requested. For an editable PNG, follow the **Final editable PNG** commands in the package's **Export invariants**, including the repair step. Keep QA images and backups out of the commit. Commit only when requested, on the branch named by the user.
   Done when the user has the requested files, the QA result per changed page, and the backup path if one was made.
