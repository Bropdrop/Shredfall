"""Test a post hoc review rule on development and previously unused repeated-cut seeds."""
import argparse
from pathlib import Path

from benchmark import TRUTH, freeze, hashes
from cycles import filter_bridges
from generate import generate
from solve import digest, solve
from verify import verify


def trial(folder, seed):
    src, truth = folder/"input", folder/"truth"
    base, screened = folder/"base", folder/"screened"
    generate(src, truth, count=100, seed=seed, repeat_cuts=True)
    commitment = hashes(truth, TRUTH)
    freeze(folder/"truth-commitment.json", commitment)
    a = solve(src, base)
    b = filter_bridges(src, base, screened, expected_manifest=a["manifest_sha256"])
    if hashes(truth, TRUTH) != commitment:
        raise ValueError("Answer key changed")
    original = verify(src, base, truth, expected_manifest=a["manifest_sha256"])
    revised = verify(src, screened, truth, expected_manifest=b["manifest_sha256"])
    return dict(seed=seed, truth=commitment, base=original, screened=revised,
                deferred=b["deferred"])


def main(runs, output):
    root = runs/"bridges"
    root.mkdir(parents=True, exist_ok=False)
    result = dict(script_sha256=digest(__file__), method_sha256=digest(Path(__file__).with_name("cycles.py")))
    for cohort, seeds in (("development", range(2026,2029)), ("holdout", range(9100,9120))):
        rows = [trial(root/str(seed), seed) for seed in seeds]
        result[cohort] = rows
        for policy in ("base", "screened"):
            print(cohort, policy, {k:sum(r[policy]["grade"][k] for r in rows)
                                  for k in ("true_joins", "correct_joins", "false_joins",
                                            "complete_pages", "conflicted_pages", "pages")})
    freeze(output, result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--runs", type=Path, default=Path("runs"))
    cli.add_argument("--output", type=Path, default=Path("runs/reports/bridges.json"))
    main(**vars(cli.parse_args()))
