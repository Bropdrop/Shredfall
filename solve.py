"""Propose reversible placements from segmented, co-registered grayscale scans."""
import argparse
import ctypes as ct
import hashlib
import json
from pathlib import Path
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
MODES = ("geometry", "texture", "recto", "duplex", "fused")
COUNTERS = ("indexed_sides", "comparisons", "compatible_pairs", "saturated_buckets",
            "saturated_sides", "sparse_arcs", "cycle_conflicts", "capacity_rejections",
            "overlap_rejections")


def digest(path):
    with Path(path).open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def solve(input_dir, solution_dir, *, mode="fused", dense=False, budget=2, pairs_only=False):
    inputs, solution = Path(input_dir).resolve(), Path(solution_dir).resolve()
    if inputs.is_relative_to(solution) or solution.is_relative_to(inputs):
        raise ValueError("Keep source and output directories separate")
    scans = np.load(inputs / "source.npy", mmap_mode="r", allow_pickle=False)
    if (scans.ndim != 4 or scans.shape[-1] != 3 or scans.shape[1] != scans.shape[2]
            or scans.dtype != np.uint8 or not scans.flags.c_contiguous):
        raise ValueError("Expected uint8 scans N x S x S x 3 in C order")
    n, size = scans.shape[:2]
    if not (1 <= n <= 1_000_000 and 12 <= size <= 4096 and budget in range(3)):
        raise ValueError("Unsupported scan count, dimension or gap budget")
    if dense and n > 5000:
        raise ValueError("Exhaustive reference implementation limited to 5,000 fragments")
    names = ("source.npy", "hashes.npy", "dataset.json")
    hashes = {p: digest(inputs / p) for p in names}
    placements = np.empty((n, 4), dtype=np.int32)
    joins = np.empty((2*n, 3), dtype=np.int32)
    stats = np.zeros(len(COUNTERS), dtype=np.int64)
    lib = ct.CDLL(str(ROOT / "_match.so"))
    run = lib.reconstruct
    run.restype = ct.c_int
    run.argtypes = [ct.c_void_p] + [ct.c_int]*6 + [ct.c_void_p]*3
    start = time.perf_counter()
    count = run(scans.ctypes.data, n, size, MODES.index(mode), budget, dense,
                not pairs_only, placements.ctypes.data, joins.ctypes.data, stats.ctypes.data)
    kernel = time.perf_counter() - start
    if count < 0:
        raise RuntimeError("Matching failed. Check capacity and scan size.")
    # New directory and exclusive publication. No updates or in-place corrections.
    solution.mkdir(parents=True, exist_ok=False)
    outputs = {}
    for name, rows in [("placements.npy", placements), ("joins.npy", joins[:count])]:
        with (solution / name).open("xb") as f:
            np.save(f, rows, allow_pickle=False)
        outputs[name] = digest(solution / name)
    record = {
        "schema": "shredfall/1",
        "status": "proposal requiring review",
        "inputs": hashes, "outputs": outputs,
        "matcher": {p: digest(ROOT / p) for p in ("solve.py", "match.cpp")},
        "parameters": dict(mode=mode, dense=dense, budget=budget, pairs_only=pairs_only),
        "convention": "rotate padded source CCW by r quarter turns, then translate by (x,y)",
        "score": "heuristic similarity in millionths, uncalibrated",
    }
    path = solution / "manifest.json"
    with path.open("x") as f:
        json.dump(record, f, indent=2, sort_keys=True)
        f.write("\n")
    for name in (*outputs, "manifest.json"):
        (solution / name).chmod(0o444)
    solution.chmod(0o555)
    return dict(zip(COUNTERS, stats.tolist()), kernel_s=kernel, fragments=n, accepted=count,
                manifest_sha256=digest(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir")
    parser.add_argument("solution_dir")
    parser.add_argument("--mode", choices=MODES, default="fused")
    parser.add_argument("--budget", choices=range(3), type=int, default=2,
                        help="maximum missing pixels per facing profile")
    parser.add_argument("--dense", action="store_true", help="exhaust all non-flat eligible sides")
    parser.add_argument("--pairs-only", action="store_true", help="disable multi-piece assemblies")
    print(json.dumps(solve(**vars(parser.parse_args())), sort_keys=True))


if __name__ == "__main__":
    main()
