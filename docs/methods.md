# What the candidate filter saves

The research question is whether retrieving a small set of facing boundaries loses correct joins. The experiment separates three decisions. First, can a shape be represented by the chosen descriptor? Next, does indexing retrieve every admissible pair? Finally, can scoring and assembly distinguish the right page? Failure at one step cannot be fixed by accelerating the next.

## Directed profiles

[The C++ engine](../match.cpp) receives only raw scan rows, dimensions and matching options. [The driver](../solve.py) commits the file hashes. Neither reads truth files. The assignment problem has no absolute upright direction. The engine reports poses in the frame of the lowest-numbered member of each connected component.

1. For each observed mask, find the extrema of the two diagonal projections. Try each quarter turn so that a prospective side faces right. Require unique endpoints on the same column, at least twelve rows, a right boundary in every row and at least four pixels of total absolute displacement. A straight margin offers almost no information. Failure at this step leaves that side out. The four orientations make the descriptor invariant to a rotation by a multiple of 90° up to a permutation of side IDs.
2. At each row store the signed deviation of the outermost pixel from the endpoint chord, its grayscale value and its inward neighbor on each registered face. The boundary at a facing edge is reversed and negated. Edge length and this sequence form a geometric descriptor. Pixel values extend it into a hand-designed multimodal feature vector. No neural model, language model, OCR or handwriting synthesis is involved.
3. At a proposed translation with chords one pixel apart, the gap on row *i* is **−dₐ(i) − dᵦ(L−1−i)**. Negative values reject the pose. Require total missing pixels across the facing profiles ≤ *B*, default 2. Interior irregularities and protrusions outside the chord are checked again on the actual masks at assembly time.
4. The two-pixel intensity response is ¾ of the boundary sample plus ¼ of its inward neighbor. Differences across the seam approximate stroke continuity, including handwriting. For light samples the texture channel compares the boundary level and the high-pass difference to the inward sample. This can respond to paper tone or lighting. It does not identify individual fibres. See the [separate duplex alignment test](datasets.md) for a real photographic pair. Standard benchmark inputs already have both faces registered.

The score starts at 1. Each missing pixel costs 0.085. The mean absolute strip difference, clipped after division by 128, costs up to 0.48. For samples with both boundary values above 150, add up to 0.24 times a texture distance, combining 70% clipped absolute level difference divided by 45 and 30% clipped high-pass difference divided by 48. Average over rows and enabled faces, with zero texture penalty on ineligible samples. The stored integer is in millionths, floored at zero. Accept only reciprocal best choices with score ≥0.66 and a lead ≥0.018 over each runner-up. These thresholds are heuristics. They have no probability calibration or status as forensic acceptance criteria.

## Why an index can preserve admissible pairs

Cluster by length and by each of *B+1* disjoint interleaved subsequences of deviations. Sort 32-bit fingerprints of forward and reversed-negated records with an orientation bit and side ID. Check candidates once, in the first common bucket. If the directed gap test passes, at most *B* positions differ because every nonzero gap costs at least one pixel. At least one subsequence must therefore agree exactly. Hash collisions can add candidates. The exact directed test still decides compatibility.

There is a deliberate overload exception. A bucket with both orientations and more than 256 oriented entries is skipped and its sides cannot be accepted, even from another bucket. This can lose correct matches. The baseline uses the same eligible sides, scoring, margin and assembly with every cross-fragment pair of those sides. It tests indexing losses only. It never tries all rotations and translations of arbitrary masks.

### Direct test against exhaustive retrieval

| Input | Exhaustive side comparisons | Indexed comparisons | Exhaustive kernel | Indexed kernel | Placement and join bytes |
|---|---:|---:|---:|---:|---|
| 100 | 44,824 | 131 | 1.24 ms | 1.00 ms | Identical |
| 1,000 | 4,534,300 | 1,379 | 39.94 ms | 9.76 ms | Identical |

These [paired reruns](../results/experiments.json) also produced identical outputs on all three repeated-cut and all three heavily damaged 100-piece inputs. That includes identical errors. The 1,000-piece reduction is about 3,288× in comparison count and 4.1× in kernel time. Sorting, descriptor extraction and merging remain. These are individual timings on a shared CPU, with no confidence interval. Dense execution was limited to small tests. At one million pieces 3,009,940 eligible sides generated 6,654,793 comparisons, 1,366,957 geometrically compatible side pairs and 1,366,489 accepted arcs. No bucket saturated in the standard runs. Exact shape matching with zero gap tolerance found 1,350 correct joins at 1,000 pieces versus 1,375 with the two-pixel allowance.

## Graph and poses

The optimization objective is to maximize the sum of selected compatibility weights subject to one mate per side, a single rigid pose per fragment, consistent cycles and no reused output pixels. First extract the reciprocal sparse graph, then process edges in descending weight. A link within a component must imply its existing relative transform. A link between components rotates and shifts the smaller group, bounding-box filters all cross-pairs and tests foreground collisions exactly before merging. Reject combinations above 1,024 members. Each output ID occurs once, including singletons. This is a greedy feasible approximation. It can commit to the wrong early edge and has no guarantee of optimality. The pair-only control found 434 correct joins and no complete surviving sets at 1,000 pieces. Global merging allowed 1,375 joins and 67 complete surviving sets. This comparison tests grouping capacity. The normal run produced no cycle or overlap rejections, so it cannot isolate the benefit of those two safeguards.

