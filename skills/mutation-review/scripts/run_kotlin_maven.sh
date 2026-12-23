#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat >&2 <<'EOF'
Usage: run_kotlin_maven.sh <source-repo> <target-classes> <target-tests> [--timeout SECONDS] [-- <extra-mvn-args...>]

Injects pinned pitest-maven:1.30.2 + pitest-junit5-plugin:1.2.3 ONLY into a
disposable scratch copy of pom.xml and runs baseline JUnit tests followed by
PITest mutation coverage without modifying the source repository.
<target-classes> and <target-tests> accept single names or comma-separated lists.
EOF
    exit 2
}

if [[ $# -lt 3 ]]; then
    usage
fi

SOURCE_REPO="$1"
TARGET_CLASSES="$2"
TARGET_TESTS="$3"
shift 3

# Validate non-empty comma-separated class/test lists without whitespace.
python3 - "${TARGET_CLASSES}" "${TARGET_TESTS}" <<'PY'
import sys
for label, raw in (("target-classes", sys.argv[1]), ("target-tests", sys.argv[2])):
    items = raw.split(",")
    if not items or any(not item or any(ch.isspace() for ch in item) for item in items):
        raise SystemExit(f"ERROR: {label} must be a comma-separated list without spaces or empty entries: {raw!r}")
PY

TIMEOUT_SECONDS="${MUTATION_TIMEOUT_SECONDS:-300}"
readonly PITEST_MAVEN_VERSION="1.30.2"
readonly PITEST_JUNIT5_VERSION="1.2.3"
EXTRA_MVN_ARGS=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --timeout)
            TIMEOUT_SECONDS="$2"
            shift 2
            ;;
        --)
            shift
            EXTRA_MVN_ARGS=("$@")
            break
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage
            ;;
    esac
done

# Allow only Maven arguments that cannot redirect the build or add goals.
# Profiles can still skip tests, so the baseline checks that tests ran.
for arg in ${EXTRA_MVN_ARGS[@]+"${EXTRA_MVN_ARGS[@]}"}; do
    case "$arg" in
        -o|--offline|-q|--quiet|-B|--batch-mode|-e|--errors|-X|--debug) ;;
        -P?*) ;;
        -Dmaven.repo.local=*|-Dspring.profiles.active=*|-Duser.timezone=*|-Drevision=*|-Dsha1=*|-Dchangelist=*) ;;
        *)
            echo "ERROR: refusing Maven option outside the allowlist: $arg" >&2
            echo "Allowed: -o -q -B -e -X -P<profile> and -D for maven.repo.local, spring.profiles.active, user.timezone, revision, sha1, changelist" >&2
            exit 2
            ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SNAPSHOT_HELPER="${SCRIPT_DIR}/scratch_snapshot.py"

exec python3 -B "${SNAPSHOT_HELPER}" run --timeout "${TIMEOUT_SECONDS}" "${SOURCE_REPO}" -- \
    bash -euo pipefail -c '
        TARGET_CLASSES="$1"
        TARGET_TESTS="$2"
        PITEST_MAVEN_VERSION="$3"
        PITEST_JUNIT5_VERSION="$4"
        shift 4

        if [[ -z "${MUTATION_SCRATCH_DIR:-}" ]]; then
            echo "ERROR: refusing to edit pom.xml outside scratch_snapshot.py (MUTATION_SCRATCH_DIR unset)" >&2
            exit 1
        fi
        if [[ ! -f pom.xml || -L pom.xml ]]; then
            echo "ERROR: regular pom.xml not found in scratch $(pwd)" >&2
            exit 1
        fi

        overall_start=$(python3 -c "import time; print(time.monotonic())")

        echo "=== Mutation Review: Kotlin/Maven (pitest-maven:${PITEST_MAVEN_VERSION}) ==="
        echo "targetClasses=${TARGET_CLASSES}"
        echo "targetTests=${TARGET_TESTS}"
        echo "scratch=${MUTATION_SCRATCH_DIR}"

        echo "=== 1. Baseline JUnit test ==="
        b0=$(python3 -c "import time; print(time.monotonic())")
        mvn --no-transfer-progress \
            -Dmaven.gitcommitid.skip=true \
            -Djacoco.skip=true \
            "-Dtest=${TARGET_TESTS}" \
            "$@" \
            test
        # A profile or the pom itself can skip tests while Maven still exits 0.
        python3 - <<'"'"'PY'"'"'
import xml.etree.ElementTree as ET
from pathlib import Path

executed = 0
for report in Path(".").rglob("surefire-reports/TEST-*.xml"):
    suite = ET.parse(report).getroot()
    executed += int(suite.get("tests", 0)) - int(suite.get("skipped", 0))
if executed <= 0:
    raise SystemExit("ERROR: baseline ran no tests (no executed tests in surefire-reports)")
print(f"baseline_tests_executed={executed}")
PY
        b1=$(python3 -c "import time; print(time.monotonic())")
        python3 -c "print(f\"baseline_mvn_s={float(${b1}) - float(${b0}):.2f}\")"

        # Patch the actual XML tree in scratch pom.xml (never regex/comment text).
        python3 - "${PITEST_MAVEN_VERSION}" "${PITEST_JUNIT5_VERSION}" <<'"'"'PY'"'"'
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

pitest_version, junit5_version = sys.argv[1:3]
pom_path = Path("pom.xml")
tree = ET.parse(pom_path)
root = tree.getroot()

ns = ""
if root.tag.startswith("{") and "}" in root.tag:
    ns = root.tag[1 : root.tag.index("}")]
    ET.register_namespace("", ns)

