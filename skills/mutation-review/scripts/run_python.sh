#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat >&2 <<'EOF'
Usage: run_python.sh <source-repo> <target-py-files> <test-files> [--timeout SECONDS] [--source-paths PATH]

Runs pinned mutmut==3.10.0 inside a disposable scratch copy of <source-repo>
without modifying the source repository. <target-py-files> and <test-files>
accept single paths or comma-separated lists of relative paths inside the repo.
EOF
    exit 2
}

if [[ $# -lt 3 ]]; then
    usage
fi

SOURCE_REPO="$1"
ONLY_MUTATE="$2"
TEST_SELECTION="$3"
shift 3

TIMEOUT_SECONDS="${MUTATION_TIMEOUT_SECONDS:-300}"
SOURCE_PATHS=""
readonly MUTMUT_VERSION="3.10.0"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --timeout)
            TIMEOUT_SECONDS="$2"
            shift 2
            ;;
        --source-paths)
            SOURCE_PATHS="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage
            ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SNAPSHOT_HELPER="${SCRIPT_DIR}/scratch_snapshot.py"

exec python3 -B "${SNAPSHOT_HELPER}" run --timeout "${TIMEOUT_SECONDS}" "${SOURCE_REPO}" -- \
    bash -euo pipefail -c '
        ONLY_MUTATE="$1"
        TEST_SELECTION="$2"
        SOURCE_PATHS="$3"
        MUTMUT_VERSION="$4"

        if [[ -z "${MUTATION_SCRATCH_DIR:-}" ]]; then
            echo "ERROR: MUTATION_SCRATCH_DIR must be set" >&2
            exit 1
        fi

        if [[ -z "${SOURCE_PATHS}" ]]; then
            if [[ -d src ]]; then
                SOURCE_PATHS="src"
            else
                SOURCE_PATHS="."
            fi
        fi

        # Validate that every target, test, and source path is relative and resolves inside scratch.
        python3 - "${MUTATION_SCRATCH_DIR}" "${SOURCE_PATHS}" "${ONLY_MUTATE}" "${TEST_SELECTION}" <<'"'"'PY'"'"'
import sys
from pathlib import Path

scratch = Path(sys.argv[1]).resolve()
source_raw, targets_raw, tests_raw = sys.argv[2:5]

def split_csv(raw: str, label: str) -> list[str]:
    items = [part.strip() for part in raw.split(",")]
    if not items or any(not item for item in items):
        raise SystemExit(f"ERROR: {label} contains an empty path entry: {raw}")
    return items

for label, items in (
    ("source-paths", split_csv(source_raw, "source-paths")),
    ("target-py-files", split_csv(targets_raw, "target-py-files")),
    ("test-files", split_csv(tests_raw, "test-files")),
):
    for raw in items:
        p = Path(raw)
        if p.is_absolute():
            raise SystemExit(f"ERROR: {label} must be a relative path inside the repository: {raw}")
        resolved = (scratch / p).resolve()
        if not resolved.is_relative_to(scratch):
            raise SystemExit(f"ERROR: {label} escapes scratch directory: {raw}")
        if not resolved.exists():
            raise SystemExit(f"ERROR: {label} does not exist in scratch: {raw}")
PY

        UV_LOCK_FLAG=()
        if [[ -f uv.lock ]]; then
            UV_LOCK_FLAG=(--frozen)
        fi

        IFS="," read -r -a TEST_ARRAY <<< "${TEST_SELECTION}"

        start_epoch=$(python3 -c "import time; print(time.monotonic())")

        echo "=== Mutation Review: Python (mutmut==${MUTMUT_VERSION}) ==="
        echo "target=${ONLY_MUTATE}"
        echo "tests=${TEST_SELECTION}"
        echo "scratch=${MUTATION_SCRATCH_DIR}"

        echo "=== 1. Baseline pytest (unmodified project config) ==="
        uv run ${UV_LOCK_FLAG[@]+"${UV_LOCK_FLAG[@]}"} pytest "${TEST_ARRAY[@]}" -v

        # Configure mutmut AFTER baseline passes, preserving existing setup.cfg / pyproject.toml settings.
        python3 - "${SOURCE_PATHS}" "${ONLY_MUTATE}" "${TEST_SELECTION}" <<'"'"'PY'"'"'
import configparser
import json
import re
import sys
from pathlib import Path

source_list = [x.strip() for x in sys.argv[1].split(",") if x.strip()]
target_list = [x.strip() for x in sys.argv[2].split(",") if x.strip()]
test_list = [x.strip() for x in sys.argv[3].split(",") if x.strip()]

pyproject = Path("pyproject.toml")
has_tool_mutmut = (
    pyproject.is_file()
    and re.search(r"(?m)^\s*\[tool\.mutmut\]\s*$", pyproject.read_text(encoding="utf-8")) is not None
)

