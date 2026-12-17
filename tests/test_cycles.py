import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from cycles import components, filter_bridges
from generate import generate
from solve import digest, solve
from verify import verify


class BridgeReview(unittest.TestCase):
    def test_two_cycles_connected_by_bridge(self):
        edges = np.int32([(0,1,1),(1,2,1),(0,2,1),(2,3,1),(3,4,1),(4,5,1),(3,5,1)])
        deferred, roots = components(7, edges)
        self.assertEqual(deferred, {3})
        np.testing.assert_array_equal(roots, [0,0,0,3,3,3,6])

    def test_rebase_and_pin(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            src, key, parent, out = [work/p for p in ("input","truth","parent","out")]
            generate(src, key, seed=2026, count=100, repeat_cuts=True)
            a = solve(src, parent)
            with self.assertRaises(ValueError):
                filter_bridges(src, parent, out, expected_manifest="0"*64)
            b = filter_bridges(src, parent, out, expected_manifest=a["manifest_sha256"])
            self.assertGreater(b["deferred"], 0)
            self.assertEqual(b["deferred"]+b["retained"], a["accepted"])
            self.assertEqual(digest(parent/"manifest.json"),
                             json.loads((out/"manifest.json").read_text())["parent_sha256"])
            verdict = verify(src, out, key, expected_manifest=b["manifest_sha256"])
            self.assertTrue(verdict["verified"])
            self.assertEqual(verdict["grade"]["false_joins"], 0)
            out.chmod(0o755)
            parent.chmod(0o755)