def qname(tag: str) -> str:
    return f"{{{ns}}}{tag}" if ns else tag

profiles_el = root.find(qname("profiles"))
if profiles_el is None:
    profiles_el = ET.SubElement(root, qname("profiles"))

# Remove any prior mutation-local profile in scratch.
for existing in list(profiles_el.findall(qname("profile"))):
    if existing.findtext(qname("id")) == "mutation-local":
        profiles_el.remove(existing)

profile_el = ET.SubElement(profiles_el, qname("profile"))
ET.SubElement(profile_el, qname("id")).text = "mutation-local"
build_el = ET.SubElement(profile_el, qname("build"))
plugins_el = ET.SubElement(build_el, qname("plugins"))
plugin_el = ET.SubElement(plugins_el, qname("plugin"))
ET.SubElement(plugin_el, qname("groupId")).text = "org.pitest"
ET.SubElement(plugin_el, qname("artifactId")).text = "pitest-maven"
ET.SubElement(plugin_el, qname("version")).text = pitest_version

deps_el = ET.SubElement(plugin_el, qname("dependencies"))
dep_el = ET.SubElement(deps_el, qname("dependency"))
ET.SubElement(dep_el, qname("groupId")).text = "org.pitest"
ET.SubElement(dep_el, qname("artifactId")).text = "pitest-junit5-plugin"
ET.SubElement(dep_el, qname("version")).text = junit5_version

cfg_el = ET.SubElement(plugin_el, qname("configuration"))
ET.SubElement(cfg_el, qname("threads")).text = "1"
out_formats = ET.SubElement(cfg_el, qname("outputFormats"))
ET.SubElement(out_formats, qname("outputFormat")).text = "XML"
ET.SubElement(cfg_el, qname("timestampedReports")).text = "false"
ET.SubElement(cfg_el, qname("parseSurefireConfig")).text = "false"
jvm_args = ET.SubElement(cfg_el, qname("jvmArgs"))
ET.SubElement(jvm_args, qname("param")).text = "-XX:+EnableDynamicAgentLoading"

ET.indent(tree, space="    ")
tree.write(pom_path, encoding="utf-8", xml_declaration=True)
PY

        echo "=== 2. PITest mutationCoverage ==="
        p0=$(python3 -c "import time; print(time.monotonic())")
        mvn --no-transfer-progress \
            -Dmaven.gitcommitid.skip=true \
            -Djacoco.skip=true \
            -Pmutation-local \
            test-compile \
            org.pitest:pitest-maven:mutationCoverage \
            "-DtargetClasses=${TARGET_CLASSES}" \
            "-DtargetTests=${TARGET_TESTS}" \
            "$@"
        p1=$(python3 -c "import time; print(time.monotonic())")
        python3 -c "print(f\"pitest_duration_s={float(${p1}) - float(${p0}):.2f}\")"

        REPORT_XML="target/pit-reports/mutations.xml"
        if [[ ! -f "${REPORT_XML}" ]]; then
            echo "ERROR: expected PITest XML report not found at ${REPORT_XML}" >&2
            exit 1
        fi

        echo "=== 3. Results Summary ==="
        python3 - "${REPORT_XML}" <<'"'"'PY'"'"'
import collections
import json
import sys
import xml.etree.ElementTree as ET

# Only label compiler-generated Java-interop null checks as synthetic noise.
# Explicit user `!!` assertions compile to Intrinsics::checkNotNull and stay real survivors.
SYNTHETIC_INTRINSICS = (
    "kotlin/jvm/internal/Intrinsics::checkNotNullExpressionValue",
    "kotlin/jvm/internal/Intrinsics::checkNotNullParameter",
)

root = ET.parse(sys.argv[1]).getroot()
mutants = root.findall("mutation")
counts = collections.Counter()
synthetic_noise = 0
details = []
for idx, m in enumerate(mutants, start=1):
    status = m.attrib.get("status", "UNKNOWN")
    line = m.findtext("lineNumber", default="")
    cls = m.findtext("mutatedClass", default="")
    method = m.findtext("mutatedMethod", default="")
    mutator = (m.findtext("mutator", default="") or "").split(".")[-1]
    desc = m.findtext("description", default="")
    killer = m.findtext("killingTest", default="")
    is_synthetic = (
        status == "SURVIVED"
        and mutator == "VoidMethodCallMutator"
        and any(tok in desc for tok in SYNTHETIC_INTRINSICS)
    )
    if is_synthetic:
        synthetic_noise += 1
        details.append(f"  [{idx}] SYNTHETIC_NOISE L{line} {cls}.{method} {mutator}: {desc}")
    else:
        counts[status] += 1
        if status != "KILLED":
            details.append(f"  [{idx}] {status} L{line} {cls}.{method} {mutator}: {desc}")
        else:
            details.append(f"  [{idx}] {status} L{line} {cls}.{method} {mutator} (killed by {killer})")

summary = {
    "total": len(mutants),
    "synthetic_noise": synthetic_noise,
    **dict(sorted(counts.items())),
}
print("SUMMARY_JSON=" + json.dumps(summary, sort_keys=True))
for entry in details:
    print(entry)
PY

        overall_end=$(python3 -c "import time; print(time.monotonic())")
        python3 -c "print(f\"total_duration_s={float(${overall_end}) - float(${overall_start}):.2f}\")"
    ' _ "${TARGET_CLASSES}" "${TARGET_TESTS}" "${PITEST_MAVEN_VERSION}" "${PITEST_JUNIT5_VERSION}" ${EXTRA_MVN_ARGS[@]+"${EXTRA_MVN_ARGS[@]}"}
