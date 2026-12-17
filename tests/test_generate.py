"""Generator invariants from the file reader's perspective, without solver code."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from generate import HISTORICAL, generate


class Surrogates(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def batch(self, name, **kwargs):
        scans, key = self.base / name / "scans", self.base / name / "key"
        metadata = generate(scans, key, **kwargs)
        self.assertEqual(json.loads((scans / "dataset.json").read_text()), metadata)
        self.assertEqual({p.name for p in scans.iterdir()},
                         {"source.npy", "hashes.npy", "dataset.json"})
        self.assertEqual({p.name for p in key.iterdir()}, {"truth.npy", "neighbors.npy"})
        source = np.load(scans / "source.npy", allow_pickle=False)
        hashes = np.load(scans / "hashes.npy", allow_pickle=False)
        truth = np.load(key / "truth.npy", allow_pickle=False)
        neighbors = np.load(key / "neighbors.npy", allow_pickle=False)
        self.assertEqual(source.dtype, np.uint8)
        self.assertEqual(source.shape, (metadata["count"], metadata["size"], metadata["size"], 3))
        self.assertEqual(truth.dtype, np.int32)
        self.assertEqual(truth.shape, (metadata["count"], 4))
        self.assertEqual(neighbors.dtype, np.int32)
        self.assertEqual(neighbors.shape[1], 2)
        self.assertTrue(np.all(source[..., 0] <= 1))
        self.assertTrue(np.all(source[source[..., 0] == 0] == 0))
        self.assertTrue(np.all(source[..., 0].sum(axis=(1, 2)) > 0))
        self.assertTrue(np.all((0 <= truth[:, 3]) & (truth[:, 3] < 4)))
        for i, scan in enumerate(source):
            self.assertEqual(hashlib.sha256(scan.tobytes()).digest(), hashes[i].tobytes())
        return source, truth, neighbors, metadata

    @staticmethod
    def project(scans, poses, page):
        # Recompute pixel ownership after unrotating the scans. Negative truth
        # offsets are legitimate, because the support includes blank padding.
        side = scans.shape[1]
        canvas = np.full((4 * side, 4 * side), -1, np.int32)
        for i in np.nonzero(poses[:, 0] == page)[0]:
            _, x, y, turns = poses[i]
            rows, columns = np.where(np.rot90(scans[i, ..., 0], turns))
            target = (y + rows, x + columns)
            if rows.size == 0 or min(target[0].min(), target[1].min()) < 0:
                raise AssertionError("observation lies outside the page")
            if np.any(canvas[target] != -1):
                raise AssertionError("two fragments claim one observed pixel")
            canvas[target] = i
        return canvas

    def test_physical_contact_graph(self):
        for name, options in (("standard", {}), ("stress", {"stress": True, "size": 96})):
            with self.subTest(name=name):
                scans, poses, neighbors, meta = self.batch(name, seed=408, **options)
                self.assertEqual(meta["historical_source"]["sha256"], HISTORICAL["sha256"])
                self.assertEqual(set(poses[:, 3]), set(range(4)))
                self.assertEqual(meta["missing_cells"], 16 * meta["pages_before_loss"] - len(scans))
                self.assertGreater(meta["missing_cells"], 0)
                found = set()
                for page in np.unique(poses[:, 0]):
                    canvas = self.project(scans, poses, page)
                    for image in (canvas, canvas.T):
                        a, b = image[1:], image[:-1]
                        contact = (a != b) & (a != -1) & (b != -1)
                        found.update(zip(np.minimum(a[contact], b[contact]),
                                         np.maximum(a[contact], b[contact])))
                self.assertEqual(neighbors.tolist(), [list(pair) for pair in sorted(found)])

    def test_independent_replay(self):
        settings = dict(count=32, seed=2**64-1, synthetic_only=True)
        first = self.batch("first", **settings)
        second = self.batch("second", **settings)
        for a, b in zip(first[:3], second[:3]):
            np.testing.assert_array_equal(a, b)
        self.assertEqual(first[3], second[3])
        self.assertIsNone(first[3]["historical_source"])
        other = self.batch("third", **{**settings, "seed": 1})
        self.assertFalse(np.array_equal(first[0], other[0]))

    def test_overlap_removes_observations(self):
        kwargs = dict(count=32, seed=113, synthetic_only=True)
        clean, poses, *_ = self.batch("clean", occlusion=0, **kwargs)
        damaged, damaged_poses, *_ = self.batch("covered", occlusion=1, **kwargs)
        np.testing.assert_array_equal(poses, damaged_poses)
        self.assertLess(damaged[..., 0].sum(), clean[..., 0].sum())
        visible = (damaged[..., 0] != 0) & (clean[..., 0] != 0)
        np.testing.assert_array_equal(damaged[visible], clean[visible])

    def test_repeat_cuts_reuses_geometry_only(self):
        scans, poses, _, _ = self.batch("pair", count=32, missing=0, repeat_cuts=True,
                                        occlusion=0, synthetic_only=True)
        originals = []
        for page in range(2):
            canvas = self.project(scans, poses, page)
            # Replace shuffled IDs by their grid order, computed independently.
            ids = np.nonzero(poses[:, 0] == page)[0]
            rows = ids[np.argsort(poses[ids, 2])].reshape(4, 4)
            grid = np.array([r[np.argsort(poses[r, 1])] for r in rows]).ravel()
            labels = np.full(len(poses)+1, -1)
            labels[grid] = np.arange(16)
            originals.append(labels[canvas])
        # Occlusion disabled, at most two abraded pixels per scan.
        self.assertLessEqual(np.count_nonzero(originals[0] != originals[1]), 64)
        self.assertEqual(len(set(hashlib.sha256(s).digest() for s in scans)), 32)

    def test_refuse_invalid_or_prior_outputs(self):
        scans, key = self.base / "s", self.base / "k"
        for options in (dict(size=47), dict(count=0), dict(seed=-1), dict(occlusion=2)):
            with self.assertRaises(ValueError):
                generate(scans, key, **options)
        with self.assertRaises(ValueError):
            generate(scans, scans / "answers")
        with patch.dict(HISTORICAL, sha256="0"*64):
            with self.assertRaisesRegex(ValueError, "checksum"):
                generate(scans, key)
        generate(scans, key, count=1, synthetic_only=True)
        with self.assertRaises(FileExistsError):
            generate(scans, key, count=1, synthetic_only=True)
