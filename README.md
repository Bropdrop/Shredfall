# Shredfall

**SHREDFALL-STASI-001 · Experimental reconstruction of torn documents**

Shredfall proposes joins between scanned paper fragments and lets an examiner trace a displayed pixel back to its source. It includes two CPU matchers, an independent raster verifier, controlled tear generators and an offline evidence viewer.

**No Stasi records were reconstructed.** The search found no authorized raw Stasi fragment corpus with independent placement labels. The experiments used fictional forms, a [public-domain manuscript scan](data/README.md) and simulated tears. A separate [duplex check](docs/datasets.md) examined two photographs of one damaged manuscript. No restricted material was obtained or uploaded.

[Research brief (PDF)](docs/brief.pdf) · [Full results](docs/results.md) · [Download the offline viewer](https://raw.githubusercontent.com/Bropdrop/Shredfall/main/demo/Shredfall.html) · [Kooperationsvorschlag (PDF)](docs/kooperation.pdf)

[![Evidence viewer with a simulated missing piece, highlighted seams and per-pixel provenance](demo/preview.png)](demo/Shredfall.html)

Save [demo/Shredfall.html](demo/Shredfall.html) locally and open it in a current browser. Click a pixel to see its original coordinates, intensity and fragment hash. Inspect the weakest joins first, switch faces, rotate or zoom. Amber seams indicate inferred joins, blue marks unscored contacts and blank areas contain no data. All proposals require review. The export embeds 100 surrogate scans in nine assemblies. The historical image credit belongs to the US National Archives.

## What worked and what failed

- A clean build reproduced the same placement and source hashes at **100, 1,000, 10,000, 100,000 and 1,000,000** fragments. At 1,000, indexing reduced eligible side comparisons from 4,534,300 to 1,379 with byte-identical answers to exhaustive retrieval.
- On the million-piece standard case the profile matcher found **1,366,489 of 1,395,099** true joins (97.95%) with zero false proposals. Solving and independent verification took 56.90 seconds and peaked at 7.25 GiB. The inputs were 48 × 48 grayscale pairs with a shared mask, quarter turns, four-sided pieces and mostly complementary boundaries. These measurements exclude capture and generation.
- The same matcher made **32 false joins** in 20 fresh 100-piece batches with repeated tear paths. It found no joins in three severely damaged batches. A local contour alternative connected all observed pieces on 14 of 15 free-form sheets, yet found only 396 of 657 direct joins. All harder cases stayed at 100 pieces.
- At 500 million pieces, the [planning scenario](economics/README.md) estimates €276.7 million over ten years plus five years of storage, or €9.25 per accepted sheet assuming 63% yield. Physical handling and review dominate. Full cataloguing is excluded. Actual yield, energy and reviewer time require a physical trial.

The research supports a **blinded physical pilot on expendable facsimiles**. It establishes neither a field accuracy rate nor a production budget.

## Run a checked example

Use Linux, CPython 3.12, Make and a C++17 compiler. Tests used Python 3.12.14 and g++ 14.2.0. The included scan and pinned packages allow offline execution after setup.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
make test
python benchmark.py --through 100
python tools/records.py --through 100
python -m viewer runs/scale-100/input runs/scale-100/solution runs/review.html \
  --expected-manifest 14b0f53ca4ca70b0de22ef5cb0724f57f4c6142137da9c8932437cb59385975a
```

The last two commands compare against this revision's published pins. Changes in the generated pixels, dependency versions or recorded source code can change a pin. Investigate mismatches before trusting an export. View [the inspection guide](viewer/README.md) for browser requirements and renderer tests.

### Reproduce the scale ladder

```sh
python benchmark.py --through 1000000
python tools/records.py --through 1000000 --archive runs/placements.zip
python tools/audit_poses.py runs/scale-100 results/scale-100.json
python tools/audit_poses.py runs/scale-1000 results/scale-1000.json
python tools/subgroups.py --through 1000000
python economics/model.py --benchmarks results/scale-*.json --output runs/economics
```

Allow about 10 GB of free disk and a 16 GiB machine for the full series. The runner always starts with 100, rechecks completed stages on resume and stops on a failed gate. It commits truth hashes before solving. A separate process verifies source hashes, connectivity, physical contacts, exact geometry, non-overlap and ground truth. Progression requires at least two pages, ≥99% direct precision and ≥80% direct recall. These are research thresholds. A passed run may still contain errors.

Generated work goes to `runs/` and new reports to `runs/reports/`. The [published reports](results/) and [clean rerun](results/replay/) are separate. The compact archive holds manifests, placements, joins and published reports. Use the generator to recreate the larger scan inputs and answer keys. Use fresh paths via `--runs` and `--reports` for an independent ladder. Preserve any incomplete run for diagnosis.

### Run the comparison suites

Run the standard ladder through at least 1,000 first. Each comparison uses fresh subdirectories and refuses to replace existing proposals.

```sh
python experiments.py
python compare_contours.py
python bridge_trial.py
```

These run the dense comparison, feature ablations, the 240-pixel viewer case, repeated-cut, severe damage and free-form experiments, and the held-out bridge review test. To reproduce the bundled demo after these experiments,

```sh
python -m viewer runs/experiments/demo/input runs/experiments/demo/fused/solution \
  runs/demo.html --start 1 \
  --expected-manifest 08cc477d4c47944f9afa644dd09b747e901daad8b78cf26a3f66476198deb0df
```

## Evidence and documentation

| Topic | Guide |
|---|---|
| Fraunhofer IPK architecture, operating results, scanning cost evidence and legal access | [Historical investigation](docs/history.md) |
| Authorized and unavailable sources, licensing and two-sided alignment | [Dataset search](docs/datasets.md) |
| Generators, input formats, challenge cases and stratified results | [Surrogate protocols](docs/surrogates.md) |
| Matching, retrieval proof and exceptions, computational complexity, comparison with e-Puzzler | [Algorithms](docs/methods.md) |
| Error analysis, throughput, resource use and holdout experiments | [Measured results](docs/results.md) |
| Authorized PNG intake, immutable records, redactions and custody limits | [Evidence handling](docs/evidence.md) |
| Independent validation and score definitions | [Verification](docs/verification.md) |
| Archive scenarios, cost model and sensitivity | [Economic feasibility](economics/README.md) |
| German research collaboration draft, unsent | [Deutsch](docs/kooperation.md) · [PDF](docs/kooperation.pdf) |

Use only material authorized for the specific purpose and processing environment. Keep any sensitive scans, metadata, filenames and HTML exports outside this public repository. Never attempt to recover redactions or infer missing text.
