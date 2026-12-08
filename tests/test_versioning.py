#!/usr/bin/env python3
"""Unit tests for .github/scripts/versioning.py."""

from __future__ import annotations

import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / ".github" / "scripts" / "versioning.py"

SPEC = importlib.util.spec_from_file_location("versioning", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
versioning = importlib.util.module_from_spec(SPEC)
import sys

sys.modules["versioning"] = versioning
SPEC.loader.exec_module(versioning)

BASE_APM = """name: agent-skills
version: 1.0.0
description: Personal AI agent skills.
dependencies:
  apm:
    - owner/repo/skills/alpha#v1.0.0
    - git: owner/bundle
      ref: v2.0.0
      skills:
        - first
        - second
"""


class VersioningTests(unittest.TestCase):
    def test_new_skill_triggers_minor(self) -> None:
        plan = versioning.plan_version(
            [("A", "skills/new-skill/SKILL.md")],
            BASE_APM,
            BASE_APM,
            ["add new skill"],
        )
        self.assertEqual(plan.bump, "minor")
        self.assertEqual(plan.target_version, "1.1.0")
        self.assertTrue(plan.needs_update)

    def test_optional_skill_addition_triggers_minor(self) -> None:
        plan = versioning.plan_version(
            [("A", "optional/extra/SKILL.md")],
            BASE_APM,
            BASE_APM,
            ["add optional skill"],
        )
        self.assertEqual(plan.bump, "minor")
        self.assertEqual(plan.target_version, "1.1.0")
        self.assertTrue(plan.needs_update)

    def test_skill_edit_triggers_patch(self) -> None:
        plan = versioning.plan_version(
            [("M", "skills/review-pr/SKILL.md")],
            BASE_APM,
            BASE_APM,
            ["fix: tighten review checklist"],
        )
        self.assertEqual(plan.bump, "patch")
        self.assertEqual(plan.target_version, "1.0.1")
        self.assertTrue(plan.needs_update)

    def test_skill_asset_edit_triggers_patch(self) -> None:
        plan = versioning.plan_version(
            [("M", "skills/review-pr/references/report-format.md")],
            BASE_APM,
            BASE_APM,
            ["docs: clarify report format"],
        )
        self.assertEqual(plan.bump, "patch")
        self.assertEqual(plan.target_version, "1.0.1")

    def test_deleted_skill_triggers_major(self) -> None:
        plan = versioning.plan_version(
            [("D", "skills/old-skill/SKILL.md")],
            BASE_APM,
            BASE_APM,
            ["chore: remove old skill"],
        )
        self.assertEqual(plan.bump, "major")
        self.assertEqual(plan.target_version, "2.0.0")
        self.assertTrue(plan.needs_update)

    def test_non_catalog_changes_do_not_bump(self) -> None:
        plan = versioning.plan_version(
            [
                ("M", "README.md"),
                ("A", ".github/workflows/release.yml"),
                ("A", "tests/test_versioning.py"),
            ],
            BASE_APM,
            BASE_APM,
            ["feat(ci): add release workflow"],
        )
        self.assertEqual(plan.bump, "none")
        self.assertEqual(plan.target_version, "1.0.0")
        self.assertFalse(plan.needs_update)

    def test_feat_title_escalates_catalog_edit_to_minor(self) -> None:
        plan = versioning.plan_version(
            [("M", "skills/mutation-review/SKILL.md")],
            BASE_APM,
            BASE_APM,
            ["feat(mutation-review): add Go runner"],
        )
        self.assertEqual(plan.bump, "minor")
        self.assertEqual(plan.target_version, "1.1.0")

    def test_breaking_marker_triggers_major(self) -> None:
        plan = versioning.plan_version(
            [("M", "skills/review-pr/SKILL.md")],
            BASE_APM,
            BASE_APM,
            ["refactor!: restructure skill layout"],
        )
        self.assertEqual(plan.bump, "major")
        self.assertEqual(plan.target_version, "2.0.0")

    def test_apm_dependency_changes(self) -> None:
        ref_bump_apm = BASE_APM.replace("#v1.0.0", "#v1.0.1")
        plan = versioning.plan_version([("M", "apm.yml")], BASE_APM, ref_bump_apm, [])
        self.assertEqual(plan.bump, "patch")

        added_skill_apm = BASE_APM + "        - third\n"
        plan = versioning.plan_version([("M", "apm.yml")], BASE_APM, added_skill_apm, [])
        self.assertEqual(plan.bump, "minor")

        removed_skill_apm = BASE_APM.replace("        - second\n", "")
        plan = versioning.plan_version([("M", "apm.yml")], BASE_APM, removed_skill_apm, [])
        self.assertEqual(plan.bump, "major")

        removed_dep_apm = BASE_APM.replace("    - owner/repo/skills/alpha#v1.0.0\n", "")
        plan = versioning.plan_version([("M", "apm.yml")], BASE_APM, removed_dep_apm, [])
        self.assertEqual(plan.bump, "major")

    def test_manual_higher_version_is_preserved(self) -> None:
        manual_major = BASE_APM.replace("version: 1.0.0", "version: 2.0.0")
        plan = versioning.plan_version(
            [("M", "skills/review-pr/SKILL.md")],
            BASE_APM,
            manual_major,
            ["fix: small edit"],
        )
        self.assertEqual(plan.bump, "patch")
        self.assertEqual(plan.target_version, "2.0.0")
        self.assertFalse(plan.needs_update)

    def test_replace_version_preserves_file_structure(self) -> None:
        updated = versioning.replace_version(BASE_APM, "1.2.0")
        self.assertEqual(updated, BASE_APM.replace("version: 1.0.0", "version: 1.2.0"))

    def test_load_git_plan_detects_rename_as_major(self) -> None:
        with tempfile.TemporaryDirectory(prefix="versioning-test-") as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)

            (repo / "apm.yml").write_text(BASE_APM, encoding="utf-8")
            skill_dir = repo / "skills" / "alpha"
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text("# alpha\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=repo, check=True)

            subprocess.run(["git", "checkout", "-q", "-b", "rename-skill"], cwd=repo, check=True)
            subprocess.run(["git", "mv", "skills/alpha", "skills/beta"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "rename alpha to beta"], cwd=repo, check=True)

            plan = versioning.load_git_plan(repo, "main", "HEAD", "rename alpha to beta")
            self.assertEqual(plan.bump, "major")
            self.assertEqual(plan.target_version, "2.0.0")
            self.assertTrue(plan.needs_update)


if __name__ == "__main__":
    unittest.main()
