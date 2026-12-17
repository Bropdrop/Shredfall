"""Checks specific to the free-form audit and plate-stratified reporting."""

from pathlib import Path
import tempfile
import unittest

import numpy as np

from freeform import generate
from tools.subgroups import split


class ShapeChallenge(unittest.TestCase):
    def test_complete_connected_partition(self):
        with tempfile.TemporaryDirectory() as d:
            scans, key = Path(d)/"input", Path(d)/"truth"
            metadata = generate(scans, key, seed=2026)
            source = np.load(scans / "source.npy")
            poses = np.load(key / "truth.npy")
            contacts = np.load(key / "neighbors.npy")
        self.assertEqual(source.shape, (100, 64, 64, 3))
        self.assertTrue(metadata["synthetic_only"])
        self.assertEqual(len(np.unique(poses[:, 0])), 5)
        self.assertGreater(np.bincount(contacts.ravel()).max(), 4)
        pages = np.zeros((5, 128, 128), np.uint8)
        for i, (page, x, y, r) in enumerate(poses):
            observed = np.rot90(source[i, ..., 0], r)
            rows, cols = np.nonzero(observed)
            self.assertGreaterEqual(min(y+rows.min(), x+cols.min()), 0)
            pages[page, y+rows, x+cols] += 1
            pixels = set((cols + 1j*rows).tolist())
            stack = [pixels.pop()]
            while stack:
                p = stack.pop()
                for q in (p-1, p+1, p-1j, p+1j):
                    if q in pixels:
                        pixels.remove(q)
                        stack.append(q)
            self.assertFalse(pixels)
        self.assertTrue(np.all(pages == 1))

    def test_strata_reject_contamination_and_wrong_turns(self):
        truth = np.array([[0, 0, 0, 0], [0, 5, 0, 0], [1, 0, 0, 0], [1, 5, 0, 0]])
        neighbors = np.array([[0, 1], [2, 3]])
        # First two are correct under one global rotation, latter pair wrong.
        poses = np.array([[0, 0, 0, 1], [0, 0, -5, 1], [2, 0, 0, 0], [2, 5, 0, 2]])
        scores = split(poses, truth, neighbors, neighbors, 2)
        self.assertEqual(scores["manuscript_crop_recto"]["all_slots_present_and_assembled"], 1)
        self.assertEqual(scores["synthetic_recto"]["all_observed_pieces_assembled"], 0)
        self.assertEqual(scores["synthetic_recto"]["false_incident_joins"], 1)
        poses[2:, 0] = 0
        mixed = split(poses, truth, np.vstack([neighbors, [0, 2]]), neighbors, 2)
        self.assertEqual(mixed["cross_stratum_joins"], 1)
        self.assertEqual(mixed["manuscript_crop_recto"]["join_precision"], .5)
        self.assertEqual(mixed["manuscript_crop_recto"]["all_observed_pieces_assembled"], 0)
        self.assertEqual(mixed["synthetic_recto"]["false_incident_joins"], 2)