[The optional bridge policy](../cycles.py) finds edges without an alternate path using low links in a depth-first traversal. Removing these bridges defers unsupported joins. It re-anchors the separated groups, retains the parent digest and leaves the original proposal intact. A wrong cycle can still survive. The [held-out results](results.md) argue against treating a graph criterion as certification.

## A different shape assumption

[The small-batch contour engine](../contour.py) traces clockwise unit edges around foreground pixels, including the boundaries of holes. It uses rightmost successors at ambiguous vertices. A 13-edge window is represented by directions relative to its first step. Require at least three directions and five direction changes. Oppositely traversed windows with the same code vote for a quarter turn and integer translation of pixel **vertices**. A hypothesis needs three votes, no pixel overlap and at least 18 contacting unit edges. Support and contact count increase the score. Mean absolute intensity difference across both faces lowers it. Scores below 0.70 are dropped. A greedy graph checks full-mask collisions and pose consistency.

This method does not need four corner anchors. Overlapping windows are correlated. The index skips a query with over 32 earlier hits, so scan order and tie breaking can matter. Repeated contours can link wrong sheets. The implementation is a reference for up to 100 pieces. The [free-form generator](surrogates.md) counts even one-pixel contacts, explaining how an assembled page can have fewer explicitly supported joins than the direct recall gate requires.

## Work and memory

Let *N* be scans, *S* the padded width, *E* ≤ 4*N* eligible sides, *L* the maximum profile length, *C* the number of directed bucket candidates visited including duplicates, *K* the 256-entry cap and *A* the number of reciprocal arcs.

- Acquiring descriptors costs O(*NS²*) including mask sweeps. Storage includes the memory-mapped 3*NS²* input bytes and O(*EL* + *N*) for profiles, best choices and poses.
- With *B* ≤ 2 fixed, sorting costs O(*E* log *E*) and bucket checks O(*CL*). The cap bounds *C* by O(*KE*) with possible recall loss. Removing the cap permits quadratic buckets. Even without saturation, comparison counts can grow faster than *N* as collisions increase. The exhaustive reference costs O(*E²L*) in the worst case.
- Best-choice storage is O(*E*), avoiding a dense score matrix. The reciprocal graph has *A* ≤ *E*/2. Sorting it costs O(*A* log *A*). For a component bound *M*, an attempted merge can require O(*M²S²*) pixel checks. Across successful merges each pair of members meets only once. Failed attempts can repeat work. A conservative bound is O(*AM²S²*). The smaller-group update touches each member O(log *M*) times across successful merges. Bridge screening takes linear graph time after verification.
- The contour reference indexes O(*P*) fixed-length windows for total perimeter *P*. It evaluates up to 32 prior hits per query, then tests surviving hypotheses on scan masks. Dense masks and repeated large group transforms can dominate the Python implementation.
- Independent replay has its own [complexity and trust assumptions](verification.md). At one million pieces verification took longer than solving. A budget based only on matching ignores a material share of the measured work.

At 500 million fragments the naive unordered search space is about 1.25 × 10¹⁷ pairs. Even just the tiny benchmark input layout would take 3.46 TB before indices. No single batch at that scale has been run. A practical design must stream capture units, shard oriented records by fingerprint, co-locate reverse queries, globally reduce best and second-best candidates, and reconcile cross-shard poses. Physical provenance can order work, but may separate mates. A cross-box audit and an explicit queue for saturated buckets are essential pilot measurements. Communication, scan fidelity, partition recall and fault recovery have not been measured on a distributed system.

## Comparison with the IPK design

| Question | Documented e-Puzzler | Shredfall experiment |
|---|---|---|
| Where does work begin? | Real physical preparation, paired scans, segmentation and human quality checks | Presegmented paired raster inputs, with a separate one-item registration test |
| How are candidates reduced? | Provenance hierarchy, virtual boxes, paper and script subsets with relaxation | Length and profile clusters, bounded damage rule, explicit saturation veto, paired exhaustive control |
| How are joins chosen? | Cascaded contours, target shapes and page context, iterative merging and correction | Hand-designed features on both faces, sparse rigid graph, alternate contour voting and optional bridge deferral |
| How can a placement be checked? | Operator review, linked outputs, layered faces, optional contours and IDs | SHA-256 pins, integer poses, disjoint pixel ownership, separate replay code, browser inspection |
| What is established? | Assisted output from 23 bags with real acquisition and cataloguing constraints | Reproducible computational measurements on simulated tears, no production acceptance evidence |

The [primary-source review](history.md) explains where the systems overlap. Hierarchical screening and multiple visual cues already existed at IPK. There is no common ground-truth test set or comparable end-to-end timing from which to calculate a speedup over e-Puzzler.
