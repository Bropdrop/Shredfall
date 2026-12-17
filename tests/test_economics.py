import json
import unittest
from dataclasses import replace

from economics.model import HERE, Plan, benchmark, project


class EconomicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = json.loads((HERE / 'scenarios.json').read_text())
        cls.plan = Plan(**cfg['planning'])

    def test_midpoint(self):
        row = project(500_000_000, 47_500_000, self.plan)
        self.assertAlmostEqual(row['accepted_sheets'], 29_925_000)
        self.assertEqual(row['stations'], 24)
        costs = ('handling', 'scanning', 'storage', 'verification', 'programme', 'processing')
        self.assertAlmostEqual(row['total_eur'], sum(row[key + '_eur'] for key in costs))
        self.assertAlmostEqual(row['handling_eur'], 75_000_000)
        self.assertAlmostEqual(row['total_eur'] / 29_925_000, row['eur_per_accepted_sheet'])

    def test_no_yield_still_charges_for_reviews(self):
        p = replace(self.plan, correct_accepted_fraction=0)
        result = project(1000, 100, p)
        self.assertIsNone(result['eur_per_accepted_sheet'])
        self.assertGreater(result['verification_eur'], 0)

    def test_tray_retakes_and_partial_load(self):
        p = replace(self.plan, rescan_fraction=0)
        tray = project(p.pieces_per_tray, 2, p)
        extra = project(p.pieces_per_tray + 1, 2, replace(p, rescan_fraction=.25))
        self.assertAlmostEqual(extra['raw_tb'], tray['raw_tb'] * 2.5)
        self.assertAlmostEqual(extra['scan_h'], tray['scan_h'] * 2.5)
        self.assertAlmostEqual(extra['scan_h'], 2.5 * 45 / 3600)

    def test_scaling_and_overhead(self):
        base = project(1000, 100, self.plan)
        other = project(1000, 100, replace(self.plan, distributed_efficiency=.4, ppi=1200))
        self.assertAlmostEqual(other['processing_eur'], base['processing_eur'] * 2)
        self.assertAlmostEqual(other['storage_eur'], base['storage_eur'] * 4)

    def test_inclusive_storage_rate_and_partial_energy(self):
        row = project(1000, 100, self.plan)
        low = project(1000, 100, replace(self.plan, storage_w_tb=.25))
        self.assertAlmostEqual(row['storage_kwh_est'], 2 * low['storage_kwh_est'])
        self.assertEqual(row['total_eur'], low['total_eur'])
        self.assertAlmostEqual(row['partial_kwh_est'], row['scan_kwh_est']
                               + row['storage_kwh_est'] + row['compute_kwh_est'])

    def test_volume_scenario_accounting(self):
        cfg = json.loads((HERE / 'scenarios.json').read_text())
        for n, sheets in cfg['volumes']:
            for changes in ({}, *cfg['alternatives'].values()):
                plan = replace(self.plan, **changes)
                row = project(n, sheets, plan)
                self.assertAlmostEqual(row['accepted_sheets'] / sheets,
                                       plan.proposed_fraction * plan.correct_accepted_fraction)
                self.assertTrue(0 <= row['stations'] - row['scan_fte'] < 1)
                self.assertAlmostEqual(row['total_eur'] / n, row['eur_per_fragment'])

    def test_reject_invalid_plan(self):
        for overrides in ({'proposed_fraction': 1.1}, {'distributed_efficiency': 0},
                          {'pieces_per_tray': 0}, {'cpu_eur_h': float('nan')}):
            with self.assertRaises(ValueError):
                replace(self.plan, **overrides)

    def test_measured_cost_excludes_generation(self):
        record = {
            'count': 100,
            'stages': {
                'generate': {'wall_s': 200, 'cpu_s': 400, 'peak_rss_kib': 6000},
                'solve': {'wall_s': 2, 'cpu_s': 4, 'peak_rss_kib': 1000},
                'verify': {'wall_s': 3, 'cpu_s': 2, 'peak_rss_kib': 1500},
            },
            'verification': {'gate_passed': False, 'verified': True, 'fragments': 100,
                             'grade': {'pages': 10, 'complete_pages': 0, 'false_joins': 2,
                                       'review_joins': 60, 'review_components': 45}},
        }
        result = benchmark(record, self.plan)
        self.assertEqual(result['peak_rss_kib'], 1500)
        self.assertEqual(result['fragments_per_s'], 20)
        self.assertEqual(result['cpu_s'], 6)
        self.assertAlmostEqual(result['kwh_est'], 6 / 3600 * .018 * 1.4)
        self.assertIsNone(result['processing_eur_per_complete_est'])
        self.assertEqual(result['review_h_if_all'], 1.5)
        record['verification']['verified'] = False
        with self.assertRaises(ValueError):
            benchmark(record, self.plan)
