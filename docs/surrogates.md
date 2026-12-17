# How the surrogate scans are made

The only historical image used here is a public-domain scan of an **intact** 1787 manuscript. [The source record](../data/README.md) gives attribution, reuse terms, download URL and SHA-256. All tears, losses, stains, sensor offsets and proposed joins in these tests are simulated. The other documents are fictional forms. No Bundesarchiv records are included.

## Replay a 100-piece case

From the repository root with the pinned Python packages installed, choose fresh directories. Run the generator and solver in separate processes. Only the grader receives the answer key.

```sh
make
python generate.py runs/example/input runs/example/truth --count 100 --seed 42
python solve.py runs/example/input runs/example/solution
python verify.py runs/example/input runs/example/solution --truth runs/example/truth
```

The verifier replays the observed pixel masks and checks the entire truth contact graph. Its quality gate concerns the selected surrogate case only. For the progressive benchmark use the gated runner described in the [main guide](../README.md). Creating a dataset or replaying a single case does not authorize a jump in the experiment.

| Additional generator option | Intended measurement |
| --- | --- |
| `--synthetic-only` | Omit the manuscript and all external images. |
| `--size 192` | Sample both dimensions at four times the default linear scale. This changes the tear profile length and the content detail, so differences cannot be attributed to resolution alone. |
| `--repeat-cuts` | Give pages 0 and 1 identical cut paths, then 2 and 3, and so on. This models sheets torn in a stack. Pose, paper, ink selection, losses and damage still vary. This case tests ambiguity under geometric ties. |
| `--stress` | Use 18% target loss, 22% occlusion including corner damage, ±24 grayscale levels of scan offset, plus 14% independent deletion of interior boundary pixels. The mask can contain small detached islands. |
| `--missing 0.12 --occlusion 0.1 --discoloration 12` | Override these three values, including under stress. Occlusion probability applies per piece. Discoloration bounds the absolute per-piece gray-level shift. |

## Acquisition model

1. Choose the whole number of 4 × 4 pages nearest the requested count divided by the expected number of surviving pieces per page. Always allocate enough slots. Shuffle fragment IDs and missing slots across pages using a seeded Fisher–Yates shuffle. Exactly the requested number of pieces survives. A 100-piece run at the 7% default loss target uses seven pages, so **12 of 112** original pieces are absent. Loss is sampled across the whole batch, without guaranteeing a connected answer or equal losses by page.
2. Let `k = size / 48`. Draw each row height and column width uniformly between `28k` and `34k` inclusive. At each internal seam, use a bounded one-dimensional random walk plus fine noise to displace a shared boundary by up to `5k` pixels. The displacement limit tapers to zero near each endpoint so orthogonal cuts cannot cross. Outer margins are straight. Cell corners are usually strict diagonal extrema. This is a favorable four-sided tear model. It lacks branched cuts, arbitrary corner counts, curl, skew and scanner perspective.
3. Generate two registered gray-level faces. Every eighth page starting at page zero has the historical recto unless disabled. Verify the original hash, convert to grayscale, take the half-open crop `[260,2860) × [460,3060)`, resize to `136k × 136k` with Lanczos and use the top-left page-sized region. All other rectos and all versos use a small library of synthetic forms and looped pen strokes. Versos are flipped horizontally into the recto pixel frame. This is ideal registration. The synthetic pair does not measure scanner calibration accuracy. Reusing eight forms and one manuscript crop creates correlated observations. Page count is not the number of independent historical examples.
4. Model low-frequency paper variation on a bilinearly interpolated lattice, add grain and short oriented intensity streaks shared by the two surfaces, modulate by the ink layers, then apply a common piece-specific offset drawn from ±8 gray levels by default. The streaks are a texture proxy. Microscopic fiber identity, fold shadows and actual optical resolution require measurement with physical scans.
5. For roughly 4% of slots, remove one or two pixels along a lateral edge to simulate abrasion. Independently of the intended page layout, a rounded occluder can hide part of one edge of a fragment with 4% default probability. Remove hidden pixels on both sides. This models the missing observations caused by overlap after segmentation. It does not evaluate segmentation of a tray image or infer hidden content. The stress option increases damage.
6. Record each observed tile in a zero-padded square with center jitter of up to `k` pixels and a random multiple of 90° of rotation. This rotation is a permutation of pixels. Arbitrary-angle alignment and resampling are outside the model. There is no interpolation after simulated acquisition.
7. Enumerate ground-truth neighbors directly from horizontal and vertical contacts after damage, clipping and loss. A pair that has lost every contact is absent from the adjacency denominator. The grader also measures pairwise placement across the observed page. A wholly missing cell never earns credit as a recovered fragment.

## Files and audit trail

All arrays are C-contiguous NumPy files without pickled objects. The ID of a fragment is its zero-based row. The generator refuses nonempty target directories and overlapping input and answer trees.

