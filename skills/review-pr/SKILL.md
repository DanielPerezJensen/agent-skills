---
name: review-pr
description: Use when asked to review a GitHub pull request for correctness, security, or unnecessary complexity, including /review-pr.
metadata:
  author: Daniel Perez Jensen
  tags:
    - github
    - code-review
    - pull-request
---

# Review a PR

1. **Gather.** Follow the [GitHub review context](references/github-context.md)
   to resolve the PR and collect evidence. If the PR is closed or merged, stop and ask whether to
   continue. Review a draft PR when the user asked for it, and say it is a draft.
2. **Review through two lenses.**
   - **Correctness/security:** behaviour, failure handling, authorization,
     affected callers, meaningful regression coverage, and the repository's
     requirements.
   - **Simplification:** dead code, speculative flexibility, redundant
     dependencies, and abstractions whose complexity has no demonstrated purpose.

   Apply the [contract and standards checks](references/github-context.md#contract-and-standards) across both lenses.
3. **Try to disprove each candidate finding** before it enters the report. Open the
   cited code at the pinned SHA. Check the callers, guards and tests that reach it,
   and check the [skip list](references/report-format.md#skip-list). Drop the finding if they rule it
   out. Merge duplicates of the same underlying issue.
4. **Match existing comments** by substantive concern, not merely by file. If a
   comment search is incomplete, say so. Do not write "not raised".
5. **Write the report** using the [report format](references/report-format.md) for classification, uncertainty, and evidence. Save it as below.

## Saving

Save the report at the shared [report location](references/github-context.md#report-location).
If a report exists at that path:

1. Copy it to `pr-<n>.<UTC time as yyyymmddThhmmssZ>.md` in the same folder.
2. Keep the ID of each finding that matches a prior finding.
3. Give new findings IDs after the prior maximum.

Only the local report is written. Source edits, GitHub comments and publication
need a separate request. Use `pr-address-feedback` to assess received feedback.
`review-followup` checks this saved report later.
