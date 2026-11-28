"""Tests for guarded release-proposal parsing and SemVer calculations."""

import importlib.util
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
