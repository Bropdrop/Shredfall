"""Optional offline browser check. Requires Playwright, Chromium and a trusted export."""
import argparse
import hashlib
from pathlib import Path
import shutil

import numpy as np
from playwright.sync_api import sync_playwright


def assemble(source, poses, component, channel):
    """Independent NumPy replay of the viewer's cropped image before display overlays."""
    ids = np.flatnonzero(poses[:, 0] == component)
    positions = poses[ids, 1:3]
    left, top = positions.min(axis=0)
    width, height = np.ptp(positions, axis=0) + source.shape[1]
    image = np.zeros((height, width, 4), np.uint8)
    for i in ids:
        _, x, y, turn = poses[i]
        row = np.rot90(source[i], turn)
        yy, xx = row[..., 0].nonzero()
        pixels = (yy + y - top, xx + x - left)
        image[pixels[0], pixels[1], :3] = row[yy, xx, channel, None]
        image[pixels[0], pixels[1], 3] = 255
    yy, xx = image[..., 3].nonzero()
    cropped = image[yy.min():yy.max()+1, xx.min():xx.max()+1]
    return hashlib.sha256(cropped.tobytes()).hexdigest()


def check(page, source, poses):
    page.locator("main").wait_for(state="visible")
    buttons = page.locator("#groups button")
    checked = 0
    for n in range(buttons.count()):
        buttons.nth(n).click()
        component = int(page.inner_text("#title").split()[-1])
        for channel, selector in [(1, "#front"), (2, "#back")]:
            page.click(selector)
            digest = page.evaluate("""async () => {
                const c = raster.image;
                const pixels = c.getContext("2d").getImageData(0,0,c.width,c.height).data;
                const hash = await crypto.subtle.digest("SHA-256",pixels);
                return [...new Uint8Array(hash)].map(b=>b.toString(16).padStart(2,"0")).join("");
            }""")
            assert digest == assemble(source, poses, component, channel), (component, channel)
            checked += 1
    buttons.first.click()
    page.click("#tabEdges")
    if page.locator("#edgeList button").count():
        page.click("#endA")
    else:
        page.click("#tabPiece")
    page.click("#ids")
    page.click("#turn")
    page.click("#in")
    box = page.locator("#sheet").bounding_box()
    page.mouse.move(box["x"] + 70, box["y"] + 55)
    page.mouse.down()
    page.mouse.move(box["x"] + 78, box["y"] + 65)
    page.mouse.up()
    assert page.evaluate("() => dx === 8")
    # Exercise pointer picking in a rotated, magnified and mirrored view.
    x, y = page.evaluate("""() => {
        const w = group.bounds.w;
        const m = inverse.inverse();
        for (const s of group.scans) {
            const p = m.transformPoint({x:s.center%w+.5, y:Math.floor(s.center/w)+.5});
            if (p.x>3 && p.x<sheet.clientWidth-3 && p.y>3 && p.y<sheet.clientHeight-76)
                return [p.x,p.y];
        }
        throw Error("Missing in-view point");
    }""")
    page.locator("#sheet").click(position={"x": x, "y": y})
    assert page.evaluate("() => pinnedPixel")
    i = int(page.inner_text("#pieceId").split()[-1])
    sx, sy = map(int, page.inner_text("#sourceXY").split(","))
    assert int(page.inner_text("#intensity")) == source[i, sy, sx, 2]
    assert page.inner_text("#sha") == hashlib.sha256(source[i]).hexdigest()
    page.click("#center")
    page.set_viewport_size({"width": 390, "height": 844})
    page.click("#showLib")
    page.fill("#search", str(i))
    page.press("#search", "Enter")
    assert page.inner_text("#pieceId") == f"Fragment {i}"
    page.click("#integrity")
    page.click("#dismiss")
    assert page.evaluate("document.body.scrollWidth <= window.innerWidth")
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("solution", type=Path)
    args = parser.parse_args()
    source = np.load(args.inputs / "source.npy", mmap_mode="r")
    poses = np.load(args.solution / "placements.npy", mmap_mode="r")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 1366, "height": 850}, service_workers="block")
        failures = []
        page.on("pageerror", lambda error: failures.append(str(error)))

        def local_only(route):
            if route.request.url == "http://localhost/":
                route.fulfill(path=args.html, content_type="text/html")
            else:
                failures.append("Unexpected network request")
                route.abort()

        page.route("**/*", local_only)
        page.goto("http://localhost/")
        checked = check(page, source, poses)
        assert not failures, failures
        browser.close()
    print(f"{checked} front/back rasters matched NumPy replay. Interaction checks passed.")


if __name__ == "__main__":
    main()
