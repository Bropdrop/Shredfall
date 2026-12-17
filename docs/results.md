# Results and limits

**Finding.** With varied, mostly complementary four-sided tears, a sparse index preserved the exhaustive small-run answers and scaled to one million low-resolution scans. Once two sheets shared the same cuts, a visually plausible connection could mix pages. That happened even after a conservative graph check. The system is suitable for controlled research. The results rule out automatic release of its proposals as archival evidence.

## Standard ladder

Each row is a new mixed batch with a different seed. All five passed a separate verifier and were reproduced from a clean build. The verifier also graded omissions. A correct join requires actual contact on the true sheet and exact relative pose. “All observed” requires every surviving piece of a sheet to be together, correctly posed and uncontaminated. “All 16” additionally requires no whole piece to have gone missing. Both allow masked pixels. No holes earned credit.

| Scans | Correct / true joins | False | Recall | All observed / pages | All 16 | Singletons |
|---:|---:|---:|---:|---:|---:|---:|
| [100](../results/scale-100.json) | 131 / 133 | 0 | 98.50% | 7 / 7 | 1 | 0 |
| [1,000](../results/scale-1000.json) | 1,375 / 1,404 | 0 | 97.93% | 67 / 67 | 26 | 0 |
| [10,000](../results/scale-10000.json) | 13,604 / 13,898 | 0 | 97.88% | 635 / 672 | 195 | 29 |
| [100,000](../results/scale-100000.json) | 136,637 / 139,518 | 0 | 97.94% | 6,437 / 6,720 | 2,117 | 236 |
| [1,000,000](../results/scale-1000000.json) | 1,366,489 / 1,395,099 | 0 | 97.95% | 64,387 / 67,204 | 21,114 | 2,310 |

