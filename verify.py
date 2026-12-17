"""Verify a Shredfall proposal, independently of the matcher and its feature code.

Run on a quiescent, read-only snapshot. To authenticate it, pin the manifest
digest via a separately trusted channel. Local hashes alone detect corruption.
Only the synthetic grading path reads answer keys.
"""
import argparse
import ctypes as ct
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


MIN_PRECISION = 0.99
MIN_RECALL = 0.80


def _require(valid, message):
    if not valid:
        raise ValueError(message)


def _sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _one_of_each(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs), 'duplicate manifest keys')
    return result


def _check_manifest(inputs, solution, expected):
    raw = (solution / 'manifest.json').read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected is not None:
        _require(digest == expected, 'manifest differs from pinned digest')
    record = json.loads(raw, object_pairs_hook=_one_of_each)
    _require(isinstance(record, dict) and record.get('schema') == 'shredfall/1'
             and isinstance(record.get('parameters'), dict), 'unsupported manifest')
    for key, base, names in (
        ('inputs', inputs, ('dataset.json', 'source.npy', 'hashes.npy')),
        ('outputs', solution, ('joins.npy', 'placements.npy')),
    ):
        hashes = record.get(key)
        _require(isinstance(hashes, dict) and set(hashes) == set(names),
                 f'unexpected {key} file list')
        for name in names:
            _require(_sha256(base / name) == hashes[name], f'hash mismatch for {name}')
    return digest


def _load(path, dtype, shape):
    result = np.load(path, mmap_mode='r', allow_pickle=False)
    _require(isinstance(result, np.memmap)
             and result.dtype == dtype and result.flags.c_contiguous
             and result.flags.aligned and result.ndim == len(shape)
             and all(n is None or n == actual for n, actual in zip(shape, result.shape))
             and result.offset + result.nbytes == path.stat().st_size,
             f'invalid array format, size or shape in {path.name}')
    return result


def _verify_scans(inputs):
    scans = _load(inputs / 'source.npy', np.uint8, (None, None, None, 3))
    n, s, h, _ = scans.shape
    _require(0 < n < 2**31 and 0 < s == h < 2**31, 'invalid fragment count or size')
    hashes = _load(inputs / 'hashes.npy', np.uint8, (n, 32))
    # Hash the complete raw record including both sides, padding and mask.
    data = memoryview(scans).cast('B')
    expected = memoryview(hashes).cast('B')
    stride = s * s * 3
    for i in range(n):
        if hashlib.sha256(data[i*stride:(i+1)*stride]).digest() != expected[32*i:32*(i+1)]:
            raise ValueError(f'fragment {i} digest mismatch')
    return scans


def _edges(poses, records):
    """Canonical edge keys. No endpoint reaches native code before validation."""
    n = len(poses)
    a, b = records[:, 0], records[:, 1]
    _require(np.all((a >= 0) & (a < n) & (b >= 0) & (b < n) & (a != b)),
             'bad edge endpoint')
    _require(np.all(poses[a, 0] == poses[b, 0]), 'edge between distinct groups')
    keys = np.minimum(a, b).astype(np.int64) * n + np.maximum(a, b)
    _require(np.unique(keys).size == len(keys), 'duplicate unordered edge')
    return keys


def _check_geometry(scans, poses, records, truth=False):
    n, s = scans.shape[:2]
    ids, turns = poses[:, 0], poses[:, 3]
    _require(np.all((ids >= 0) & (turns >= 0) & (turns <= 3)), 'invalid group or turn')
    if not truth:
        _require(np.all(ids <= np.arange(n)), 'component ID exceeds member ID')
        _require(np.all(poses[ids, 0] == ids) and not np.any(poses[ids, 1:]),
                 'missing canonical component root or nonzero root pose')
        _require(np.all((records[:, 2] >= 0) & (records[:, 2] <= 1_000_000)),
                 'out-of-range heuristic score')
    keys = _edges(poses, records)
    edges = np.ascontiguousarray(records[:, :2])
    lib = ct.CDLL(str(Path(__file__).with_name('_geometry.so').resolve()))
    check = lib.check_geometry
    check.restype = ct.c_int
    check.argtypes = [ct.c_int32, ct.c_int32, ct.c_void_p, ct.c_void_p, ct.c_int64,
                      ct.c_void_p, ct.c_bool, ct.POINTER(ct.c_int32)]
    at = (ct.c_int32 * 2)()
    error = check(n, s, scans.ctypes.data, poses.ctypes.data,
                  len(edges), edges.ctypes.data, truth, at)
    if error:
        i, j = at
        detail = {
            1: f'empty or nonbinary mask at fragment {i}',
            2: f'pixel overlap between fragments {i} and {j}',
            3: f'no edge contact between fragments {i} and {j}',
            4: f'incomplete truth adjacency on page {i}',
            5: f'disconnected component {i}',
            6: 'raster replay failed',
        }[error]
        raise ValueError(('truth' if truth else 'proposal') + ' failed replay, ' + detail)
    return keys


def _ratio(num, den):
    return float(num / den) if den else None


