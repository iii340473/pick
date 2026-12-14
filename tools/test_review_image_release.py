import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from review_image_release import PLAN, audit, load_reviewed_media, production_entries, release_html, status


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

    def test_optional_song_does_not_block_and_does_not_leak_unreviewed_url(self):
        song = dict(self.row, kind="song", id="jay-001", name="晴天", topic="jay")
        plan = [{"key": "song", "type": "song"}]
        output, counts = production_entries({"song": song}, {}, plan)
        self.assertEqual(counts["song"]["blocked"], 0)
        self.assertEqual(counts["song"]["without_art"], 1)
        self.assertEqual(output["song"]["id"], song["id"])
        self.assertFalse(set(self.reviewed) & set(output["song"]))
        self.assertIn("url", song)
        approved, _ = production_entries({"song": song}, {"song": self.reviewed}, plan)
        self.assertEqual(approved["song"], song)

    def test_required_art_cannot_be_replaced_by_icon_or_live_but_unreviewed_url(self):
        entries = {"person": {"kind": "illustration"}, "anime": dict(self.row, kind="anime")}
        plan = [{"key": kind, "type": kind} for kind in entries]
        _, counts = production_entries(entries, {}, plan)
        self.assertEqual(counts["person"]["blocked"], 1)
        self.assertEqual(counts["anime"]["blocked"], 1)
        entries["person"] = self.row
        _, counts = production_entries(entries, {key: self.reviewed for key in entries}, plan)
        self.assertEqual(counts["person"]["ready"] + counts["anime"]["ready"], 2)

    def test_release_removes_seed_and_rejects_unreviewed_embeds(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "index.html"
            html = 'const ANIME_PACK = {};\nconst FIXED_IMAGE_PACK = {};\nconst FIXED_REMOTE_SEED = {"unreviewed":true};\n'
            path.write_text(html, encoding="utf-8")
            release_html(path)
            self.assertNotIn("unreviewed", path.read_text(encoding="utf-8"))
            path.write_text(html.replace("ANIME_PACK = {}", 'ANIME_PACK = {"unreviewed":true}'), encoding="utf-8")
            with self.assertRaises(ValueError):
                release_html(path)

