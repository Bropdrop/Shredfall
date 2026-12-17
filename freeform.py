"""Independent shape challenge with 100 unabraded, non-grid surrogate fragments."""

import argparse
import hashlib
import json
from collections import deque
from pathlib import Path

import numpy as np
import PIL

from generate import ink_plates

WIDTH, SIDE, CELLS, PAGES = 128, 64, 20, 5
COUNT = CELLS * PAGES


def field(rng, x, y, pitch, amplitude):
    """Bilinear displacement in sixteenths of a pixel, with integer arithmetic."""
    n = WIDTH // pitch + 2
    a = rng.integers(-amplitude, amplitude+1, size=(n, n))
    i, u = divmod(x, pitch)
    j, v = divmod(y, pitch)
    p = a[j, i]*(pitch-u) + a[j, i+1]*u
    q = a[j+1, i]*(pitch-u) + a[j+1, i+1]*u
    return (p*(pitch-v) + q*v)//(pitch*pitch)


def connected(labels):
    """Grow the largest component of each cell into any disconnected specks."""
    visited = np.zeros_like(labels, dtype=bool)
    regions = [[] for _ in range(CELLS)]

    def neighbors(y, x):
        if y: yield y-1, x
        if x: yield y, x-1
        if x+1 < WIDTH: yield y, x+1
        if y+1 < WIDTH: yield y+1, x

    for y, x in np.ndindex(labels.shape):
        if visited[y, x]:
            continue
        label = labels[y, x]
        visited[y, x] = True
        group = [(y, x)]
        for row, col in group:
            for p in neighbors(row, col):
                if not visited[p] and labels[p] == label:
                    visited[p] = True
                    group.append(p)
        if len(group) > len(regions[label]):
            regions[label] = group

    out = np.full_like(labels, -1)
    queue = deque()
    for label, group in enumerate(regions):
        for p in group:
            out[p] = label
            queue.append(p)
    while queue:
        p = queue.popleft()
        for q in neighbors(*p):
            if out[q] < 0:
                out[q] = out[p]
                queue.append(q)
    return out


def partition(rng):
    """Best-candidate point process followed by warped Euclidean Voronoi cells."""
    y, x = np.indices((WIDTH, WIDTH))
    for _ in range(100):
        sites = [rng.integers(6, WIDTH-6, size=2)]
        while len(sites) < CELLS:
            candidates = rng.integers(6, WIDTH-6, size=(24, 2))
            delta = candidates[:, None] - np.asarray(sites)
            sites.append(candidates[np.argmax(np.min((delta**2).sum(axis=2), axis=1))])

        def warp(a):
            return (16*a + field(rng, x, y, 16, 69) + field(rng, x, y, 3, 19)
                    + rng.integers(-10, 11, size=a.shape))

        u, v = warp(x), warp(y)
        d2 = [(u-16*sx)**2 + (v-16*sy)**2 for sx, sy in sites]
        labels = connected(np.argmin(d2, axis=0))
        boxes = [np.where(labels == i) for i in range(CELLS)]
        if all(len(rows) > 100 and max(np.ptp(rows), np.ptp(cols)) < SIDE-4
               for rows, cols in boxes):
            return labels, boxes
    raise RuntimeError("Unable to find an unclipped partition for this seed")


def generate(input_dir, truth_dir, *, seed=2026):
    scans, key = Path(input_dir).resolve(), Path(truth_dir).resolve()
    if scans.is_relative_to(key) or key.is_relative_to(scans):
        raise ValueError("Choose disjoint input and truth directories")
    for path in (scans, key):
        if path.exists() and any(path.iterdir()):
            raise FileExistsError(path)
        path.mkdir(parents=True, exist_ok=True)
    rng = np.random.Generator(np.random.PCG64(seed))
    ids = rng.permutation(COUNT).reshape(PAGES, CELLS)
    plates = ink_plates(1, False)
    rows, cols = np.indices((WIDTH, WIDTH))
    source = np.zeros((COUNT, SIDE, SIDE, 3), dtype=np.uint8)
    poses = np.empty((COUNT, 4), dtype=np.int32)
    contacts = set()
    for page in range(PAGES):
        labels, boxes = partition(rng)
        paper = (220 + field(rng, cols, rows, 10, 18)
                 + rng.integers(-4, 5, size=(WIDTH, WIDTH)))
        recto = plates[page, :WIDTH, :WIDTH] * paper // 255
        verso = plates[page+3, :WIDTH, :WIDTH][:, ::-1] * paper // 255
        for label, (y, x) in enumerate(boxes):
            i = ids[page, label]
            r = int(rng.integers(4))
            left = x.min() - (SIDE-1-np.ptp(x))//2 - rng.integers(-1, 2)
            top = y.min() - (SIDE-1-np.ptp(y))//2 - rng.integers(-1, 2)
            image = np.rot90(source[i], r)
            image[y-top, x-left, 0] = 1
            image[y-top, x-left, 1] = recto[y, x]
            image[y-top, x-left, 2] = verso[y, x]
            poses[i] = page, left, top, r
        owners = ids[page, labels]
        for view in (owners, owners.T):
            a, b = view[:-1], view[1:]
            seams = a != b
            contacts.update(zip(np.minimum(a[seams], b[seams]), np.maximum(a[seams], b[seams])))

    hashes = np.stack([np.frombuffer(hashlib.sha256(s).digest(), dtype=np.uint8) for s in source])
    np.save(scans / "source.npy", source)
    np.save(scans / "hashes.npy", hashes)
    np.save(key / "truth.npy", poses)
    np.save(key / "neighbors.npy", np.array(sorted(contacts), dtype=np.int32))
    data = dict(schema="shredfall-surrogate-v1", surrogate=True, seed=seed, size=SIDE,
                count=COUNT, generator="freeform", partition="warped Voronoi",
                pages_before_loss=PAGES, cells_per_page=CELLS, page_side=WIDTH,
                missing_cells=0, occlusion=0, stress=False, repeat_cuts=False,
                synthetic_only=True, historical_source=None, numpy=np.__version__,
                pillow=PIL.__version__, ink_plates_sha256=hashlib.sha256(plates).hexdigest(),
                channels=["observed mask", "recto", "registered verso"],
                generator_sha256={name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                  for name in ("generate.py", "freeform.py")})
    (scans / "dataset.json").write_text(json.dumps(data, sort_keys=True, indent=2)+"\n")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("truth_dir", type=Path)
    parser.add_argument("--seed", type=int, default=2026)
    print(json.dumps(generate(**vars(parser.parse_args())), sort_keys=True))
