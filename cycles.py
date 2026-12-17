"""Defer graph bridges to review, preserving the original proposal."""
import argparse
import json
from pathlib import Path

import numpy as np

from solve import digest
from verify import verify


def components(n, edges):
    """Find bridges by iterative depth-first search, then re-label components."""
    incident = [[] for _ in range(n)]
    for e, (a,b,_) in enumerate(edges):
        incident[a].append((int(b),e))
        incident[b].append((int(a),e))
    order = [-1]*n
    low = [0]*n
    defer = set()
    counter = 0
    for start in range(n):
        if order[start] != -1:
            continue
        low[start] = order[start] = counter
        counter += 1
        stack = [(start, -1, iter(incident[start]))]
        while stack:
            v, via, cursor = stack[-1]
            item = next(cursor, None)
            if item is None:
                stack.pop()
                if stack:
                    parent = stack[-1][0]
                    if low[v] > order[parent]:
                        defer.add(via)
                    low[parent] = min(low[parent], low[v])
                continue
            w, e = item
            if e == via:
                continue
            if order[w] != -1:
                low[v] = min(low[v], order[w])
            else:
                low[w] = order[w] = counter
                counter += 1
                stack.append((w, e, iter(incident[w])))
    labels = np.full(n, -1, np.int32)
    for start in range(n):
        if labels[start] != -1:
            continue
        labels[start] = start
        group = [start]
        for v in group:
            for w,e in incident[v]:
                if e not in defer and labels[w] == -1:
                    labels[w] = start
                    group.append(w)
    return defer, labels


def filter_bridges(inputs, parent, out, *, expected_manifest=None):
    """Re-express remaining placements in each new lowest-ID member's frame."""
    inputs, parent, out = map(Path, (inputs, parent, out))
    checked = verify(inputs, parent, expected_manifest=expected_manifest)
    original = json.loads((parent / "manifest.json").read_text())
    edges = np.load(parent / "joins.npy", allow_pickle=False)
    poses = np.load(parent / "placements.npy", allow_pickle=False)
    defer, roots = components(len(poses), edges)
    retained = np.delete(edges, sorted(defer), axis=0) if defer else edges
    _, x, y, r = poses.astype(np.int64).T
    t = (4 - r[roots])%4
    u, v = x - x[roots], y - y[roots]
    shifted = np.column_stack((roots, np.choose(t, (u, v, -u, -v)),
                               np.choose(t, (v, -u, -v, u)), (t+r)%4))
    if np.any(shifted != shifted.astype(np.int32)):
        raise ValueError("Rebased coordinates outside placement format")
    out.mkdir(exist_ok=False, parents=True)
    np.save(out/"joins.npy", retained)
    np.save(out/"placements.npy", shifted.astype(np.int32))
    record = dict(original, parent_sha256=checked["manifest_sha256"],
                  parameters=dict(policy="defer graph bridges", deferred=len(defer)),
                  matcher={"cycles.py": digest(__file__)},
                  outputs={f: digest(out/f) for f in ("joins.npy", "placements.npy")})
    manifest = out / "manifest.json"
    with manifest.open("x") as f:
        f.write(json.dumps(record, sort_keys=True, indent=2)+"\n")
    for path in out.iterdir():
        path.chmod(0o444)
    out.chmod(0o555)
    return dict(parent=checked["manifest_sha256"], manifest_sha256=digest(manifest),
                retained=len(retained), deferred=len(defer))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("parent", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--expected-manifest")
    print(json.dumps(filter_bridges(**vars(parser.parse_args()))))
