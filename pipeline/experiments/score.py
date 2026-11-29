"""Score transcriptions against reference text.

Reference per page: data/experiments/vision/pages/<page>.gold.txt if present (hand-adjudicated),
else <page>.layer.txt (pymupdf text layer of the born-digital PDF).

Metrics (after stripping Markdown syntax and normalising quotes/dashes/whitespace):
  char   difflib ratio on the normalised character stream (case-sensitive)
  word   difflib ratio on the lowercase alphanumeric word sequence
  miss   reference words deleted or replaced in the output
  extra  output words inserted or replacing reference words
  num    F1 over the multiset of signed numbers (table/figure fidelity)
Reading-order mistakes show up as both miss and extra.

Usage: .venv/bin/python pipeline/experiments/score.py [vision|cleanup]
"""

from __future__ import annotations

import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "data/experiments/vision/pages"


def norm(t: str, is_md: bool) -> str:
    t = unicodedata.normalize("NFKC", t)
    t = t.replace("\u2029", " ").replace("\u00ad", "")
    t = re.sub(r"[‘’´`]", "'", t)
    t = re.sub(r"[“”]", '"', t)
    t = re.sub(r"[–—]", " - ", t)  # en/em dash: separate words
    t = re.sub(r"[‐‑−]", "-", t)
    t = t.replace("¬\n", "").replace("¬", "")
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)  # rejoin end-of-line hyphenation in references
    if is_md:
        t = re.sub(r"^\s*\|?\s*:?-{3,}.*$", " ", t, flags=re.M)  # table separator rows
        t = re.sub(r"\[\^(\d+)\]:?", r"\1", t)  # footnote markers -> number
        t = re.sub(r"\$([^$]*)\$", r"\1", t)  # inline latex delimiters
        t = re.sub(r"[_^]\{([^{}]*)\}", r"\1", t)  # y_{nt} -> ynt, x^{2} -> x2
        t = re.sub(r"(\w)[_^](\w)", r"\1\2", t)
        t = re.sub(r"\\(text|mathrm|hat|left|right|quad|cdot|times)\b", " ", t)
        t = re.sub(r"[#*_|>\\{}^]", " ", t)
        t = re.sub(r"<sup>|</sup>|<sub>|</sub>|<br\s*/?>", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def words(t: str) -> list[str]:
    # hyphens between letters are dropped on both sides, so 'culti-vators' == 'cultivators'
    # (left-over line-break hyphens are counted separately as a formatting flaw)
    t = re.sub(r"([A-Za-z])-([A-Za-z])", r"\1\2", t)
    return re.findall(r"[a-z0-9]+", t.lower())


def leftover_hyphens(ref: str, hyp: str) -> int:
    """Output tokens like 'culti-vators' whose joined form is a single word in the reference."""
    refw = set(re.findall(r"[a-z]+", norm(ref, False).lower()))
    return sum(1 for a, b in re.findall(r"\b([a-z]+)-([a-z]+)\b", hyp.lower()) if a + b in refw and len(a) > 1)


def score(ref: str, hyp: str) -> dict:
    r, h = norm(ref, False), norm(hyp, True)
    cr = difflib.SequenceMatcher(None, r, h, autojunk=False).ratio()
    rw, hw = words(r), words(h)
    sm = difflib.SequenceMatcher(None, rw, hw, autojunk=False)
    miss = extra = 0
    diffs = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        miss += i2 - i1
        extra += j2 - j1
        diffs.append(f"{op}: ref[{' '.join(rw[i1:i2])[:80]}] -> out[{' '.join(hw[j1:j2])[:80]}]")
    # numeric fidelity: multiset of signed numbers (catches dropped minus signs / wrong digits in tables)
    from collections import Counter

    rn = Counter(re.findall(r"-?\d+(?:\.\d+)?", r))
    hn = Counter(re.findall(r"-?\d+(?:\.\d+)?", h))
    common = sum((rn & hn).values())
    num_r = common / max(1, sum(rn.values()))
    num_p = common / max(1, sum(hn.values()))
    num_f1 = 2 * num_r * num_p / max(1e-9, num_r + num_p)
    diffs.append(f"numbers missing={dict(rn - hn)} extra={dict(hn - rn)}")
    return {
        "hyph": leftover_hyphens(ref, hyp),
        "char": round(cr, 3),
        "num": round(num_f1, 3),
        "word": round(sm.ratio(), 3),
        "ref_words": len(rw),
        "out_words": len(hw),
        "miss": miss,
        "extra": extra,
        "diffs": diffs,
    }


def ref_for(page: str) -> str | None:
    for suffix in (".gold.txt", ".layer.txt"):
        p = PAGES / f"{page}{suffix}"
        if p.exists():
            return p.read_text()
    return None


def main(kind: str = "vision") -> None:
    base = ROOT / "data/experiments/vision" / ("out" if kind == "vision" else "cleanup")
    rows = []
    for md in sorted(base.glob("*/*.md")):
        model, page = md.parent.name.replace("__", "/"), md.stem
        meta = json.loads(md.with_suffix(".json").read_text())
        last = meta["attempts"][-1]
        if kind == "vision":
            ref = ref_for(page)
        else:
            ref = (base / f"{page}.raw.txt").read_text() if not page.startswith("T3") else ref_for("D_ew1963_p199")
        if ref is None:
            continue
        s = score(ref, md.read_text())
        rows.append(
            {
                "model": model,
                "page": page,
                "secs": last.get("seconds"),
                "tries": len(meta["attempts"]),
                "err": bool(last.get("error")),
                **s,
            }
        )
    (base / "scores.json").write_text(json.dumps(rows, indent=1))
    print(f"{'model':40} {'page':18} {'char':>6} {'word':>6} {'num':>6} {'miss':>5} {'extra':>5} {'hyph':>4} {'secs':>6} tries")
    for r in sorted(rows, key=lambda r: (r["page"], -r["word"])):
        print(
            f"{r['model']:40} {r['page']:18} {r['char']:6.3f} {r['word']:6.3f} {r['num']:6.3f} {r['miss']:5d} {r['extra']:5d} {r['hyph']:4d} "
            f"{r['secs'] or 0:6.1f} {r['tries']}{' ERR' if r['err'] else ''}"
        )


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["vision"]))
