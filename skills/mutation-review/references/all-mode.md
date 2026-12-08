# All-Mode Subdomain Orchestration

Use this branch only when explicitly invoked with `all` or `--all` (optional
scope path, for example `/mutation-review all` or `/mutation-review --all src/api`).
Never use all-mode by default during `/orchestrate` post-plan review.

## Steps

1. **Gate stack support first.**
   - Match one qualified runner (`run_python.sh`, `run_ts_jest.sh`, or `run_kotlin_maven.sh`).
   - Stop immediately and report `unsupported` for unqualified stacks (such as Vitest/Bun repos with cluster e2e tests).

2. **Discover and partition subdomains.**
   - Inventory business-logic source files (in the optional scope path, or the whole repo/app) that have matching fast, isolated unit tests.
   - Skip tests, migrations, generated code, controllers, DTOs, configs, docs, infra-only files, and `@WebMvcTest` / DB / e2e suites.
   - Group remaining files by subdomain directory (for example, `src/api/utils`, `src/features/scan/domain`, `application/service`).
   - Split any subdomain larger than **5 files** or **1,000 source lines** into smaller chunks so every chunk fits comfortably inside a **300s** scratch run.
   - Record each chunk's comma-separated `<targets>` and `<tests>` lists.

3. **Confirm large audits.**
   - If discovery yields **more than 4 subdomains/chunks**, print the subdomain table (name, file count, matched test count, estimated runner) and ask the user to confirm or narrow scope before dispatching any subagents.
   - If 4 or fewer chunks exist, proceed directly.

4. **Dispatch bounded fresh-context subagents.**
   - Spawn one subagent per subdomain chunk. Give each subagent:
     - The repository path, subdomain name, comma-separated target list, and comma-separated test list.
     - The exact single runner invocation (`bash scripts/run_*.sh ... --timeout 300`) so all files in the subdomain share one scratch copy.
     - Instruction to return only the 4-part evidence summary (`Scope`, `Counts`, `Gaps`, `Proposal`) and **never** edit files in the source repository.
   - **Concurrency caps (mandatory):**
     - **Python / TypeScript:** at most **2 subagents concurrently** in bounded batches. Wait for each batch to finish before launching the next.
     - **Kotlin / Maven:** **1 subagent at a time** (sequential batches) to prevent Kotlin daemon and PITest minion CPU contention.

5. **Aggregate and stop.**
   Return one consolidated report in this exact order:
   1. **Subdomain Summary Table:** subdomain, files, baseline, `killed`, `survived`, `uncovered`, `ignored`/`synthetic_noise`, `inconclusive`, elapsed time.
   2. **Top Gaps:** surviving and uncovered mutants across subdomains with `file:line`, mutator, and diff or description (group by subdomain).
   3. **Skipped / Unsupported:** subdomains skipped for missing fast unit tests, timeout, or unsupported runtime.
   4. **Proposal:** prioritized concrete test assertions to add, ending with an explicit request for user approval.

   Stop after presenting the report. Apply test edits only after explicit user approval, then re-run only the affected subdomain runner(s) once to verify the mutants die.

## Discipline guardrails

| Excuse | Reality |
| --- | --- |
| "I'll launch all 8 subdomains in parallel to finish faster" | Unbounded concurrency starves CPU and causes PITest `MINION_DIED` or Jest timeouts. Respect the caps: max 2 for Python/TS, 1 for Kotlin/Maven. |
| "It's 6 subdomains, I'll skip asking and just run them" | More than 4 subdomains requires user confirmation before dispatching. |
| "I'll run one scratch copy per file inside a subdomain" | Pass comma-separated targets and tests to the runner so each subdomain pays environment setup cost once. |
