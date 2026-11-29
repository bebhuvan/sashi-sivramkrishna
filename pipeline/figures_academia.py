"""Crop every figure from the original PDFs and decide which can be published: data/clean/figures.json.

Indica's DOM records each figure region's box on its page, so crops come straight from the PDF
(no re-extraction). Charts that Indica mistook for tables (caption starts "Figure") are cropped
too. Each crop is classified by Gemini 3.1 Flash Lite; only the author's own material (charts,
diagrams, maps, images of tables) is published. Photos are held for a rights check, and logos,
advertisements and stock images are dropped. Crops: site assets/figures/<work_id>/<region>.webp
"""

import io
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf
from PIL import Image

from indica.providers.base import ImageInput, VisionRequest
from indica.providers.registry import ProviderRegistry

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "extract" / "academia"
PDF = ROOT / "data" / "academia" / "pdf"
CROPS = ROOT / "data" / "clean" / "figures"
OUT = ROOT / "data" / "clean" / "figures.json"
PUBLISH = {"chart", "diagram", "map", "table_image"}

SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {
            "type": "string",
            "enum": ["chart", "diagram", "map", "table_image", "photo", "logo", "advertisement", "stock_image", "blank", "other"],
        },
        "description": {"type": "string", "description": "One plain sentence describing what the image shows, for alt text."},
    },
    "required": ["kind", "description"],
}
PROMPT = (
    "This image was cropped from a publication by the economist Sashi Sivramkrishna ({kind}, {venue}). "
    "Classify it. 'chart' = data plot; 'diagram' = drawn schematic, T-account or flow; 'table_image' = a table "
    "printed as an image; 'stock_image' = generic illustrative photo of the kind news sites add; 'photo' = a "
    "specific photograph (people, places, objects); 'logo'; 'advertisement'; 'blank'. Caption printed near it: {caption}"
)


def regions(dom):
    """Figure regions with their caption. Each caption region goes to the one figure nearest to it
    on the page (by vertical gap), so two neighbouring images never share a caption."""
    text = lambda r: " ".join(s["text"] for l in (r.get("text_block") or {}).get("lines", []) for s in l["spans"])
    for p in dom["pages"]:
        regs = p["regions"]
        figs = []
        for r in regs:
            t = r.get("table") or {}
            if r["region_type"] in ("figure", "chart"):
                figs.append((r, None))
            elif r["region_type"] == "table" and re.match(r"\s*fig", t.get("caption") or "", re.I):
                figs.append((r, t.get("caption")))
        caps = {}
        for c in (r for r in regs if r["region_type"] == "caption" and r.get("text_block")):
            gap = lambda f: min(abs(c["bbox"]["y0"] - f["bbox"]["y1"]), abs(f["bbox"]["y0"] - c["bbox"]["y1"]))  # noqa: B023 (used within this pass)
            if figs:
                nearest = min((f for f, _ in figs), key=gap)
                caps.setdefault(nearest["id"], text(c))
        for r, table_caption in figs:
            yield p, r, table_caption or caps.get(r["id"])


def frac(region):
    b = region["bbox"]
    return pymupdf.Rect(
        b["x0"] / b["page_width"], b["y0"] / b["page_height"], b["x1"] / b["page_width"], b["y1"] / b["page_height"]
    )


def vector_charts(dom, doc):
    """Charts drawn as vectors (born-digital Word/Excel charts) have no image region in Indica's DOM:
    their axis labels come through as stray text. Find them from the PDF's drawing operations:
    a sizeable cluster of paths that is not a table, an image figure or a page frame, widened to
    take in short label lines just outside it. Yields (page, synthetic region id, rect, fraction rect)."""
    for p in dom["pages"]:
        page = doc[p["index"]]
        W, H = page.rect.width, page.rect.height
        taken = [frac(r) for r in p["regions"] if r["region_type"] in ("table", "figure", "chart")]
        if p.get("source") == "vlm" or not page.get_text().strip():
            continue  # scanned pages: Indica already sees their charts as images
        try:
            clusters = page.cluster_drawings()
        except Exception:
            continue
        k = 0
        for c in clusters:
            if c.width < 110 or c.height < 60 or c.width * c.height > 0.8 * W * H:
                continue
            paths = [d for d in page.get_drawings() if pymupdf.Rect(d["rect"]).intersects(c)]
            if len(paths) < 12:
                continue
            fr = pymupdf.Rect(c.x0 / W, c.y0 / H, c.x1 / W, c.y1 / H)
            if any(abs(fr & t) > 0.3 * abs(fr) for t in taken):
                continue  # a table's ruling or an image figure Indica already has
            rect = pymupdf.Rect(c)
            for x0, y0, x1, y1, text, *_ in page.get_text("blocks"):
                tb = pymupdf.Rect(x0, y0, x1, y1)
                near = pymupdf.Rect(c.x0 - 30, c.y0 - 24, c.x1 + 30, c.y1 + 30)
                centre = pymupdf.Point((tb.x0 + tb.x1) / 2, (tb.y0 + tb.y1) / 2)
                if centre in near and len(text.split()) <= 6 and tb.width < 0.6 * c.width + 40:
                    rect |= tb  # axis numbers, legend entries, the chart's own title line
            rect = (rect + (-4, -4, 4, 4)) & page.rect
            yield p, f"vector-p{p['index']}-{k}", rect, [rect.x0 / W, rect.y0 / H, rect.x1 / W, rect.y1 / H]
            k += 1


