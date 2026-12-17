"""Hand-placed fixtures independent of the generator, solver and renderer."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

import verify


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class VerificationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.source = np.ones((6, 4, 4, 3), np.uint8)
        self.poses = np.array([[k, x, 0, r] for k in (0, 3)
                               for r, x in enumerate((0, 3, 7))], np.int32)
        # An interlock between pieces one and two of each page.
        for k in (0, 3):
            self.source[k, :, 3, 0] = [0, 1, 0, 0]
            self.source[k+1, 1, 0, 0] = 0
        for i, (_, _, _, r) in enumerate(self.poses):
            self.source[i] = np.rot90(self.source[i], -r).copy()
        self.joins = np.array([[0, 1, 950000], [2, 1, 999999],
                               [3, 4, 123], [4, 5, 0]], np.int32)
        self.neighbors = self.joins[:, :2].copy()
        self.truth = self.poses.copy()
        # Two arbitrary page reference frames, including negative origins.
        self.truth[:3, 1] = -3
        self.truth[:3, 2] = 11 - self.poses[:3, 1]
        self.truth[:3, 3] += 1
        self.truth[3:, 1] = 8
        self.truth[3:, 2] = self.poses[3:, 1] - 20
        self.truth[3:, 3] = (self.poses[3:, 3] - 1) % 4
        (self.base / 'dataset.json').write_text('{}')
        self.write()

    def write(self):
        hashes = np.array([list(hashlib.sha256(a).digest()) for a in self.source], np.uint8)
        for name, a in dict(source=self.source, hashes=hashes, placements=self.poses,
                            joins=self.joins, truth=self.truth, neighbors=self.neighbors).items():
            np.save(self.base / name, a)
        self.seal()

    def seal(self):
        record = dict(schema='shredfall/1', parameters={})
        for k, names in dict(inputs=['source.npy', 'hashes.npy', 'dataset.json'],
                             outputs=['placements.npy', 'joins.npy']).items():
            record[k] = {name: digest(self.base / name) for name in names}
        path = self.base / 'manifest.json'
        path.write_text(json.dumps(record))
        self.pinned = digest(path)

    def check(self):
        return verify.verify(self.base, self.base, self.base, expected_manifest=self.pinned)

    def test_correct_up_to_independent_quarter_turns_and_translation(self):
        result = self.check()
        self.assertTrue(result['verified'])
        self.assertTrue(result['gate_passed'])
        self.assertEqual(result['grade']['complete_pages'], 2)
        self.assertEqual(result['grade']['placement_recall'], 1)
        self.assertIsNone(verify.verify(self.base, self.base)['gate_passed'])

    def test_wrong_pose_can_have_same_edges_and_no_overlap(self):
        self.poses[2, 2] += 1
        self.write()
        result = self.check()
        self.assertFalse(result['gate_passed'])
        self.assertEqual(result['grade']['false_joins'], 1)
        self.assertEqual(result['grade']['conflicted_pages'], 1)
        self.assertAlmostEqual(result['grade']['placement_precision'], 4/6)

    def test_cross_page_contamination(self):
        self.poses[[2, 5]] = self.poses[[5, 2]]
        # Ensure both component IDs remain the minimum member.
        self.poses[3:, 0] = [2, 2, 0]
        self.poses[2, 0] = 2
        self.poses[2:5, 1] -= 7
        self.poses[2:5, 3] = (self.poses[2:5, 3] - 2) % 4
        self.poses[2:5, 1] *= -1
        self.joins[1, 0] = 5
        self.joins[3, 1] = 2
        self.write()
        grade = self.check()['grade']
        self.assertEqual(grade['mixed_components'], 2)
        self.assertEqual(grade['conflicted_pages'], 2)
        self.assertEqual(grade['complete_pages'], 0)
        self.assertEqual(grade['false_joins'], 2)
        self.assertAlmostEqual(grade['component_purity'], 4/6)

    def test_full_abstention_does_not_pass(self):
        self.poses.fill(0)
        self.poses[:, 0] = np.arange(6)
        self.joins = self.joins[:0]
        self.write()
        result = self.check()
        self.assertFalse(result['gate_passed'])
        self.assertIsNone(result['grade']['join_precision'])
        self.assertEqual(result['grade']['join_recall'], 0)
        self.assertEqual(result['grade']['partial_pages'], 2)
        self.assertEqual(result['grade']['unplaced_fragments'], 6)

    def test_overlapping_non_neighbors(self):
        self.poses[2, 1] = -1
        self.write()
        with self.assertRaisesRegex(ValueError, 'pixel overlap'):
            self.check()

    def test_floating_fragment(self):
        self.poses[2, 1] += 1
        self.write()
        with self.assertRaisesRegex(ValueError, 'no edge contact'):
            self.check()

    def test_graph_disconnected_despite_contact(self):
        self.joins = self.joins[:-1]
        self.write()
        with self.assertRaisesRegex(ValueError, 'disconnected'):
            self.check()

    def test_truth_omits_neighbor(self):
        self.neighbors = self.neighbors[1:]
        self.write()
        with self.assertRaisesRegex(ValueError, 'incomplete truth adjacency'):
            self.check()

    def test_duplicate_and_invalid_edges(self):
        self.joins[1, :2] = [1, 0]
        self.write()
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.check()
        self.joins[1, :2] = [2, -1]
        self.write()
        with self.assertRaisesRegex(ValueError, 'endpoint'):
            self.check()

    def test_invalid_mask(self):
        self.source[0, 1, 1, 0] = 2
        self.write()
        with self.assertRaisesRegex(ValueError, 'mask'):
            self.check()

    def test_integrity_chain(self):
        trusted = self.pinned
        self.source[0, 0, 3, 2] ^= 1  # padded back pixel
        np.save(self.base / 'source.npy', self.source)
        with self.assertRaisesRegex(ValueError, 'hash mismatch for source'):
            self.check()
        self.seal()
        with self.assertRaisesRegex(ValueError, 'fragment 0 digest mismatch'):
            self.check()
        self.write()
        with self.assertRaisesRegex(ValueError, 'pinned digest'):
            verify.verify(self.base, self.base, expected_manifest=trusted)

    def test_sparse_runs_agree_with_explicit_pixel_replay(self):
        from tools.audit_poses import replay

        # Irregular holes and disconnected islands exercise row sweeps,
        # multiple contacts per run, right/left boundaries and empty lines.
        rng = np.random.default_rng(866)
        for _ in range(30):
            n, s = 6, int(rng.integers(4, 12))
            grid = rng.integers(0, n + 1, (s, s))
            grid.flat[:n] = np.arange(n)
            scans = np.zeros((n, s, s, 3), np.uint8)
            poses = np.zeros((n, 4), np.int32)
            poses[:, 3] = rng.integers(0, 4, n)
            for i in range(n):
                scans[i, :, :, 0] = np.rot90(grid == i, -poses[i, 3])
            _, actual, _ = replay(poses, scans)
            edges = np.asarray(sorted(actual), np.int32).reshape(-1, 2)
            verify._check_geometry(scans, poses, edges, truth=True)

    def test_malformed_records(self):
        np.save(self.base / 'placements.npy', self.poses.astype(np.float32))
        self.seal()
        with self.assertRaisesRegex(ValueError, 'array format'):
            self.check()
        self.poses[1, 3] = 4
        self.write()
        with self.assertRaisesRegex(ValueError, 'turn'):
            self.check()


if __name__ == '__main__':
    unittest.main()
