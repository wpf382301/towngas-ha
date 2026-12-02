"""Regression coverage for the GitHub Release version gate."""

from pathlib import Path
from runpy import run_path
import unittest

release_tag = run_path(str(Path(__file__).resolve().parents[1] / ".github/scripts/release_plan.py"))["release_tag"]


def release(tag, *, draft=False, prerelease=False):
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease}


class ReleasePlanTests(unittest.TestCase):
    def test_unpublished_manifest_version(self):
        self.assertEqual(release_tag("3.2.1", [release("v3.1.0")]), "v3.2.1")

    def test_same_version_is_skipped(self):
        self.assertIsNone(release_tag("3.2.1", [release("v3.2.1")]))

    def test_release_versions_are_compared_numerically(self):
        self.assertEqual(release_tag("3.10.0", [release("v3.2.1")]), "v3.10.0")
        with self.assertRaisesRegex(ValueError, "must be newer"):
            release_tag("3.2.1", [release("v3.10.0")])

    def test_invalid_manifest_versions_do_not_publish(self):
        for version in ("v3.2.1", "3.02.1", "3.2.1-beta", None):
            with self.subTest(version=version), self.assertRaises(ValueError):
                release_tag(version, [])

    def test_draft_or_prerelease_does_not_claim_stable_tag(self):
        for item in (release("v3.2.1", draft=True), release("v3.2.1", prerelease=True)):
            with self.subTest(item=item), self.assertRaisesRegex(ValueError, "draft or prerelease"):
                release_tag("3.2.1", [item])
        self.assertEqual(
            release_tag("3.2.1", [release("v4.0.0-beta.1", prerelease=True)]), "v3.2.1"
        )
