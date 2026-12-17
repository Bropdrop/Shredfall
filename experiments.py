"""Small controlled comparisons. Never advance a failed challenge to a larger scale."""
import argparse
from pathlib import Path

from benchmark import ROOT, TRUTH, digest, freeze, hashes, measure

VARIANTS = {
    "fused": [],
    "dense": ["--dense"],
    "exact": ["--budget", "0"],
    "geometry": ["--mode", "geometry"],
    "texture": ["--mode", "texture"],
    "recto": ["--mode", "recto"],
    "duplex": ["--mode", "duplex"],
    "pairs": ["--pairs-only"],
}


def experiment(work, generator, variants, reference=None):
    work.mkdir(exist_ok=False, parents=True)
    report = {"variants": {}}
    if reference is not None:
        data = reference
    else:
        data = work
        report["dataset"], report["generation"] = measure(
            work, "generate", data / "input", data / "truth", "--count", 100, *generator)
    inputs, truth = data / "input", data / "truth"
    report["truth"] = hashes(truth, TRUTH)
    report["input_sha256"] = digest(inputs / "source.npy")
    for mode in variants:
        child = work / mode
        child.mkdir()
        out = child / "solution"
        solver, solve_time = measure(child, "solve", inputs, out, *VARIANTS[mode])
        result, verify_time = measure(child, "verify", inputs, out, "--truth", truth,
                                      "--expected-manifest", solver["manifest_sha256"],
                                      allow_fail=True)
        if hashes(truth, TRUTH) != report["truth"] or not result["verified"]:
            raise RuntimeError("Integrity check failed")
        files = hashes(out, ["joins.npy", "placements.npy"])
        report["variants"][mode] = dict(solver=solver, verification=result, files=files,
                                         solve=solve_time, verify=verify_time)
        grade = result["grade"]
        print(work.name, mode, grade["correct_joins"], "/", grade["true_joins"],
              "false", grade["false_joins"], "complete", grade["complete_pages"],
              "compared", solver["comparisons"], flush=True)
    if "dense" in variants:
        v = report["variants"]
        report["identical_to_exhaustive"] = v["fused"]["files"] == v["dense"]["files"]
    return report


def main(runs, output):
    root = runs / "experiments"
    root.mkdir(parents=True, exist_ok=False)
    series = {}
    # Reference only already verified standard runs.
    for n in (100, 1000):
        source = runs / f"scale-{n}"
        import json
        check = json.loads((source / "verify.json").read_text())
        if not check["gate_passed"] or check["fragments"] != n:
            raise RuntimeError("Missing validated reference run")
        series[str(n)] = experiment(root / str(n), [], VARIANTS, reference=source)
    series["demo"] = experiment(root / "demo", ["--seed", 2026, "--size", 240], ["fused"])
    for kind, option in (("damage", "--stress"), ("repeated", "--repeat-cuts")):
        for seed in (2026, 2027, 2028):
            name = f"{kind}-{seed}"
            series[name] = experiment(root / name, ["--seed", seed, option], VARIANTS)
    freeze(output, {"script_sha256": digest(ROOT / "experiments.py"), "series": series})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--runs", type=Path, default=Path("runs"))
    cli.add_argument("--output", type=Path, default=Path("runs/reports/experiments.json"))
    main(**vars(cli.parse_args()))
