#!/usr/bin/env python3
"""Create a disposable scratch copy of a repository's reviewed state.

Snapshots staged edits, unstaged edits, and untracked non-ignored files while
honoring deletions. Excludes dotenv files, private keys and keystores, virtual
environments, node_modules, database volumes, build outputs, and .git internals.
Builds may need certificates (*.crt, *.cer) and package registry config, so
those are copied. Optionally runs a command inside the scratch copy with deadline
and process-group cleanup covering snapshot creation and execution.

Commands do not inherit environment variables that look like credentials. List
names in MUTATION_KEEP_ENV (comma-separated) to pass them through. The scratch
copy is not a sandbox: commands can still read files such as ~/.aws.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path

DEFAULT_TIMEOUT_SECONDS = 300
EXIT_TIMEOUT = 124
EXIT_SIGNAL_BASE = 128
TERM_WAIT_SECONDS = 5
KILL_WAIT_SECONDS = 2
GROUP_POLL_ATTEMPTS = 10
GROUP_POLL_DELAY_SECONDS = 0.1
RMTREE_RETRIES = 5
RMTREE_RETRY_DELAY_SECONDS = 0.2

DOTENV_NAME = "." + "env"
DOTENV_PREFIX = DOTENV_NAME + "."

EXCLUDED_DIR_NAMES = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "pgdata",
        "target",
        ".next",
        ".turbo",
        "mutants",
        ".stryker-tmp",
        "htmlcov",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".worktrees",
    }
)

EXCLUDED_FILE_PATTERNS = (
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.p8",
    "*.ppk",
    "*.jks",
    "*.keystore",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
)

KEEP_ENV_VAR = "MUTATION_KEEP_ENV"
CREDENTIAL_NAME = re.compile(
    r"PASSWORD|PASSWD|PASSPHRASE|CREDENTIAL|SECRET"
    r"|TOKENS?(_|$)|(^|_)(API)?KEYS?(_|$)|(^|_)(AUTH|PASS|PAT)(_|$)|_PWD$",
    re.IGNORECASE,
)
CREDENTIAL_URL = re.compile(r"://[^/\s@]*:[^/\s@]+@")


def is_excluded(rel_path: Path) -> bool:
    for part in rel_path.parts[:-1]:
        if part in EXCLUDED_DIR_NAMES:
            return True
    name = rel_path.name
    if name in EXCLUDED_DIR_NAMES:
        return True
    if name == DOTENV_NAME or name.startswith(DOTENV_PREFIX):
        return True
    return any(fnmatch.fnmatch(name, pat) for pat in EXCLUDED_FILE_PATTERNS)


def validate_dest_outside_source(source_root: Path, candidate: Path) -> Path:
    resolved_src = source_root.resolve()
    resolved_dst = candidate.resolve()
    if resolved_dst == resolved_src or resolved_dst.is_relative_to(resolved_src):
        raise ValueError(f"scratch location {resolved_dst} must be outside source repo {resolved_src}")
    return resolved_dst


def credential_names(env: Mapping[str, str]) -> list[str]:
    """Names of credential variables that mutated code must not receive."""
    keep = {name.strip() for name in env.get(KEEP_ENV_VAR, "").split(",")}
    return sorted(
        name
        for name, value in env.items()
        if name not in keep and (CREDENTIAL_NAME.search(name) or CREDENTIAL_URL.search(value))
    )


def list_snapshot_files(source_root: Path, deadline: float | None = None) -> list[Path]:
    resolved_root = source_root.resolve()
    git_dir = source_root / ".git"
    if git_dir.exists():
        try:
            proc = subprocess.run(
                ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                cwd=source_root,
                capture_output=True,
                check=True,
                timeout=None if deadline is None else max(deadline - time.monotonic(), 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("deadline exceeded while listing files") from exc
        raw_entries = [p for p in proc.stdout.split(b"\x00") if p]
        files: list[Path] = []
        seen: set[Path] = set()
        for raw in raw_entries:
            rel = Path(os.fsdecode(raw))
            if rel in seen or is_excluded(rel):
                continue
            full = source_root / rel
            if not full.exists() and not full.is_symlink():
                continue
            if full.is_symlink():
                try:
                    resolved = full.resolve(strict=False)
                except OSError:
                    continue
                if any(part in EXCLUDED_DIR_NAMES for part in resolved.parts):
                    continue
                if not resolved.is_relative_to(resolved_root):
                    continue
            if full.is_dir() and not full.is_symlink():
                continue
            seen.add(rel)
            files.append(rel)
        return files

    files = []
    for root, dirs, filenames in os.walk(source_root):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIR_NAMES]
        root_path = Path(root)
        for fname in filenames:
            rel = (root_path / fname).relative_to(source_root)
            if is_excluded(rel):
                continue
            full = source_root / rel
            if full.is_symlink():
                try:
                    resolved = full.resolve(strict=False)
                except OSError:
                    continue
                if any(part in EXCLUDED_DIR_NAMES for part in resolved.parts):
                    continue
                if not resolved.is_relative_to(resolved_root):
                    continue
            files.append(rel)
    return files


def allocate_scratch_dir(source_root: Path, dest_root: Path | None = None) -> Path:
    resolved_src = source_root.resolve()
    if dest_root is None:
        raw_tmp = os.environ.get("MUTATION_TMPDIR") or tempfile.gettempdir()
        base_tmp = validate_dest_outside_source(resolved_src, Path(raw_tmp))
        base_tmp.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix="mutation-scratch-", dir=base_tmp))

    validated = validate_dest_outside_source(resolved_src, dest_root)
    validated.mkdir(parents=True, exist_ok=True)
    if any(validated.iterdir()):
        raise ValueError(f"snapshot destination {validated} must be empty")
    return validated


def populate_snapshot(
    source_root: Path,
    dest_root: Path,
    deadline: float | None = None,
) -> None:
    resolved_src = source_root.resolve()
    resolved_dst = dest_root.resolve()

    for rel in list_snapshot_files(resolved_src, deadline):
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("deadline exceeded during scratch snapshot copy")
        src = resolved_src / rel
        dst = resolved_dst / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_symlink():
            # Rebase every in-repo symlink (including absolute ones) to a relative
            # target inside dest_root so scratch never retains a write path to source.
            target_resolved = src.resolve(strict=False)
            if not target_resolved.is_relative_to(resolved_src):
                continue
            target_rel = target_resolved.relative_to(resolved_src)
            if is_excluded(target_rel):
                continue
            rebased_target = os.path.relpath(resolved_dst / target_rel, dst.parent)
            os.symlink(rebased_target, dst)
        else:
            shutil.copy2(src, dst)


def create_snapshot(source_root: Path, dest_root: Path | None = None) -> Path:
    resolved_src = source_root.resolve()
    scratch_dir = allocate_scratch_dir(resolved_src, dest_root)
    try:
        populate_snapshot(resolved_src, scratch_dir)
    except BaseException:
        if dest_root is None:
            remove_tree_with_retry(scratch_dir)
        raise
    return scratch_dir


def remove_tree_with_retry(
    path: Path,
    attempts: int = RMTREE_RETRIES,
    delay_s: float = RMTREE_RETRY_DELAY_SECONDS,
) -> None:
    """Retry rmtree briefly to handle teardown races with exiting child processes."""
    for attempt in range(attempts):
        if not path.exists():
            return
        try:
            shutil.rmtree(path)
            return
        except OSError:
            if attempt + 1 < attempts:
                time.sleep(delay_s)
    shutil.rmtree(path, ignore_errors=True)


def terminate_process_group(pgid: int, child: subprocess.Popen[bytes] | None) -> None:
    """Terminate the entire child process group, even if the group leader exited."""
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        return

    if child is not None and child.poll() is None:
        try:
            child.wait(timeout=TERM_WAIT_SECONDS)
        except subprocess.TimeoutExpired:
            pass

    # Wait briefly for any remaining non-leader workers in the process group.
    for _ in range(GROUP_POLL_ATTEMPTS):
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return
        time.sleep(GROUP_POLL_DELAY_SECONDS)

    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        return
    if child is not None and child.poll() is None:
        try:
            child.wait(timeout=KILL_WAIT_SECONDS)
        except subprocess.TimeoutExpired:
            pass


def run_in_scratch(
    source_root: Path,
    command: list[str],
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    keep: bool = False,
) -> int:
    deadline = time.monotonic() + timeout_seconds
    scratch_dir = allocate_scratch_dir(source_root)
    child: subprocess.Popen[bytes] | None = None
    pgid: int | None = None
    interrupted = False

    def handle_signal(signum: int, _frame: object) -> None:
        nonlocal interrupted
        interrupted = True
        if pgid is not None:
            terminate_process_group(pgid, child)
        if not keep:
            remove_tree_with_retry(scratch_dir)
        sys.exit(EXIT_SIGNAL_BASE + signum)

    prev_int = signal.signal(signal.SIGINT, handle_signal)
    prev_term = signal.signal(signal.SIGTERM, handle_signal)

    removed = credential_names(os.environ)
    if removed:
        print(
            f"mutation-scratch: removed credential-like variables: {', '.join(removed)} "
            f"(set {KEEP_ENV_VAR} to keep)",
            file=sys.stderr,
        )
    env = os.environ.copy()
    for name in removed:
        del env[name]
    env["MUTATION_SCRATCH_DIR"] = str(scratch_dir)
    env["MUTATION_SOURCE_REPO"] = str(source_root.resolve())

    try:
        try:
            populate_snapshot(source_root, scratch_dir, deadline=deadline)
        except TimeoutError:
            print(
                f"mutation-scratch: timed out after {timeout_seconds}s during snapshot copy",
                file=sys.stderr,
            )
            return EXIT_TIMEOUT

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            print(
                f"mutation-scratch: timed out after {timeout_seconds}s before launching command",
                file=sys.stderr,
            )
            return EXIT_TIMEOUT

        child = subprocess.Popen(
            command,
            cwd=scratch_dir,
            env=env,
            start_new_session=True,
        )
        pgid = child.pid
        try:
            rc = child.wait(timeout=remaining)
            terminate_process_group(pgid, child)
            return rc
        except subprocess.TimeoutExpired:
            print(
                f"mutation-scratch: timed out after {timeout_seconds}s; terminating child group",
                file=sys.stderr,
            )
            terminate_process_group(pgid, child)
            return EXIT_TIMEOUT
    finally:
        signal.signal(signal.SIGINT, prev_int)
        signal.signal(signal.SIGTERM, prev_term)
        if pgid is not None and not interrupted:
            terminate_process_group(pgid, child)
        if not keep and not interrupted:
            remove_tree_with_retry(scratch_dir)


def parse_args(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    if "--" in argv:
        sep_idx = argv.index("--")
        head, tail = argv[:sep_idx], argv[sep_idx + 1 :]
    else:
        head, tail = argv, []

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)

    p_snap = sub.add_parser("snapshot", help="Create a scratch snapshot and print its path")
    p_snap.add_argument("source", type=Path)
    p_snap.add_argument("--dest", type=Path, default=None)

    p_run = sub.add_parser("run", help="Snapshot repo, run command inside scratch, and clean up")
    p_run.add_argument("source", type=Path)
    p_run.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    p_run.add_argument("--keep", action="store_true", help="Keep scratch dir after exit (debug)")

    args = parser.parse_args(head)
    if args.mode == "run" and not tail:
        parser.error("run requires a command after --")
    return args, tail


def main(argv: list[str] | None = None) -> int:
    args, command = parse_args(sys.argv[1:] if argv is None else argv)
    if args.mode == "snapshot":
        out = create_snapshot(args.source, args.dest)
        print(out)
        return 0
    return run_in_scratch(args.source, command, timeout_seconds=args.timeout, keep=args.keep)


if __name__ == "__main__":
    raise SystemExit(main())