if has_tool_mutmut:
    try:
        import tomllib
    except ModuleNotFoundError:
        raise SystemExit("ERROR: python3 must be 3.11 or newer to merge [tool.mutmut] settings")
    text = pyproject.read_text(encoding="utf-8")
    settings = tomllib.loads(text)["tool"]["mutmut"]
    # mutmut appends the deprecated tests_dir to the test selection.
    settings.pop("tests_dir", None)
    settings.update(
        source_paths=source_list,
        only_mutate=target_list,
        pytest_add_cli_args_test_selection=test_list,
        mutants_dir="mutants",
    )
    # mutmut settings are flat scalars and lists, which JSON and TOML write the same way.
    new_block = "[tool.mutmut]\n" + "".join(
        f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in settings.items()
    )
    updated, count = re.subn(
        r"(?ms)^\s*\[tool\.mutmut\]\s*$.*?(?=^\s*\[|\Z)",
        lambda _match: new_block,
        text,
        count=1,
    )
    if count != 1 or tomllib.loads(updated)["tool"]["mutmut"] != settings:
        raise SystemExit("ERROR: failed to update [tool.mutmut] in scratch pyproject.toml")
    pyproject.write_text(updated, encoding="utf-8")
else:
    setup_cfg = Path("setup.cfg")
    parser = configparser.ConfigParser()
    if setup_cfg.is_file():
        parser.read(setup_cfg, encoding="utf-8")
    # mutmut/configuration.py splits list options in setup.cfg on newlines.
    if not parser.has_section("mutmut"):
        parser.add_section("mutmut")
    parser.remove_option("mutmut", "tests_dir")
    parser["mutmut"].update({
        "source_paths": "\n".join(source_list),
        "only_mutate": "\n".join(target_list),
        "pytest_add_cli_args_test_selection": "\n".join(test_list),
        "mutants_dir": "mutants",
    })
    with setup_cfg.open("w", encoding="utf-8") as fh:
        parser.write(fh)
PY

        echo "=== 2. Run mutmut==${MUTMUT_VERSION} (--max-children 1) ==="
        mutmut_start=$(python3 -c "import time; print(time.monotonic())")
        uv run ${UV_LOCK_FLAG[@]+"${UV_LOCK_FLAG[@]}"} --with "mutmut==${MUTMUT_VERSION}" mutmut run --max-children 1
        mutmut_end=$(python3 -c "import time; print(time.monotonic())")

        echo "=== 3. Results Summary ==="
        if ! results_out="$(uv run ${UV_LOCK_FLAG[@]+"${UV_LOCK_FLAG[@]}"} --with "mutmut==${MUTMUT_VERSION}" mutmut results --all true)"; then
            echo "ERROR: mutmut results failed; marking run INCONCLUSIVE" >&2
            exit 1
        fi
        python3 - "${results_out}" <<'"'"'PY'"'"'
import collections
import json
import sys

lines = [ln.strip() for ln in sys.argv[1].splitlines() if ln.strip()]
counts = collections.Counter()
for ln in lines:
    if ":" not in ln:
        continue
    _name, status = [part.strip() for part in ln.split(":", 1)]
    counts[status] += 1

total = sum(counts.values())
if total == 0:
    print("SUMMARY_JSON=" + json.dumps({"inconclusive": 1, "total": 0}, sort_keys=True))
    raise SystemExit("ERROR: mutmut produced zero mutant results; marking run INCONCLUSIVE")

summary = {"total": total, **dict(sorted(counts.items()))}
print("SUMMARY_JSON=" + json.dumps(summary, sort_keys=True))
for ln in lines:
    print("  " + ln)
PY

        echo "=== 4. Non-killed Mutant Diffs ==="
        shown=0
        while IFS= read -r line; do
            trimmed="$(printf "%s" "${line}" | sed "s/^[[:space:]]*//")"
            [[ -z "${trimmed}" || "${trimmed}" != *:* ]] && continue
            mutant_name="$(printf "%s" "${trimmed}" | awk -F: "{print \$1}" | sed "s/[[:space:]]*$//")"
            mutant_status="$(printf "%s" "${trimmed}" | awk -F: "{print \$2}" | sed "s/^[[:space:]]*//")"
            if [[ "${mutant_status}" != "killed" ]]; then
                uv run ${UV_LOCK_FLAG[@]+"${UV_LOCK_FLAG[@]}"} --with "mutmut==${MUTMUT_VERSION}" mutmut show "${mutant_name}"
                shown=$((shown + 1))
            fi
        done <<< "${results_out}"
        if [[ "${shown}" -eq 0 ]]; then
            echo "(none — all mutants killed)"
        fi

        end_epoch=$(python3 -c "import time; print(time.monotonic())")
        python3 -c "print(f\"mutmut_duration_s={float(${mutmut_end}) - float(${mutmut_start}):.2f}\"); print(f\"total_duration_s={float(${end_epoch}) - float(${start_epoch}):.2f}\")"
    ' _ "${ONLY_MUTATE}" "${TEST_SELECTION}" "${SOURCE_PATHS}" "${MUTMUT_VERSION}"
