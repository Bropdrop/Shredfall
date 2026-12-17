"""Verify and package selected assemblies into a single offline HTML file."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

TEMPLATES = Path(__file__).parent
BYTE_LIMIT = 32 * 1024 * 1024
PIXEL_LIMIT = 8_000_000


def encode(data):
    return base64.b64encode(data).decode("ascii")


def bundle(inputs, solution, manifest_hash, *, component=None, limit=48, start=None, rotate=0):
    """Copy whole components only. All input files must already be verified."""
    source = np.load(inputs / "source.npy", mmap_mode="r")
    hashes = np.load(inputs / "hashes.npy", mmap_mode="r")
    poses = np.load(solution / "placements.npy", mmap_mode="r")
    edges = np.load(solution / "joins.npy", mmap_mode="r")
    side = source.shape[1]
    keys, sizes = np.unique(poses[:, 0], return_counts=True)
    if component is not None:
        if component not in keys:
            raise ValueError("No assembly has that component ID")
        selection = [component]
    else:
        if limit < 1:
            raise ValueError("Assembly limit must be positive")
        order = np.lexsort((keys, -sizes))[:limit]
        fits = sizes[order].cumsum() * side**2 * 3 <= BYTE_LIMIT
        selection = keys[order[fits]].tolist()
    ids = np.flatnonzero(np.isin(poses[:, 0], selection))
    if not len(ids) or len(ids) * side**2 * 3 > BYTE_LIMIT:
        raise ValueError("Export exceeds 32 MiB of scans. Select a smaller assembly.")
    if start is not None and start not in selection:
        raise ValueError("Starting assembly must be in the exported selection")
    groups = {key: {"id": key, "scans": [], "joins": []} for key in selection}
    for row in ids:
        key, x, y, turn = poses[row].tolist()
        raw = source[row].copy()
        digest = hashes[row].tobytes().hex()
        if hashlib.sha256(raw.tobytes()).hexdigest() != digest:
            raise ValueError(f"Source changed during export at row {row}")
        # Excluded pixels are never bundled, including on the registered reverse.
        raw[raw[:, :, 0] == 0] = 0
        groups[key]["scans"].append({
            "id": int(row), "x": x, "y": y, "r": turn, "sha": digest,
            "bytes": encode(zlib.compress(raw.tobytes())),
        })
    for a, b, score in edges[np.isin(poses[edges[:, 0], 0], selection)].tolist():
        groups[int(poses[a, 0])]["joins"].append([a, b, score])
    for group in groups.values():
        group["joins"].sort(key=lambda j: (j[2], j[0], j[1]))
        bounds = [np.ptp([f[k] for f in group["scans"]]) + side for k in ("x", "y")]
        if max(bounds) > 8192 or bounds[0] * bounds[1] > PIXEL_LIMIT:
            raise ValueError(f"Assembly {group['id']} exceeds browser limits")
    metadata = json.loads((inputs / "dataset.json").read_text(encoding="utf-8"))
    surrogate = (metadata.get("schema") == "shredfall-surrogate-v1"
                 and metadata.get("surrogate") is True)
    return {
        "manifest": manifest_hash, "side": side, "total": len(source),
        "count": len(ids), "assemblies": len(keys), "groups": list(groups.values()),
        "benchmark": surrogate, "start": start, "rotate": rotate,
    }


def render(data):
    """Inline the scripts and verify the embedded payload again in the browser."""
    content = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    script = (TEMPLATES / "viewer.js").read_text(encoding="utf-8")
    style = (TEMPLATES / "style.css").read_text(encoding="utf-8")
    html = (TEMPLATES / "template.html").read_text(encoding="utf-8")
    return (html.replace("$CSP", encode(hashlib.sha256(script.encode()).digest()))
            .replace("$HASH", hashlib.sha256(content.encode()).hexdigest())
            .replace("$STYLE", style).replace("$SCRIPT", script).replace("$DATA", content))


def main():
    import verify

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("solution", type=Path)
    parser.add_argument("output", type=Path, help="new local HTML file (contains scan data)")
    parser.add_argument("--expected-manifest", help="pin a trusted SHA-256 digest")
    parser.add_argument("--start", type=int, help="open this assembly at launch")
    parser.add_argument("--rotate", type=int, choices=(0, 90, 180, 270), default=0,
                        help="initial clockwise display rotation only")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--component", type=int, help="one component ID to display")
    group.add_argument("--limit", type=int, default=48, help="maximum assemblies (default 48)")
    args = parser.parse_args()
    try:
        result = verify.verify(args.inputs, args.solution, expected_manifest=args.expected_manifest)
        if not result["verified"]:
            raise ValueError("Independent verification failed")
        data = bundle(args.inputs, args.solution, result["manifest_sha256"],
                      component=args.component, limit=args.limit,
                      start=args.start, rotate=args.rotate)
        data["pinned"] = result["pinned"]
        page = render(data)
        with args.output.open("x", encoding="utf-8", newline="\n") as output:
            output.write(page)
    except (ValueError, OSError, OverflowError, EOFError) as error:
        parser.error(str(error))
    print(f"{args.output} includes {data['count']} of {data['total']} scans "
          f"in {len(data['groups'])} assemblies. Keep this file with the evidence.")


if __name__ == "__main__":
    main()
