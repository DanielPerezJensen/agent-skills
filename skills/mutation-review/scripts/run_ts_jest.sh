#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat >&2 <<'EOF'
Usage: run_ts_jest.sh <source-repo> <app-rel-dir> <target-ts-files> <test-spec-files> [--filter PKG] [--timeout SECONDS]

Runs pinned StrykerJS 10.1.1 (@stryker-mutator/jest-runner) inside a disposable
scratch copy of a pnpm + Jest TypeScript repository without modifying the source
repository. Pass "." for <app-rel-dir> in a non-monorepo repository.
<target-ts-files> and <test-spec-files> accept single paths or comma-separated
lists of relative paths inside <app-rel-dir>.
EOF
    exit 2
}

if [[ $# -lt 4 ]]; then
    usage
fi

SOURCE_REPO="$1"
APP_REL_DIR="$2"
TARGET_FILE="$3"
TEST_SPEC="$4"
shift 4

PNPM_FILTER=""
TIMEOUT_SECONDS="${MUTATION_TIMEOUT_SECONDS:-300}"
readonly STRYKER_VERSION="10.1.1"
readonly STRYKER_HOME="${HOME}/.local/share/mutation-tools/stryker"
readonly STRYKER_BIN="${STRYKER_HOME}/node_modules/.bin/stryker"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --filter)
            PNPM_FILTER="$2"
            shift 2
            ;;
        --timeout)
            TIMEOUT_SECONDS="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage
            ;;
    esac
done

# Verify pinned StrykerJS packages exist and match exact expected version.
python3 - "${STRYKER_HOME}" "${STRYKER_VERSION}" <<'PY'
import json
import sys
from pathlib import Path

home = Path(sys.argv[1])
expected = sys.argv[2]
stryker_bin = home / "node_modules" / ".bin" / "stryker"
required = [
    home / "node_modules" / "@stryker-mutator" / "core" / "package.json",
    home / "node_modules" / "@stryker-mutator" / "jest-runner" / "package.json",
]

errors = []
if not stryker_bin.is_file():
    errors.append(f"missing binary: {stryker_bin}")
for pkg_json in required:
    if not pkg_json.is_file():
        errors.append(f"missing package: {pkg_json}")
        continue
    data = json.loads(pkg_json.read_text(encoding="utf-8"))
    if data.get("version") != expected:
        errors.append(f"{data.get('name')} version is {data.get('version')!r}, expected {expected!r}")

if errors:
    msg = "\n".join(f"  - {e}" for e in errors)
    raise SystemExit(
        f"ERROR: Pinned StrykerJS {expected} installation invalid at {home}:\n{msg}\n"
        f"Install once outside team repositories:\n"
        f"  mkdir -p \"{home}\"\n"
        f"  npm --prefix \"{home}\" install --save-exact "
        f"@stryker-mutator/core@{expected} @stryker-mutator/jest-runner@{expected} typescript@5.9.3"
    )
PY

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SNAPSHOT_HELPER="${SCRIPT_DIR}/scratch_snapshot.py"

exec python3 -B "${SNAPSHOT_HELPER}" run --timeout "${TIMEOUT_SECONDS}" "${SOURCE_REPO}" -- \
    bash -euo pipefail -c '
        APP_REL_DIR="$1"
        TARGET_FILE="$2"
        TEST_SPEC="$3"
        PNPM_FILTER="$4"
        STRYKER_BIN="$5"

        if [[ -z "${MUTATION_SCRATCH_DIR:-}" ]]; then
            echo "ERROR: MUTATION_SCRATCH_DIR must be set" >&2
            exit 1
        fi

        # Validate that app, target, and test paths are relative and resolve strictly inside scratch.
        python3 - "${MUTATION_SCRATCH_DIR}" "${APP_REL_DIR}" "${TARGET_FILE}" "${TEST_SPEC}" <<'"'"'PY'"'"'
import sys
from pathlib import Path

