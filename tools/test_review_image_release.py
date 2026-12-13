import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from review_image_release import PLAN, audit, load_reviewed_media, status


class ReviewImageReleaseTest(unittest.TestCase):
    def setUp(self):
        self.reviewed = dict(url="https://upload.wikimedia.org/example.jpg",
                             source="https://commons.wikimedia.org/wiki/File:Example.jpg",
                             credit="Author", license="CC BY 4.0",
                             license_url="https://creativecommons.org/licenses/by/4.0")
        self.row = {**self.reviewed, "kind": "person", "http_check": "image_response_ok"}

    def test_complete_verified_sample(self):
        report, pending = audit({"person": self.row, "flag": {"kind": "flag"}}, {"person": self.reviewed})
        self.assertTrue(report["links_complete"])
        self.assertTrue(report["source_review_complete"])
        self.assertEqual(pending, [])

    def test_http_success_does_not_approve_an_unreviewed_photo_or_album(self):
        report, pending = audit({"person": self.row, "song": {**self.row, "kind": "song"}}, {})
        self.assertTrue(report["links_complete"])
        self.assertFalse(report["source_review_complete"])
        self.assertEqual([x["review_status"] for x in pending],
                         ["needs_exact_source_review", "permission_not_documented"])

    def test_source_metadata_change_invalidates_review(self):
        self.assertEqual(status("person", {**self.row, "credit": "Other author"},
                                {"person": self.reviewed}), "needs_exact_source_review")

    def test_reviewed_art_with_unverified_link_is_not_release_ready(self):
        report, _ = audit({"person": {**self.row, "http_check": "http_429"}}, {"person": self.reviewed})
        self.assertEqual(report["reviewed_link_pending"], 1)
        self.assertFalse(report["links_complete"])
        self.assertFalse(report["source_review_complete"])

    def test_song_review_requires_explicit_https_reuse_evidence(self):
        key = next(row["key"] for row in PLAN if row["type"] == "song")
        with TemporaryDirectory() as d:
            path = Path(d) / "media.json"
            path.write_text(json.dumps({key: self.reviewed}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_reviewed_media({key: {}}, set(), path)
            evidence = "https://example.org/rights/album-art"
            path.write_text(json.dumps({key: {**self.reviewed, "reuse_evidence": evidence}}),
                            encoding="utf-8")
            self.assertEqual(load_reviewed_media({key: {}}, set(), path)[key]["reuse_evidence"], evidence)
