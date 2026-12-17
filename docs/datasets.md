# What data can support this experiment?

No authorized set of raw **Stasi** scans with placement labels was identified. See [the archive investigation](history.md) for access and institutional context. The [bundled U.S. National Archives manuscript](../data/README.md) is a public-domain historical page whose tears are generated for the benchmark. The experiment below separately tests alignment on photographs of a genuine damaged item. Neither establishes recovery of archival joins.

## Two photographs of a damaged manuscript

**Credit** — Younes and Soraya Nazarian Library, University of Haifa & The Friedberg Genizah Project. *Fragment of the Cairo Genizah – The Passover Haggadah*, record 001493323, MSS-20, unknown date. The University supplied the photographs to Wikimedia Commons. Both are licensed [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). The files are downloaded unchanged for this optional experiment. Keep this attribution, link the license, indicate changes and apply the license's share-alike terms when sharing adaptations. Only measurements are published here.

| Source and local name | JPEG pixels | SHA-256 of retrieved file |
|---|---:|---|
| [Pages 1 and 2 plus ruler](https://commons.wikimedia.org/wiki/File:Fragment_of_the_Cairo_Genizah_-_The_Passover_Haggadah,_pages_1%262_plus_ruler.jpg) · `hg1.jpg` | 2484 × 1383 | `7d7df953520743b9369fdc1c3f4bae2bbe4bd44984a59ba46597fe1bd2e608b4` |
| [Pages 3 and 4 plus ruler](https://commons.wikimedia.org/wiki/File:Fragment_of_the_Cairo_Genizah_-_The_Passover_Haggadah,_pages_3%264_plus_ruler.jpg) · `hg3.jpg` | 2507 × 1387 | `51e295d0a5e3f26ece6233b4914de3721e0dee26e5f6ab45dfe9c49264f439a3` |

### Reproduce the duplex check

Run from the repository root, after installing the base requirements. Only the optional install and two explicit downloads need network access. The [registration script](../tools/duplex_check.py) verifies each file hash before decoding and works entirely offline.

```sh
set -eu
python -m pip install scipy==1.17.0
mkdir -p runs
work=$(mktemp -d runs/duplex.XXXXXX)
base=https://upload.wikimedia.org/wikipedia/commons
file='Fragment_of_the_Cairo_Genizah_-_The_Passover_Haggadah%2C_pages_'
curl -fsSL "$base/f/f7/${file}1%262_plus_ruler.jpg" -o "$work/hg1.jpg"
curl -fsSL "$base/a/a3/${file}3%264_plus_ruler.jpg" -o "$work/hg3.jpg"
python tools/duplex_check.py "$work" > "$work/result.json"
diff -u docs/duplex-result.json "$work/result.json"
```

The [recorded output](duplex-result.json) repeated byte-for-byte on independent downloads with CPython 3.12.14, NumPy 2.3.5, SciPy 1.17.0 and Pillow 13.0.0 (libjpeg-turbo 3.2.0). A substituted input was rejected. Floating-point optimization or JPEG decoding on other platforms may change low-order digits.

### Method and measured result

The two photographs show the same catalogued item against a backing grid with a ruler. To test whether the damage is consistent with opposite sides, the experiment selects the largest connected region of warm paper by red minus blue intensity. It fills internal holes for the **outline calculation only**. It fits a small rotation, isotropic scale and translation to the nearest exterior contour points using robust least squares, starting with aligned bounding-box centers. It repeats the fit for four possible initial orientations. The transforms in the JSON map `[x, y, 1]` pixel centers of `hg3.jpg` to `[x, y]` in `hg1.jpg`, with origin at the upper left and y increasing downwards. They are estimates for review. No pixels are resampled into evidence.

As a separate check, the script finds bright, cool regions inside the paper consistent with losses exposing the grid. It excludes a 15-pixel margin and components smaller than 100 pixels. These 27,204 and 24,426 candidate pixels never enter the fit. For each direction, the script counts what fraction falls within two pixels of a counterpart and averages the two fractions. Many-to-one neighbors are allowed.

| Initial orientation | Median outline distance after fit, px | 90th percentile, px | Interior support, centered only | Interior support, fitted |
|---|---:|---:|---:|---:|
| Unchanged | 5.225 | 21.754 | 23.43% | 21.44% |
| Left-right reflection | **0.678** | **1.545** | **86.67%** | **92.36%** |
| Top-bottom reflection | 4.828 | 22.393 | 3.30% | 3.49% |
| Half turn | 5.828 | 20.263 | 2.77% | 3.35% |

The left-right reflection explains most of the agreement by itself. Fitting adds 5.69 percentage points of support at two pixels but only 0.07 points at five pixels. This is a per-pixel consistency check within **one** known pair. Pixels are spatially correlated, threshold choices reflect this background, and there is no independently measured physical transform. The result cannot estimate false matches among different fragments. It does not count towards the benchmark scale gates. A stronger test would include similar-looking decoy items, independent fiducials and blinded decisions.

## Other candidate data and limitations

The search covered DataCite dataset records, OpenAlex and arXiv publications, project repositories and collection portals. Search terms included “torn documents”, “hand-torn”, “shredded documents”, “Stasi” with “fragments”, and “papyrus fragments”. These records illustrate the limits of the search. Other collections may exist.

| Resource | What could be verified | Decision |
|---|---|---|
| [Paixão et al., §4.2](https://arxiv.org/pdf/2007.00779) and [DeepRec](https://github.com/thiagopx/deeprec-pr20#download-the-datasets) | S-Marques, S-Isri-OCR and S-Cdip include 60, 20 and 100 mechanically strip-shredded documents respectively. The project's [download script](https://github.com/thiagopx/deeprec-pr20/blob/master/scripts/get_dataset.sh) points to a reachable [datasets.zip landing page](https://drive.google.com/file/d/1hWpdOemB4ERppMBYRgKItK5zoGgy_qc3/view). | No redistribution terms for all underlying scans established from the README. Bulk files and potentially personal contents were not retrieved. A strip-ordering study would need separate rights review. |
| [Saboia & Goldenstein, CCSD v4](https://doi.org/10.6084/m9.figshare.1224247.v4) | [Figshare metadata](https://api.figshare.com/v2/articles/1224247) lists only [Dataset.pdf](https://ndownloader.figshare.com/files/1773628), 28,600 bytes. It describes 12 cross-cut documents with 120–530 pieces each. The linked [dataset page](https://www.recod.ic.unicamp.br/~psaboia/CCSD.html) redirected to a 404 at recod.ai. | [DataCite](https://api.datacite.org/dois/10.6084/m9.figshare.1224247.v4) lists CC BY 4.0. The description alone cannot establish access to, or rights in, separate image archives. Seek an updated link and explicit terms from the authors. |
| [Shevchuk & Huskin, Universität Hamburg](https://www.fdr.uni-hamburg.de/record/14729) | CC BY 4.0. The catalogue offers TIFF collections of modern ink samples on parchment and papyrus including Color.zip and PROCESSED.zip. | Useful for spectral instrumentation controls. No evaluated tear placements. No files used. |
| [Diem, Kleber & Sablatnig, CVL Ruling Database](https://api.datacite.org/dois/10.5281/zenodo.1492287) | CC BY-SA 4.0 metadata describes 600 images with synthetically added ruling. The cited paper mentions torn documents. Zenodo returned HTTP 403 here. | Potential control for line analysis only. The publication title is insufficient evidence for a collection of physical tears. |

The next useful acquisition is an authorized, independently labeled physical tear study. Scan expendable test stock before and after controlled tearing, image both sides with a calibration target, preserve the raw captures, and keep page identities and reference joins hidden until scoring. Include folds, occlusions, losses and non-mates. Any historical pilot requires a separate archival agreement and appropriate privacy controls before ingestion.
