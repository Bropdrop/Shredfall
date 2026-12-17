"""Bottom-up scenario costs in constant EUR. See README.md for units and limits."""

import argparse
import csv
import hashlib
import json
from dataclasses import asdict, dataclass, replace
from math import ceil, isfinite
from pathlib import Path

HERE = Path(__file__).resolve().parent
A2_MM2 = 420 * 594
HOURS_PER_YEAR = 365 * 24


@dataclass(frozen=True)
class Plan:
    years: int
    post_years: float
    hours_per_fte_year: float
    handling_eur_h: float
    scan_operator_eur_h: float
    archivist_eur_h: float
    handling_s: float
    pieces_per_tray: int
    rescan_fraction: float
    capture_per_side_s: float
    tray_turn_and_qc_s: float
    station_kw: float
    station_eur_year: float
    supply_eur_tray: float
    ppi: int
    bytes_per_pixel: int
    compression: float
    storage_copies: int
    storage_overhead_factor: float
    eur_tb_month: float
    storage_w_tb: float
    electricity_eur_kwh: float
    cpu_eur_h: float
    core_kw: float
    gpu_eur_h: float
    gpu_kw: float
    pue: float
    distributed_efficiency: float
    machine_utilization: float
    extract_verify_core_s: float
    candidates: int
    rescore_core_s: float
    gpu_fraction: float
    gpu_s: float
    proposed_fraction: float
    correct_accepted_fraction: float
    review_s: float
    second_review_fraction: float
    extra_cases_per_sheet: float
    triage_s: float
    setup_eur: float
    support_eur_year: float

    def __post_init__(self):
        for key, value in asdict(self).items():
            if not isfinite(value) or value < 0 or (key.endswith('_fraction') and value > 1):
                raise ValueError(key)
        for key, kind in self.__annotations__.items():
            if kind is int and (type(getattr(self, key)) is not int or getattr(self, key) < 1):
                raise ValueError(key)
        if not 0 < self.distributed_efficiency <= 1 or not 0 < self.machine_utilization <= 1:
            raise ValueError('invalid efficiency or utilization')
        if min(self.compression, self.storage_overhead_factor, self.pue) < 1:
            raise ValueError('factors must be >= 1')
        if not 0 < self.hours_per_fte_year <= HOURS_PER_YEAR:
            raise ValueError('invalid working hours')

    def processing(self, cpu_h, gpu_h=0):
        kwh = (cpu_h * self.core_kw + gpu_h * self.gpu_kw) * self.pue
        eur = cpu_h * self.cpu_eur_h + gpu_h * self.gpu_eur_h + kwh * self.electricity_eur_kwh
        return kwh, eur


def project(n, sheets, p):
    if not 0 < sheets <= n:
        raise ValueError('expected 0 < sheets <= fragments')
    hand_h = n * p.handling_s / 3600
    scans = ceil(n / p.pieces_per_tray) * (1 + p.rescan_fraction)
    scan_h = scans * (2 * p.capture_per_side_s + p.tray_turn_and_qc_s) / 3600
    scan_kwh = scan_h * p.station_kw

    # Keep both sides of every full tray including retakes. One TB = 10**12 bytes.
    raw_tb = scans * 2 * A2_MM2 * (p.ppi / 25.4) ** 2 * p.bytes_per_pixel / 1e12
    final_tb = raw_tb * p.storage_overhead_factor * p.storage_copies / p.compression
    tb_months = final_tb * 12 * (p.years / 2 + p.post_years)

    # Storage power is included in the TB-month price. Do not charge it twice.
    storage_kwh = tb_months * (HOURS_PER_YEAR / 12) * p.storage_w_tb / 1000 * p.pue
    effective_h = p.years * HOURS_PER_YEAR * p.machine_utilization
    cpu_s = p.extract_verify_core_s + p.candidates * p.rescore_core_s
    cpu_h = n * cpu_s / (3600 * p.distributed_efficiency)
    gpu_h = n * p.gpu_fraction * p.gpu_s / (3600 * p.distributed_efficiency)
    compute_kwh, compute_eur = p.processing(cpu_h, gpu_h)

    proposals = sheets * p.proposed_fraction
    accepted = proposals * p.correct_accepted_fraction
    reviews = proposals * (1 + p.second_review_fraction)
    exceptions = sheets * p.extra_cases_per_sheet
    review_h = (reviews * p.review_s + exceptions * p.triage_s) / 3600
    staff_h = p.years * p.hours_per_fte_year
    stations = ceil(scan_h / staff_h)
    costs = {
        'handling_eur': hand_h * p.handling_eur_h,
        'scanning_eur': (scan_h * p.scan_operator_eur_h + stations * p.station_eur_year * p.years
                         + scans * p.supply_eur_tray + scan_kwh * p.electricity_eur_kwh),
        'processing_eur': compute_eur,
        'verification_eur': review_h * p.archivist_eur_h,
        'storage_eur': tb_months * p.eur_tb_month,
        'programme_eur': p.setup_eur + p.years * p.support_eur_year,
    }
    total = sum(costs.values())
    return {
        'fragments': n, 'sheets': sheets, 'proposals': proposals,
        'accepted_sheets': accepted, 'exception_cases': exceptions,
        **costs, 'total_eur': total, 'eur_per_fragment': total / n,
        'eur_per_accepted_sheet': total / accepted if accepted else None,
        'fragments_per_year_required': n / p.years,
        'handling_h': hand_h, 'scan_h': scan_h, 'review_h': review_h,
        'handling_fte': hand_h / staff_h, 'scan_fte': scan_h / staff_h,
        'review_fte': review_h / staff_h, 'stations': stations,
        'cpu_h': cpu_h, 'gpu_h': gpu_h, 'cpu_cores': ceil(cpu_h / effective_h),
        'gpus': ceil(gpu_h / effective_h),
        'scan_kwh_est': scan_kwh, 'compute_kwh_est': compute_kwh,
        'storage_kwh_est': storage_kwh,
        'partial_kwh_est': scan_kwh + compute_kwh + storage_kwh,
        'raw_tb': raw_tb, 'retained_tb': final_tb,
        'ingest_mb_s_during_scanning': raw_tb * 1e6 / (3600 * staff_h),
    }


