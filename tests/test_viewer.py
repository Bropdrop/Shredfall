"""Check selection, masking, and the exporter integrity envelope."""
import base64
import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest
import zlib

import numpy as np

from viewer.__main__ import bundle, render


class ViewerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = np.ones((3, 3, 3, 3), np.uint8)
        self.source[1, 0, 0] = [0, 83, 242]  # nonzero readings outside mask
        hashes = [list(hashlib.sha256(row).digest()) for row in self.source]
        np.save(self.root / "source.npy", self.source)
        np.save(self.root / "hashes.npy", np.asarray(hashes, dtype=np.uint8))
        np.save(self.root / "placements.npy",
                np.array([[0, 0, 0, 0], [1, 0, 0, 0], [1, -3, 0, 3]], np.int32))
        np.save(self.root / "joins.npy", np.array([[2, 1, 18]], np.int32))
        (self.root / "dataset.json").write_text('{"other":"</script>"}')

    def export(self, **kwargs):
        return bundle(self.root, self.root, "2"*64, **kwargs)

    def test_export_complete_groups_only(self):
        data = self.export(limit=1)
        self.assertEqual((data["count"], data["total"]), (2, 3))
        self.assertEqual(data["groups"][0]["joins"], [[2, 1, 18]])
        self.assertFalse(data["benchmark"])
        single = self.export(component=0)
        self.assertEqual(single["count"], 1)
        self.assertFalse(single["groups"][0]["joins"])
        with self.assertRaises(ValueError):
            self.export(component=2)
        with self.assertRaises(ValueError):
            self.export(start=0, limit=1)

    def test_source_bytes_holes_and_hash(self):
        scan = self.export()["groups"][0]["scans"][0]
        self.assertEqual(scan["sha"], hashlib.sha256(self.source[1]).hexdigest())
        decoded = zlib.decompress(base64.b64decode(scan["bytes"]))
        self.assertEqual(decoded, bytes(3) + self.source[1].tobytes()[3:])
        self.source[1, 0, 0, 2] ^= 1
        np.save(self.root / "source.npy", self.source)
        with self.assertRaisesRegex(ValueError, "Source changed"):
            self.export()

    def test_integrity_envelope(self):
        (self.root / "dataset.json").write_text(
            '{"schema":"shredfall-surrogate-v1","surrogate":true}')
        html = render(self.export())
        digest, data = re.search(r'data-hash="(\w+)">(.*?)</script>', html).groups()
        self.assertEqual(hashlib.sha256(data.encode()).hexdigest(), digest)
        self.assertTrue(json.loads(data)["benchmark"])
        self.assertIn("default-src 'none'", html)
        self.assertNotIn("<script src=", html)


if __name__ == "__main__":
    unittest.main()
