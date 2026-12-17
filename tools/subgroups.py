"""Split verified scale reports by synthetic form or manuscript-crop recto.

This is a post-verification analysis. It rechecks the commitments for the files
it reads, computes relative poses and reconciles aggregate counts. A false join
between strata counts against both endpoints' strata, once per stratum.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

SCALES = (100, 1000, 10000, 100000, 1000000)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def split(poses, truth, joins, neighbors, cells_per_page):
    """Express observed placement frames in the coordinate system of the labels."""
    n = len(poses)
    group, x, y, r = poses.T
    page, tx, ty, tr = truth.T
    # Y increases downward, so multiplication by -i is counterclockwise.
    spin = np.array([1, -1j, -1, 1j])[(r - tr) % 4]
    offset = (x + 1j*y) - spin*(tx + 1j*ty)

    def consistent(i, j):
        return ((group[i] == group[j]) & (page[i] == page[j])
                & (spin[i] == spin[j]) & (offset[i] == offset[j]))

    def keys(i, j):
        return np.minimum(i, j).astype(np.int64)*n + np.maximum(i, j)

    a, b = joins[:, :2].T
    u, v = neighbors.T
    correct = consistent(a, b) & np.isin(keys(a, b), keys(u, v), assume_unique=True)
    group_size = np.bincount(group, minlength=n)[group]
    size = np.bincount(page)
    aligned = consistent(np.arange(n), group) & (group_size == size[page])
    complete = size > 1
    np.logical_and.at(complete, page, aligned)
    manuscript = np.arange(len(size)) % 8 == 0
    cross = int(np.count_nonzero(manuscript[page[a]] != manuscript[page[b]]))
    out = {"cross_stratum_joins": cross}
    for name, pages in (("manuscript_crop_recto", manuscript), ("synthetic_recto", ~manuscript)):
        members = pages[page]
        incident = members[a] | members[b]
        accepted = int(incident.sum())
        hits = int(np.count_nonzero(correct & incident))
        possible = int(members[u].sum())
        out[name] = {
            "fragments": int(members.sum()),
            "observed_pages": int(np.count_nonzero(pages & (size > 0))),
            "all_observed_pieces_assembled": int(np.count_nonzero(pages & complete)),
            "all_slots_present_and_assembled": int(np.count_nonzero(pages & complete & (size == cells_per_page))),
            "unplaced_fragments": int(np.count_nonzero(members & (group_size == 1))),
            "true_joins": possible, "accepted_incident_joins": accepted,
            "correct_joins": hits, "false_incident_joins": accepted-hits,
            "join_recall": hits/possible if possible else None,
            "join_precision": hits/accepted if accepted else None,
        }
    return out


def analyze(run, report):
    data = json.loads(report.read_text())
    verdict = data["verification"]
    require(verdict["verified"] and verdict["pinned"], "expected a verified, pinned benchmark")
    solution = run / "solution"
    manifest = solution / "manifest.json"
    require(digest(manifest) == verdict["manifest_sha256"], "manifest mismatch")
    record = json.loads(manifest.read_text())
    meta_file = run / "input/dataset.json"
    require(digest(meta_file) == record["inputs"]["dataset.json"], "bad dataset metadata")
    meta = json.loads(meta_file.read_text())
    require(meta == data["dataset"] and meta["schema"] == "shredfall-surrogate-v1"
            and meta["historical_source"] and meta["cells_per_page"] == 16
            and meta["generator_sha256"]["synthesize.cpp"] == digest(Path(__file__).resolve().parents[1] / "synthesize.cpp"),
            "not the expected standard surrogate protocol")

    def load(folder, name, hashes):
        path = folder / name
        require(digest(path) == hashes[name], f"changed {name}")
        return np.load(path, mmap_mode="r", allow_pickle=False)

    labels = run / "truth"
    poses = load(solution, "placements.npy", record["outputs"])
    joins = load(solution, "joins.npy", record["outputs"])
    truth = load(labels, "truth.npy", data["truth"])
    neighbors = load(labels, "neighbors.npy", data["truth"])
    require(len(poses) == len(truth) == data["count"] == verdict["fragments"], "count mismatch")
    rows = split(poses, truth, joins, neighbors, meta["cells_per_page"])
    for key, expected in (("observed_pages", "pages"), ("all_observed_pieces_assembled", "complete_pages"),
                          ("true_joins", "true_joins"), ("correct_joins", "correct_joins"),
                          ("accepted_incident_joins", "accepted_joins"), ("unplaced_fragments", "unplaced_fragments")):
        total = rows["manuscript_crop_recto"][key] + rows["synthetic_recto"][key]
        if key == "accepted_incident_joins":
            total -= rows["cross_stratum_joins"]
        require(total == verdict["grade"][expected], f"subgroup counts disagree on {expected}")
    return dict(count=len(poses), report_sha256=digest(report), **rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=Path("runs"))
    parser.add_argument("--reports", type=Path, default=Path("results"))
    parser.add_argument("--through", type=int, choices=SCALES, default=1000)
    args = parser.parse_args()
    rows = [analyze(args.runs/f"scale-{n}", args.reports/f"scale-{n}.json")
            for n in SCALES if n <= args.through]
    print(json.dumps(dict(script_sha256=digest(Path(__file__)), surrogate=True,
                          note="Simulated tears only. A manuscript crop is reused. All versos are synthetic.",
                          runs=rows), sort_keys=True, indent=2))
