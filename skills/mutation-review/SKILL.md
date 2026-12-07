---
name: mutation-review
description: Use when verifying test strength on changed business logic after unit tests pass, or when asked for mutation testing or /mutation-review.
metadata:
  author: Daniel Perez Jensen
  tags:
    - testing
    - mutation-testing
    - code-review
---

# Mutation Review

Run deterministic mutation testing in a disposable scratch copy so the primary
checkout stays clean.

Read [Runners reference](references/runners.md) when you need per-runner flags,
one-time Stryker setup, or troubleshooting.

When invoked with `all` or `--all`, read [All-mode orchestration](references/all-mode.md)
before selecting targets.

## Scripts

Invoke every bundled script through its interpreter (`bash` or `python3`), never
by bare path. Target and test arguments accept a single item or a comma-separated
list for one subdomain.

| Script | Stack | Use |
| --- | --- | --- |
| [run_python.sh](scripts/run_python.sh) | Python (`uv` + `pytest`) | `bash scripts/run_python.sh <repo> <target.py[,...]> <test.py[,...]> --timeout 300` |
| [run_ts_jest.sh](scripts/run_ts_jest.sh) | TypeScript (`pnpm` + Jest) | `bash scripts/run_ts_jest.sh <repo> <app-dir> <target.ts[,...]> <test.spec.ts[,...]> --timeout 300` |
| [run_kotlin_maven.sh](scripts/run_kotlin_maven.sh) | Kotlin (`mvn` + JUnit) | `bash scripts/run_kotlin_maven.sh <repo> <TargetClass[,...]> <TargetTest[,...]> --timeout 300` |
| [scratch_snapshot.py](scripts/scratch_snapshot.py) | Shared | `python3 -B scripts/scratch_snapshot.py run <repo> -- <cmd...>` |

## Instructions

1. **Select one unit.**
   - Use explicit paths when supplied; otherwise read `git diff --name-only <base>...HEAD` plus working-tree changes.
   - Pick **one** changed business-logic file with fast, isolated unit tests.
   - Skip mechanical, generated, config, controller, DTO, docs, and infra-only files.
   - Done when target file, matching unit test(s), and stack runner are identified.

2. **Gate stack support before running.**
   - Match one of the three qualified runners above. For Kotlin top-level functions, use the generated `*Kt` class name.
   - If the repository uses an unqualified stack (for example, Vitest/Bun repositories whose root config includes cluster or e2e tests), stop immediately and report `unsupported` with the reason.

3. **Run in scratch within budget.**
   - Run the matching runner with **1 worker** and a **300s (5-minute) total budget**.
   - Each runner snapshots uncommitted edits and deletions into scratch, runs baseline tests first, and deletes scratch on exit, timeout, or signal.
   - If the baseline fails, stop and report the baseline failure.
   - If the 300s budget expires, stop and report partial or timed-out status.

4. **Return the evidence report.**
   Format the response in this exact order:
   1. **Scope:** target file, test file(s), baseline status, elapsed time.
   2. **Counts:** `killed`, `survived`, `uncovered` (`noCoverage`), `ignored` / `synthetic_noise`, `inconclusive`.
   3. **Gaps:** surviving and uncovered mutants with `file:line`, mutator, and diff or description.
   4. **Proposal:** concrete test assertions to add, ending with an explicit request for user approval.

5. **Wait for approval.**
   - Stop after presenting the report.
   - Apply test edits only after explicit user approval, then re-run the same runner once to confirm the targeted mutants die.

## Discipline guardrails

| Excuse | Reality |
| --- | --- |
| "I'll edit `pom.xml` or a runner config in place and revert before the PR" | All runs execute inside `scratch_snapshot.py`. Never edit team build files or run mutation tools in the primary checkout. |
| "I'll run an ad hoc mutation command on an unlisted repo" | Unqualified configs can hit live cluster or e2e setups. Report `unsupported` and stop. |
| "I'll run all changed repos at once to save time" | Bound each run to one cohesive unit and 300s. |
| "We're short on time, so I'll patch the tests now" | Report evidence first and wait for explicit approval before editing or deleting tests. |

## Optional hybrid mutant (named behavioral risk only)

When deterministic operators miss one specific requirement (such as retrying
the wrong exception type), replay **one** concrete source patch inside scratch
via `python3 -B scripts/scratch_snapshot.py run <repo> -- <cmd...>` and report
the observed test exit status. Skip when the baseline or runtime is broken.

## Examples

```bash
# Run from the skill's base directory against a TypeScript/Jest monorepo app
bash scripts/run_ts_jest.sh \
  /path/to/monorepo \
  apps/web \
  src/features/billing/domain/discount.ts \
  src/features/billing/domain/discount.spec.ts \
  --timeout 300
```
