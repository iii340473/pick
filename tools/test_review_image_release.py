from build_image_map import GOVERNMENT_REVIEWED_PHOTOS, TAINAN_REVIEWED_PHOTO, load_curated
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from review_image_release import PLAN, apply_official_stills, audit, load_reviewed_media, production_entries, release_html, status
from validate_image_map import BUNDLED_PORTRAITS, CHIZU_STILLS, allowed, bundled_portrait_check


class ReviewImageReleaseTest(unittest.TestCase):
    def setUp(self):
        self.reviewed = dict(url="https://upload.wikimedia.org/example.jpg",
                             source="https://commons.wikimedia.org/wiki/File:Example.jpg",
                             credit="Author", license="CC BY 4.0",
                             license_url="https://creativecommons.org/licenses/by/4.0")
        self.row = {**self.reviewed, "kind": "person", "http_check": "image_response_ok"}

    def test_bundled_portraits_require_exact_files_and_hashes(self):
        root = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as d:
            tmp = Path(d)
            for url in BUNDLED_PORTRAITS:
                target = tmp / url[2:]
                target.parent.mkdir(parents=True, exist_ok=True)
                self.assertEqual(bundled_portrait_check(url, tmp), "missing_bundled_image")
                data = (root / url[2:]).read_bytes()
                target.write_bytes(data + b"change")
                self.assertEqual(bundled_portrait_check(url, tmp), "invalid_bundled_image")
                target.write_bytes(data)
                self.assertEqual(bundled_portrait_check(url, tmp), "image_response_ok")
                self.assertIsNone(bundled_portrait_check(url + "?different=1", tmp))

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

    def test_studio_still_matches_one_work_and_requires_fresh_link_check(self):
        key = "anime|千與千尋(神隱少女)"
        work = "https://www.ghibli.jp/works/chihiro/"
        still = "https://www.ghibli.jp/gallery/chihiro001.jpg"
        review = dict(url=still, source=work, license_url=work, reuse_evidence=work,
                      credit="Studio Ghibli", license="Publisher still reuse notice")
        rows = {key: dict(self.row, id="anime-036", name="千與千尋（神隱少女）", topic="anime")}
        with TemporaryDirectory() as d:
            path = Path(d) / "media.json"
            path.write_text(json.dumps({key: review}), encoding="utf-8")
            approved = load_reviewed_media(rows, set(), path)
            apply_official_stills(rows, approved)
            self.assertEqual(status(key, rows[key], approved), "reviewed_link_pending")
            rows[key]["http_check"] = "image_response_ok"
            self.assertEqual(status(key, rows[key], approved), "reviewed")
            path.write_text(json.dumps({key: dict(review, url=still.replace("chihiro", "howl"))}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_reviewed_media(rows, set(), path)
        self.assertTrue(allowed(still))
        self.assertFalse(allowed(still.replace("/gallery/", "/images/")))
        self.assertFalse(allowed(still + "?other=1"))
        self.assertFalse(allowed(still.replace("www.ghibli.jp", "www.ghibli.jp.example.com")))

    def test_production_shell_accepts_only_selected_third_party_still(self):
        art = "https://www.ghibli.jp/gallery/chihiro002.jpg"
        work = "https://www.ghibli.jp/works/chihiro/"
        with TemporaryDirectory() as d:
            # Use the actual checked-in runtime markers, so template changes fail closed.
            shell = Path(d) / "index.html"
            shell.write_bytes(Path(__file__).resolve().parents[1].joinpath("index.html").read_bytes())
            release_html(shell, {"anime": {"url": art, "source": work}})
            html = shell.read_text(encoding="utf-8")
            self.assertIn(f'["{art}"].includes(u.href)', html)
            self.assertIn(f'["{work}"].includes(u.href)', html)
            self.assertNotIn('https://www.ghibli.jp/gallery/chihiro001.jpg', html)



    def test_production_shell_links_only_the_reviewed_government_source_and_terms(self):
        row = TAINAN_REVIEWED_PHOTO
        raw = Path(__file__).resolve().parents[1].joinpath("index.html").read_bytes()
        with TemporaryDirectory() as d:
            shell = Path(d) / "index.html"
            for key, candidate, expected in (
                ("male|李玉璽", row, True),
                ("male|李玉璽", {**row, "credit": "wrong author"}, False),
                ("male|陳零九", row, False),
            ):
                with self.subTest(key=key, expected=expected):
                    shell.write_bytes(raw)
                    release_html(shell, {key: candidate})
                    html = shell.read_text(encoding="utf-8")
                    for field in ("source", "license_url"):
                        self.assertEqual(row[field] in html, expected)
                    self.assertNotIn("'www.tainan.gov.tw'", html)


    def test_chizu_exact_work_post_and_image_only(self):
        key, alternate = tuple(CHIZU_STILLS)[:2]
        review = CHIZU_STILLS[key]
        raw = Path(__file__).resolve().parents[1].joinpath("index.html").read_bytes()
        self.assertTrue(allowed(review["url"]))
        self.assertFalse(allowed(review["url"] + "&other=1"))
        self.assertFalse(allowed("https://pbs.twimg.com/media/unlisted?format=jpg&name=small"))
        with TemporaryDirectory() as d:
            path = Path(d) / "media.json"
            shell = Path(d) / "index.html"
            path.write_text(json.dumps({key: review}), encoding="utf-8")
            rows = {k: {"id": "test", "name": k, "topic": "anime"} for k in CHIZU_STILLS}
            approved = load_reviewed_media(rows, set(), path)
            apply_official_stills(rows, approved)
            self.assertEqual(status(key, rows[key], approved), "reviewed_link_pending")
            shell.write_bytes(raw)
            release_html(shell, {key: rows[key]})
            html = shell.read_text(encoding="utf-8")
            self.assertIn(review["url"], html)
            self.assertIn(review["source"], html)
            self.assertNotIn(CHIZU_STILLS[alternate]["url"], html)
            for k, row in ((alternate, review), (key, dict(review, reuse_evidence=CHIZU_STILLS[alternate]["source"])), (key, dict(review, credit="wrong"))):
                path.write_text(json.dumps({k: row}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_reviewed_media(rows, set(), path)
            shell.write_bytes(raw)
            with self.assertRaises(ValueError):
                release_html(shell, {alternate: rows[key]})

    def test_taichung_photo_needs_exact_topic_photo_and_terms(self):
        key = "female|簡嫚書"
        other = next(r["key"] for r in PLAN if r["type"] == "person" and r["key"] != key)
        approved = GOVERNMENT_REVIEWED_PHOTOS[key]
        raw = Path(__file__).resolve().parents[1].joinpath("index.html").read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "curated.json"
            shell = Path(tmp) / "index.html"
            for k, row, valid in ((key, approved, True), (other, approved, False),
                (key, {**approved, "source": "https://www.news.taichung.gov.tw/different"}, False)):
                with self.subTest(key=k, valid=valid):
                    path.write_text(json.dumps({k: row}), encoding="utf-8")
                    if valid:
                        self.assertEqual(load_curated({k: {}}, set(), path)[k]["url"], approved["url"])
                    else:
                        with self.assertRaises(ValueError):
                            load_curated({k: {}}, set(), path)
                    shell.write_bytes(raw)
                    release_html(shell, {k: row})
                    html = shell.read_text(encoding="utf-8")
                    self.assertEqual(approved["source"] in html, valid)
                    self.assertEqual(approved["license_url"] in html, valid)