def benchmark(record, p):
    """Do not include artificial page generation or extrapolate synthetic yield."""
    n = record['count']
    solve, verify = (record['stages'][key] for key in ('solve', 'verify'))
    verification = record['verification']
    if verification['verified'] is not True or verification['fragments'] != n:
        raise ValueError('unverified or inconsistent benchmark')
    grade = verification['grade']
    completed = grade['complete_pages']
    wall_s = solve['wall_s'] + verify['wall_s']
    cpu_s = solve['cpu_s'] + verify['cpu_s']
    if n <= 0 or wall_s <= 0 or cpu_s < 0 or not 0 <= completed <= grade['pages'] <= n:
        raise ValueError('invalid benchmark')
    kwh, eur = p.processing(cpu_s / 3600)
    # Separate hypothetical workload: an operator opens each component once.
    review_h = grade['review_components'] * p.review_s / 3600
    return {
        'fragments': n, 'gate_passed': verification['gate_passed'],
        'pages': grade['pages'], 'all_survivors_correct': completed,
        'false_joins': grade['false_joins'], 'review_components': grade['review_components'],
        'review_joins': grade['review_joins'], 'wall_s': wall_s, 'cpu_s': cpu_s,
        'peak_rss_kib': max(solve['peak_rss_kib'], verify['peak_rss_kib']),
        'fragments_per_s': n / wall_s, 'core_s_per_fragment': cpu_s / n,
        'kwh_est': kwh, 'processing_eur_est': eur,
        'processing_eur_per_complete_est': eur / completed if completed else None,
        'review_h_if_all': review_h, 'review_eur_if_all': review_h * p.archivist_eur_h,
        'processing_and_review_eur_per_complete_if_all': (
            (eur + review_h * p.archivist_eur_h) / completed if completed else None),
    }


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as target:
        writer = csv.DictWriter(target, fieldnames=rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: format(v, '.10g') if isinstance(v, float) else v
                             for k, v in row.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=HERE / 'scenarios.json')
    parser.add_argument('--output', type=Path, default=HERE / 'outputs')
    parser.add_argument('--benchmarks', type=Path, nargs='+')
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text())
    p = Plan(**cfg['planning'])
    scenarios = {'planning': {}, **cfg['alternatives']}
    archive = [{'scenario': name, **project(n, sheets, replace(p, **changes))}
               for n, sheets in cfg['volumes'] for name, changes in scenarios.items()]

    n, sheets = cfg['volumes'][len(cfg['volumes']) // 2]
    changes = {
        'planning': {},
        'handling +1 s': {'handling_s': p.handling_s + 1},
        'review +60 s': {'review_s': p.review_s + 60},
        'proposal rate halved': {'proposed_fraction': p.proposed_fraction / 2},
        'lower selectivity': {'candidates': 1024},
        'tight shortlist': {'candidates': 8},
        'no accelerator': {'gpu_fraction': 0},
        'accelerator for all': {'gpu_fraction': 1},
        'CPU work x100': {'extract_verify_core_s': 100 * p.extract_verify_core_s,
                          'rescore_core_s': 100 * p.rescore_core_s},
        'parallel efficiency 40%': {'distributed_efficiency': 0.4},
        'storage unit cost x2': {'eur_tb_month': p.eur_tb_month * 2},
        'RGB8 acquisition': {'bytes_per_pixel': 3},
        'no correct acceptances': {'correct_accepted_fraction': 0},
    }
    sensitivity = [{'change': name, **project(n, sheets, replace(p, **values))}
                   for name, values in changes.items()]
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / 'archive.csv', archive)
    write_csv(args.output / 'sensitivity.csv', sensitivity)
    if args.benchmarks:
        measured = []
        for path in args.benchmarks:
            raw = path.read_bytes()
            measured.append({**benchmark(json.loads(raw), p),
                             'report_sha256': hashlib.sha256(raw).hexdigest()})
        write_csv(args.output / 'benchmarks.csv', sorted(measured, key=lambda row: row['fragments']))


if __name__ == '__main__':
    main()
