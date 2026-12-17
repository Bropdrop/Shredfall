# Independent verification and grading

Build the replay library with `make _geometry.so`. The verifier uses NumPy, the
standard library and `verify_geometry.cpp`. It imports no extraction, matching,
generation, placement or viewer code. Use a read-only snapshot throughout.
For example, from the repository root after a benchmark run,

```sh
python verify.py runs/scale-100/input runs/scale-100/solution \
    --truth runs/scale-100/truth \
    --expected-manifest "$(python -c 'import json; print(json.load(open("results/scale-100.json"))["verification"]["manifest_sha256"])')"
python tools/audit_poses.py runs/scale-100 results/scale-100.json
```

For proposals without a known answer key, omit `--truth`. Exit 0 means the
integrity checks succeeded and, if graded, the trial passed. Exit 1 indicates
an integrity or file error. Exit 2 from a valid grading invocation means the
scale gate failed. A null gate means ungraded and cannot authorize advancement.

## What is checked

1. Compare the SHA-256 of the exact manifest bytes to the supplied pin. Require
   the versioned file list and recompute every named input and output digest.
   Check array shape, dtype, layout and length. For every fragment recompute
   SHA-256 over its complete raw C-order record including mask, both faces
   and padding, then compare the 32 bytes to its own row in `hashes.npy`.
2. Require one placement per source index. The lowest ID anchors each component
   at zero translation and rotation. Reject malformed edge references, duplicate
   unordered joins, scores outside the allowed range, invalid quarter turns,
   empty masks and nonbinary masks. Verify connectivity using the proposed edges.
3. Replay every mask with exact integer rotation and translation. Group occupied
   pixels into row intervals. Sweep sorted intervals to reject all collisions,
   even across pairs without a declared join. Check each join has at least one
   shared horizontal or vertical pixel edge. The two sides use the same physical
   mask and placement. Singletons carry their own component ID.
4. When grading, replay the answer key separately and require its neighbor list
   to equal **all** observed four-connected contacts. Missing fragments can
   disconnect a true page. The benchmark driver commits the truth hashes before
   matching. The CLI expects a trusted answer key. The small audit script also
   compares both truth digests to the recorded report.

For an occupied point `(u,v)` in a component, subtract the fragment's `(x,y)`
translation to get `(a,b)`. With `e = S - 1`, the corresponding source coordinates are

| Counterclockwise quarter turns | Source column | Source row |
| --- | --- | --- |
| 0 | a | b |
| 1 | e − b | a |
| 2 | e − a | e − b |
| 3 | b | e − a |

The replay guarantees at most one source owner. A visible sample must take its
value directly from that owner's indexed face. Unowned points stay empty.
Display overlays and magnification are outside the evidence plane. Registered
verso means the pixel behind the recto location. Any earlier optical calibration
or registration requires its own preserved raw scans and provenance.

## How correctness is scored

A page has no known absolute placement on the viewer canvas. For each fragment
compute the quarter turn taking its truth pose to its proposed pose, then
subtract the correspondingly rotated truth translation from the proposal
translation. Square supports have a common center offset for each turn. This
offset cancels in comparisons. Fragments agree precisely when their component,
true page, turn difference and translation residual all agree. Group sizes
give exact pair counts via `k(k−1)/2` without storing a dense compatibility matrix.

- **Join precision** counts explicitly accepted true neighbors with correct
  relative pose divided by all accepted joins. **Join recall** divides the same
  numerator by all true neighboring pairs. Missing or abstained joins count
  against recall. Implied recall additionally credits correctly co-placed
  neighbors whose direct link was omitted.
- **Placement precision and recall** use all unordered pairs sharing a proposed
  component and all unordered pairs sharing a true page as their respective
  denominators. The numerator counts pairs co-placed with the correct relative
  pose on the correct page. Undefined fractions are null.
- **Component purity** is the sum of majority-page counts across components,
  divided by all fragments. Pure singletons alone can score 1. Always interpret
  this metric with coverage, pair recall and singleton count.
- **Complete pages** have at least two surviving fragments, placed together in a
  single uncontaminated component, with every relative pose correct. This gives
  no credit for absent material. A page is conflicted if any of its pieces lie
  in a mixed-page or internally misregistered component. All other incomplete
  pages are partial. Page counts refer to pages represented by surviving scans.
- **Review counts** include all proposed joins and all components, including
  singletons. They describe potential work. They do not measure archivist effort.

Scale advancement requires integrity, at least two represented pages, at least
99% direct join precision and at least 80% direct join recall. Undefined
precision or recall fails. These are experimental progression criteria chosen
to penalize contamination and rule out near-total abstention. They do not
establish a bound on archival error or replace individual review.

## Independent cross-check and limits

`tools/audit_poses.py` is an additional slow check for runs up to 1,000 pieces.
It repaints individual pixels in dictionaries, discovers contacts by probing
four adjacent coordinates and rotates three labeled markers per fragment via
NumPy. It explicitly enumerates each same-page or same-component pair and
compares the marker locations in the first fragment's local frame. It checks
reported join, placement and complete-page statistics against this replay.

For N fragments of width S, M declared links and R horizontal foreground runs,
primary verification reads O(NS²) pixels. It sorts fragments, links and runs,
with total sorting work bounded by O((N+M+R) log(N+M+R)). Sweep and contact
enumeration are linear in sorted run count before contact deduplication.
Auxiliary storage is O(N+M) plus the largest component's runs and contacts.
Mapped file pages also contribute to measured resident memory.

A trusted pin needs an independent custody channel. Local read-only flags and
a hash report kept beside writable data cannot prevent an actor replacing every
file. Archive deployment requires independently witnessed deposits or signed
digests and retention-locked storage. Successful structural replay establishes
source mapping and feasible geometry. It cannot establish historical identity,
calibrate similarity scores, certify the scanner, authenticate an answer key
or prove that a particular renderer faithfully displays the proposal.

The preserved [secondary replay](../results/pose-audit.json) links its script
and both reports by SHA-256. The published 100 and 1,000 fragment trials agreed
on all checked statistics. A perfect pair recall can coexist with missing
direct links because alternative paths still constrain the same placements.
The remaining trials use only the primary replay for geometric validation.
Run `python -m unittest discover -s tests -p test_published.py` for a lightweight
check of report chaining, embedded digests, totals and stage energy arithmetic.
This lightweight check does not open the original arrays.
