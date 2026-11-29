"""Turn archival engravings into alpha masks: ink becomes opacity, paper and foxing vanish.

The site colours them with CSS (background: var(--indigo); mask-image: url(...)), so one file
serves both themes.
"""
import io
import sys
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "design" / "prototype" / "img"


def to_mask(img, floor=0.06, span=0.38, max_side=1800):
    g = np.asarray(img.convert("L"), dtype=np.float32) / 255
    # paper is blotchy: normalise against a heavily blurred background estimate
    bg = np.asarray(img.convert("L").filter(ImageFilter.GaussianBlur(25)), dtype=np.float32) / 255
    ink = np.clip(1 - g / np.maximum(bg, 1e-3), 0, 1)
    a = np.clip((ink - floor) / span, 0, 1)
    a = (a ** 0.85 * 255).astype(np.uint8)
    # despeckle: engraving strokes and stipple sit in dense neighbourhoods, foxing specks are isolated
    ink_px = Image.fromarray(((a > 50) * 255).astype(np.uint8))
    density = np.asarray(ink_px.filter(ImageFilter.BoxBlur(18)), dtype=np.float32) / 255
    keep = np.asarray(Image.fromarray(((density > 0.035) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0
    a = np.where(keep, a, 0).astype(np.uint8)
    out = Image.new("LA", img.size)
    out.putdata([(0, v) for v in a.ravel()])
    ys, xs = np.nonzero(a > 40)
    pad = 20
    box = (max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad, img.width), min(ys.max() + pad, img.height))
    out = out.crop(box)
    out.thumbnail((max_side, max_side), Image.LANCZOS)
    return out


def page_image(pdf, index, clip=None, dpi=220):
    page = pymupdf.open(pdf)[index]
    pix = page.get_pixmap(dpi=dpi, clip=clip)
    return Image.open(io.BytesIO(pix.tobytes("png")))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    # name, volume, page index, clip as fractions of the page (x0, y0, x1, y1), optional rotation
    jobs = [
        ("furnace", "0002", 463, (0.06, 0.06, 0.96, 0.92)),
        ("bull", "0002", 22, (0.12, 0.165, 0.88, 0.455)),
        ("oil-mill", "0001", 199, (0.06, 0.06, 0.96, 0.92), 90),
        ("forge", "0001", 186, (0.06, 0.06, 0.96, 0.92)),
        ("cart", "0001", 156, (0.08, 0.08, 0.92, 0.48)),
        ("plough", "0002", 396, (0.06, 0.06, 0.96, 0.92)),
    ]
    only = set(sys.argv[1:])
    for name, vol, idx, f, *rot in jobs:
        if only and name not in only:
            continue
        pdf = ROOT / "data" / "archival" / f"buchanan_{vol}.pdf"
        r = pymupdf.open(pdf)[idx].rect
        clip = pymupdf.Rect(r.x0 + f[0] * r.width, r.y0 + f[1] * r.height, r.x0 + f[2] * r.width, r.y0 + f[3] * r.height)
        img = page_image(pdf, idx, clip)
        if rot:
            img = img.rotate(rot[0], expand=True)
        m = to_mask(img)
        m.save(OUT / f"{name}.png", optimize=True)
        print(name, m.size, (OUT / f"{name}.png").stat().st_size // 1024, "KB")