| File | Meaning |
| --- | --- |
| `input/source.npy` | Unsigned bytes with shape `[N,S,S,3]` for observed mask, recto and registered verso. Mask zero means neither face has a recorded pixel there. Padding and occluded samples are all zeros. A black pixel with mask one is observed evidence. |
| `input/hashes.npy` | `[N,32]` unsigned bytes. Each SHA-256 covers precisely the C-order bytes of one complete row of the source, including both faces, mask and padding. |
| `input/dataset.json` | Generator settings, source attribution, original image digest, rendered plate digest, Python package versions and hashes of the Python and C++ generator files. |
| `truth/truth.npy` | `[N,4]` signed 32-bit integers. Each row gives page ID, x, y and the counterclockwise quarter turns that restore the padded source. Apply `np.rot90` first, then place its upper-left pixel at (x, y). Padded origins may be negative. |
| `truth/neighbors.npy` | Sorted `[M,2]` signed 32-bit unordered fragment IDs in ascending order, one occurrence per surviving four-connected contact pair. |

A seed and the generator code make the answer key derivable. The solver reads scan data and hashes the inputs for its manifest. It must never derive the answers from the seed. For blinded evaluation, a separate custodian should keep the seed, page identities, generation metadata and truth private until placements are frozen. An independent physical test should also hold out paper stock and source documents, vary capture conditions and include genuinely unrelated fragments.

The random streams use SplitMix64 with a specified integer shuffle. Rebuild the native code after changing the source. The rendered-plate digest detects differences in image decoding and font rendering across platforms. For replay, use the same package versions and compare source and truth file hashes with the recorded run. The default raw scan array uses `6912 × N` bytes before the NumPy header, and storage grows quadratically in the selected side length. Generation takes work proportional to the simulated pixel count plus sorting the observed contact pairs. A memory map provides the scan array. Shuffled writes can put substantial pressure on the page cache.

## Off-grid shape challenge

```sh
python freeform.py runs/shapes/input runs/shapes/truth --seed 2026
```

This separate 100-fragment case uses five 128 × 128 synthetic pages with 20 cells each. For each new Voronoi site, select the candidate farthest from the existing sites among 24 random samples. Warp the sampling coordinates with two bilinear displacement fields at pitches 16 and 3 pixels plus fine-scale noise. Keep each cell's largest connected region and fill disconnected specks by four-neighbor growth. Reject and redraw a partition if a cell is too small or would not fit the padded 64 × 64 support. This produces groups with varying corner angles, seam lengths and numbers of neighbors. The test checks that every pixel of each original page maps to exactly one observed fragment and that each mask is connected.

The challenge has random quarter turns, registered faces, paper variation and shuffled IDs. It omits occlusion, abrasion and missing pieces to isolate the change in shape. Its ground truth includes even one-pixel contacts. Success on these exact complementary boundaries cannot establish robustness to material loss or physical scanner artifacts. The generator uses the pinned NumPy PCG64 implementation independently of the main C++ simulator.

## Stratified counts

```sh
python tools/subgroups.py --runs runs --reports results --through 1000
```

For completed scales this utility checks the commitments of the arrays it reads and reconciles its totals with the pinned verifier report. It separates pages using the manuscript recto crop from those using synthetic forms. Both sets have synthetic versos. A cross-group proposed join counts as a false incident join for both strata and once in the aggregate. A page with all observed pieces assembled may still have lost cells. The stricter all-slots count also requires all 16 pieces to have been observed. Even those pieces can have masked or abraded pixels.

[Recorded subgroup results](../results/subgroups.json) from the five standard runs show no false joins in either stratum. Ratios below count exact proposed contacts over all surviving contacts. Page columns combine the strata.

| Fragments | Manuscript-crop joins | Synthetic-form joins | All observed pieces assembled | All 16 slots present and assembled | Observed pages |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 19 / 19 | 112 / 114 | 7 | 1 | 7 |
| 1,000 | 184 / 187 | 1,191 / 1,217 | 67 | 26 | 67 |
| 10,000 | 1,690 / 1,723 | 11,914 / 12,175 | 635 | 195 | 672 |
| 100,000 | 17,055 / 17,433 | 119,582 / 122,085 | 6,437 | 2,117 | 6,720 |
| 1,000,000 | 170,709 / 174,199 | 1,195,780 / 1,220,900 | 64,387 | 21,114 | 67,204 |

At the largest scale, the 124,943 pieces in the manuscript-crop group reuse the same historical scan under independently simulated cuts and damage. A high join rate in this group says little about recognizing unfamiliar handwriting. Shared exact seam geometry often settles these cases before any visual cue can distinguish candidates. The repeated-cut challenge is a more informative test of visual disambiguation.
