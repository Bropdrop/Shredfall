"""Run the ordered surrogate scale ladder. Revalidate completed runs on resume."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
SCALES = (100, 1_000, 10_000, 100_000, 1_000_000)
SEED = 1701
SOURCES = ("benchmark.py", "Makefile", "generate.py", "synthesize.cpp", "match.cpp",
           "solve.py", "verify.py", "verify_geometry.cpp", "requirements.txt")
TRUTH = ("truth.npy", "neighbors.npy")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def hashes(base, paths):
    return {name: digest(base / name) for name in paths}


def freeze(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as out:
        json.dump(obj, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")
    path.chmod(0o444)


def powercap():
    """Read package-level energy only. Negative or unreadable deltas are unknown."""
    root = Path("/sys/class/powercap")
    try:
        return {str(p): int(p.read_text()) for p in root.glob("*/energy_uj")
                if (p.parent / "name").read_text().strip().startswith("package-")}
    except (OSError, ValueError):
        return {}


def measure(work, stage, *args, allow_fail=False):
    # wait4 reports a per-child high water mark. Do not subtract cumulative maxima.
    command = [sys.executable, str(ROOT / f"{stage}.py"), *map(str, args)]
    log = work / f"{stage}.json"
    with log.open("x") as out:
        start_energy = powercap()
        start = time.monotonic()
        pid = os.posix_spawn(sys.executable, command, {**os.environ, "OPENBLAS_NUM_THREADS": "1"},
                             file_actions=[(os.POSIX_SPAWN_DUP2, out.fileno(), 1)])
        _, status, usage = os.wait4(pid, 0)
        elapsed = time.monotonic() - start
        end_energy = powercap()
    code = os.waitstatus_to_exitcode(status)
    if code and not (allow_fail and code == 2 and stage == "verify"):
        raise RuntimeError(f"{stage} failed ({code}), see {work}")
    joules = None
    if start_energy and end_energy.keys() == start_energy.keys():
        diff = [end_energy[k]-v for k, v in start_energy.items()]
        if min(diff) >= 0:
            joules = sum(diff)/1e6
    cpu = usage.ru_utime + usage.ru_stime
    return json.loads(log.read_text()), {
        "wall_s": elapsed, "cpu_s": cpu, "peak_rss_kib": usage.ru_maxrss,
        "measured_host_package_j": joules,
        "estimated_cpu_kwh_at_18w_per_active_core": cpu*18/3_600_000,
    }


def hostname_free_environment():
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")), None)
    return dict(cpu=cpu, python=platform.python_version(), system=platform.system(),
                architecture=platform.machine(), compiler=subprocess.check_output(
                    ["g++", "--version"], text=True).splitlines()[0],
                binaries=hashes(ROOT, ("_match.so", "_geometry.so", "_synthesize.so")))


def check_record(work, result, n, previous):
    if (result["count"] != n or result["previous_report_sha256"] != previous
            or result["code"] != hashes(ROOT, SOURCES)
            or result["truth"] != hashes(work / "truth", TRUTH)):
        raise ValueError("Input, code, or predecessor changed. Use a fresh series directory.")
    if result["environment"]["binaries"] != hostname_free_environment()["binaries"]:
        raise ValueError("Binaries changed. Use a fresh series directory.")
    output = subprocess.check_output([
        sys.executable, ROOT / "verify.py", work / "input", work / "solution",
        "--truth", work / "truth", "--expected-manifest", result["solver"]["manifest_sha256"]])
    if json.loads(output) != result["verification"]:
        raise ValueError("Recomputed verdict differs from saved verification")


def evaluate(work, n, previous):
    work.mkdir(parents=True, exist_ok=False)
    inputs, truth, out = (work / d for d in ("input", "truth", "solution"))
    stages = {}
    code = hashes(ROOT, SOURCES)
    environment = hostname_free_environment()
    data, stages["generate"] = measure(work, "generate", inputs, truth,
                                      "--count", n, "--seed", SEED + SCALES.index(n))
    answers = hashes(truth, TRUTH)
    freeze(work / "truth-commitment.json", answers)
    for f in (*truth.iterdir(), *inputs.iterdir()):
        f.chmod(0o444)
    solver, stages["solve"] = measure(work, "solve", inputs, out)
    if hashes(truth, TRUTH) != answers:
        raise RuntimeError("Answer key changed during solving")
    verification, stages["verify"] = measure(work, "verify", inputs, out, "--truth", truth,
                                            "--expected-manifest", solver["manifest_sha256"],
                                            allow_fail=True)
    if (code != hashes(ROOT, SOURCES) or environment != hostname_free_environment()
            or verification["fragments"] != n or data["count"] != n
            or hashes(truth, TRUTH) != answers):
        raise RuntimeError("Run inputs changed or incorrect count")
    return dict(count=n, previous_report_sha256=previous, code=code,
                environment=environment, dataset=data, stages=stages, truth=answers,
                solver=solver, manifest=json.loads((out / "manifest.json").read_text()),
                verification=verification, manual_edits=0, archivist_seconds_measured=None)


def ladder(through, runs, reports):
    if through not in SCALES:
        raise ValueError("Unknown scale")
    previous = None
    for n in SCALES:
        if n > through:
            break
        work, path = runs / f"scale-{n}", reports / f"scale-{n}.json"
        print(f"Checking {n:,} fragments", flush=True)
        if path.exists():
            report = json.loads(path.read_text())
            check_record(work, report, n, previous)
        else:
            report = evaluate(work, n, previous)
            freeze(path, report)
        v = report["verification"]
        print(json.dumps(v, sort_keys=True), flush=True)
        if not (v["verified"] and v["pinned"] and v["gate_passed"] and v["fragments"] == n):
            raise RuntimeError(f"Scale {n} failed. No advancement.")
        previous = digest(path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--through", type=int, choices=SCALES, default=SCALES[0])
    cli.add_argument("--runs", type=Path, default=Path("runs"))
    cli.add_argument("--reports", type=Path, default=Path("runs/reports"))
    ladder(**vars(cli.parse_args()))
