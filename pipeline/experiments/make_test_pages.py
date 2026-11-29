"""Build the vision test set: page images + reference text.

Pages:
  A mpra_p03        born-digital prose + footnote (ref = PDF text layer)
  B mpra_p17        born-digital regression tables (ref = PDF text layer)
  C mpra_p03_scan   page A synthetically degraded like a photocopy/scan (ref = text layer)
  D ew1963_p199     real 1963 Economic Weekly scan, 3 columns + notes (ref = adjudicated gold)
  E toi_column      Times of India 'Swaminomics' column crop, 5 columns (ref = adjudicated gold)
"""

from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data/test_pdfs"
OUT = ROOT / "data/experiments/vision/pages"
OUT.mkdir(parents=True, exist_ok=True)
DPI = 170


def render(pdf: str, pno: int, name: str) -> Image.Image:
    doc = pymupdf.open(SRC / pdf)
    page = doc[pno - 1]
    pix = page.get_pixmap(dpi=DPI)
    pix.save(OUT / f"{name}.png")
    (OUT / f"{name}.layer.txt").write_text(page.get_text())
    return Image.open(OUT / f"{name}.png")


def degrade(im: Image.Image, seed: int = 7) -> Image.Image:
    rng = np.random.default_rng(seed)
    g = im.convert("L").resize((int(im.width * 150 / DPI), int(im.height * 150 / DPI)), Image.LANCZOS)
    g = g.rotate(0.9, resample=Image.BICUBIC, expand=True, fillcolor=235)
    g = g.filter(ImageFilter.GaussianBlur(0.8))
    a = np.asarray(g).astype(np.float32)
    a = a * 0.85 + 25  # grey paper, weaker contrast
    a += rng.normal(0, 14, a.shape)  # sensor/photocopy noise
    yy = np.linspace(-1, 1, a.shape[0])[:, None]
    a -= 18 * (yy + 1)  # uneven illumination
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    a = render("mpra_31793.pdf", 3, "A_mpra_p03")
    render("mpra_31793.pdf", 17, "B_mpra_p17")
    degrade(a).save(OUT / "C_mpra_p03_scan.jpg", quality=35)
    (OUT / "C_mpra_p03_scan.layer.txt").write_text((OUT / "A_mpra_p03.layer.txt").read_text())
    # D: real scan from archive.org (DLI 1963 Economic Weekly), downsampled to ~170 dpi-equivalent
    ew = Image.open(SRC / "ew_1963_n199.jpg").convert("L")
    ew.thumbnail((1700, 2400), Image.LANCZOS)
    ew.save(OUT / "D_ew1963_p199.png")
    # E: newspaper column crop at native e-paper resolution (1600 px wide for the full broadsheet)
    Image.open(SRC / "toi_swaminomics_crop.png").save(OUT / "E_toi_column.png")
    for p in sorted(OUT.glob("*.*g")):
        print(p.name, Image.open(p).size, p.stat().st_size // 1024, "KB")
