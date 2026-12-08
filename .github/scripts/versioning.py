#!/usr/bin/env python3
"""Compute SemVer bumps for the agent-skills catalog and update apm.yml."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

BUMP_ORDER = {"none": 0, "patch": 1, "minor": 2, "major": 3}

VERSION_LINE_RE = re.compile(
    r'^(version:\s*)(["\']?)(\d+)\.(\d+)\.(\d+)\2(\s*)$',
    re.MULTILINE,
)
SKILL_MANIFEST_RE = re.compile(r"^(skills|optional)/([^/]+)/SKILL\.md$")
CATALOG_ASSET_RE = re.compile(r"^(skills|optional)/")
BREAKING_HEADER_RE = re.compile(r"^[a-z]+(?:\([^)]+\))?!:")
BREAKING_FOOTER_RE = re.compile(r"^BREAKING[ -]CHANGE:", re.MULTILINE)
FEAT_HEADER_RE = re.compile(r"^feat(?:\([^)]+\))?:")


@dataclass(frozen=True)
class VersionPlan:
    base_version: str
    head_version: str
    bump: str
    target_version: str
    needs_update: bool
    reasons: tuple[str, ...]


def parse_version(text: str) -> tuple[int, int, int]:
    match = VERSION_LINE_RE.search(text)
    if not match:
        raise ValueError("Could not find a top-level SemVer 'version:' field in apm.yml")
    return int(match.group(3)), int(match.group(4)), int(match.group(5))


def format_version(version: tuple[int, int, int]) -> str:
    return f"{version[0]}.{version[1]}.{version[2]}"


def bump_version(version: tuple[int, int, int], bump: str) -> tuple[int, int, int]:
    major, minor, patch = version
    if bump == "major":
        return (major + 1, 0, 0)
    if bump == "minor":
        return (major, minor + 1, 0)
    if bump == "patch":
        return (major, minor, patch + 1)
    return version


def replace_version(text: str, new_version: str) -> str:
    if not VERSION_LINE_RE.search(text):
        raise ValueError("Could not find a top-level SemVer 'version:' field in apm.yml")
    return VERSION_LINE_RE.sub(rf"\g<1>\g<2>{new_version}\g<2>\g<6>", text, count=1)


def parse_apm_dependencies(text: str) -> dict[str, tuple[str, frozenset[str]]]:
    """Parse dependencies.apm entries without external YAML libraries."""
    deps: dict[str, tuple[str, frozenset[str]]] = {}
    lines = text.splitlines()
    in_dependencies = False
    in_apm = False
    current_git: str | None = None
    current_ref = ""
    current_skills: set[str] = set()
    in_skills = False

    def flush_current() -> None:
        nonlocal current_git, current_ref, current_skills, in_skills
        if current_git is not None:
            deps[current_git] = (current_ref, frozenset(current_skills))
        current_git = None
        current_ref = ""
        current_skills = set()
        in_skills = False

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        indent = len(raw_line) - len(raw_line.lstrip(" "))

        if indent == 0:
            flush_current()
            in_dependencies = stripped == "dependencies:"
            in_apm = False
            continue

        if not in_dependencies:
            continue

        if indent == 2:
            flush_current()
            in_apm = stripped == "apm:"
            continue

        if not in_apm:
            continue

        if indent == 4 and stripped.startswith("- "):
            flush_current()
            item = stripped[2:].strip()
            if item.startswith("git:"):
                current_git = item[4:].strip().strip("\"'")
            else:
                spec = item.strip("\"'")
                if "#" in spec:
                    identity, ref = spec.split("#", 1)
                else:
                    identity, ref = spec, ""
                deps[identity] = (ref, frozenset())
            continue

        if current_git is not None and indent >= 6:
            if stripped.startswith("ref:"):
                in_skills = False
                current_ref = stripped[4:].strip().strip("\"'")
            elif stripped == "skills:":
                in_skills = True
            elif in_skills and stripped.startswith("- "):
                current_skills.add(stripped[2:].strip().strip("\"'"))
            else:
                in_skills = False

    flush_current()
    return deps


def max_bump(current: str, candidate: str) -> str:
    return candidate if BUMP_ORDER[candidate] > BUMP_ORDER[current] else current


def evaluate_bump(
    changed_files: list[tuple[str, str]],
    base_apm_text: str,
    head_apm_text: str,
    messages: list[str],
) -> tuple[str, tuple[str, ...]]:
    bump = "none"
    reasons: list[str] = []
    catalog_changed = False

    for status, path in changed_files:
        manifest_match = SKILL_MANIFEST_RE.match(path)
        if manifest_match:
            catalog_changed = True
            skill_name = f"{manifest_match.group(1)}/{manifest_match.group(2)}"
            if status == "D":
                bump = max_bump(bump, "major")
                reasons.append(f"removed skill {skill_name}")
            elif status == "A":
                bump = max_bump(bump, "minor")
                reasons.append(f"added skill {skill_name}")
            else:
                bump = max_bump(bump, "patch")
                reasons.append(f"updated skill {skill_name}")
            continue

        if CATALOG_ASSET_RE.match(path):
            catalog_changed = True
            bump = max_bump(bump, "patch")
            reasons.append(f"updated catalog file {path}")

    base_deps = parse_apm_dependencies(base_apm_text)
    head_deps = parse_apm_dependencies(head_apm_text)

    for dep_id, (base_ref, base_skills) in sorted(base_deps.items()):
        if dep_id not in head_deps:
            catalog_changed = True
            bump = max_bump(bump, "major")
            reasons.append(f"removed dependency {dep_id}")
            continue
        head_ref, head_skills = head_deps[dep_id]
        removed_skills = sorted(base_skills - head_skills)
        added_skills = sorted(head_skills - base_skills)
        if removed_skills:
            catalog_changed = True
            bump = max_bump(bump, "major")
            reasons.append(f"removed skills {', '.join(removed_skills)} from {dep_id}")
        if added_skills:
            catalog_changed = True
            bump = max_bump(bump, "minor")
            reasons.append(f"added skills {', '.join(added_skills)} to {dep_id}")
        if head_ref != base_ref:
            catalog_changed = True
            bump = max_bump(bump, "patch")
            reasons.append(f"updated dependency ref {dep_id} ({base_ref} -> {head_ref})")

    for dep_id in sorted(head_deps.keys() - base_deps.keys()):
        catalog_changed = True
        bump = max_bump(bump, "minor")
        reasons.append(f"added dependency {dep_id}")

    for msg in messages:
        header = msg.splitlines()[0].strip() if msg.strip() else ""
        if BREAKING_HEADER_RE.match(header) or BREAKING_FOOTER_RE.search(msg):
            bump = max_bump(bump, "major")
            reasons.append("breaking change marker in PR title or commit message")
        elif catalog_changed and FEAT_HEADER_RE.match(header):
            bump = max_bump(bump, "minor")
            reasons.append("feat commit or PR title with catalog changes")

    return bump, tuple(dict.fromkeys(reasons))


def plan_version(
    changed_files: list[tuple[str, str]],
    base_apm_text: str,
    head_apm_text: str,
    messages: list[str],
) -> VersionPlan:
    base_ver = parse_version(base_apm_text)
    head_ver = parse_version(head_apm_text)
    bump, reasons = evaluate_bump(changed_files, base_apm_text, head_apm_text, messages)
    computed_ver = bump_version(base_ver, bump)
    target_ver = max(head_ver, computed_ver)
    needs_update = target_ver > head_ver
    return VersionPlan(
        base_version=format_version(base_ver),
        head_version=format_version(head_ver),
        bump=bump,
        target_version=format_version(target_ver),
        needs_update=needs_update,
        reasons=reasons,
    )


def git_output(args: list[str], cwd: Path) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def load_git_plan(repo_root: Path, base: str, head: str, title: str | None) -> VersionPlan:
    diff_out = git_output(["diff", "--name-status", "--no-renames", f"{base}...{head}"], repo_root)
    changed_files: list[tuple[str, str]] = []
    for line in diff_out.splitlines():
        if not line.strip():
            continue
        status, path = line.split("\t", 1)
        changed_files.append((status[0], path))

    base_apm_text = git_output(["show", f"{base}:apm.yml"], repo_root)
    head_apm_text = git_output(["show", f"{head}:apm.yml"], repo_root)

    log_out = git_output(["log", "--format=%B%x1e", f"{base}..{head}"], repo_root)
    messages = [entry.strip() for entry in log_out.split("\x1e") if entry.strip()]
    if title and title.strip():
        messages.insert(0, title.strip())

    return plan_version(changed_files, base_apm_text, head_apm_text, messages)


def write_github_output(path: Path, plan: VersionPlan) -> None:
    lines = [
        f"base_version={plan.base_version}",
        f"head_version={plan.head_version}",
        f"bump={plan.bump}",
        f"target_version={plan.target_version}",
        f"needs_update={'true' if plan.needs_update else 'false'}",
        f"reason={'; '.join(plan.reasons) if plan.reasons else 'no catalog changes'}",
    ]
    with path.open("a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compute and apply agent-skills SemVer bumps.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan_parser = subparsers.add_parser("plan", help="Compute required version bump between refs.")
    plan_parser.add_argument("--base", required=True, help="Base git ref (for example origin/main).")
    plan_parser.add_argument("--head", default="HEAD", help="Head git ref.")
    plan_parser.add_argument("--title", default="", help="Optional PR title.")
    plan_parser.add_argument("--repo", default=".", help="Repository root.")
    plan_parser.add_argument("--github-output", default="", help="Path to GITHUB_OUTPUT file.")

    apply_parser = subparsers.add_parser("apply", help="Set version in apm.yml.")
    apply_parser.add_argument("--version", required=True, help="Target SemVer string (X.Y.Z).")
    apply_parser.add_argument("--file", default="apm.yml", help="Path to apm.yml.")

    read_parser = subparsers.add_parser("read", help="Print current version from apm.yml.")
    read_parser.add_argument("--file", default="apm.yml", help="Path to apm.yml.")

    args = parser.parse_args(argv)

    if args.command == "plan":
        plan = load_git_plan(Path(args.repo).resolve(), args.base, args.head, args.title)
        print(f"Base version:   {plan.base_version}")
        print(f"Head version:   {plan.head_version}")
        print(f"Detected bump:  {plan.bump}")
        print(f"Target version: {plan.target_version}")
        print(f"Needs update:   {plan.needs_update}")
        if plan.reasons:
            print("Reasons:")
            for reason in plan.reasons:
                print(f"  - {reason}")
        if args.github_output:
            write_github_output(Path(args.github_output), plan)
        return 0

    if args.command == "apply":
        apm_path = Path(args.file)
        updated = replace_version(apm_path.read_text(encoding="utf-8"), args.version)
        apm_path.write_text(updated, encoding="utf-8")
        print(f"Updated {apm_path} to version {args.version}")
        return 0

    if args.command == "read":
        apm_path = Path(args.file)
        version = format_version(parse_version(apm_path.read_text(encoding="utf-8")))
        print(version)
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
