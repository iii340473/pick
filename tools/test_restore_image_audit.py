import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from restore_image_audit import restore


class RestoreAuditTest(unittest.TestCase):
    def test_restores_missing_or_invalid_cache_then_keeps_good_cache(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "nested" / "image-map.json"
            self.assertIn("Restored", restore(p))
            baseline = p.read_bytes()
            self.assertEqual(len(json.loads(baseline)["entries"]), 1591)
            self.assertIn("Kept", restore(p))
            p.write_text("{not-json", encoding="utf-8")
            self.assertIn("Restored", restore(p))
            self.assertEqual(p.read_bytes(), baseline)
