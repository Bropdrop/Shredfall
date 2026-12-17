"""Create reproducible mixed-page surrogate scans and a separate truth set."""

import argparse
import ctypes as ct
import hashlib
import json
import math
from pathlib import Path
import shutil

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
HISTORICAL = {
    "path": "data/constitution.jpg",
    "name": "United States Constitution, page 1 (1787), US National Archives",
    "sha256": "9c159ca9863f52ad038805e43c9e68ec24961ba5d7ac07b47e235fd442b3de1a",
    "crop_xyxy": [260, 460, 2860, 3060],
    "sampling": "recto of every eighth page starting at zero, grayscale Lanczos",
}


def ink_plates(scale, historical):
    """Eight fictional synthetic forms plus one optional public-domain manuscript."""
    side = 136 * scale
    plates = np.full((9, side, side), 255, dtype="u1")
    title = ImageFont.load_default(size=11 * scale)
    body = ImageFont.load_default(size=8 * scale)
    for i in range(8):
        sheet = Image.new("L", (side, side), 255)
        draw = ImageDraw.Draw(sheet)
        draw.text((5*scale, 5*scale), f"TEST FORM  /  0{i+1}", font=title, fill=20)
        draw.line((4*scale, 19*scale, 130*scale, 19*scale), fill=36, width=scale)
        nouns = ("tile", "line", "circle", "wedge", "dot", "bar", "ring", "arc")
        for j in range(7):
            y = (23 + 12*j)*scale
            item = nouns[(i + j) % len(nouns)]
            label = f"{j+1}   {item:<7}  {17*i+31*j:03d}    {i+3*j:02d} units"
            draw.text((6*scale, y), label, font=body, fill=18 + (i*27+j*13) % 80)
            if (i+j) % 3 == 0:
                draw.line((2*scale, y+9*scale, 125*scale, y+9*scale), fill=163, width=scale)
        # Hand-drawn loops crossing several tears. The historical plate carries
        # real script. These non-linguistic pen strokes are only a proxy.
        points = []
        for j in range(8):
            x, y = (5+12*j)*scale, (116-((j+i)%4))*scale
            high = (5+(5*j+2*i)%10)*scale
            points.extend([(x, y), (x+8*scale, y-high), (x+3*scale, y-high),
                           (x+4*scale, y), (x+8*scale, y-3*scale)])
        draw.line(points, fill=65, width=scale)
        plates[i] = np.asarray(sheet)

    if historical:
        path = ROOT / HISTORICAL["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != HISTORICAL["sha256"]:
            raise ValueError("Historical source checksum mismatch")
        with Image.open(path) as scan:
            # Crop to the writing, avoiding a distorted aspect ratio.
            writing = scan.convert("L").crop(HISTORICAL["crop_xyxy"])
            plates[8] = np.asarray(writing.resize((side, side), Image.Resampling.LANCZOS))
    return plates


def generate(input_dir, truth_dir, *, count=100, seed=42, size=48, missing=None,
             occlusion=None, discoloration=None, stress=False, synthetic_only=False,
             repeat_cuts=False):
    """Create a new, disjoint scan and truth pair, refusing prior outputs."""
    if not (1 <= count <= 1_000_000 and 0 <= seed < 2**64):
        raise ValueError("Count must be in 1..1000000, seed an unsigned 64-bit integer")
    if not (48 <= size <= 768 and size % 48 == 0):
        raise ValueError("Size must be a multiple of 48 in 48..768")
    if missing is None:
        missing = .18 if stress else .07
    if occlusion is None:
        occlusion = .22 if stress else .04
    if discoloration is None:
        discoloration = 24 if stress else 8
    if not (0 <= missing <= .5 and 0 <= occlusion <= 1 and 0 <= discoloration <= 64):
        raise ValueError("Invalid missing rate, occlusion rate or discoloration")
    input_dir, truth_dir = Path(input_dir).resolve(), Path(truth_dir).resolve()
    if input_dir.is_relative_to(truth_dir) or truth_dir.is_relative_to(input_dir):
        raise ValueError("Input and truth must have separate paths")
    for d in (input_dir, truth_dir):
        if d.exists() and any(d.iterdir()):
            raise FileExistsError(f"Refusing to overwrite {d}")
        d.mkdir(parents=True, exist_ok=True)

    # Avoid a SIGBUS while writing a sparse memory map on an undersized disk.
    scan_bytes = count * (size * size * 3 + 32) + 65536
    truth_bytes = count * 32 + 65536
    if input_dir.stat().st_dev == truth_dir.stat().st_dev:
        scan_bytes += truth_bytes
    for d, needed in ((input_dir, scan_bytes), (truth_dir, truth_bytes)):
        if needed > shutil.disk_usage(d).free:
            raise OSError(f"Insufficient disk space for {d} (need {needed} bytes)")

    pages = max(math.ceil(count/16), round(count / (16*(1 - missing))))
    plates = ink_plates(size // 48, not synthetic_only)
    lib = ct.CDLL(str(ROOT / "_synthesize.so"))
    lib.synthesize.argtypes = [ct.c_int]*3 + [ct.c_uint64] + [ct.c_int]*5 + [ct.c_void_p]*4
    lib.synthesize.restype = ct.c_int
    source = np.lib.format.open_memmap(input_dir / "source.npy", mode="w+",
                                       dtype="u1", shape=(count, size, size, 3))
    truth = np.empty((count, 4), dtype=np.int32)
    pairs = np.empty((2*count, 2), dtype=np.int32)
    length = lib.synthesize(count, pages, size, seed, round(occlusion * 1_000_000),
                            discoloration, stress, not synthetic_only, repeat_cuts,
                            plates.ctypes.data, source.ctypes.data, truth.ctypes.data,
                            pairs.ctypes.data)
    if length < 0:
        raise RuntimeError("Unexpected non-grid physical contacts")
    source.flush()
    hashes = np.empty((count, 32), dtype=np.uint8)
    view = memoryview(hashes).cast("B")
    raw = memoryview(source).cast("B")
    stride = size * size * 3
    for i in range(count):
        view[32*i:32*(i+1)] = hashlib.sha256(raw[i*stride:(i+1)*stride]).digest()
    np.save(input_dir / "hashes.npy", hashes)
    np.save(truth_dir / "truth.npy", truth)
    pairs = pairs[:length]
    pairs = pairs[np.lexsort((pairs[:, 1], pairs[:, 0]))]
    np.save(truth_dir / "neighbors.npy", pairs)

    metadata = {
        "schema": "shredfall-surrogate-v1", "surrogate": True,
        "count": count, "seed": seed, "size": size, "stress": stress, "repeat_cuts": repeat_cuts,
        "missing": missing, "occlusion": occlusion, "discoloration": discoloration,
        "pages_before_loss": pages, "cells_per_page": 16,
        "missing_cells": pages*16-count, "synthetic_only": synthetic_only,
        "channels": ["observed mask", "recto", "registered verso"],
        "historical_source": None if synthetic_only else HISTORICAL,
        "ink_plates_sha256": hashlib.sha256(plates).hexdigest(),
        "pillow": PIL.__version__, "numpy": np.__version__,
        "generator_sha256": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
                             for p in ("generate.py", "synthesize.cpp")},
    }
    (input_dir / "dataset.json").write_text(json.dumps(metadata, indent=2, sort_keys=True)+"\n")
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("truth_dir", type=Path)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--size", type=int, default=48, help="scan width, multiple of 48")
    parser.add_argument("--missing", type=float, help="target loss, rounded to whole pages")
    parser.add_argument("--occlusion", type=float, help="probability of obscuring part of a scan")
    parser.add_argument("--discoloration", type=int, help="max absolute intensity shift per scan")
    parser.add_argument("--stress", action="store_true", help="heavier loss, occlusion and abrasion")
    parser.add_argument("--repeat-cuts", action="store_true",
                        help="identical tear shapes on consecutive pairs of pages")
    parser.add_argument("--synthetic-only", action="store_true", help="omit the public-domain manuscript")
    print(json.dumps(generate(**vars(parser.parse_args())), sort_keys=True))


if __name__ == "__main__":
    main()
