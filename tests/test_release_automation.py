"""Tests for development release preparation and main publication safeguards."""

import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = (
    Path(__file__).parents[1]
    / ".github"
    / "scripts"
    / "release_automation.py"
)
SPEC = importlib.util.spec_from_file_location("release_automation", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
release_automation = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release_automation)


class ReleaseAutomationTests(unittest.TestCase):
    """Verify version arithmetic, notes, changelog, and stable PR identity."""

    def test_increment_supports_only_the_three_recommendations(self) -> None:
        base = release_automation.parse_version("0.2.0")
        self.assertEqual(release_automation.increment(base, "patch"), "0.2.1")
        self.assertEqual(release_automation.increment(base, "minor"), "0.3.0")
        self.assertEqual(release_automation.increment(base, "major"), "1.0.0")
        with self.assertRaises(ValueError):
            release_automation.increment(base, "1.0.0")
        with self.assertRaises(ValueError):
            release_automation.parse_version("v0.2.0")

    def test_notes_are_concise_plain_bullets(self) -> None:
        notes = "- Makes it easier to choose a heating mode.\n- Improves setup guidance."
        self.assertEqual(release_automation.validate_notes(notes), notes)
        with self.assertRaisesRegex(ValueError, "format or safety"):
            release_automation.validate_notes("- <script>unsafe</script>")
        with self.assertRaisesRegex(ValueError, "format or safety"):
            release_automation.validate_notes("- `technical detail`")
        with self.assertRaisesRegex(ValueError, "format or safety"):
            release_automation.validate_notes("A summary without a bullet.")

    def test_changelog_prepends_candidate_and_preserves_release_history(self) -> None:
        previous = (
            "# Changelog\n\n## [0.2.0]\n\n- Improves heating controls.\n"
            "\n## [0.1.0]\n\n- Adds the integration."
        )
        changelog = release_automation.format_changelog(
            "0.2.1", "- Makes setup easier.", previous
        )
        self.assertTrue(changelog.startswith(
            "# Changelog\n\n## [0.2.1]\n\n- Makes setup easier."
        ))
        self.assertIn("## [0.2.0]\n\n- Improves heating controls.", changelog)
        self.assertEqual(
            release_automation.changelog_notes(changelog, "0.2.1"),
            "- Makes setup easier.",
        )

    def test_changelog_rejects_missing_or_malformed_top_entry(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "does not start"):
            release_automation.changelog_notes(
                "# Changelog\n\n## [0.2.0]\n\n- Old note.", "0.2.1"
            )
        with self.assertRaisesRegex(RuntimeError, "Invalid notes"):
            release_automation.changelog_notes(
                "# Changelog\n\n## [0.2.1]\n\nNot a bullet.", "0.2.1"
            )

    def test_readme_version_is_updated_once(self) -> None:
        readme = (
            "# Solar Heating\n\n<!-- solar-heating-version -->\n"
            "**Integration version:** `0.2.0`\n"
        )
        self.assertIn(
            "**Integration version:** `0.2.1`",
            release_automation.update_readme_version(readme, "0.2.1"),
        )
        with self.assertRaisesRegex(RuntimeError, "exactly one"):
            release_automation.update_readme_version("# Solar Heating\n", "0.2.1")

    def test_squash_release_boundary_matches_exact_version_commit(self) -> None:
        history = [
            "new\tfeat: add a new option",
            "release\tchore(release-preparation): v0.2.1",
            "old\tchore(release-preparation): v0.2.0",
        ]
        self.assertEqual(
            release_automation.release_boundary(
                history, "chore(release-preparation): v0.2.1"
            ),
            "release",
        )
        self.assertIsNone(
            release_automation.release_boundary(
                history, "chore(release-preparation): v0.3.0"
            )
        )

    def test_pr_matching_requires_the_exact_head_and_base_repository(self) -> None:
        local_pr = {
            "author": {"login": "github-actions[bot]"},
            "headRefName": "dev",
            "headRepositoryOwner": {"login": "Bodefrei"},
            "headRepository": {"name": "ha-solar-heating"},
            "isCrossRepository": False,
        }
        fork_pr = {
            **local_pr,
            "headRepositoryOwner": {"login": "another-owner"},
            "isCrossRepository": True,
        }
        self.assertTrue(
            release_automation.is_same_repository_pr(
                local_pr, "Bodefrei/ha-solar-heating"
            )
        )
        self.assertFalse(
            release_automation.is_same_repository_pr(
                fork_pr, "Bodefrei/ha-solar-heating"
            )
        )
        self.assertTrue(
            release_automation.is_automated_release_proposal(
                {
                    **local_pr,
                    "headRefName": "automation/solar-heating-release-123-1",
                },
                "Bodefrei/ha-solar-heating",
            )
        )
        self.assertFalse(
            release_automation.is_automated_release_proposal(
                {
                    **fork_pr,
                    "headRefName": "automation/solar-heating-release-123-1",
                },
                "Bodefrei/ha-solar-heating",
            )
        )

    def test_squash_release_sync_excludes_released_work_from_next_notes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            remote = root / "origin.git"
            work = root / "work"
            work.mkdir()

            def run_git(*args: str, cwd: Path = work) -> str:
                result = subprocess.run(
                    ["git", *args],
                    cwd=cwd,
                    check=True,
                    capture_output=True,
                    text=True,
                )
                return result.stdout.strip()

            run_git("init", "--bare", str(remote))
            run_git("init")
            run_git("checkout", "-b", "main")
            run_git("config", "user.name", "Test")
            run_git("config", "user.email", "test@example.invalid")
            (work / "base.txt").write_text("base\n", encoding="utf-8")
            run_git("add", "base.txt")
            run_git("commit", "-m", "chore: base")
            run_git("remote", "add", "origin", str(remote))
            run_git("push", "-u", "origin", "main")
            run_git("checkout", "-b", "dev")

            released_files = {
                "released_feature/feature.txt": "released feature\n",
                "custom_components/solar_heating/manifest.json": '{"version":"0.2.1"}\n',
                "CHANGELOG.md": "# Changelog\n\n## [0.2.1]\n\n- Adds a feature.\n",
            }
            for name, contents in released_files.items():
                path = work / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(contents, encoding="utf-8")
            run_git("add", ".")
            run_git("commit", "-m", "feat: released behavior")
            run_git("commit", "--allow-empty", "-m",
                    "chore(release-preparation): v0.2.1")
            run_git("push", "-u", "origin", "dev")

            run_git("checkout", "main")
            for name, contents in released_files.items():
                path = work / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(contents, encoding="utf-8")
            run_git("add", ".")
            run_git("commit", "-m", "Squash release v0.2.1")
            run_git("tag", "-a", "v0.2.1", "-m", "Release v0.2.1")
            run_git("push", "origin", "main", "v0.2.1")

            run_git("checkout", "dev")
            with (
                patch.object(release_automation, "ROOT", work),
                patch.dict("os.environ", {"RELEASE_TAG": "v0.2.1"}),
            ):
                release_automation.sync_dev_with_main()

            self.assertEqual(
                run_git("log", "-1", "--format=%s"),
                "chore(release-sync): v0.2.1",
            )
            (work / "new_feature").mkdir()
            (work / "new_feature/new.txt").write_text("new behavior\n", encoding="utf-8")
            run_git("add", "new_feature/new.txt")
            run_git("commit", "-m", "feat: new behavior")
            run_git("push", "origin", "dev")
            run_git(
                "fetch",
                "origin",
                "refs/heads/main:refs/remotes/origin/main",
                "refs/heads/dev:refs/remotes/origin/dev",
            )
            with patch.object(release_automation, "ROOT", work):
                subjects, changed_areas = release_automation.release_history(
                    ((0, 2, 1), "v0.2.1")
                )
            self.assertEqual(subjects, ["feat: new behavior"])
            self.assertEqual(changed_areas, "new_feature: 1 file(s)")

    def test_sync_conflict_fails_without_pushing_dev(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            remote = root / "origin.git"
            work = root / "work"
            work.mkdir()

            def run_git(*args: str, cwd: Path = work) -> str:
                result = subprocess.run(
                    ["git", *args],
                    cwd=cwd,
                    check=True,
                    capture_output=True,
                    text=True,
                )
                return result.stdout.strip()

            run_git("init", "--bare", str(remote))
            run_git("init")
            run_git("checkout", "-b", "main")
            run_git("config", "user.name", "Test")
            run_git("config", "user.email", "test@example.invalid")
            (work / "shared.txt").write_text("base\n", encoding="utf-8")
            run_git("add", "shared.txt")
            run_git("commit", "-m", "chore: base")
            run_git("remote", "add", "origin", str(remote))
            run_git("push", "-u", "origin", "main")
            run_git("checkout", "-b", "dev")
            (work / "shared.txt").write_text("dev change\n", encoding="utf-8")
            run_git("commit", "-am", "feat: dev change")
            run_git("push", "-u", "origin", "dev")
            run_git("checkout", "main")
            (work / "shared.txt").write_text("main change\n", encoding="utf-8")
            run_git("commit", "-am", "fix: main change")
            run_git("push", "origin", "main")
            remote_dev_before = run_git(
                "ls-remote", "origin", "refs/heads/dev"
            ).split()[0]

            with (
                patch.object(release_automation, "ROOT", work),
                patch.dict("os.environ", {"RELEASE_TAG": "v0.2.1"}),
            ):
                with self.assertRaisesRegex(RuntimeError, "no dev update was pushed"):
                    release_automation.sync_dev_with_main()
                with self.assertRaisesRegex(RuntimeError, "does not contain"):
                    release_automation.release_history(
                        ((0, 2, 1), "v0.2.1")
                    )

            remote_dev_after = run_git(
                "ls-remote", "origin", "refs/heads/dev"
            ).split()[0]
            self.assertEqual(remote_dev_after, remote_dev_before)
            self.assertEqual(run_git("status", "--porcelain"), "")

    def test_only_legacy_workflow_proposals_are_identified(self) -> None:
        automated = {
            "author": {"login": "github-actions[bot]"},
            "headRefName": "automation/solar-heating-release-123-1",
            "headRepositoryOwner": {"login": "Bodefrei"},
            "headRepository": {"name": "ha-solar-heating"},
            "isCrossRepository": False,
        }
        user_pr = {
            **automated,
            "author": {"login": "octocat"},
        }
        unrelated_bot_pr = {
            **automated,
            "author": {"login": "github-actions[bot]"},
            "headRefName": "feature/solar-heating",
        }
        self.assertTrue(
            release_automation.is_automated_release_proposal(
                automated, "Bodefrei/ha-solar-heating"
            )
        )
        self.assertFalse(
            release_automation.is_automated_release_proposal(
                user_pr, "Bodefrei/ha-solar-heating"
            )
        )
        self.assertFalse(
            release_automation.is_automated_release_proposal(
                unrelated_bot_pr, "Bodefrei/ha-solar-heating"
            )
        )


if __name__ == "__main__":
    unittest.main()