scratch = Path(sys.argv[1]).resolve()
app_raw, targets_raw, specs_raw = sys.argv[2:5]

if Path(app_raw).is_absolute():
    raise SystemExit(f"ERROR: app-rel-dir must be a relative path: {app_raw}")

app_dir = (scratch / app_raw).resolve()
if not app_dir.is_relative_to(scratch) or not app_dir.is_dir():
    raise SystemExit(f"ERROR: app-rel-dir invalid or escapes scratch: {app_raw}")

def split_csv(raw: str, label: str) -> list[str]:
    items = [part.strip() for part in raw.split(",")]
    if not items or any(not item for item in items):
        raise SystemExit(f"ERROR: {label} contains an empty path entry: {raw}")
    return items

for label, items in (
    ("target-ts-files", split_csv(targets_raw, "target-ts-files")),
    ("test-spec-files", split_csv(specs_raw, "test-spec-files")),
):
    for raw in items:
        if Path(raw).is_absolute():
            raise SystemExit(f"ERROR: {label} must be a relative path: {raw}")
        resolved = (app_dir / raw).resolve()
        if not resolved.is_relative_to(app_dir) or not resolved.is_file():
            raise SystemExit(f"ERROR: {label} missing or escapes app directory: {raw}")
PY

        overall_start=$(python3 -c "import time; print(time.monotonic())")

        echo "=== Mutation Review: TypeScript/Jest (StrykerJS) ==="
        echo "app=${APP_REL_DIR}"
        echo "target=${TARGET_FILE}"
        echo "tests=${TEST_SPEC}"
        echo "scratch=${MUTATION_SCRATCH_DIR}"

        if [[ -z "${PNPM_FILTER}" && "${APP_REL_DIR}" != "." && -f "${APP_REL_DIR}/package.json" ]]; then
            PNPM_FILTER="$(python3 - "${APP_REL_DIR}/package.json" <<'"'"'PY'"'"'
import json
import sys
from pathlib import Path

data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
print(data.get("name", ""))
PY
            )"
        fi

        t0=$(python3 -c "import time; print(time.monotonic())")
        if [[ -n "${PNPM_FILTER}" ]]; then
            pnpm install --offline --frozen-lockfile --ignore-scripts --filter "${PNPM_FILTER}..." >/dev/null
        else
            pnpm install --offline --frozen-lockfile --ignore-scripts >/dev/null
        fi
        t1=$(python3 -c "import time; print(time.monotonic())")
        python3 -c "print(f\"pnpm_install_s={float(${t1}) - float(${t0}):.2f}\")"

        IFS="," read -r -a SPEC_ARRAY <<< "${TEST_SPEC}"

        echo "=== 1. Baseline Jest (exact paths) ==="
        b0=$(python3 -c "import time; print(time.monotonic())")
        if [[ -n "${PNPM_FILTER}" ]]; then
            pnpm --filter "${PNPM_FILTER}" exec jest --runTestsByPath "${SPEC_ARRAY[@]}" --coverage=false
        else
            pnpm exec jest --runTestsByPath "${SPEC_ARRAY[@]}" --coverage=false
        fi
        b1=$(python3 -c "import time; print(time.monotonic())")
        python3 -c "print(f\"baseline_jest_s={float(${b1}) - float(${b0}):.2f}\")"

        if [[ "${APP_REL_DIR}" != "." ]]; then
            cd "${APP_REL_DIR}"
        fi

        JEST_CFG=""
        for candidate in jest.config.js jest.config.mjs jest.config.cjs jest.config.ts; do
            if [[ -f "${candidate}" ]]; then
                JEST_CFG="${candidate}"
                break
            fi
        done

        # Escape glob metacharacters (such as Next.js [id] and (group) paths) for Stryker and Jest testMatch.
        python3 - "${TARGET_FILE}" "${TEST_SPEC}" "${JEST_CFG}" <<'"'"'PY'"'"'
import json
import re
import sys
from pathlib import Path

targets_raw, specs_raw, jest_cfg = sys.argv[1:4]

