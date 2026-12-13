import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import unittest
from review_image_release import ORIGINAL_ASSETS, PLAN, audit, load_reviewed_media, status, verify_original_assets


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

    def test_dedicated_original_counts_separately_and_does_not_approve_remote_covers(self):
        local = {"kind": "fallback"}
        report, pending = audit({"dedicated": local, "placeholder": local, "remote": {**self.row, "kind": "song"}},
                                {}, {"dedicated", "remote"})
        self.assertEqual(report["dedicated_original_illustrations"], 1)
        self.assertEqual(report["no_url"], 1)
        self.assertEqual(report["permission_not_documented"], 1)
        self.assertFalse(report["source_review_complete"])
        self.assertEqual(len(pending), 2)

    def test_packaged_song_asset_digest_and_offline_cache_are_required(self):
        root = ORIGINAL_ASSETS.parent.parent
        curated = json.loads(ORIGINAL_ASSETS.read_text(encoding="utf-8"))
        keys = set(curated)
        rows = {r["key"]: {"id": r["id"], "name": r["name"], "topic": r["topic"]}
                for r in PLAN if r["key"] in keys}
        with TemporaryDirectory() as folder:
            site = Path(folder)
            for name in ("index.html", "sw.js", "smart-engine.js"):
                (site / name).write_bytes((root / name).read_bytes())
            image_map = site / "image-map.json"
            image_map.write_text(json.dumps({"entries": rows}), encoding="utf-8")
            self.assertEqual(verify_original_assets(image_map, site), keys)
            first = next(iter(rows))
            rows[first]["url"] = self.row["url"]
            image_map.write_text(json.dumps({"entries": rows}), encoding="utf-8")
            self.assertEqual(verify_original_assets(image_map, site), keys - {first})
            manifest = site / "invalid-review.json"
            curated[first]["artSha256"] = "0" * 64
            manifest.write_text(json.dumps(curated), encoding="utf-8")
            with self.assertRaises(subprocess.CalledProcessError):
                verify_original_assets(image_map, site, manifest)
            (site / "sw.js").unlink()
            with self.assertRaises(subprocess.CalledProcessError):
                verify_original_assets(image_map, site)