def _pairs(counts):
    return int(np.sum(counts * (counts - 1) // 2))


def _grade(poses, joins, keys, truth, neighbors, true_keys):
    # A fragment maps its true page frame to a component frame by a rigid
    # transform. For equal square supports, rotating around each square center
    # adds the same constant, which cancels when testing relative poses.
    component, x, y, turn = poses.T
    page, tx, ty, tr = truth.astype(np.int64).T
    delta = (turn - tr) % 4
    dx = x - np.choose(delta, (tx, ty, -tx, -ty))
    dy = y - np.choose(delta, (ty, -tx, -ty, tx))
    _, p, page_sizes = np.unique(page, return_inverse=True, return_counts=True)
    p = p.reshape(-1)
    sizes = np.bincount(component, minlength=len(poses))
    # Sort once to form nested groups by component, page and relative pose.
    # Equality classes suffice to grade all pairs without a quadratic loop.
    order = np.lexsort((dy, dx, delta, p, component))
    def changes(v):
        return v[order[1:]] != v[order[:-1]]

    comp_change = changes(component)
    page_change = comp_change | changes(p)
    pose_change = page_change | changes(delta) | changes(dx) | changes(dy)
    pose_class = np.empty_like(order)
    pose_class[order] = np.cumsum(np.r_[True, pose_change])
    pose_counts = np.diff(np.flatnonzero(np.r_[True, pose_change, True]))
    exact_pairs = _pairs(pose_counts)

    boundaries = np.flatnonzero(np.r_[True, page_change, True])
    owners = component[order[boundaries[:-1]]]
    majority = np.zeros_like(sizes)
    np.maximum.at(majority, owners, np.diff(boundaries))
    mixed = majority < sizes
    conflicts = mixed.copy()
    conflicts[component[order[1:][pose_change & ~page_change]]] = True
    conflicted_pages = np.bincount(p[conflicts[component]], minlength=len(page_sizes)) > 0
    pieces_per_page = np.bincount(p[order[boundaries[:-1]]], minlength=len(page_sizes))
    complete = ~conflicted_pages & (pieces_per_page == 1) & (page_sizes > 1)

    def aligned(records):
        return pose_class[records[:, 0]] == pose_class[records[:, 1]]

    aligned_edges = aligned(joins)
    correct = int(np.count_nonzero(aligned_edges & np.isin(keys, true_keys, assume_unique=True)))
    singletons = int(np.count_nonzero(sizes == 1))
    groups = int(np.count_nonzero(sizes))
    return {
        'pages': len(page_sizes),
        'complete_pages': int(np.count_nonzero(complete)),
        'partial_pages': int(np.count_nonzero(~complete & ~conflicted_pages)),
        'conflicted_pages': int(np.count_nonzero(conflicted_pages)),
        'components': groups,
        'mixed_components': int(np.count_nonzero(mixed)),
        'component_purity': float(majority.sum() / len(poses)),
        'unplaced_fragments': singletons,
        'joined_fragments': len(poses) - singletons,
        'true_joins': len(neighbors),
        'accepted_joins': len(joins),
        'correct_joins': correct,
        'false_joins': len(joins) - correct,
        'missed_joins': len(neighbors) - correct,
        'join_precision': _ratio(correct, len(joins)),
        'join_recall': _ratio(correct, len(neighbors)),
        'implied_join_recall': _ratio(np.count_nonzero(aligned(neighbors)), len(neighbors)),
        'placement_precision': _ratio(exact_pairs, _pairs(sizes)),
        'placement_recall': _ratio(exact_pairs, _pairs(page_sizes)),
        'review_components': groups,
        'review_joins': len(joins),
    }


def verify(input_dir, solution_dir, truth_dir=None, *, expected_manifest=None):
    """Raise on integrity failure. A proposal without an answer key cannot pass a scale gate."""
    inputs, solution = Path(input_dir), Path(solution_dir)
    digest = _check_manifest(inputs, solution, expected_manifest)
    scans = _verify_scans(inputs)
    poses = _load(solution / 'placements.npy', np.int32, (len(scans), 4))
    joins = _load(solution / 'joins.npy', np.int32, (None, 3))
    keys = _check_geometry(scans, poses, joins)
    result = dict(verified=True, manifest_sha256=digest, pinned=expected_manifest is not None,
                  fragments=len(scans), gate_passed=None, grade=None)
    if truth_dir is not None:
        directory = Path(truth_dir)
        truth = _load(directory / 'truth.npy', np.int32, (len(scans), 4))
        neighbors = _load(directory / 'neighbors.npy', np.int32, (None, 2))
        true_keys = _check_geometry(scans, truth, neighbors, truth=True)
        grade = _grade(poses, joins, keys, truth, neighbors, true_keys)
        result['grade'] = grade
        result['gate_passed'] = (grade['pages'] >= 2
                                 and (grade['join_precision'] or 0) >= MIN_PRECISION
                                 and (grade['join_recall'] or 0) >= MIN_RECALL)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input')
    parser.add_argument('solution')
    parser.add_argument('--truth')
    parser.add_argument('--expected-manifest', help='trusted SHA-256 of manifest.json')
    args = parser.parse_args()
    try:
        result = verify(args.input, args.solution, args.truth, expected_manifest=args.expected_manifest)
    except (ValueError, OSError, EOFError, OverflowError) as exc:
        print(json.dumps(dict(verified=False, error=str(exc))), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, indent=2))
    return 2 if result['gate_passed'] is False else 0


if __name__ == '__main__':
    sys.exit(main())
