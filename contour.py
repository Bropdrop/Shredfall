"""Small-batch alternative matcher for scans without four identifiable corners.

Use boundary chain codes on pixel vertices. A match votes for a rigid pose,
never for painting, deleting or interpolating an evidence pixel.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

from solve import digest

DIRECTIONS = (1, 1j, -1, -1j)  # east, south, west, north
WINDOW = 13


def turn(z, r, end=0):
    return z * (-1j)**r + (0, 1j, 1+1j, 1)[r % 4] * end


def boundaries(mask):
    """Walk each loop with the paper on the right, even around holes."""
    ys, xs = np.nonzero(mask)
    pixels = set((xs + 1j*ys).tolist())
    edges = set()
    for z in pixels:
        for d, offset in enumerate((0, 1, 1+1j, 1j)):
            if z - DIRECTIONS[d]*1j not in pixels:
                edges.add((z+offset, d))
    # Rightmost successor splits point contacts into distinct loops.
    remaining = edges.copy()
    while remaining:
        cursor = remaining.pop()
        start = cursor
        chain = []
        while True:
            z, d = cursor
            chain.append(cursor)
            v = z + DIRECTIONS[d]
            cursor = next((v, (d+k)%4) for k in (1, 0, -1) if (v, (d+k)%4) in edges)
            if cursor == start:
                break
            remaining.remove(cursor)
        if len(chain) >= WINDOW:
            yield chain


def windows(chain):
    loop = chain + chain[:WINDOW-1]
    for i, (z, d) in enumerate(chain):
        key = bytes((direction-d)%4 for _, direction in loop[i:i+WINDOW])
        if len(set(key)) >= 3 and sum(a != b for a,b in zip(key,key[1:])) >= 5:
            yield key, z, d


def hypotheses(scans):
    size = scans.shape[1]
    lookup = defaultdict(list)
    votes = Counter()
    for b, scan in enumerate(scans):
        pending = []
        for chain in boundaries(scan[...,0]):
            reverse = [(z+DIRECTIONS[d], (d+2)%4) for z,d in reversed(chain)]
            for key, z, direction in windows(reverse):
                candidates = lookup.get(key, ())
                if len(candidates) > 32:
                    continue
                for a, anchor, facing in candidates:
                    r = (direction-facing)%4
                    delta = anchor-turn(z, r, size)  # vertices include coordinate S
                    votes[a,b,delta,r] += 1
            pending.extend(windows(chain))
        for key, z, d in pending:
            lookup[key].append((b,z,d))
    return votes


def proposals(scans):
    """Rank by complementary chain length and independently count contacts."""
    size = scans.shape[1]
    votes = hypotheses(scans)
    arcs = []
    for (a,b,delta,r), support in votes.items():
        if support < 3:
            continue
        x, y = int(delta.real), int(delta.imag)
        rows, cols = np.nonzero(scans[b,...,0])
        z = turn(cols + 1j*rows, r, size-1) + delta
        u, v = np.int32(z.real), np.int32(z.imag)
        mask = scans[a,...,0]
        hit = (0<=v) & (v<size) & (0<=u) & (u<size)
        if mask[v[hit],u[hit]].any():
            continue
        count = 0
        error = 0.
        for du, dv in ((-1,0),(1,0),(0,-1),(0,1)):
            t = (0<=v+dv) & (v+dv<size) & (0<=u+du) & (u+du<size)
            k = np.flatnonzero(t)
            k = k[mask[v[k]+dv,u[k]+du] == 1]
            p = scans[a,v[k]+dv,u[k]+du,1:].astype(float)
            q = scans[b,rows[k],cols[k],1:]
            count += len(k)
            error += np.abs(p-q).sum()
        if count < 18:
            continue
        score = (1 - 6/(support+count)) * (1 - min(.6, error/(count*400)))
        if score >= .70:
            arcs.append((round(score*1_000_000), a,b,x,y,r))
    return sorted(arcs, reverse=True), len(votes)


def assemble(scans, arcs):
    """Enforce non-overlap and cycle consistency in a common pixel frame."""
    size = scans.shape[1]
    root = list(range(len(scans)))
    poses = [(0j,0)] * len(scans)
    groups = [{i} for i in root]
    used = []
    for scan in scans:
        y, x = np.nonzero(scan[...,0])
        used.append(set((x+1j*y).tolist()))
    joins = []
    for score,a,b,x,y,r in arcs:
        i,j = root[a], root[b]
        za, ra = poses[a]
        zb, rb = poses[b]
        angle = (ra + r - rb)%4
        shift = za + turn(complex(x, y), ra) - turn(zb, angle)
        if i == j:
            if angle or shift:
                continue
        else:
            fixed = {turn(z,angle,size-1)+shift for z in used[j]}
            if not used[i].isdisjoint(fixed):
                continue
            for member in groups[j]:
                z, t = poses[member]
                poses[member] = (turn(z,angle) + shift, (t+angle)%4)
                root[member] = i
            groups[i].update(groups[j])
            groups[j].clear()
            used[i].update(fixed)
            used[j].clear()
        joins.append((a,b,score))
    result = np.empty((len(root),4), np.int32)
    for group in groups:
        if group:
            key = min(group)
            o, rot = poses[key]
            for k in group:
                p, ang = poses[k]
                loc = turn(p-o, -rot)
                result[k] = key, int(loc.real), int(loc.imag), (ang-rot)%4
    return result, np.array(joins, np.int32).reshape(-1,3)


def solve(input_dir, solution_dir):
    src, out = Path(input_dir), Path(solution_dir)
    scans = np.load(src / "source.npy", mmap_mode="r", allow_pickle=False)
    if (scans.ndim != 4 or scans.dtype != np.uint8 or scans.shape[1] != scans.shape[2]
            or scans.shape[-1] != 3 or len(scans)>100):
        raise ValueError("Expected up to 100 segmented paired scans")
    arcs, candidates = proposals(scans)
    placements, joins = assemble(scans, arcs)
    out.mkdir(parents=True, exist_ok=False)
    np.save(out / "placements.npy", placements)
    np.save(out / "joins.npy", joins)
    record = {
        "schema": "shredfall/1", "status": "proposal requiring review",
        "inputs": {f: digest(src/f) for f in ("source.npy", "hashes.npy", "dataset.json")},
        "outputs": {f: digest(out/f) for f in ("placements.npy", "joins.npy")},
        "matcher": {"contour.py": digest(__file__)},
        "parameters": {"window": WINDOW, "method": "boundary turn voting"},
        "score": "heuristic similarity in millionths, uncalibrated",
        "convention": "rotate padded source CCW by r quarter turns, then translate by (x,y)",
    }
    path = out / "manifest.json"
    with path.open("x") as f:
        f.write(json.dumps(record, indent=2, sort_keys=True)+"\n")
    for f in out.iterdir():
        f.chmod(0o444)
    out.chmod(0o555)
    return dict(manifest_sha256=digest(path), candidates=candidates, arcs=len(arcs), joins=len(joins))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir")
    parser.add_argument("solution_dir")
    print(json.dumps(solve(**vars(parser.parse_args())), sort_keys=True))
