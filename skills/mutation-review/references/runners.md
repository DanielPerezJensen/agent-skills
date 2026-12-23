# Mutation Review Runners

All runners execute inside a disposable scratch copy via
`scripts/scratch_snapshot.py`. Source repositories stay untouched, in-repo
symlinks are rebased strictly inside scratch, and `MUTATION_TMPDIR` must
resolve outside the source repository.

Scratch protects the checkout, but it is not a sandbox: commands can still use
the network and read files in your home directory. The helper removes environment
variables that look like credentials and prints their names. If a build needs one
(for example, a private registry token), pass it with `MUTATION_KEEP_ENV=NAME[,NAME]`.

## Prerequisites

- **Python:** `uv` with project dependencies cached (`mutmut==3.10.0` is resolved via `uv run --with mutmut==3.10.0`).
- **TypeScript / Jest:** `pnpm` with offline store populated, plus one-time pinned StrykerJS install outside team repositories:

```bash
mkdir -p ~/.local/share/mutation-tools/stryker
npm --prefix ~/.local/share/mutation-tools/stryker install --save-exact \
  @stryker-mutator/core@10.1.1 \
  @stryker-mutator/jest-runner@10.1.1 \
  typescript@5.9.3
```

- **Kotlin / Maven:** `mvn` and JDK matching the repository, with local `.m2` cache.

## Runner details

### 1. Python (`scripts/run_python.sh`)

```bash
bash scripts/run_python.sh <source-repo> <target-py-files> <test-files> [--timeout 300] [--source-paths src]
```

- `<target-py-files>` and `<test-files>` accept a single relative path or a comma-separated list for a subdomain.
- Runs baseline `pytest` against unmodified project config first.
- Sets the source, target, test, and output options in scratch `[tool.mutmut]` (`pyproject.toml`, needs `python3` 3.11+) or `[mutmut]` (`setup.cfg`). Keeps other settings, such as `also_copy`.
- Rejects absolute/escaping paths and marks zero-result or failed `mutmut results` as `INCONCLUSIVE`.

### 2. TypeScript / Jest (`scripts/run_ts_jest.sh`)

```bash
bash scripts/run_ts_jest.sh <source-repo> <app-rel-dir> <target-ts-files> <test-spec-files> [--filter PKG] [--timeout 300]
```

- `<target-ts-files>` and `<test-spec-files>` accept a single relative path or a comma-separated list inside `<app-rel-dir>`.
- Verifies exact installed `@stryker-mutator/core@10.1.1` and `@stryker-mutator/jest-runner@10.1.1`.
- Pins `typescript@5.9.3` beside Stryker so repositories on TypeScript 7 do not break Stryker's `TSConfigPreprocessor`.
- Runs `pnpm install --offline --frozen-lockfile --ignore-scripts` in scratch, uses `--runTestsByPath` for baseline Jest, escapes glob metacharacters (`[id]`, `(group)`), sets `testRegex: []` beside `testMatch`, and exports `NODE_PATH="$MUTATION_SCRATCH_DIR/node_modules/.pnpm/node_modules"`.

### 3. Kotlin / Maven (`scripts/run_kotlin_maven.sh`)

```bash
bash scripts/run_kotlin_maven.sh <source-repo> <target-classes> <target-tests> [--timeout 300] [-- <extra-mvn-args...>]
```

- `<target-classes>` and `<target-tests>` accept a single class name or a comma-separated list for a subdomain.

- Injects `org.pitest:pitest-maven:1.30.2` + `org.pitest:pitest-junit5-plugin:1.2.3` into the XML tree of scratch `pom.xml` only.
- Accepts only these extra Maven arguments, for both baseline and PITest: `-o`, `-q`, `-B`, `-e`, `-X`, `-P<profile>`, and `-D` for `maven.repo.local`, `spring.profiles.active`, `user.timezone`, `revision`, `sha1`, `changelist`.
- Fails the baseline when the Surefire reports show no executed tests.
- Passes `-Dmaven.gitcommitid.skip=true`, `-Djacoco.skip=true`, `<parseSurefireConfig>false</parseSurefireConfig>`, and `-XX:+EnableDynamicAgentLoading`.
- Labels surviving `VoidMethodCallMutator` calls to `kotlin/jvm/internal/Intrinsics::checkNotNullExpressionValue` and `checkNotNullParameter` as `SYNTHETIC_NOISE`; explicit `!!` (`Intrinsics::checkNotNull`) stays a real survivor.

## Troubleshooting

| Error / symptom | Cause | Solution |
| --- | --- | --- |
| `Pinned StrykerJS 10.1.1 installation invalid` | External Stryker folder missing or wrong version | Run the one-time `npm --prefix ~/.local/share/mutation-tools/stryker install --save-exact ...` command above. |
| `PITest` generates 0 mutations on a Kotlin file | Top-level Kotlin file compiled as `*Kt` class | Pass `com.example.FileNameKt` as `<target-classes>`. |
| `MINION_DIED` / `EOFException` in PITest | Heavy concurrent CPU contention with other builds | Re-run sequentially with 1 worker (`--timeout 300`). |
| Build fails with an authentication error | The helper removed a credential variable | Pass its name in `MUTATION_KEEP_ENV`. |
| `mutmut produced zero mutant results` | Wrong `--source-paths` or target contains only module-level wiring | Pass `--source-paths` matching the package root, or skip wiring-only files. |
| Unsupported Vitest/Bun repo | Root config includes cluster or e2e setup | Report `unsupported` and do not run an unfiltered test runner. |
