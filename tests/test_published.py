"""Audit the frozen public reports without large scan files or solver imports."""
from hashlib import sha256
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results'


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()


class PublishedTrials(unittest.TestCase):
    def test_ladder(self):
        previous = None
        code = binaries = None
        for n in (100, 1000, 10000, 100000, 1000000):
            raw = (RESULTS / f'scale-{n}.json').read_bytes()
            r = json.loads(raw)
            self.assertEqual(r['previous_report_sha256'], previous)
            previous = sha256(raw).hexdigest()
            if code is None:
                code = r['code']
                binaries = r['environment']['binaries']
            self.assertEqual(r['code'], code)
            self.assertEqual(r['environment']['binaries'], binaries)
            manifest, dataset, solver = r['manifest'], r['dataset'], r['solver']
            for file, digest in (dataset['generator_sha256'] | manifest['matcher']).items():
                self.assertEqual(code[file], digest)
            self.assertEqual(sha256(encoded(dataset)).hexdigest(), manifest['inputs']['dataset.json'])
            pin = sha256(encoded(manifest)).hexdigest()
            self.assertEqual(pin, solver['manifest_sha256'])
            v = r['verification']
            self.assertEqual(pin, v['manifest_sha256'])
            self.assertTrue(v['verified'] and v['pinned'])
            for count in (r['count'], solver['fragments'], dataset['count'], v['fragments']):
                self.assertEqual(n, count)
            self.assertEqual(dataset['cells_per_page'] * dataset['pages_before_loss']
                             - dataset['missing_cells'], n)
            g = v['grade']
            self.assertEqual(g['joined_fragments'] + g['unplaced_fragments'], n)
            self.assertEqual(g['complete_pages'] + g['conflicted_pages'] + g['partial_pages'], g['pages'])
            self.assertEqual(g['accepted_joins'], solver['accepted'])
            self.assertEqual(g['accepted_joins'], g['correct_joins'] + g['false_joins'])
            self.assertEqual(g['true_joins'], g['correct_joins'] + g['missed_joins'])
            self.assertEqual(g['join_precision'], g['correct_joins'] / g['accepted_joins'])
            self.assertEqual(g['join_recall'], g['correct_joins'] / g['true_joins'])
            passed = g['pages'] >= 2 and g['join_precision'] >= .99 and g['join_recall'] >= .80
            self.assertEqual(v['gate_passed'], passed)
            if n != 1000000:
                self.assertTrue(passed, 'later scale lacks prior qualification')
            for stage in r['stages'].values():
                self.assertGreater(stage['peak_rss_kib'], 0)
                self.assertGreater(stage['wall_s'], 0)
                self.assertAlmostEqual(stage['estimated_cpu_kwh_at_18w_per_active_core'],
                                       stage['cpu_s'] * 18 / 3_600_000, places=14)

    def test_small_independent_audits(self):
        rows = json.loads((RESULTS / 'pose-audit.json').read_bytes())
        self.assertEqual([entry['count'] for entry in rows], [100, 1000])
        for row in rows:
            raw = (RESULTS / f"scale-{row['count']}.json").read_bytes()
            self.assertEqual(sha256(raw).hexdigest(), row['report_sha256'])
            grade = json.loads(raw)['verification']['grade']
            for key, value in row['checked'].items():
                self.assertEqual(grade[key], value, key)

    def test_fresh_build_replay(self):
        previous = None
        for count in (100, 1000, 10000, 100000, 1000000):
            filename = f"scale-{count}.json"
            original = json.loads((RESULTS / filename).read_bytes())
            duplicate = (RESULTS / "replay" / filename).read_bytes()
            second = json.loads(duplicate)
            self.assertEqual(second["previous_report_sha256"], previous)
            previous = sha256(duplicate).hexdigest()
            for field in ("manifest", "verification", "code", "dataset", "truth"):
                self.assertEqual(original[field], second[field])
            for name, value in original["solver"].items():
                if name != "kernel_s":
                    self.assertEqual(value, second["solver"][name])

    def test_challenges_used_same_data_and_mates(self):
        profiles = json.loads((RESULTS / "experiments.json").read_bytes())["series"]
        contours = json.loads((RESULTS / "contours.json").read_bytes())["series"]
        screening = json.loads((RESULTS / "bridges.json").read_bytes())
        for name, trial in profiles.items():
            if "dense" in trial["variants"]:
                a, b = (trial["variants"][m] for m in ("dense", "fused"))
                self.assertEqual(a["files"], b["files"])
                self.assertEqual(a["verification"]["grade"], b["verification"]["grade"])
            if name in contours:
                self.assertEqual(trial["truth"], contours[name]["truth"])
                self.assertEqual(trial["variants"]["fused"]["verification"],
                                 contours[name]["solve"]["verification"])
        for row in screening["development"]:
            label = f'repeated-{row["seed"]}'
            self.assertEqual(row["base"], contours[label]["solve"]["verification"])
        self.assertEqual(list(range(9100, 9120)), [x["seed"] for x in screening["holdout"]])
        for row in screening["holdout"]:
            self.assertEqual(row["base"]["fragments"], 100)
            self.assertEqual(row["base"]["grade"]["accepted_joins"] - row["deferred"],
                             row["screened"]["grade"]["accepted_joins"])
