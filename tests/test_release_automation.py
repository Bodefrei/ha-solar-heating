"""Tests for guarded release-proposal parsing and SemVer calculations."""

import importlib.util
import json
from pathlib import Path
import unittest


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
    """Verify PR metadata and version output are validated before publication."""

    def test_parse_proposal_checks_version_bump_and_notes(self) -> None:
        body = "\n".join(
            [
                release_automation.PROPOSAL_MARKER,
                "Proposed version: `v0.1.1`",
                "Base manifest version: `0.1.0`",
                "SemVer bump: `patch`",
                "",
                "## Proposed release notes",
                "",
                release_automation.NOTES_START,
                "- Adds release proposals from development pushes.",
                release_automation.NOTES_END,
            ]
        )
        self.assertEqual(
            release_automation.parse_proposal(body),
            {
                "base_version": "0.1.0",
                "version": "0.1.1",
                "bump": "patch",
                "notes": "- Adds release proposals from development pushes.",
            },
        )

    def test_parse_proposal_rejects_mismatched_version_and_unsafe_notes(self) -> None:
        body = "\n".join(
            [
                release_automation.PROPOSAL_MARKER,
                "Proposed version: `v0.2.0`",
                "Base manifest version: `0.1.0`",
                "SemVer bump: `patch`",
                "## Proposed release notes",
                release_automation.NOTES_START,
                "- Suggested change.",
                release_automation.NOTES_END,
            ]
        )
        with self.assertRaisesRegex(ValueError, "does not match"):
            release_automation.parse_proposal(body)

        with self.assertRaisesRegex(ValueError, "safety validation"):
            release_automation.validate_notes("- <script>unsafe</script>")

    def test_increment_supports_only_the_three_recommendations(self) -> None:
        base = release_automation.parse_version("0.1.0")
        self.assertEqual(release_automation.increment(base, "patch"), "0.1.1")
        self.assertEqual(release_automation.increment(base, "minor"), "0.2.0")
        self.assertEqual(release_automation.increment(base, "major"), "1.0.0")
        with self.assertRaises(ValueError):
            release_automation.increment(base, "1.0.0")

    def test_candidate_files_get_proposed_version_without_mutating_baseline(self) -> None:
        manifest = json.dumps(
            {"domain": "solar_heating", "name": "Solar Heating", "version": "0.1.0"}
        )
        readme = "\n".join(
            [
                "# Solar Heating",
                release_automation.README_VERSION_MARKER,
                "**Integration version:** `0.1.0`",
                "",
            ]
        )

        updated_manifest, updated_readme = release_automation.build_proposal_files(
            manifest, readme, "0.1.0", "0.2.0"
        )

        self.assertEqual(json.loads(updated_manifest)["version"], "0.2.0")
        self.assertEqual(
            release_automation.read_readme_version(updated_readme), "0.2.0"
        )
        self.assertEqual(json.loads(manifest)["version"], "0.1.0")
        self.assertEqual(release_automation.read_readme_version(readme), "0.1.0")

    def test_candidate_files_reject_stale_baseline(self) -> None:
        manifest = '{"version":"0.1.0"}'
        readme = (
            f"{release_automation.README_VERSION_MARKER}\n"
            "**Integration version:** `0.1.0`\n"
        )
        with self.assertRaisesRegex(ValueError, "README version"):
            release_automation.build_proposal_files(
                manifest, readme.replace("0.1.0", "0.2.0"), "0.1.0", "0.1.1"
            )

    def test_identical_unreleased_trees_still_prepare_recovery_proposal(self) -> None:
        self.assertTrue(
            release_automation.should_prepare_proposal(True, "0.1.0", set())
        )
        self.assertFalse(
            release_automation.should_prepare_proposal(
                True, "0.1.0", {"v0.1.0"}
            )
        )

    def test_publication_requires_merged_version_files_and_is_idempotent(self) -> None:
        proposal = release_automation.parse_proposal(
            "\n".join(
                [
                    release_automation.PROPOSAL_MARKER,
                    "Proposed version: `v0.2.0`",
                    "Base manifest version: `0.1.0`",
                    "SemVer bump: `minor`",
                    "## Proposed release notes",
                    release_automation.NOTES_START,
                    "- Adds a release proposal.",
                    release_automation.NOTES_END,
                ]
            )
        )

        self.assertTrue(
            release_automation.validate_publication_state(
                "0.2.0",
                "0.2.0",
                proposal,
                tag_exists=False,
                latest_tag_version="0.1.0",
            )
        )
        self.assertFalse(
            release_automation.validate_publication_state(
                "0.2.0",
                "0.2.0",
                proposal,
                tag_exists=True,
                latest_tag_version="0.2.0",
                tagged_manifest_version="0.2.0",
                tagged_readme_version="0.2.0",
            )
        )
        with self.assertRaisesRegex(RuntimeError, "must both match"):
            release_automation.validate_publication_state(
                "0.2.0",
                "0.1.0",
                proposal,
                tag_exists=False,
                latest_tag_version="0.1.0",
            )
        with self.assertRaisesRegex(RuntimeError, "mismatched version files"):
            release_automation.validate_publication_state(
                "0.2.0",
                "0.2.0",
                proposal,
                tag_exists=True,
                latest_tag_version="0.2.0",
                tagged_manifest_version="0.1.0",
                tagged_readme_version="0.2.0",
            )

    def test_only_workflow_authored_candidate_branches_are_replaced(self) -> None:
        automated = {
            "author": {"login": "github-actions[bot]"},
            "headRefName": "automation/solar-heating-release-123-1",
        }
        user_pr = {
            "author": {"login": "octocat"},
            "headRefName": "automation/solar-heating-release-123-1",
        }
        unrelated_bot_pr = {
            "author": {"login": "github-actions[bot]"},
            "headRefName": "feature/solar-heating",
        }
        self.assertTrue(
            release_automation.is_automated_release_proposal(automated)
        )
        self.assertFalse(
            release_automation.is_automated_release_proposal(user_pr)
        )
        self.assertFalse(
            release_automation.is_automated_release_proposal(unrelated_bot_pr)
        )


if __name__ == "__main__":
    unittest.main()
