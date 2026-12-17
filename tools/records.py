"""Check regenerated files against published pins. Optionally export placement records."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

SCALES = (100, 1000, 10_000, 100_000, 1_000_000)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(runs, reports, through):
    previous = None
    members = {}
    for count in SCALES:
        name = f"scale-{count}"
        path = reports / f"{name}.json"
        record = json.loads(path.read_text())
        v = record["verification"]
        if (record["previous_report_sha256"] != previous or record["count"] != count
                or not v["verified"] or not v["pinned"] or not v["gate_passed"]
                or v["fragments"] != count):
            raise ValueError(f"Broken report chain or failed gate at {count}")
        previous = digest(path)
        root = runs / name
        solution = root / "solution"
        pin = v["manifest_sha256"]
        if digest(solution / "manifest.json") != pin:
            raise ValueError(f"Manifest mismatch at {count}")
        manifest = json.loads((solution / "manifest.json").read_text())
        if manifest != record["manifest"] or json.loads((root/"verify.json").read_text()) != v:
            raise ValueError(f"Replay result differs at {count}")
        for folder, table in (("input",manifest["inputs"]), ("truth",record["truth"]),
                              ("solution",manifest["outputs"])):
            for filename, expected in table.items():
                if Path(filename).name != filename or digest(root/folder/filename) != expected:
                    raise ValueError(f"Mismatch in {name}/{folder}/{filename}")
        members[f"results/{name}.json"] = path
        for filename in ("manifest.json", "placements.npy", "joins.npy"):
            members[f"{name}/solution/{filename}"] = solution/filename
        print(f"{count:,} reproduced   {pin}", flush=True)
        if through == count:
            break
    return members


def archive(path, members):
    # Store a compact, standalone copy of the reports and their placement records.
    # Matching source pixels and answer keys are regenerated separately.
    with zipfile.ZipFile(path, "x") as z:
        for name, src in sorted(members.items()):
            entry = zipfile.ZipInfo(name)
            entry.external_attr = 0o100444 << 16
            z.writestr(entry, src.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(path) as z:
        if set(z.namelist()) != set(members):
            raise ValueError("Incomplete output")
        for name, src in members.items():
            if hashlib.sha256(z.read(name)).hexdigest() != digest(src):
                raise ValueError(f"Read-back failure for {name}")
    path.chmod(0o444)
    print("Archive SHA-256", digest(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=Path("runs"))
    parser.add_argument("--reports", type=Path, default=Path("results"))
    parser.add_argument("--through", type=int, choices=SCALES, default=100)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    files = check(args.runs, args.reports, args.through)
    if args.archive:
        archive(args.archive, files)