At one million, 28,610 direct joins were missed. Other paths through the graph still placed many of those pairs correctly. Implied neighbor recall reached 99.90%, and 99.34% of all same-page pairs had the correct relative placement. Only 31.42% of represented sheets retained all 16 pieces in one correct assembly. [Stratification](surrogates.md#stratified-counts) gives 98.00% direct recall on the 124,943 scans using a repeated historic crop and 97.94% on the 875,057 synthetic scans. Repeated use of one manuscript and eight forms precludes a claim about generalization to new historical materials.

### Resources on the test host

Linux x86-64, AMD EPYC 9V74 virtualized host, four-core quota, 16 GiB memory limit. Each stage ran as a separate process with one native worker. The first three time columns are elapsed seconds, including process startup. Peak RSS is the largest resident high-water mark across all stages, including mapped files. The comparison column counts exact side comparisons after indexing. Synthetic generation and physical capture are excluded from the solve-plus-verify rate.

| Scans | Generate | Solve | Verify and grade | Peak MiB | Comparisons | Solve + verify scans/s | Est. Wh¹ |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 0.304 | 0.092 | 0.086 | 89.7 | 131 | 564 | 0.00124 |
| 1,000 | 0.418 | 0.128 | 0.163 | 89.7 | 1,379 | 3,433 | 0.00204 |
| 10,000 | 0.668 | 0.303 | 0.460 | 95.9 | 14,151 | 13,118 | 0.00533 |
| 100,000 | 4.751 | 2.026 | 2.882 | 767.0 | 189,638 | 20,376 | 0.0343 |
| 1,000,000 | 75.569 | 22.621 | 34.278 | 7,425.1 | 6,654,793 | 17,575 | 0.391 |

¹ The host exposed no hardware energy counters. Energy is **modeled** from measured solve and verification CPU time at 18 W per active core and a facility multiplier of 1.4. Stage JSON omits that multiplier and records unavailable meter readings as null. This proxy excludes idle host, storage, physical handling and scanning. At the largest scale the 17.04-second kernel accounted for only part of the 56.90-second software pipeline. The [second execution](../results/replay/) took 56.06 seconds for the same two stages and reproduced the same hashes. Two executions on one host do not establish production throughput.

No human changed benchmark placements. No archivist assessed the output or timed a review. Every component, including a singleton, remains reviewable. The 70,187 components in the largest run imply 2,340 hours under a hypothetical two minutes per component. The [scale economics](../economics/outputs/benchmarks.csv) show modeled processing and review costs separately. The [archive scenarios](../economics/README.md) use independent assumptions about physical capture and yield.

## How failures were provoked

The following columns pool three separate 100-fragment tests per condition, seeds 2026–2028. No challenge advanced to a larger batch. The [profile](../results/experiments.json) and [contour comparisons](../results/contours.json) used the same input for a given case and seed. Free-form tears have many short seams. Abrasion changes both the anchoring corners and profile. Repeated cuts force the system to choose among plausible sheets.

| Condition | Matcher | Correct / true joins | False | All observed / pages | Conflicted pages |
|---|---|---:|---:|---:|---:|
| Repeated cuts | Profile | 356 / 408 | 2 | 13 / 21 | 4 |
| Repeated cuts | Contour | 400 / 408 | 6 | 17 / 21 | 2 |
| Severe damage | Profile | 0 / 349 | 0 | 0 / 24 | 0 |
| Severe damage | Contour | 113 / 349 | 3 | 0 / 24 | 6 |
| Free-form | Profile | 0 / 657 | 0 | 0 / 15 | 0 |
| Free-form | Contour | 396 / 657 | 0 | 14 / 15 | 0 |

Zero proposals have undefined precision. On free-form cuts the contour method assembled many pages using a subset of contacts. All three free-form trials still failed the direct recall threshold. Neither method assembled a complete surviving set under severe damage. A separate [240-pixel demo](../demo/Shredfall.html) proposed 130 of 132 true joins with zero errors and assembled five of seven surviving sets. It changes both sampling density and shape detail.

### Which signals helped?

The [ablation suite](../experiments.py) kept the geometry and selection rules and varied the appearance features. On the 1,000-piece standard batch the five appearance variants each produced 1,375 correct links with no false links. On the three repeated-cut batches the outcome changed.

| Features with geometric filtering | Correct / 408 | False | All observed / 21 |
|---|---:|---:|---:|
| Geometry alone | 60 | 5 | 2 |
| Front paper level and local texture | 302 | 4 | 10 |
| Front strip intensity | 310 | 6 | 11 |
| Both faces, strip intensity | 334 | 2 | 11 |
| Both faces, intensity and texture | 356 | 2 | 13 |

Matching the absolute appearance of nearby pixels helped disambiguate cloned outlines. These are handcrafted continuity features. The setup does not measure microscopic fibre identity, recognition of writers or the added value of a learned model. Simulated illumination and perfectly registered backs may make the features artificially useful. The [duplex photograph experiment](datasets.md) separately reports what could be checked on one real item.

### Holdout challenge

The two false profile links on the initial repeated cuts were bridges with high similarity scores of 0.867503 and 0.902305. We tried a **post hoc** rule deferring every bridge. It removed both mistakes on those development batches, leaving only two complete surviving sets out of 21. We then fixed the rule and used 20 new, separate 100-piece repeated-cut batches, seeds 9100–9119.

| Policy | Correct / 2,687 | Wrong | Precision | Recall | Conflicted / 140 | All observed / 140 | Batches passing gate |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | 2,053 | 32 | 98.47% | 76.40% | 38 | 68 | 5 / 20 |
| Defer bridges | 1,489 | 4 | 99.73% | 55.41% | 4 | 17 | 1 / 20 |

The [results by seed](../results/bridges.json) show that cycles can support incorrect assignments. Deferring bridges reduced wrong joins but lost 564 correct links and left 51 fewer sheets assembled. No human effort savings were measured. The policy remains optional. A precision threshold alone cannot prevent a damaging mixed-page release.

## Decision for a physical pilot

Prioritize a blinded 100-piece trial on expendable duplex facsimiles, stratified by single-sheet and stack tears, missing edges, folds, repeated forms and unrelated decoys. Keep source pages, capture order and acquisition parameters with an independent custodian until predictions are locked. Include a manual control. Use actual calibrated scanner measurements, continuous angles, physical landmarks, independent double review and wall power. Record time by task and stop for any untraceable pixel or incorrectly accepted cross-sheet combination. The [German proposal](kooperation.md) describes the collaboration. No operational deployment or external data transfer follows from these experiments.
