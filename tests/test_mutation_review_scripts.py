#!/usr/bin/env python3
"""Automated tests for mutation-review helper scripts."""

from __future__ import annotations

import configparser
import os
import signal
import subprocess
import tempfile
import time
import tomllib
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "mutation-review" / "scripts"
SNAPSHOT_SCRIPT = SCRIPTS_DIR / "scratch_snapshot.py"
PYTHON_RUNNER = SCRIPTS_DIR / "run_python.sh"
TS_RUNNER = SCRIPTS_DIR / "run_ts_jest.sh"
KOTLIN_RUNNER = SCRIPTS_DIR / "run_kotlin_maven.sh"


def init_sample_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)


def write_stub(tmp_path: Path, name: str, body: str) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / name
    stub.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    stub.chmod(0o755)
    return bin_dir


class ScratchSnapshotTests(unittest.TestCase):
    def test_snapshot_fidelity_exclusions_and_rebased_symlinks(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mutation-test-") as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            outside = tmp_path / "outside.txt"
            outside.write_text("secret-outside", encoding="utf-8")

            init_sample_repo(repo)
            (repo / "tracked.txt").write_text("v1", encoding="utf-8")
            (repo / "staged.txt").write_text("s1", encoding="utf-8")
            (repo / "deleted.txt").write_text("gone", encoding="utf-8")
            (repo / ".env").write_text("API_KEY=secret", encoding="utf-8")
            (repo / ".env.local").write_text("DB_PASS=secret", encoding="utf-8")
            (repo / "cert.pem").write_text("PEM", encoding="utf-8")
            (repo / "mutants").mkdir()
            (repo / "mutants" / "keep.txt").write_text("preexisting", encoding="utf-8")
            (repo / "pgdata").mkdir()
            (repo / "pgdata" / "data.bin").write_text("db", encoding="utf-8")
            (repo / ".venv" / "bin").mkdir(parents=True)
            (repo / ".venv" / "bin" / "python").write_text("fake", encoding="utf-8")
            nested = repo / "apps" / "(authenticated)" / "[id]"
            nested.mkdir(parents=True)
            (nested / "page.ts").write_text("export const x = 1;\n", encoding="utf-8")

            subprocess.run(
                ["git", "add", "tracked.txt", "staged.txt", "deleted.txt", "apps"],
                cwd=repo,
                check=True,
            )
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

            # Unstaged edit, staged edit, deletion, untracked file, relative/absolute/escaping symlinks
            (repo / "tracked.txt").write_text("v2-unstaged", encoding="utf-8")
            (repo / "staged.txt").write_text("s2-staged", encoding="utf-8")
            subprocess.run(["git", "add", "staged.txt"], cwd=repo, check=True)
            (repo / "deleted.txt").unlink()
            (repo / "new_untracked.txt").write_text("hello", encoding="utf-8")
            os.symlink("tracked.txt", repo / "safe_link.txt")
            os.symlink(str((repo / "tracked.txt").resolve()), repo / "abs_inrepo_link.txt")
            os.symlink(str(outside), repo / "escape_link.txt")
            os.symlink(".venv/bin/python", repo / "venv_link")

            snap_path = Path(
                subprocess.check_output(
                    ["python3", "-B", str(SNAPSHOT_SCRIPT), "snapshot", str(repo)],
                    text=True,
                ).strip()
            )
            try:
                self.assertEqual((snap_path / "tracked.txt").read_text(encoding="utf-8"), "v2-unstaged")
                self.assertEqual((snap_path / "staged.txt").read_text(encoding="utf-8"), "s2-staged")
                self.assertFalse((snap_path / "deleted.txt").exists())
                self.assertEqual((snap_path / "new_untracked.txt").read_text(encoding="utf-8"), "hello")
                self.assertTrue((snap_path / "apps" / "(authenticated)" / "[id]" / "page.ts").is_file())
                self.assertTrue((snap_path / "safe_link.txt").is_symlink())

                # Absolute in-repo symlink must be rebased inside scratch; writing via it must NOT touch source.
                rebased = snap_path / "abs_inrepo_link.txt"
                self.assertTrue(rebased.is_symlink())
                self.assertTrue(rebased.resolve().is_relative_to(snap_path.resolve()))
                rebased.write_text("mutated-in-scratch", encoding="utf-8")
                self.assertEqual((repo / "tracked.txt").read_text(encoding="utf-8"), "v2-unstaged")

                self.assertFalse((snap_path / "escape_link.txt").exists())
                self.assertFalse((snap_path / "venv_link").exists())
                self.assertFalse((snap_path / ".env").exists())
                self.assertFalse((snap_path / ".env.local").exists())
                self.assertFalse((snap_path / "cert.pem").exists())
                self.assertFalse((snap_path / "mutants").exists())
                self.assertFalse((snap_path / "pgdata").exists())
                self.assertFalse((snap_path / ".venv").exists())
                self.assertFalse((snap_path / ".git").exists())
            finally:
                subprocess.run(["rm", "-rf", str(snap_path)], check=True)

    def test_rejects_scratch_inside_source_repo(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mutation-tmpdir-") as tmp:
            repo = Path(tmp) / "repo"
            init_sample_repo(repo)
            (repo / "a.txt").write_text("ok", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

            env = os.environ.copy()
            env["MUTATION_TMPDIR"] = str(repo / "nested-tmp")
            proc = subprocess.run(
                ["python3", "-B", str(SNAPSHOT_SCRIPT), "snapshot", str(repo)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("must be outside source repo", proc.stderr)
            self.assertFalse((repo / "nested-tmp").exists())

    def test_option_order_before_and_after_source(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mutation-opt-") as tmp:
            repo = Path(tmp) / "repo"
            init_sample_repo(repo)
            (repo / "a.txt").write_text("ok", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

            rc1 = subprocess.run(
                ["python3", "-B", str(SNAPSHOT_SCRIPT), "run", "--timeout", "10", str(repo), "--", "true"],
                check=False,
            ).returncode
            rc2 = subprocess.run(
                ["python3", "-B", str(SNAPSHOT_SCRIPT), "run", str(repo), "--timeout", "10", "--", "true"],
                check=False,
            ).returncode
            self.assertEqual(rc1, 0)
            self.assertEqual(rc2, 0)

    def test_sigint_timeout_and_orphan_worker_cleanup(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mutation-sig-") as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            init_sample_repo(repo)
            (repo / "a.txt").write_text("ok", encoding="utf-8")
            (repo / "mutants").mkdir()
            (repo / "mutants" / "keep.txt").write_text("source-preserved", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

            # SIGINT test
            marker = tmp_path / "scratch_sig.txt"
            worker_pid_file = tmp_path / "worker.pid"
            proc = subprocess.Popen(
                [
                    "python3",
                    "-B",
                    str(SNAPSHOT_SCRIPT),
                    "run",
                    str(repo),
                    "--timeout",
                    "30",
                    "--",
                    "sh",
                    "-c",
                    f'echo "$MUTATION_SCRATCH_DIR" > "{marker}"; sleep 30 & echo $! > "{worker_pid_file}"; wait',
                ],
            )
            for _ in range(50):
                if worker_pid_file.exists() and worker_pid_file.read_text(encoding="utf-8").strip():
                    break
                time.sleep(0.05)
            scratch_dir = Path(marker.read_text(encoding="utf-8").strip())
            worker_pid = int(worker_pid_file.read_text(encoding="utf-8").strip())
            self.assertTrue(scratch_dir.exists())
            proc.send_signal(signal.SIGINT)
            rc = proc.wait(timeout=5)
            self.assertEqual(rc, 130)
            self.assertFalse(scratch_dir.exists())
            self.assertTrue((repo / "mutants" / "keep.txt").exists())
            with self.assertRaises(ProcessLookupError):
                os.kill(worker_pid, 0)

            # Timeout test
            marker_to = tmp_path / "scratch_to.txt"
            rc_to = subprocess.run(
                [
                    "python3",
                    "-B",
                    str(SNAPSHOT_SCRIPT),
                    "run",
                    str(repo),
                    "--timeout",
                    "1",
                    "--",
                    "sh",
                    "-c",
                    f'echo "$MUTATION_SCRATCH_DIR" > "{marker_to}"; sleep 30',
                ],
                stderr=subprocess.DEVNULL,
                check=False,
            ).returncode
            self.assertEqual(rc_to, 124)
            scratch_to = Path(marker_to.read_text(encoding="utf-8").strip())
            self.assertFalse(scratch_to.exists())
            self.assertTrue((repo / "mutants" / "keep.txt").exists())

            # Leader exits while background child worker is still running -> process group must be terminated.
            orphan_pid_file = tmp_path / "orphan.pid"
            rc_orphan = subprocess.run(
                [
                    "python3",
                    "-B",
                    str(SNAPSHOT_SCRIPT),
                    "run",
                    str(repo),
                    "--timeout",
                    "10",
                    "--",
                    "sh",
                    "-c",
                    f'sleep 30 >/dev/null 2>&1 & echo $! > "{orphan_pid_file}"; exit 0',
                ],
                check=False,
            ).returncode
            self.assertEqual(rc_orphan, 0)
            orphan_pid = int(orphan_pid_file.read_text(encoding="utf-8").strip())
            time.sleep(0.2)
            with self.assertRaises(ProcessLookupError):
                os.kill(orphan_pid, 0)

    def test_private_keys_excluded_and_certificates_copied(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mutation-keys-") as tmp:
            repo = Path(tmp) / "repo"
            dest = Path(tmp) / "dest"
            init_sample_repo(repo)
            for name in ("id_rsa", "id_ed25519", "store.jks", "ca.crt", ".npmrc"):
                (repo / name).write_text("x", encoding="utf-8")
            subprocess.run(["git", "add", "id_rsa", "ca.crt"], cwd=repo, check=True)
            command = ["python3", "-B", str(SNAPSHOT_SCRIPT), "snapshot", str(repo), "--dest", str(dest)]

            subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
            self.assertEqual({p.name for p in dest.iterdir()}, {"ca.crt", ".npmrc"})

            # A second run must not overwrite the existing files.
            (dest / "ca.crt").write_text("keep", encoding="utf-8")
            again = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertNotEqual(again.returncode, 0)
            self.assertIn("must be empty", again.stderr)
            self.assertEqual((dest / "ca.crt").read_text(encoding="utf-8"), "keep")

    def test_credential_variables_removed_unless_kept(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mutation-env-") as tmp:
            repo = Path(tmp) / "repo"
            init_sample_repo(repo)
            env = {
                "PATH": os.environ["PATH"],
                "HOME": tmp,
                "JAVA_HOME": "/jdk",
                "TOKENIZERS_PARALLELISM": "false",
                "AWS_ACCESS_KEY_ID": "canary-value",
                "GITHUB_TOKEN": "canary-value",
                "PGPASSWORD": "canary-value",
                "DATABASE_URL": "postgres://user:canary-value@host/db",
                "NODE_AUTH_TOKEN": "needed",
                "MUTATION_KEEP_ENV": "NODE_AUTH_TOKEN",
            }
            proc = subprocess.run(
                ["python3", "-B", str(SNAPSHOT_SCRIPT), "run", str(repo), "--", "env"],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            names = {line.split("=", 1)[0] for line in proc.stdout.splitlines()}
            self.assertLessEqual({"HOME", "JAVA_HOME", "TOKENIZERS_PARALLELISM", "NODE_AUTH_TOKEN"}, names)
            self.assertFalse({"AWS_ACCESS_KEY_ID", "GITHUB_TOKEN", "PGPASSWORD", "DATABASE_URL"} & names)
            self.assertIn("GITHUB_TOKEN", proc.stderr)
            self.assertNotIn("canary-value", proc.stdout + proc.stderr)

    def test_file_listing_honors_deadline(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mutation-slow-git-") as tmp:
            repo = Path(tmp) / "repo"
            init_sample_repo(repo)
            stub = write_stub(Path(tmp), "git", "exec sleep 30")
            start = time.monotonic()
            proc = subprocess.run(
                ["python3", "-B", str(SNAPSHOT_SCRIPT), "run", str(repo), "--timeout", "1", "--", "true"],
                env={**os.environ, "PATH": f"{stub}:{os.environ['PATH']}"},
                stderr=subprocess.DEVNULL,
                check=False,
            )
            self.assertEqual(proc.returncode, 124)
            self.assertLess(time.monotonic() - start, 10)

    def test_kotlin_runner_rejects_arguments_outside_allowlist(self) -> None:
        for arg in ("-f/tmp/pom.xml", "-s/tmp/settings.xml", "-DskipTests", "-Dtest=Other", "deploy", "-P"):
            with self.subTest(arg=arg):
                proc = subprocess.run(
                    ["bash", str(KOTLIN_RUNNER), "/unused", "FooKt", "FooTest", "--", "-o", arg],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 2)
                self.assertIn("refusing Maven option", proc.stderr)

    def test_kotlin_baseline_requires_executed_tests(self) -> None:
        report = (
            "mkdir -p target/surefire-reports; "
            "echo '<testsuite tests=\"2\" skipped=\"{skipped}\"/>' > target/surefire-reports/TEST-Foo.xml"
        )
        for body, ran in (("exit 0", False), (report.format(skipped=2), False), (report.format(skipped=1), True)):
            with self.subTest(body=body), tempfile.TemporaryDirectory(prefix="mutation-mvn-") as tmp:
                repo = Path(tmp) / "repo"
                init_sample_repo(repo)
                (repo / "pom.xml").write_text("<project/>", encoding="utf-8")
                stub = write_stub(Path(tmp), "mvn", body)
                proc = subprocess.run(
                    ["bash", str(KOTLIN_RUNNER), str(repo), "FooKt", "FooTest", "--", "-Pci"],
                    env={**os.environ, "PATH": f"{stub}:{os.environ['PATH']}"},
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual("baseline ran no tests" in proc.stderr, not ran, proc.stderr)
                self.assertEqual("=== 2. PITest" in proc.stdout, ran, proc.stdout)

    def run_python_runner_with_config(self, name: str, content: str) -> str:
        """Return the config file as mutmut would see it."""
        with tempfile.TemporaryDirectory(prefix="mutation-cfg-") as tmp:
            repo = Path(tmp) / "repo"
            init_sample_repo(repo)
            (repo / name).write_text(content, encoding="utf-8")
            (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
            captured = Path(tmp) / "captured"
            stub = write_stub(Path(tmp), "uv", f'cp {name} "{captured}"')
            subprocess.run(
                ["bash", str(PYTHON_RUNNER), str(repo), "a.py", "a.py"],
                env={**os.environ, "PATH": f"{stub}:{os.environ['PATH']}"},
                capture_output=True,
                check=False,
            )
            return captured.read_text(encoding="utf-8")

    def test_python_runner_keeps_mutmut_settings_in_pyproject(self) -> None:
        text = self.run_python_runner_with_config(
            "pyproject.toml",
            '[tool.mutmut]\nalso_copy = [\n  "fixtures",\n]\ndo_not_mutate_patterns = ["log\\\\.debug"]\n'
            'only_mutate = ["old.py"]\ntests_dir = ["all"]\n\n[tool.other]\nx = 1\n',
        )
        tool = tomllib.loads(text)["tool"]
        self.assertEqual(tool["mutmut"]["also_copy"], ["fixtures"])
        self.assertEqual(tool["mutmut"]["do_not_mutate_patterns"], ["log\\.debug"])
        self.assertEqual(tool["mutmut"]["only_mutate"], ["a.py"])
        self.assertNotIn("tests_dir", tool["mutmut"])
        self.assertEqual(tool["other"], {"x": 1})

    def test_python_runner_keeps_mutmut_settings_in_setup_cfg(self) -> None:
        parser = configparser.ConfigParser()
        parser.read_string(
            self.run_python_runner_with_config(
                "setup.cfg",
                "[mutmut]\nalso_copy =\n    fixtures\nonly_mutate = old.py\ntests_dir = all\n\n[other]\nx = 1\n",
            )
        )
        self.assertEqual(parser["mutmut"]["also_copy"].strip(), "fixtures")
        self.assertEqual(parser["mutmut"]["only_mutate"], "a.py")
        self.assertNotIn("tests_dir", parser["mutmut"])
        self.assertEqual(parser["other"]["x"], "1")

    def test_runner_safety_guards(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mutation-guard-") as tmp:
            repo = Path(tmp) / "repo"
            init_sample_repo(repo)
            (repo / "a.txt").write_text("ok", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

            # Kotlin runner refuses Maven -f redirect flag
            proc_k = subprocess.run(
                ["bash", str(KOTLIN_RUNNER), str(repo), "FooKt", "FooTest", "--", "-f", "/tmp/pom.xml"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_k.returncode, 2)
            self.assertIn("refusing Maven option", proc_k.stderr)

            # Python runner refuses absolute target path
            proc_p = subprocess.run(
                ["bash", str(PYTHON_RUNNER), str(repo), "/etc/passwd", "tests/test_a.py"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc_p.returncode, 0)
            self.assertIn("must be a relative path", proc_p.stderr)

            # Provide a minimal stub Stryker installation under a temp HOME so
            # argument validation tests do not depend on machine-global tooling.
            fake_home = Path(tmp) / "fake-home"
            stryker_nm = fake_home / ".local" / "share" / "mutation-tools" / "stryker" / "node_modules"
            (stryker_nm / ".bin").mkdir(parents=True)
            (stryker_nm / ".bin" / "stryker").write_text("#!/bin/sh\n", encoding="utf-8")
            for pkg in ("core", "jest-runner"):
                pkg_dir = stryker_nm / "@stryker-mutator" / pkg
                pkg_dir.mkdir(parents=True)
                (pkg_dir / "package.json").write_text(
                    f'{{"name": "@stryker-mutator/{pkg}", "version": "10.1.1"}}\n',
                    encoding="utf-8",
                )
            ts_env = {**os.environ, "HOME": str(fake_home)}

            # TypeScript runner refuses absolute app path
            proc_t = subprocess.run(
                ["bash", str(TS_RUNNER), str(repo), "/tmp", "src/a.ts", "src/a.spec.ts"],
                capture_output=True,
                text=True,
                env=ts_env,
                check=False,
            )
            self.assertNotEqual(proc_t.returncode, 0)
            self.assertIn("must be a relative path", proc_t.stderr)

            # Multi-target validation: second CSV entry escaping scratch or empty entry rejected
            proc_p2 = subprocess.run(
                ["bash", str(PYTHON_RUNNER), str(repo), "a.txt,../escape.py", "a.txt"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc_p2.returncode, 0)
            self.assertIn("escapes scratch", proc_p2.stderr)

            proc_t2 = subprocess.run(
                ["bash", str(TS_RUNNER), str(repo), ".", "a.txt,", "a.txt"],
                capture_output=True,
                text=True,
                env=ts_env,
                check=False,
            )
            self.assertNotEqual(proc_t2.returncode, 0)
            self.assertIn("empty path entry", proc_t2.stderr)

            proc_k2 = subprocess.run(
                ["bash", str(KOTLIN_RUNNER), str(repo), "FooKt,", "FooTest"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc_k2.returncode, 0)
            self.assertIn("empty entries", proc_k2.stderr)


if __name__ == "__main__":
    unittest.main()
