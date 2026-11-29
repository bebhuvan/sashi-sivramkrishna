"""Classify every downloaded Academia file before extraction: data/academia/triage.json.

For PDFs, each page is born-digital (a usable text layer), scanned (a page-sized image with no
real text, or only an OCR layer we should not trust), or blank. A document is "digital" when
every content page is digital, "scanned" when none is, and "mixed" otherwise. Office files are
read directly, so they need no model at all.
"""

import json
import re
import zipfile
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "academia" / "pdf"
CATALOG = ROOT / "data" / "academia" / "catalog.json"
OUT = ROOT / "data" / "academia" / "triage.json"

MIN_CHARS = 200  # a content page with a real text layer has at least this much text
IMAGE_COVER = 0.6  # an image covering this share of the page means it is a scan or photo


def words_ok(text):
    """Share of tokens that look like real words; low values flag garbage or bad OCR layers."""
    toks = re.findall(r"\S+", text)
    if not toks:
        return 0.0
    good = sum(1 for t in toks if re.fullmatch(r"[\(\[\"'“‘]*[A-Za-z][A-Za-z'’\-]*[\)\]\"'”’.,;:!?]*", t))
    return good / len(toks)


def page_kind(page):
    text = page.get_text().strip()
    area = abs(page.rect)
    cover = 0.0
    for info in page.get_image_info():
        r = pymupdf.Rect(info["bbox"]) & page.rect
        cover = max(cover, abs(r) / area if area else 0)
    if len(text) >= MIN_CHARS and cover < IMAGE_COVER:
        kind = "digital"
    elif cover >= IMAGE_COVER:
        kind = "scanned"  # even with an OCR text layer underneath, we re-read the image
    elif len(text) < 40:
        kind = "blank"
    else:
        kind = "digital_sparse"
    return {
        "kind": kind,
        "chars": len(text),
        "image_cover": round(cover, 2),
        "word_quality": round(words_ok(text), 2),
        "ocr_layer": bool(text) and cover >= IMAGE_COVER,
    }


def docx_words(path):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.startswith(("word/document", "xl/sharedStrings"))]
        xml = " ".join(z.read(n).decode("utf8", "ignore") for n in names)
    return len(re.sub(r"<[^>]+>", " ", xml).split())


def main():
    meta = {str(w["work_id"]): w for w in json.loads(CATALOG.read_text())}
    rows = []
    for f in sorted(SRC.iterdir()):
        w = meta.get(f.stem, {})
        row = {
            "work_id": int(f.stem),
            "file": f.name,
            "format": f.suffix[1:],
            "title": w.get("title"),
            "venue": w.get("venue"),
            "year": w.get("year"),
        }
        if f.suffix == ".pdf":
            doc = pymupdf.open(f)
            pages = [page_kind(p) for p in doc]
            kinds = [p["kind"] for p in pages if p["kind"] != "blank"]
            row.update(
                pages=len(doc),
                producer=(doc.metadata or {}).get("producer"),
                creator=(doc.metadata or {}).get("creator"),
                page_kinds=pages,
                digital_pages=sum(k.startswith("digital") for k in kinds),
                scanned_pages=sum(k == "scanned" for k in kinds),
                ocr_layer_pages=sum(p["ocr_layer"] for p in pages),
            )
            row["kind"] = (
                "digital"
                if kinds and all(k.startswith("digital") for k in kinds)
                else "scanned"
                if kinds and all(k == "scanned" for k in kinds)
                else "mixed"
                if kinds
                else "empty"
            )
            row["text_quality"] = round(
                sum(p["word_quality"] * p["chars"] for p in pages) / max(1, sum(p["chars"] for p in pages)), 2
            )
        else:
            row.update(kind="office", pages=None, words=docx_words(f))
        rows.append(row)
    OUT.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(f"{len(rows)} files -> {OUT}")


if __name__ == "__main__":
    main()