def escape_glob(path_str: str) -> str:
    return re.sub(r"([*?\[\](){}])", r"\\\1", path_str)

escaped_targets = [escape_glob(x.strip()) for x in targets_raw.split(",") if x.strip()]
escaped_specs = [escape_glob(x.strip()) for x in specs_raw.split(",") if x.strip()]

jest_block = {
    "projectType": "custom",
    "config": {
        "testMatch": [f"<rootDir>/{spec}" for spec in escaped_specs],
        "testRegex": [],
    },
    "enableFindRelatedTests": False,
}
if jest_cfg:
    jest_block["configFile"] = jest_cfg

cfg = {
    "mutate": escaped_targets,
    "testRunner": "jest",
    "plugins": ["@stryker-mutator/jest-runner"],
    "inPlace": True,
    "jest": jest_block,
    "coverageAnalysis": "perTest",
    "concurrency": 1,
    "reporters": ["clear-text", "json"],
    "jsonReporter": {"fileName": "stryker-report.json"},
    "tempDirName": ".stryker-tmp",
    "ignoreStatic": True,
}
Path("stryker.local.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
PY

        ESCAPED_SPECS_CSV="$(python3 - "${TEST_SPEC}" <<'"'"'PY'"'"'
import re
import sys
items = [re.sub(r"([*?\[\](){}])", r"\\\1", x.strip()) for x in sys.argv[1].split(",") if x.strip()]
print(",".join(items))
PY
        )"

        echo "=== 2. StrykerJS run ==="
        s0=$(python3 -c "import time; print(time.monotonic())")
        if [[ -d "${MUTATION_SCRATCH_DIR}/node_modules/.pnpm/node_modules" ]]; then
            export NODE_PATH="${MUTATION_SCRATCH_DIR}/node_modules/.pnpm/node_modules${NODE_PATH:+:${NODE_PATH}}"
        fi
        "${STRYKER_BIN}" run stryker.local.json --testFiles "${ESCAPED_SPECS_CSV}"
        s1=$(python3 -c "import time; print(time.monotonic())")
        python3 -c "print(f\"stryker_duration_s={float(${s1}) - float(${s0}):.2f}\")"

        echo "=== 3. Results Summary ==="
        python3 - <<'"'"'PY'"'"'
import json
from collections import Counter

with open("stryker-report.json", "r", encoding="utf-8") as fh:
    report = json.load(fh)

files = report.get("files", {})
print("Mutated files:", sorted(files.keys()))
all_mutants = [m for f in files.values() for m in f.get("mutants", [])]
counts = Counter(m["status"] for m in all_mutants)
summary = {
    "total": len(all_mutants),
    "killed": counts.get("Killed", 0),
    "survived": counts.get("Survived", 0),
    "noCoverage": counts.get("NoCoverage", 0),
    "timeout": counts.get("Timeout", 0),
    "runtimeError": counts.get("RuntimeError", 0),
    "compileError": counts.get("CompileError", 0),
    "ignored": counts.get("Ignored", 0),
    "pending": counts.get("Pending", 0),
}
print("SUMMARY_JSON=" + json.dumps(summary, sort_keys=True))
for fname, fdata in sorted(files.items()):
    for m in fdata.get("mutants", []):
        if m["status"] != "Killed":
            line = m["location"]["start"]["line"]
            status = m["status"]
            mutator = m["mutatorName"]
            repl = m.get("replacement", "")
            reason = m.get("statusReason", "")
            print(f"  {status:12s} {fname}:{line} {mutator} replacement={repl!r} reason={reason}")
PY

        overall_end=$(python3 -c "import time; print(time.monotonic())")
        python3 -c "print(f\"total_duration_s={float(${overall_end}) - float(${overall_start}):.2f}\")"
    ' _ "${APP_REL_DIR}" "${TARGET_FILE}" "${TEST_SPEC}" "${PNPM_FILTER}" "${STRYKER_BIN}"