def crop(pdf_page, region):
    b = region["bbox"]
    sx, sy = pdf_page.rect.width / b["page_width"], pdf_page.rect.height / b["page_height"]
    rect = pymupdf.Rect(b["x0"] * sx, b["y0"] * sy, b["x1"] * sx, b["y1"] * sy) & pdf_page.rect
    pix = pdf_page.get_pixmap(dpi=220, clip=rect)
    return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"), rect


def main():
    provider = ProviderRegistry().get("gemini-3.1-flash-lite")
    jobs = []
    for d in sorted(SRC.iterdir()):
        if not (d / f"{d.name}.json").exists():
            continue
        meta = json.loads((ROOT / "data" / "clean" / "academia" / f"{d.name}.json").read_text())["meta"]
        dom = json.loads((d / f"{d.name}.json").read_text())
        doc = pymupdf.open(PDF / f"{d.name}.pdf")
        for p, r, cap in regions(dom):
            img, rect = crop(doc[p["index"]], r)
            if img.width < 60 or img.height < 40:
                continue
            jobs.append((d.name, p["index"] + 1, r["id"], img, cap, meta))
        for p, rid, rect, fr in vector_charts(dom, doc):
            pix = doc[p["index"]].get_pixmap(dpi=220, clip=rect)
            img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
            jobs.append((d.name, p["index"] + 1, rid, img, None, {**meta, "_vector_rect": fr}))

    def classify(job):
        wid, page, rid, img, cap, meta = job
        resp = provider.complete(
            VisionRequest(
                prompt=PROMPT.format(kind=meta.get("kind"), venue=meta.get("venue"), caption=cap or "none"),
                images=[ImageInput(image=img)],
                json_schema=SCHEMA,
                max_tokens=300,
            )
        )
        ans = resp.parsed or {"kind": "other", "description": ""}
        out = {
            "work_id": int(wid),
            "page": page,
            "region": rid,
            "caption": cap,
            "kind": ans["kind"],
            "vector_rect": meta.get("_vector_rect"),
            "alt": ans["description"],
            "width": img.width,
            "height": img.height,
            "classified_by": resp.model_id,
            "status": "publish" if ans["kind"] in PUBLISH else "check_rights" if ans["kind"] == "photo" else "drop",
        }
        if out["status"] != "drop":
            path = CROPS / wid / f"{rid}.webp"
            path.parent.mkdir(parents=True, exist_ok=True)
            img.save(path, "WEBP", quality=88, method=6)
            out["file"] = str(path.relative_to(ROOT))
        return out

    previous = {(f["work_id"], f["region"]): f for f in (json.loads(OUT.read_text()) if OUT.exists() else [])}

    def classify_once(job):
        wid, page, rid, img, cap, meta = job
        old = previous.get((int(wid), rid))
        if old:  # reuse the earlier classification; refresh caption and crop
            out = {**old, "caption": cap, "vector_rect": meta.get("_vector_rect")}
            if out["status"] != "drop":
                path = CROPS / wid / f"{rid}.webp"
                path.parent.mkdir(parents=True, exist_ok=True)
                img.save(path, "WEBP", quality=88, method=6)
            return out
        return classify(job)

    with ThreadPoolExecutor(6) as ex:
        figs = list(ex.map(classify_once, jobs))
    OUT.write_text(json.dumps(figs, indent=1, ensure_ascii=False))
    from collections import Counter

    print(len(figs), "figures;", Counter(f["kind"] for f in figs), Counter(f["status"] for f in figs))


if __name__ == "__main__":
    main()
