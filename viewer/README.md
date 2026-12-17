# Local evidence viewer

Run from the repository root on a read-only snapshot of inputs and solution. The exporter uses the independent verifier and takes no answer key. The command below writes a new HTML file. It refuses to overwrite existing files.

```sh
make _geometry.so
python -m viewer runs/experiments/demo/input runs/experiments/demo/fused/solution runs/local-review.html
```

- Use `--expected-manifest HEX` with a trusted SHA-256 digest obtained separately. Without a pin, matching hashes establish internal consistency only.
- The default selection is up to 48 complete assemblies by descending fragment count, then ascending component ID. `--limit N` changes the assembly count. `--component ID` isolates one component, including a singleton. The viewer reports exactly how many fragments and components it contains.
- `--start ID` chooses a starting assembly within the selection. `--rotate 90` rotates that initial view clockwise. The placement records stay unchanged.
- The exporter caps the sum of uncompressed scan sizes at 32 MiB. It caps each uncropped assembly box at 8,000,000 pixels and 8,192 pixels on either axis. Export a smaller assembly separately when needed.

Open the HTML locally in a current browser with Web Crypto and DecompressionStream. Managed browsers may prohibit local files. In that case serve only the exported file from an isolated, authorized directory on loopback. No remote fonts, services, analytics, uploads or storage are used. The browser validates a checksum over the embedded data. Someone who can replace the HTML could replace this check as well. Preserve the original files and trusted digest independently.

**Handle the HTML as sensitive evidence.** It embeds both observed sides of every selected fragment. The exporter zeros both channels outside the observation mask. The displayed per-fragment SHA-256 covers the complete original record, including any masked padding. Redaction and access decisions belong upstream. The viewer cannot identify restricted pixels within an observation mask.

## Inspecting a proposal

Select a thumbnail, or enter a numeric fragment ID and press Enter. Click a pixel to see the registered scan, zero-based source and assembly coordinates, grayscale value, placement and source hash. Drag to pan, scroll to zoom or use **+** and **−**. **0** fits, **R** rotates, **B** switches sides and **I** labels fragments. Press **?** for integrity details and a key.

The back view mirrors the already registered reverse for reading. The source panel and coordinates always use the stored orientation. Placement rotations are counterclockwise quarter turns. Display rotation and mirroring are independent. Blank regions remain transparent. The center view uses nearest-neighbor sampling and separate inspection overlays. The source data never include marks from those overlays. Thumbnails are downsampled front-side previews.

Amber lines show proposed joins. Blue lines indicate boundaries where fragments touch without a listed join. Green outlines indicate selection. The Joins tab sorts the solver's integer scores divided by one million, weakest first. Select either endpoint to inspect the source. Scores have no probability calibration. A coherent placement can still be wrong.

## Test the renderer

```sh
python -m unittest discover -s tests -p test_viewer.py
python viewer/smoke.py runs/local-review.html runs/experiments/demo/input runs/experiments/demo/fused/solution
```

The optional second check uses Python Playwright and Chromium. It supplies the exported HTML from a local file through an intercepted localhost request, rejects unexpected requests, and compares every pre-overlay RGBA raster on both sides with independent NumPy replay. It also exercises selection, pan/zoom controls, the mobile assembly drawer and the integrity dialog. Run only on trusted exports.
