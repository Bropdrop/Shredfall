# Evidence handling and limitations

The public repository is for controlled, non-sensitive experiments. The code has no online matching component. Never put confidential records into this repository, a public issue, hosted demo or external AI system. The [legal and access review](history.md) explains why an application for access to processed historical material cannot be assumed to cover raw fragment work. Technical validation has no authority to release a document.

## Approved, presegmented input

In an authorized local environment, keep the original scans and their acquisition log under the custodian's control. Stage only authorized, already redacted, grayscale crops from one physical piece per record. The intake tool expects three opaque 8-bit grayscale PNGs per ID, all with identical dimensions within a triplet.

| Example name | Contents |
|---|---|
| `0001.front.png` | Recto in the scan orientation |
| `0001.back.png` | Verso registered behind that recto |
| `0001.mask.png` | 255 for observed, permitted pixels on both faces, 0 everywhere else |

Use pseudonymous IDs. Sorting names lexicographically assigns row numbers. The two faces must have the same pixel coordinates. If registration needs only a left-right flip, pass `--mirror-back` to intake and its check. The original verso column is then *width − 1 − registered column*. Calibrated acquisition, face pairing, tray segmentation, continuous orientation recovery and mapping to whole-tray originals remain upstream responsibilities. This package proves lineage to the submitted PNGs. Keep a separate capture record for any preprocessing.

```sh
python intake.py /path/to/approved-pngs /path/to/new-input
python intake.py /path/to/approved-pngs /path/to/new-input --check
python solve.py /path/to/new-input /path/to/new-solution
python verify.py /path/to/new-input /path/to/new-solution --expected-manifest "$PIN"
```

Here `PIN` is the SHA-256 of the exact manifest bytes, recorded by the custodian separately from the working directory. The first solve reports the proposed digest. Check it against the trusted copy. The standalone verifier needs no truth directory. An ungraded result cannot pass the benchmark gate. For at most 100 irregular pieces, try `contour.py` in a separate output directory. Inspect all alternatives, including their conflicts. Do not choose a proposal solely because it is more legible.

Intake records the exact PNG hashes, dimensions, order, mirror setting and intake program hash. It places each triplet at the top left of a common square with zero padding. It zeros excluded pixels on both faces without interpolation. A black pixel with a positive mask remains black. Redaction must be irrevocably applied to the approved inputs before use. Do not submit hidden layers, reversible masks over restricted content or a back image revealing restricted front content. The software cannot establish permission from the pixel values. Rechecking intake compares original file digests, every included pixel, the row hashes and the recorded mapping.

The primary matcher uses one shared padded size of 12–4,096 pixels, up to one million rows and a 32-bit index into its boundary sample store. Memory and disk can bind much earlier. Test small batches first. Keep the source and results quiescent during matching, verification and export. Worker isolation, access control and protection from concurrent modification belong to the deployment environment.

## Source ownership and immutability

The authoritative artifact is the **placement record**. Each occupied coordinate has a single owner with an integer transform. Both faces use that transform. The [inverse mapping](verification.md#what-is-checked) points to the source row, face and pixel. Independent replay rejects any overlapping evidence, empty masks and impossible direct contacts. Gaps stay transparent. UI overlays, thumbnails and zoom are separate display products. No restoration or language generation is performed.

- Every published solution has an exclusive directory and read-only data files. Its manifest fixes the input dataset, packed sources, per-fragment hash table, code hashes, parameters and output arrays. Failed or superseded hypotheses must keep their original digest. The optional `cycles.py INPUT PARENT NEW --expected-manifest "$PIN"` records the parent digest when deferring unsupported joins. Retain the parent to recover the list of deferred edges by difference.
- The five standard reports embed the exact manifest data. Canonical JSON uses sorted keys, two-space indentation, a trailing newline and SHA-256. Each report includes the previous report's digest. The published million-piece report SHA-256 is `67b40667ea2b4b6783877ca3afce4c57bcd8d5c7e7af1e8ab53ae6deb1841de6`. A separately preserved copy of that value anchors the first series. Check out a pinned Git commit when replaying.
- Content hashes identify immutable versions and the application refuses in-place edits. Local permissions alone cannot prevent a privileged actor from replacing or deleting files. The project has no hardware write-once store, institutional signature or external timestamp. For evidentiary work, deposit originals, manifests, placements, verification records and approvals in retention-locked storage with independently witnessed signatures and custody logs. Preserve access and retention rules for derivatives as well as masters.
- A successful integrity check establishes internal consistency with the pinned bits. Only a known, independently secured answer key can establish benchmark correctness. The public seed makes this a transparent engineering benchmark. A real blind study must withhold generator metadata, seeds, labels and acquisition order. Even a geometrically consistent, high-scoring assembly can be historically wrong.

The HTML file embeds both faces of all exported fragments. Handle it at the same sensitivity as the scans. The browser checks the embedded payload, and the exporter first replays the original solution. Replacing the entire HTML could also replace that browser check. Preserve the HTML hash separately and verify the underlying originals. An export does not replace the custody record.
