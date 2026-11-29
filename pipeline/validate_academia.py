"""Independent check of every extracted page: data/extract/academia/_validation.json.

Model-read pages (scans, outlined text, broken fonts) are re-read with Tesseract at 300 dpi, which
is weaker but has no way to invent fluent text. The two readings are compared word by word:
  coverage   share of Tesseract's dictionary words that also appear in the model's text
             (low: the model dropped or replaced a passage)
  ratio      model words / Tesseract words (low: truncated page; high: possibly invented text)
  odd words  words in the model's text that are not dictionary words and that Tesseract did not
             see either (candidates for misreadings like "buck" for "back")
Text-layer pages are compared with the PDF's own text the same way.
"""

import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "extract" / "academia"
PDF = ROOT / "data" / "academia" / "pdf"
OUT = SRC / "_validation.json"

VOCAB = set()
for f in ("/usr/share/dict/american-english", "/usr/share/dict/british-english"):
    try:
        VOCAB |= {w.strip().lower() for w in open(f, encoding="utf8", errors="ignore")}
    except FileNotFoundError:
        pass


def toks(text):
    return [w.lower() for w in re.findall(r"[A-Za-z]{3,}", text)]


def tesseract(page):
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        page.get_pixmap(dpi=300).save(f.name)
        r = subprocess.run(["tesseract", f.name, "-", "--psm", "1"], capture_output=True, text=True, check=True)
    return r.stdout


def page_texts(dom):
    """Per page: (model-read text, text-layer text, models used)."""
    out = {}
    for p in dom["pages"]:
        vlm, layer, models = [], [], Counter()
        for r in p["regions"]:
            for l in (r.get("text_block") or {}).get("lines", []):
                for s in l["spans"]:
                    pv = s["provenance"]
                    (vlm if pv["extractor"] == "vlm" else layer).append(s["text"])
                    if pv.get("model_id"):
                        models[pv["model_id"]] += 1
            if r.get("table"):
                t = r["table"]
                for c in t.get("cells", []):
                    (vlm if c["provenance"]["extractor"] == "vlm" else layer).append(c.get("text") or "")
                layer.extend([t.get("caption") or ""] + list(t.get("notes") or []))
        out[p["index"]] = (" ".join(vlm), " ".join(layer), dict(models))
    return out


def compare(model_text, reference):
    m, ref = Counter(toks(model_text)), Counter(toks(reference))
    ref_dict = {w for w in ref if w in VOCAB}
    cov = sum(1 for w in ref_dict if w in m) / len(ref_dict) if ref_dict else None
    ratio = sum(m.values()) / sum(ref.values()) if ref else None
    odd = sorted({w for w in m if w not in VOCAB and w not in ref and len(w) > 3})
    return cov, ratio, odd


def check(wid):
    dom = json.loads((SRC / wid / f"{wid}.json").read_text())
    doc = pymupdf.open(PDF / f"{wid}.pdf")
    rows = []
    for idx, (vlm, layer, models) in page_texts(dom).items():
        page = doc[idx]
        words_vlm = len(toks(vlm))
        if words_vlm >= 40 and len(toks(vlm)) >= len(toks(layer)):
            ref = tesseract(page)
            cov, ratio, odd = compare(vlm + " " + layer, ref)
            source = "tesseract"
        else:
            ref = page.get_text()
            cov, ratio, odd = compare(vlm + " " + layer, ref)
            source = "text_layer"
            odd = []  # not meaningful when both readings come from the same text layer
        flags = []
        if cov is not None and cov < 0.8 and len(toks(ref)) >= 60:
            flags.append(f"low coverage {cov:.2f}")
        if ratio is not None and len(toks(ref)) >= 60 and (ratio < 0.7 or ratio > 1.35):
            flags.append(f"length ratio {ratio:.2f}")
        rows.append(
            {
                "page": idx + 1,
                "checked_against": source,
                "models": models,
                "coverage": cov and round(cov, 3),
                "ratio": ratio and round(ratio, 3),
                "odd_words": odd[:40],
                "flags": flags,
            }
        )
    return wid, rows


def main(only):
    wids = sorted(p.name for p in SRC.iterdir() if p.is_dir() and (p / f"{p.name}.json").exists())
    if only:
        wids = [w for w in wids if w in only]
    with ThreadPoolExecutor(6) as ex:
        results = dict(ex.map(check, wids))
    OUT.write_text(json.dumps(results, indent=1))
    pages = [(w, r) for w, rows in results.items() for r in rows]
    model_pages = [x for x in pages if x[1]["checked_against"] == "tesseract"]
    flagged = [x for x in pages if x[1]["flags"]]
    print(f"{len(results)} docs, {len(pages)} pages; {len(model_pages)} model-read pages checked against Tesseract")
    print(f"{len(flagged)} pages flagged")
    for w, r in flagged:
        print(f"  {w} p{r['page']} [{r['checked_against']}] {', '.join(r['flags'])} models={r['models']}")
    odd = Counter(o for _, r in model_pages for o in r["odd_words"])
    print("most common odd words on model-read pages:", odd.most_common(25))


if __name__ == "__main__":
    main(set(sys.argv[1:]))
