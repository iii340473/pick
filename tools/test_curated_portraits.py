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
            if row['source'].split('/')[2] == 'www.tainan.gov.tw':
                self.assertEqual(key, 'male|李玉璽')
                self.assertEqual({k: row[k] for k in index.TAINAN_REVIEWED_PHOTO}, index.TAINAN_REVIEWED_PHOTO)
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
