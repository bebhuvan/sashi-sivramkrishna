"""Images inside the Word files: data/clean/office_media/<work_id>/<name>.

Photos (JPEG/PNG) are copied as they are. Windows metafiles (EMF/WMF), which browsers cannot show,
are converted to SVG with LibreOffice (vector, so T-accounts and charts stay sharp) and the SVG's
view box, which LibreOffice sets to a whole A4 page, is trimmed to the drawing's real bounds as
measured in Chrome. LibreOffice is a snap here and cannot read /tmp, so work happens under data/.
"""

import asyncio
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "academia" / "pdf"
OUT = ROOT / "data" / "clean" / "office_media"
WORK = ROOT / "data" / "tmp_office_media"


def convert(docx):
    wid = docx.stem
    dest = OUT / wid
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(docx) as z:
        for name in z.namelist():
            if not name.startswith("word/media/"):
                continue
            base = Path(name).name
            data = z.read(name)
            if base.lower().endswith((".emf", ".wmf")):
                tmp = WORK / wid
                tmp.mkdir(parents=True, exist_ok=True)
                (tmp / base).write_bytes(data)
                subprocess.run(
                    ["libreoffice", "--headless", "--convert-to", "svg", "--outdir", str(tmp), str(tmp / base)],
                    capture_output=True,
                    timeout=180,
                    check=False,
                )  # a missing SVG is reported below
                svg = tmp / (Path(base).stem + ".svg")
                if svg.exists():
                    shutil.copy(svg, dest / svg.name)
            else:
                (dest / base).write_bytes(data)


async def trim(svgs):
    """Find the drawing's real extent by rendering the SVG and taking the box of non-white pixels
    (LibreOffice adds a page-sized white background, so element geometry would give the whole page)."""
    import io
    from PIL import Image, ImageOps

    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        pg = await b.new_page(viewport={"width": 2100, "height": 2970})
        for svg in svgs:
            svg = svg.resolve()
            t = svg.read_text()
            m = re.search(r'viewBox="([\d.\-]+) ([\d.\-]+) ([\d.]+) ([\d.]+)"', t)
            if not m:
                continue
            vx, vy, vw, vh = map(float, m.groups())
            page = svg.with_suffix(".render.html")  # a file page may load the SVG; about:blank may not
            page.write_text(
                f'<html><body style="margin:0;background:#fff"><img src="{svg.name}" style="width:2100px;height:2970px;display:block"></body></html>'
            )
            await pg.goto(page.as_uri())
            await pg.wait_for_timeout(300)
            page.unlink()
            img = Image.open(io.BytesIO(await pg.screenshot())).convert("L")
            box = ImageOps.invert(img).point(lambda v: 255 if v > 12 else 0).getbbox()
            if not box:
                print("  could not trim", svg.name)
                continue
            sx, sy = vw / 2100, vh / 2970
            x0, y0, x1, y1 = vx + box[0] * sx, vy + box[1] * sy, vx + box[2] * sx, vy + box[3] * sy
            px, py = 0.02 * (x1 - x0) + 60, 0.06 * (y1 - y0) + 60  # pad each axis on its own
            x0, y0, w, h = x0 - px, y0 - py, (x1 - x0) + 2 * px, (y1 - y0) + 2 * py
            t = re.sub(r'viewBox="[^"]*"', f'viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}"', t, count=1)
            t = re.sub(r'(<svg[^>]*?)\swidth="[^"]*"', r"\1", t, count=1)
            t = re.sub(r'(<svg[^>]*?)\sheight="[^"]*"', r"\1", t, count=1)
            t = t.replace("<svg", f'<svg width="{w / 26.46:.0f}" height="{h / 26.46:.0f}"', 1)  # 1/100 mm -> px
            svg.write_text(t)
        await b.close()


def main():
    for docx in sorted(SRC.glob("*.docx")):
        convert(docx)
    asyncio.run(trim(sorted(OUT.rglob("*.svg"))))
    shutil.rmtree(WORK, ignore_errors=True)
    print(sum(1 for _ in OUT.rglob("*.*")), "images;", sum(1 for _ in OUT.rglob("*.svg")), "converted from EMF/WMF")


if __name__ == "__main__":
    main()
