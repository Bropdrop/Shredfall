"""Package approved, segmented PNG pairs locally. No interpolation or inference."""
import argparse
import hashlib
import io
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

from solve import digest


def read_triplet(folder, name, mirror_back):
    files, channels = {}, []
    for kind in ("mask", "front", "back"):
        filename = f"{name}.{kind}.png"
        data = (folder / filename).read_bytes()
        files[filename] = hashlib.sha256(data).hexdigest()
        with Image.open(io.BytesIO(data)) as im:
            if (im.format != "PNG" or im.mode != "L" or im.n_frames != 1
                    or "transparency" in im.info or max(im.size) > 4096):
                raise ValueError(f"Expected one opaque 8-bit grayscale PNG in {filename}")
            channels.append(np.array(im))
    mask, front, back = channels
    if mask.shape != front.shape or mask.shape != back.shape:
        raise ValueError(f"Unregistered dimensions for {name}")
    if not np.any(mask) or np.any((mask != 0) & (mask != 255)):
        raise ValueError(f"Expected nonempty 0/255 mask for {name}")
    observed = mask // 255
    if mirror_back:
        back = back[:, ::-1]
    # Even hidden bytes are excluded. A black observed pixel remains black.
    return files, np.stack((observed, front * observed, back * observed), axis=-1)


def intake(scans, output, *, mirror_back=False, check=False):
    folder, dst = Path(scans).resolve(), Path(output).resolve()
    if folder.is_relative_to(dst) or dst.is_relative_to(folder):
        raise ValueError("Use disjoint intake and output directories")
    names = sorted(p.name.removesuffix(".mask.png") for p in folder.glob("*.mask.png"))
    if not 0 < len(names) <= 1_000_000:
        raise ValueError("Supply between one and one million mask files")
    for kind in ("front", "back"):
        suffix = f".{kind}.png"
        if names != sorted(p.name.removesuffix(suffix) for p in folder.glob("*"+suffix)):
            raise ValueError(f"Incomplete {kind} set")
    dims = []
    for name in names:
        with Image.open(folder / f"{name}.mask.png") as mask:
            dims.append(mask.size)
    side = max(12, max(max(d) for d in dims))
    if side > 4096:
        raise ValueError("Maximum supported side is 4096 pixels")
    shape = (len(names), side, side, 3)
    if check:
        packed = np.load(dst / "source.npy", allow_pickle=False, mmap_mode="r")
        if packed.shape != shape or packed.dtype != np.uint8:
            raise ValueError("Unexpected source dimensions")
    else:
        dst.mkdir(parents=True, exist_ok=False)
        if shutil.disk_usage(dst).free < len(names)*(3*side*side+32)+65536:
            raise OSError("Insufficient disk space for packed scans")
        packed = np.lib.format.open_memmap(dst / "source.npy", mode="w+", dtype=np.uint8, shape=shape)
    metadata = dict(schema="shredfall-png-v1", surrogate=False, size=side, count=len(names),
                    mirror_back=mirror_back, intake_sha256=digest(__file__), rows=[])
    hashes = np.empty((len(names),32), np.uint8)
    for i, name in enumerate(names):
        files, pixels = read_triplet(folder, name, mirror_back)
        h,w = pixels.shape[:2]
        row = np.zeros(shape[1:], np.uint8)
        row[:h,:w] = pixels
        if check:
            if not np.array_equal(row, packed[i]):
                raise ValueError(f"Pixel mismatch for fragment {i}")
        else:
            packed[i] = row
        hashes[i] = np.frombuffer(hashlib.sha256(row).digest(), np.uint8)
        metadata["rows"].append(dict(id=i, files=files, width=w, height=h))
    if check:
        if (metadata != json.loads((dst / "dataset.json").read_text()) or
                not np.array_equal(hashes, np.load(dst / "hashes.npy", allow_pickle=False))):
            raise ValueError("Original files, settings or commitments changed")
    else:
        packed.flush()
        np.save(dst / "hashes.npy", hashes)
        (dst / "dataset.json").write_text(json.dumps(metadata, indent=2, sort_keys=True)+"\n")
        for name in ("source.npy", "hashes.npy", "dataset.json"):
            (dst / name).chmod(0o444)
    return {"checked": check, "count": len(names), "dataset_sha256": digest(dst / "dataset.json")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scans", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mirror-back", action="store_true", help="horizontal flip before masking")
    parser.add_argument("--check", action="store_true", help="replay against existing package")
    print(json.dumps(intake(**vars(parser.parse_args()))))
