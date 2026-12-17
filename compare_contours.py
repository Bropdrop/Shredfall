"""Compare directed side profiles and local contour voting on separate 100-piece tasks."""
import argparse
from pathlib import Path

from benchmark import ROOT, TRUTH, digest, freeze, hashes, measure


def compare(work, kind, seed):
    work.mkdir(parents=True, exist_ok=False)
    src, truth = work / "input", work / "truth"
    if kind == "freeform":
        data, gen = measure(work, "freeform", src, truth, "--seed", seed)
    else:
        flag = {"damage": "--stress", "repeated": "--repeat-cuts"}[kind]
        data, gen = measure(work, "generate", src, truth, "--seed", seed, "--count", 100, flag)
    answers = hashes(truth, TRUTH)
    freeze(work / "truth-commitment.json", answers)
    result = dict(dataset=data, truth=answers, generate=gen)
    for solver in ("solve", "contour"):
        child = work / solver
        child.mkdir()
        out = child / "solution"
        stats, cost = measure(child, solver, src, out)
        verdict, replay = measure(child, "verify", src, out, "--truth", truth,
                                  "--expected-manifest", stats["manifest_sha256"], allow_fail=True)
        if hashes(truth, TRUTH) != answers or not verdict["verified"]:
            raise RuntimeError("Integrity failure")
        result[solver] = dict(stats=stats, solve=cost, verify=replay, verification=verdict)
        g = verdict["grade"]
        print(kind, seed, solver, g["correct_joins"], "/", g["true_joins"], "false",
              g["false_joins"], "complete", g["complete_pages"], "/", g["pages"], flush=True)
    return result


def main(runs, output):
    directory = runs / "contours"
    directory.mkdir(parents=True, exist_ok=False)
    series = {}
    for kind in ("freeform", "damage", "repeated"):
        for seed in (2026, 2027, 2028):
            name = f"{kind}-{seed}"
            series[name] = compare(directory / name, kind, seed)
    freeze(output, {"script_sha256": digest(ROOT / "compare_contours.py"),
                    "contour_sha256": digest(ROOT / "contour.py"), "series": series})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--runs", type=Path, default=Path("runs"))
    cli.add_argument("--output", type=Path, default=Path("runs/reports/contours.json"))
    main(**vars(cli.parse_args()))
