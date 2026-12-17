"""Integration tests for retrieval, pose invariance, evidence and progression."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

import benchmark
import contour
import freeform
from generate import generate
from intake import intake
from solve import digest, solve
from verify import verify


class Engine(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.work = Path(self.temp.name)
        self.src = self.work/"input"
        self.key = self.work/"truth"

    def tearDown(self):
        for folder in self.work.rglob("*"):
            if folder.is_dir():
                folder.chmod(0o755)
        self.temp.cleanup()

    def test_equal_to_dense_and_repeatable(self):
        generate(self.src, self.key, synthetic_only=True, repeat_cuts=True)
        for budget in range(3):
            indexed = self.work/f"sparse{budget}"
            a = solve(self.src, indexed, budget=budget)
            dense = self.work/f"dense{budget}"
            b = solve(self.src, dense, budget=budget, dense=True)
            for name in ("placements.npy", "joins.npy"):
                self.assertEqual(digest(indexed/name), digest(dense/name))
            self.assertLess(a["comparisons"], b["comparisons"])
            self.assertEqual(a["compatible_pairs"], b["compatible_pairs"])
            self.assertTrue(verify(self.src, indexed, self.key,
                                   expected_manifest=a["manifest_sha256"])["verified"])
        replica = solve(self.src, self.work/"replica")
        self.assertEqual(replica["manifest_sha256"], a["manifest_sha256"])
        with self.assertRaises(FileExistsError):
            solve(self.src, self.work/"replica")

    def test_ingest_quarter_turns_and_permutation(self):
        generate(self.src, self.key, synthetic_only=True, missing=0, count=96)
        old = np.load(self.src/"source.npy")
        truth = np.load(self.key/"truth.npy")
        edges = np.load(self.key/"neighbors.npy")
        scans = self.work/"scans"
        scans.mkdir()
        for i, image in enumerate(old[::-1]):
            mask, front, back = np.rot90(image, i%4).transpose(2,0,1).copy()
            front[mask==0] = 255  # untrusted background must be discarded
            for suffix, plane in (("mask",mask*255), ("front",front), ("back",back[:,::-1])):
                Image.fromarray(plane).save(scans/f"{i:03d}.{suffix}.png")
        raw = self.work/"import"
        intake(scans, raw, mirror_back=True)
        self.assertTrue(intake(scans, raw, mirror_back=True, check=True)["checked"])
        packed = np.load(raw/"source.npy")
        for i, row in enumerate(packed):
            np.testing.assert_array_equal(row, np.rot90(old[-1-i], i%4))
        poses = truth[::-1].copy()
        poses[:,3] = (poses[:,3] - np.arange(len(old))) % 4
        np.save(self.key/"truth.npy", poses)
        np.save(self.key/"neighbors.npy", len(old)-1-edges)
        solve(raw, self.work/"result")
        verdict = verify(raw, self.work/"result", self.key)
        self.assertTrue(verdict["gate_passed"])
        self.assertEqual(verdict["grade"]["false_joins"], 0)
        self.assertIsNone(verify(raw, self.work/"result")["gate_passed"])
        (scans/"000.front.png").unlink()
        with self.assertRaises(ValueError):
            intake(scans, raw, mirror_back=True, check=True)

    def test_irregular_shape(self):
        freeform.generate(self.src, self.key)
        result = self.work/"alternative"
        contour.solve(self.src, result)
        verdict = verify(self.src, result, self.key)
        self.assertEqual(verdict["grade"]["complete_pages"], 5)
        self.assertEqual(verdict["grade"]["false_joins"], 0)
        self.assertFalse(verdict["gate_passed"])  # short direct links remain unproposed

    def test_ladder_stops_and_rejects_corrupt_answer_key(self):
        reports = self.work/"reports"
        with patch("benchmark.evaluate", return_value={"verification": {
                "fragments": 100, "verified": True, "pinned": True,
                "gate_passed": False}}) as evaluate:
            with self.assertRaises(RuntimeError):
                benchmark.ladder(1000, self.work, reports)
            self.assertEqual(evaluate.call_count, 1)
        record = benchmark.evaluate(self.work/"real",100,None)
        benchmark.check_record(self.work/"real", record, 100, None)
        record["truth"]["truth.npy"] = "0"*64
        with self.assertRaises(ValueError):
            benchmark.check_record(self.work/"real", record, 100, None)
