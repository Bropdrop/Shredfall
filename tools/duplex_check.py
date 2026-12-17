"""Offline geometric check on a published pair of Haifa MSS-20 photographs.

Download and attribution instructions in docs/datasets.md. Reports only numeric
statistics and a provisional transform. No image is rendered or written.
"""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.optimize import least_squares
from scipy.spatial import cKDTree


FILES = {
    "hg1.jpg": "7d7df953520743b9369fdc1c3f4bae2bbe4bd44984a59ba46597fe1bd2e608b4",
    "hg3.jpg": "51e295d0a5e3f26ece6233b4914de3721e0dee26e5f6ab45dfe9c49264f439a3",
}


def features(path):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != FILES[path.name]:
        raise ValueError(f"Source hash mismatch for {path.name}")
    rgb = np.asarray(Image.open(BytesIO(raw)), dtype=np.int16)
    # Warm paper on a neutral grid. Ignore disconnected objects such as the ruler.
    warm = rgb[:, :, 0] - rgb[:, :, 2] > 22
    labels, _ = ndimage.label(ndimage.gaussian_filter(warm.astype(float), 1) > 0.33)
    paper = labels == 1 + np.bincount(labels.ravel())[1:].argmax()
    solid = ndimage.binary_fill_holes(paper)
    outline = solid & ~ndimage.binary_erosion(solid)
    # Bright disconnected islands of backing grid inside paper are candidate
    # lacunae. Exclude the outline band. These never enter the optimizer.
    gaps = solid & ~warm & (rgb[:, :, 2] > 140)
    gaps &= ndimage.minimum_filter(solid, size=31)
    labels, _ = ndimage.label(gaps)
    gaps &= np.bincount(labels.ravel())[labels] >= 100
    return np.argwhere(outline)[:, ::-1], np.argwhere(gaps)[:, ::-1]


def register(front, back, axes):
    """Fit a similarity transform in (x, y) pixel coordinates from back to front."""
    target, front_gaps = front
    source, back_gaps = back
    tree = cKDTree(target)

    def center(points):
        return (points.max(axis=0) + points.min(axis=0)) / 2

    tx, ty = center(target)
    origin = center(source)
    reflection = np.diag(axes)

    def transform(params):
        a, b, x, y = params
        linear = np.array([[a, -b], [b, a]]) @ reflection
        return linear, [x, y] - linear @ origin

    def residual(params):
        linear, shift = transform(params)
        return tree.query(source @ linear.T + shift)[0]

    initial = np.array([1., 0., tx, ty])
    bounds = np.array([0.05, 0.05, 40, 40])
    solution = least_squares(
        residual, initial, bounds=(initial - bounds, initial + bounds),
        x_scale="jac", loss="soft_l1", f_scale=3,
    )
    if not solution.success:
        raise RuntimeError(solution.message)
    linear, shift = transform(solution.x)

    def score(matrix, delta):
        # Bidirectional fraction of candidate gap pixels with support nearby.
        moved = back_gaps @ matrix.T + delta
        a = cKDTree(front_gaps).query(moved)[0]
        b = cKDTree(moved).query(front_gaps)[0]
        return {
            f"within_{r}px": round(float(((a <= r).mean() + (b <= r).mean()) / 2), 4)
            for r in [2, 5, 10]
        }

    return {
        "back_to_front_xy": np.column_stack([linear, shift]).round(7).tolist(),
        "outline_median_px": round(float(np.median(solution.fun)), 3),
        "outline_p90_px": round(float(np.percentile(solution.fun, 90)), 3),
        "gap_support_centered": score(*transform(initial)),
        "gap_support_fitted": score(linear, shift),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory containing hg1.jpg and hg3.jpg")
    args = parser.parse_args()
    pair = [features(args.directory / filename) for filename in FILES]
    print(json.dumps({
        "source_sha256": FILES,
        "gap_pixel_counts": [len(gaps) for _, gaps in pair],
        "no_mirror": register(*pair, (1, 1)),
        "flip_x": register(*pair, (-1, 1)),
        "flip_y": register(*pair, (1, -1)),
        "half_turn": register(*pair, (-1, -1)),
    }, indent=2))


if __name__ == "__main__":
    main()
