"""Run with python -m unittest discover -s tools -p 'test_*.py'."""
import json
import tempfile
import unittest
from pathlib import Path
import build_image_map as index


class CuratedPortraitsTest(unittest.TestCase):
    def test_catalog_accepts_only_separate_person_entries(self):
        records = index.load_curated(index.SEED['entries'], set())
        self.assertTrue(records)
        for key, row in records.items():
            self.assertEqual(row['kind'], 'person')
            if key in index.GOVERNMENT_REVIEWED_PHOTOS:
                approved = index.GOVERNMENT_REVIEWED_PHOTOS[key]
                self.assertEqual({field: row[field] for field in approved}, approved)
                continue
            if key in index.WAA_WEI_PD_KEYS:
                self.assertEqual({field: row[field] for field in index.WAA_WEI_PD_PHOTO}, index.WAA_WEI_PD_PHOTO)
                continue
            self.assertEqual(row['source'].split('/')[2], 'commons.wikimedia.org')
            self.assertFalse('http_check' in row)
            self.assertIn(row['license'].split()[0], ('CC', 'CC0'))

    def test_disabled_entries_are_not_restored(self):
        records = index.load_curated(index.SEED['entries'], set())
        self.assertGreater(len(records), 0)
        self.assertEqual(index.load_curated(index.SEED['entries'], set(records)), {})

    def test_unapproved_rights_or_hosts_fail_closed(self):
        records = index.load_curated(index.SEED['entries'], set())
        key, row = next(iter(records.items()))
        for field, bad in [('license', 'All rights reserved'),
                           ('url', 'https://example.org/image.jpg'),
                           ('source', 'https://commons.wikimedia.org/wiki/Unrelated')]:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as folder:
                p = Path(folder) / 'candidate.json'
                p.write_text(json.dumps({key: {**row, field: bad}}), encoding='utf-8')
                with self.assertRaises(ValueError):
                    index.load_curated(index.SEED['entries'], set(), p)

    def test_tainan_exception_requires_exact_asset_full_credit_and_topic(self):
        row = index.TAINAN_REVIEWED_PHOTO.copy()
        for key, candidate in [('male|李玉璽', {**row, 'credit': 'other'}),
                               ('male|李玉璽', {**row, 'url': row['url'] + '&variant=2'}),
                               ('male|陳零九', row)]:
            with self.subTest(key=key, candidate=candidate), tempfile.TemporaryDirectory() as folder:
                p = Path(folder) / 'candidate.json'
                p.write_text(json.dumps({key: candidate}), encoding='utf-8')
                with self.assertRaises(ValueError):
                    index.load_curated(index.SEED['entries'], set(), p)

    def test_reviewed_japanese_portraits_preserve_original_assets(self):
        verified = index.load_curated(index.SEED['entries'], set())
        audit = Path(__file__).parent / 'audit' / 'japan-mic-dec17-1142.json'
        reviewed = {row['id']: row for row in json.loads(audit.read_text(encoding='utf-8'))}
        for key in ('female|上白石萌歌', 'female|深田恭子'):
            with self.subTest(key=key):
                record = reviewed[index.SEED['entries'][key]['id']]
                self.assertEqual(verified[key]['url'], record['url'])
                self.assertEqual(verified[key]['source'], record['source'])
                self.assertEqual(verified[key]['license'], 'CC BY 4.0')
                self.assertIn('総務省', verified[key]['credit'])

    def test_waa_pd_exception_requires_exact_image_attribution_and_scope(self):
        row = index.WAA_WEI_PD_PHOTO
        self.assertIn('female|魏如萱', index.load_curated(index.SEED['entries'], set()))
        for key, candidate in [('female|魏如萱', {**row, 'url': row['url'] + '&other=1'}),
                               ('fsinger|魏如萱', {**row, 'credit': 'other'}),
                               ('female|生田繪梨花', row)]:
            with self.subTest(key=key), tempfile.TemporaryDirectory() as folder:
                p = Path(folder) / 'candidate.json'
                p.write_text(json.dumps({key: candidate}), encoding='utf-8')
                with self.assertRaises(ValueError):
                    index.load_curated(index.SEED['entries'], set(), p)
