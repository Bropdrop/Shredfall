"""Second check for small published trials using explicit pixels and marker pairs.

This implementation imports neither the matcher nor the primary verifier.
It intentionally enumerates pairs and repaints both layouts from scratch.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

import numpy as np


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def replay(rows, source):
    # Map three non-collinear sensor locations into the output via NumPy's
    # actual rotation. The three positions also determine the rigid frame.
    points = np.zeros(source.shape[1:3], dtype=np.uint8)
    points[0, 0], points[0, 1], points[1, 0] = 1, 2, 3
    groups = defaultdict(list)
    frames = {}
    for i, (group, x, y, r) in enumerate(rows.tolist()):
        groups[group].append(i)
        rotated = np.rot90(points, r)
        frames[i] = []
        for label in (1, 2, 3):
            (row, col), = np.argwhere(rotated == label)
            frames[i].append(complex(col + x, row + y))

    contacts, relative = set(), {}
    for members in groups.values():
        owner = {}
        for i in members:
            _, x, y, r = rows[i].tolist()
            for row, col in np.argwhere(np.rot90(source[i, :, :, 0], r)).tolist():
                location = complex(x + col, y + row)
                require(location not in owner, f'collision at {location} on piece {i}')
                for step in (-1, 1, 1j, -1j):
                    other = owner.get(location + step)
                    if other is not None and other != i:
                        contacts.add((other, i))
                owner[location] = i
        for i, j in combinations(members, 2):
            origin, unit, _ = frames[i]
            # Express j's three markers in the local unit basis of i.
            relative[i, j] = tuple((p - origin) / (unit - origin) for p in frames[j])
    return groups, contacts, relative


def audit(run, report):
    inputs, truth, solution = (run / name for name in ('input', 'truth', 'solution'))
    record = json.loads(report.read_text())
    expected = record['verification']
    manifest = (solution / 'manifest.json').read_bytes()
    require(sha256(manifest).hexdigest() == expected['manifest_sha256'], 'manifest mismatch')
    files = json.loads(manifest)
    for base, hashes, names in (
        (inputs, files['inputs'], ('source.npy', 'hashes.npy', 'dataset.json')),
        (solution, files['outputs'], ('placements.npy', 'joins.npy')),
        (truth, record['truth'], ('truth.npy', 'neighbors.npy')),
    ):
        for name in names:
            with (base / name).open('rb') as f:
                h = sha256()
                for chunk in iter(lambda: f.read(1024 * 1024), b''):
                    h.update(chunk)
            require(h.hexdigest() == hashes[name], f'{name} mismatch')

    source = np.load(inputs / 'source.npy', mmap_mode='r')
    require(1 < len(source) == record['count'] <= 1000, 'use only for small trials')
    poses, labels = np.load(solution / 'placements.npy'), np.load(truth / 'truth.npy')
    joins = {tuple(sorted(row[:2])) for row in np.load(solution / 'joins.npy').tolist()}
    neighbors = {tuple(sorted(row)) for row in np.load(truth / 'neighbors.npy').tolist()}
    components, observed, proposed = replay(poses, source)
    pages, actual, correct = replay(labels, source)
    require(actual == neighbors, 'independent truth adjacency mismatch')
    require(joins <= observed, 'accepted join lacks physical contact')

    exact = {pair for pair, frame in proposed.items() if correct.get(pair) == frame}
    successes = len(joins & actual & exact)
    complete = 0
    for members in pages.values():
        linked = components[poses[members[0], 0]]
        if len(members) > 1 and linked == members:
            complete += all(pair in exact for pair in combinations(members, 2))
    checked = dict(
        components=len(components), pages=len(pages), complete_pages=complete,
        true_joins=len(actual), accepted_joins=len(joins), correct_joins=successes,
        false_joins=len(joins)-successes,
        join_precision=successes/len(joins) if joins else None,
        join_recall=successes/len(actual) if actual else None,
        placement_precision=len(exact)/len(proposed) if proposed else None,
        placement_recall=len(exact)/len(correct) if correct else None,
    )
    for key, value in checked.items():
        require(expected['grade'][key] == value, f'disagreement on {key}, audit got {value}')
    return {
        'count': len(source),
        'report_sha256': sha256(report.read_bytes()).hexdigest(),
        'audit_script_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
        'checked': checked,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.run, args.report), sort_keys=True))
