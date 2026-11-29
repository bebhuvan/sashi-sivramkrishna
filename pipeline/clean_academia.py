"""Turn Indica's document model into clean, publishable text: data/clean/academia/<id>.{json,md}.

The body is built by code, never retyped by a model, so no word can change:
  - page headers, footers, page numbers and repeated running heads are dropped;
  - lines are joined into paragraphs using line geometry (vertical gaps, short last lines);
  - words hyphenated across lines are rejoined when the joined word is real, otherwise the
    hyphen is kept (so "colo- nial" -> "colonial" but "pre- colonial" -> "pre-colonial");
  - italics, lists, section heads, captions, footnotes and tables are kept as structure.
A model (Gemini 3.1 Flash Lite) only reads a numbered list of blocks and answers questions about
it: which block is the title, standfirst, byline, date, and which are page clutter. Its answers
are checked: it can only point at blocks, and a display title may differ from the printed one
in letter case alone. Every document then gets a word-level audit against the source.

    python pipeline/clean_academia.py              # all
    python pipeline/clean_academia.py 129511765    # some
"""

import hashlib
import html
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from indica.providers.base import VisionRequest
from indica.providers.registry import ProviderRegistry

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "extract" / "academia"
CATALOG = ROOT / "data" / "academia" / "catalog.json"
OUT = ROOT / "data" / "clean" / "academia"
CACHE = ROOT / "data" / "clean" / "_model_cache"
MODEL = "gemini-3.1-flash-lite"

FURNITURE = {"page_header", "page_footer", "page_number"}
BULLET = re.compile(r"^\s*(?:[•●▪◦‣∙·*\-–]\s*)+")
SENTENCE_END = re.compile(r"[.!?][\"'”’)\]]*$")
WORD = re.compile(r"[A-Za-z][A-Za-z'’]*")
HEAD_MARK = "\x00H"  # paragraphs() marks bold subheadings with this prefix
ITALIC_SEAM = re.compile(r"\*(\s+)\*")  # "*India,* *modernity*" -> "*India, modernity*"


def load_vocab():
    words = set()
    for f in ("/usr/share/dict/american-english", "/usr/share/dict/british-english"):
        try:
            words |= {w.strip().lower() for w in open(f, encoding="utf8", errors="ignore")}
        except FileNotFoundError:
            pass
    return words


VOCAB = load_vocab()


def span_text(spans):
    """Spans to inline Markdown: italic runs become *...*, with surrounding spaces kept outside the
    markers and neighbouring italic runs (split only by a space) merged."""
    runs = []
    for sp in spans:
        ital = bool(sp.get("italic"))
        if runs and runs[-1][0] == ital:
            runs[-1][1] += sp["text"]
        else:
            runs.append([ital, sp["text"]])
    # an upright run that is only whitespace between two italic runs belongs to the italic run
    merged = []
    for ital, t in runs:
        if merged and not ital and not t.strip() and merged[-1][0]:
            merged[-1][1] += t
        elif merged and ital and merged[-1][0]:
            merged[-1][1] += t
        else:
            merged.append([ital, t])
    out = []
    for ital, t in merged:
        if ital and t.strip():
            lead, core, trail = re.match(r"(\s*)(.*?)(\s*)$", t, re.S).groups()
            out.append(f"{lead}*{core}*{trail}")
        else:
            out.append(t)
    return "".join(out)


def line_box(line):
    pv = line["provenance"]
    return pv.get("bbox_pdf") or pv.get("bbox_image")


def join_lines(a, b, corpus_words):
    """Join line b onto a, repairing hyphenation across the break."""
    a = a.rstrip()
    b = b.lstrip()
    m = re.search(r"([A-Za-z]+)-$", a)
    if m and b[:1].islower() and not a.endswith("--"):
        head = m.group(1)
        tail = WORD.match(b).group(0) if WORD.match(b) else ""
        joined = (head + tail).lower()
        keep_hyphen = (f"{head}-{tail}".lower() in corpus_words) or (
            joined not in VOCAB and joined not in corpus_words and head.lower() in VOCAB and tail.lower() in VOCAB
        )
        return a + b if keep_hyphen else a[:-1] + b
    return a + " " + b


def paragraphs(region, corpus_words):
    """Split a text region into paragraphs from line geometry."""
    lines = region["text_block"]["lines"]
    texts = [span_text(l["spans"]).strip() for l in lines]
    boxes = [line_box(l) for l in lines]
    if len(lines) < 2:
        return [t for t in texts if t]
    if not all(boxes) or len({(b["y0"], b["y1"]) for b in boxes}) < len(boxes) * 0.7:
        # Model-read region: no per-line geometry. If most lines end mid-sentence they are visual
        # lines of a column (join them, using character count as a stand-in for width); otherwise
        # each line is already a paragraph.
        ends = sum(1 for t in texts if SENTENCE_END.search(t))
        if ends >= 0.5 * len(texts):
            return [t for t in texts if t]
        gaps, med = [0] * (len(texts) - 1), 0
        widths = [len(t) for t in texts]
    else:
        gaps = [boxes[i + 1]["y0"] - boxes[i]["y0"] for i in range(len(boxes) - 1)]
        pos = [g for g in gaps if g > 0]
        med = statistics.median(pos) if pos else 0
        widths = [b["x1"] - b["x0"] for b in boxes]
    full = statistics.quantiles(widths, n=10)[-1] if len(widths) >= 4 else max(widths)
    bold = [
        all(sp.get("bold") for sp in l["spans"] if sp["text"].strip()) and any(sp["text"].strip() for sp in l["spans"])
        for l in lines
    ]
    subhead = [bold[i] and not all(bold) and len(texts[i].split()) <= 12 for i in range(len(texts))]
    paras, cur = [], (HEAD_MARK + texts[0]) if subhead[0] else texts[0]
    for i in range(1, len(texts)):
        if subhead[i] or subhead[i - 1]:  # a bold subheading stands on its own line
            paras.append(cur)
            cur = (HEAD_MARK + texts[i]) if subhead[i] else texts[i]
            continue
        g = gaps[i - 1]
        prev, nxt = texts[i - 1], texts[i]
        short_end = widths[i - 1] < 0.8 * full and SENTENCE_END.search(prev)
        starts_new = nxt[:1].isupper() or nxt[:1] in "“\"‘'(0123456789*"
        if (med and g > 1.3 * med) or (short_end and starts_new) or g < 0:
            paras.append(cur)
            cur = nxt
        else:
            cur = join_lines(cur, nxt, corpus_words)
    paras.append(cur)
    return [ITALIC_SEAM.sub(r"\1", p) for p in paras if p.strip()]


OVERRIDES = (
    json.loads((ROOT / "data" / "clean" / "overrides.json").read_text())
    if (ROOT / "data" / "clean" / "overrides.json").exists()
    else {}
)
FIGURES = {}


def figures_for(wid):
    """Figure decisions from figures_academia.py, by region id."""
    global FIGURES
    if not FIGURES:
        f = ROOT / "data" / "clean" / "figures.json"
        for fig in json.loads(f.read_text()) if f.exists() else []:
            FIGURES.setdefault(str(fig["work_id"]), {})[fig["region"]] = fig
    return FIGURES.get(str(wid), {})


def voted_tables(wid):
    """Tables re-read by several models and voted cell by cell (pipeline/table_vote.py), by page."""
    out = {}
    for f in (ROOT / "data" / "clean" / "tables").glob(f"{wid}_p*.json"):
        v = json.loads(f.read_text())
        for row in v["rows"]:
            out.setdefault(row["page"], []).append(row)
    return out


def voted_html(rows, header):
    head = "".join(f"<th>{html.escape(h)}</th>" for h in header) if header else ""
    body = "".join(
        '<tr><th scope="row">'
        + html.escape(r["label"])
        + "</th>"
        + "".join(f"<td>{html.escape(v or '')}</td>" for v in r["values"])
        + "</tr>"
        for r in rows
    )
    return f"<table>{'<thead><tr>' + head + '</tr></thead>' if head else ''}<tbody>{body}</tbody></table>"


def cells_html(table):
    """HTML for a table that Indica stored only as cells."""
    grid = {}
    for c in table.get("cells", []):
        grid[(c["row"], c["col"])] = c
    rows = []
    for r in range(table.get("n_rows") or 0):
        tds = []
        for col in range(table.get("n_cols") or 0):
            c = grid.get((r, col))
            if not c:
                continue
            tag = "th" if c.get("is_header") else "td"
            span = "".join(f' {k}="{c[f"{k}_span"]}"' for k in ("row", "col") if (c.get(f"{k}_span") or 1) > 1)
            tds.append(
                f"<{tag}{span.replace('row=', 'rowspan=').replace('col=', 'colspan=')}>{html.escape(c.get('text') or '')}</{tag}>"
            )
        rows.append("<tr>" + "".join(tds) + "</tr>")
    return "<table>" + "".join(rows) + "</table>"


def norm_caption(t):
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())[:120]


def norm_furniture(t):
    return re.sub(r"[\d\s|·•.,:–-]+", " ", t).strip().lower()


def build_blocks(dom, wid=None):
    """Ordered content blocks with stable ids; furniture and running heads removed."""
    pages = sorted(dom["pages"], key=lambda p: p["index"])
    corpus_words = Counter()
    for p in pages:
        for r in p["regions"]:
            for l in (r.get("text_block") or {}).get("lines", []):
                for w in re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)*", "".join(s["text"] for s in l["spans"])):
                    corpus_words[w.lower()] += 1
    corpus = set(corpus_words)

    # running heads that Indica labelled as ordinary text: short and repeated on 3+ pages
    seen = Counter()
    for p in pages:
        for t in {
            norm_furniture(" ".join(span_text(l["spans"]) for l in r["text_block"]["lines"]))
            for r in p["regions"]
            if r.get("text_block")
            and r["region_type"] in ("text", "section_header", "title")
            and len(" ".join(span_text(l["spans"]) for l in r["text_block"]["lines"])) < 90
        }:
            if t:
                seen[t] += 1
    repeated = {t for t, c in seen.items() if c >= 3 and len(pages) >= 3}

    voted = voted_tables(wid) if wid else {}
    figs = figures_for(wid) if wid else {}
    skip_caption = False
    attached = {}  # page index -> captions now printed inside a published figure
    for fig in figs.values():
        if fig["status"] == "publish" and fig.get("caption"):
            attached.setdefault(fig["page"] - 1, set()).add(norm_caption(fig["caption"]))
    vectors = defaultdict(list)  # page index -> published vector charts (their text regions are labels)
    for fig in figs.values():
        if fig.get("vector_rect") and fig["status"] == "publish":
            vectors[fig["page"] - 1].append(fig)
    blocks, dropped = [], []

    def vector_block(fig, base):
        return {
            **base,
            "kind": "figure",
            "region": fig["region"],
            "src": fig["file"],
            "alt": fig["alt"],
            "caption": fig.get("caption"),
            "figure_kind": fig["kind"],
            "text": "",
            "image_text": "",
        }

    for p in pages:
        pending = sorted(vectors.get(p["index"], []), key=lambda f: f["vector_rect"][1])
        for r in sorted(p["regions"], key=lambda r: r["reading_order"]):
            kind = r["region_type"]
            b_ = r["bbox"]
            fr = (
                b_["x0"] / b_["page_width"],
                b_["y0"] / b_["page_height"],
                b_["x1"] / b_["page_width"],
                b_["y1"] / b_["page_height"],
            )
            inside = next((f for f in vectors.get(p["index"], []) if overlap_share(fr, f["vector_rect"]) >= 0.6), None)
            while pending and pending[0]["vector_rect"][1] <= fr[1] + 0.005:
                fig = pending.pop(0)
                blocks.append(vector_block(fig, {"page": p["index"] + 1, "region": fig["region"], "kind": "figure"}))
            if inside and kind not in ("footnote", "section_header"):
                raw_ = " ".join(span_text(l["spans"]) for l in (r.get("text_block") or {}).get("lines", []))
                dropped.append(
                    {"page": p["index"] + 1, "region": r["id"], "kind": kind, "text": raw_, "why": "text_inside_vector_chart"}
                )
                if inside in pending:
                    pending.remove(inside)
                    blocks.append(vector_block(inside, {"page": p["index"] + 1, "region": inside["region"], "kind": "figure"}))
                continue
            text_lines = (r.get("text_block") or {}).get("lines", [])
            raw = " ".join(span_text(l["spans"]) for l in text_lines).strip()
            base = {"page": p["index"] + 1, "region": r["id"], "kind": kind}
            if kind in FURNITURE or (raw and norm_furniture(raw) in repeated):
                dropped.append({**base, "text": raw, "why": kind if kind in FURNITURE else "running_head"})
                continue
            fig = figs.get(r["id"])
            if fig and (kind in ("figure", "chart") or kind == "table"):
                if fig["status"] == "publish":
                    blocks.append(
                        {
                            **base,
                            "kind": "figure",
                            "src": fig["file"],
                            "alt": fig["alt"],
                            "caption": fig.get("caption"),
                            "figure_kind": fig["kind"],
                            "text": "",
                            "image_text": raw,
                        }
                    )  # labels inside the chart: kept, as pixels
                else:
                    dropped.append(
                        {
                            **base,
                            "text": " ".join(filter(None, [fig.get("caption"), raw])),
                            "why": f"figure_{fig['status']}:{fig['kind']}",
                        }
                    )
                    skip_caption = True
                continue
            if kind == "caption" and skip_caption:
                dropped.append({**base, "text": raw, "why": "caption_of_unpublished_figure"})
                skip_caption = False
                continue
            if kind == "caption" and norm_caption(raw) in attached.get(p["index"], set()):
                attached[p["index"]].discard(norm_caption(raw))
                dropped.append({**base, "text": raw, "why": "caption_inside_figure"})
                continue  # printed inside the published figure instead (whether it sat above or below)
            skip_caption = False
            if kind == "table" and (p["index"] + 1) in voted:
                rows = voted.pop(p["index"] + 1)
                header = re.findall(r"\bC[I1l\d]+\b", raw[:120])
                header = [f"C{i + 1}" for i in range(len(header))] if header else None
                blocks.append(
                    {
                        **base,
                        "html": voted_html(rows, header),
                        "caption": None,
                        "notes": None,
                        "source": "voted",
                        "votes": [r["how"] for r in rows],
                    }
                )
            elif kind == "table" and r.get("table"):
                t = r["table"]
                blocks.append(
                    {**base, "html": t.get("html") or cells_html(t), "caption": t.get("caption"), "notes": t.get("notes")}
                )
            elif kind in ("figure", "chart"):
                blocks.append({**base, "image_ref": r.get("image_ref"), "text": raw if raw.lower() != "image" else ""})
            elif kind == "list":
                items = [BULLET.sub("", span_text(l["spans"])).strip() for l in text_lines]
                blocks.append({**base, "items": [i for i in items if i]})
            elif kind == "text":
                k = 0
                for run, fig in split_at_charts(r, vectors.get(p["index"], [])):
                    if fig is not None:  # lines inside a vector chart: its labels
                        dropped.append(
                            {
                                **base,
                                "region": f"{r['id']}#chart",
                                "text": " ".join(span_text(l["spans"]) for l in run),
                                "why": "text_inside_vector_chart",
                            }
                        )
                        if fig in pending:
                            pending.remove(fig)
                            blocks.append(vector_block(fig, {"page": p["index"] + 1, "region": fig["region"], "kind": "figure"}))
                        continue
                    for para in paragraphs({**r, "text_block": {"lines": run}}, corpus):
                        if para.startswith(HEAD_MARK):
                            blocks.append(
                                {
                                    **base,
                                    "kind": "section_header",
                                    "region": f"{r['id']}#{k}",
                                    "text": para[len(HEAD_MARK) :].strip("* "),
                                }
                            )
                        else:
                            blocks.append({**base, "region": f"{r['id']}#{k}", "text": para})
                        k += 1
            elif raw:
                blocks.append({**base, "text": raw})
        for fig in pending:  # charts below the last text region on the page
            blocks.append(vector_block(fig, {"page": p["index"] + 1, "region": fig["region"], "kind": "figure"}))
    for i, b in enumerate(blocks):
        b["id"] = i
    return blocks, dropped


HEADING = re.compile(r"^(?:\d+(?:\.\d+)*\.?|[IVX]+\.)\s+[A-Z][^.]{2,90}$")
BARE_HEADINGS = {
    "introduction",
    "conclusion",
    "conclusions",
    "references",
    "bibliography",
    "acknowledgements",
    "acknowledgments",
    "notes",
    "abstract",
    "appendix",
    "concluding remarks",
    "discussion",
}


def tidy_structure(body, title, authors):
    """Structure fixes made by rule, never by editing words:
    a lone author name near the start is byline, not text; a block repeating the title after the
    opening is a running head; numbered short lines and bare 'Conclusion' become section heads."""
    squash = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").lower())
    names = {squash(a) for a in authors} | {squash(a.split()[-1]) for a in authors if a.split()}
    t_sq = squash(title)
    out, drops = [], []
    head_counts = Counter(squash(b.get("text")) for b in body if b["kind"] == "section_header")
    for i, b in enumerate(body):
        if b["kind"] == "section_header":
            sq_h = squash(b.get("text"))
            if sq_h in names or re.sub(r"\d+$", "", sq_h) in names or head_counts[sq_h] >= 3:
                drops.append(b)  # running heads: the author's name or a repeated line at the top of pages
                continue
            if not re.match(r"[\w“\"'(]", (b.get("text") or "").strip()) or not re.search(r"[A-Za-z]{2}", b.get("text") or ""):
                b = {**b, "kind": "text"}  # "% of GDP" and other chart labels are not headings
        text = (b.get("text") or "").strip().strip("*").strip()
        sq = squash(text)
        if (
            b["kind"] == "text"
            and i < 8
            and sq
            and (sq in names or all(squash(p) in names | {""} for p in re.split(r",| and |&", text)))
        ):
            drops.append(b)
            continue
        if (
            b["kind"] in ("text", "section_header", "title")
            and i > 2
            and sq
            and t_sq
            and (sq == t_sq or (len(sq) > 25 and t_sq.startswith(sq)))
        ):
            drops.append(b)
            continue
        if b["kind"] == "text" and len(text.split()) <= 12 and (HEADING.match(text) or text.lower().rstrip(":") in BARE_HEADINGS):
            b = {**b, "kind": "section_header", "text": text}
        out.append(b)
    return out, drops


def split_at_charts(region, charts):
    """Split a text region's lines into runs: ordinary lines, and lines inside a vector chart."""
    lines = region["text_block"]["lines"]
    if not charts:
        return [(lines, None)]
    runs = []
    for l in lines:
        b = l["provenance"].get("bbox_pdf") or l["provenance"].get("bbox_image")
        fig = None
        if b:
            fr = (b["x0"] / b["page_width"], b["y0"] / b["page_height"], b["x1"] / b["page_width"], b["y1"] / b["page_height"])
            fig = next((f for f in charts if overlap_share(fr, f["vector_rect"]) >= 0.6), None)
        if runs and runs[-1][1] is fig:
            runs[-1][0].append(l)
        else:
            runs.append(([l], fig))
    return runs


def overlap_share(a, b):
    """Share of rectangle a (x0, y0, x1, y1) that lies inside rectangle b."""
    w = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    area = max(1e-9, (a[2] - a[0]) * (a[3] - a[1]))
    return w * h / area


SCHEMA = {
    "type": "object",
    "properties": {
        "title_printed": {"type": "string", "description": "The title exactly as printed in the document."},
        "title_display": {
            "type": "string",
            "description": "Same title in sentence case: only letter case may change. Keep proper nouns, acronyms and the first word capitalised.",
        },
        "title_block_ids": {"type": "array", "items": {"type": "integer"}},
        "standfirst_block_ids": {
            "type": "array",
            "items": {"type": "integer"},
            "description": "A strapline/summary printed under the title, if any.",
        },
        "byline_block_ids": {"type": "array", "items": {"type": "integer"}},
        "date_block_ids": {"type": "array", "items": {"type": "integer"}},
        "authors": {
            "type": "array",
            "items": {"type": "string"},
            "description": "All authors, in the order printed. Normal capitalisation.",
        },
        "date": {
            "type": ["string", "null"],
            "description": "Publication date as printed in the document: YYYY-MM-DD, YYYY-MM or YYYY. Null if not printed.",
        },
        "venue": {
            "type": ["string", "null"],
            "description": "Newspaper, journal or series, as printed in the document. Null if not printed.",
        },
        "clutter_block_ids": {
            "type": "array",
            "items": {"type": "integer"},
            "description": "Blocks that are not part of the work: website navigation, ads, share buttons, newspaper section labels, 'also read' links, subscription prompts, journal boilerplate such as copyright lines and 'received/accepted' dates. Never a paragraph of the author's argument, a heading, a footnote, a caption or the references.",
        },
        "kind": {
            "type": "string",
            "enum": ["column", "journal_article", "working_paper", "book_review", "book_chapter", "note", "other"],
        },
    },
    "required": [
        "title_printed",
        "title_display",
        "title_block_ids",
        "standfirst_block_ids",
        "byline_block_ids",
        "date_block_ids",
        "authors",
        "date",
        "venue",
        "clutter_block_ids",
        "kind",
    ],
}

PROMPT = """You are cataloguing one publication by the economist Sashi Sivramkrishna for an archive.
Below is the document as numbered blocks, in reading order: [id] (block type, page) text.
Long documents show only the first and last blocks.

Academia.edu listed it as: title "{title}", venue "{venue}", year {year}.

Identify the title, standfirst, byline, date and venue as printed, the authors, the kind of
work, and any clutter blocks. Only refer to blocks by id; do not rewrite their text.

{blocks}"""


WEB_CLUTTER = re.compile(
    r"https?://|www\.|\(/[a-z0-9\-/]+\)|^\s*\d+\s*/\s*\d+\s*$|read more|also read|subscribe|sign in|"
    r"advertisement|representative image|share (this|on)|follow us|download (the )?app|₹|\bbuy\b|"
    r"^\s*\d{1,2}/\d{1,2}/\d{2,4}\b|all rights reserved|copyright|©|disclaimer|views are personal",
    re.I,
)


def looks_like_clutter(block):
    """Accept a model's clutter call only for short blocks or ones that look like page furniture.

    Long prose is never removed on the model's word alone."""
    t = block_text(block)
    n = len(words(t))
    return n <= 25 or bool(WEB_CLUTTER.search(t)) or block["kind"] in ("figure", "chart") and n <= 60


def after_references(blocks):
    """Blocks under a References / Bibliography / Further readings heading: never clutter."""
    out, inside = set(), False
    for b in blocks:
        if b["kind"] in ("section_header", "title"):
            inside = bool(re.match(r"\s*(references|bibliography|further read|works cited|notes)\b", block_text(b), re.I))
            if inside:
                out.add(b["id"])
                continue
        if inside:
            out.add(b["id"])
    return out


def describe(blocks, head=45, tail=12):
    def one(b):
        t = b.get("text") or " | ".join(b.get("items", [])) or ("[table]" if b.get("html") else "[figure]")
        return f"[{b['id']}] ({b['kind']}, p{b['page']}) {t[:260]}"

    if len(blocks) <= head + tail:
        return "\n".join(one(b) for b in blocks)
    return "\n".join(
        [one(b) for b in blocks[:head]]
        + [f"... {len(blocks) - head - tail} blocks omitted ..."]
        + [one(b) for b in blocks[-tail:]]
    )


def fix_author(name, text):
    """Keep an author name only in a spelling the document itself prints.

    The surname (last token) is matched against similar words in the document, including running
    heads; the most frequent printed spelling wins, so one misread byline ("JYOTISH" beside the
    superscript) loses to the eight running heads that print "Jyotishi". Names with no match in the
    document come back prefixed with "?"."""
    import difflib

    parts = name.split()
    if not parts:
        return name
    counts = Counter(re.findall(r"[A-Za-z][A-Za-z'’-]+", text))
    by_lower = Counter()
    for t, c in counts.items():
        by_lower[t.lower()] += c
    last = parts[-1].lower()
    near = [w for w in by_lower if w == last or difflib.SequenceMatcher(None, w, last).ratio() >= 0.85]
    if not near:
        return "?" + name
    best = max(near, key=lambda w: (by_lower[w], len(w)))
    printed = max((t for t in counts if t.lower() == best), key=lambda t: (not t.isupper(), counts[t]))
    surname = printed.title() if printed.isupper() else printed
    return " ".join(parts[:-1] + [surname])


def case_only_change(a, b):
    """True when two titles have the same letters and digits in the same order.

    Line breaks, ligatures (ﬁ), broken spaces ("Deﬁ cit") and punctuation added at a printed line
    break may differ; no word can."""
    import unicodedata

    squash = lambda s: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", s).lower())
    return squash(a) == squash(b)


def words(text):
    return [w.lower() for w in re.findall(r"[A-Za-z0-9]+", text)]


def block_text(b):
    if b.get("src"):
        return b.get("caption") or ""
    if b.get("items"):
        return " ".join(b["items"])
    if b.get("html"):
        return " ".join([b.get("caption") or "", html.unescape(re.sub(r"<[^>]+>", " ", b["html"]))] + list(b.get("notes") or []))
    return b.get("text") or ""


def render_md(meta, blocks):
    out = []
    notes = []
    for b in blocks:
        if b["kind"] == "footnote":
            notes.append(b["text"])
        elif b["kind"] == "section_header":
            out.append(f"## {b['text']}")
        elif b.get("items"):
            out.append("\n".join(f"- {i}" for i in b["items"]))
        elif b.get("html"):
            cap = f"*{b['caption']}*\n\n" if b.get("caption") else ""
            notes_md = "".join(f"\n\n{n}" for n in (b.get("notes") or []) if n.strip())
            out.append(cap + b["html"] + notes_md)
        elif b.get("src"):
            cap = f"<figcaption>{html.escape(b['caption'])}</figcaption>" if b.get("caption") else ""
            out.append(f'<figure><img src="{b["src"]}" alt="{html.escape(b["alt"] or "")}">{cap}</figure>')
        elif b["kind"] in ("figure", "chart") or "text" not in b:
            continue  # figure with no publishable image
        elif b["kind"] == "caption":
            out.append(f"*{b['text']}*")
        elif b["kind"] == "title":
            out.append(f"## {b['text']}")
        else:
            out.append(b["text"])
    if notes:
        out.append("## Notes\n\n" + "\n\n".join(notes))
    fm = json.dumps(
        {k: meta[k] for k in ("title", "title_printed", "authors", "date", "venue", "kind", "standfirst", "source_url")},
        ensure_ascii=False,
        indent=1,
    )
    return f"---\n{fm}\n---\n\n" + "\n\n".join(out) + "\n"


def clean(wid, provider, catalog):
    dom = json.loads((SRC / wid / f"{wid}.json").read_text())
    blocks, dropped = build_blocks(dom, wid)
    cat = catalog.get(wid, {})
    prompt = PROMPT.format(title=cat.get("title"), venue=cat.get("venue"), year=cat.get("year"), blocks=describe(blocks))
    key = hashlib.sha256((MODEL + json.dumps(SCHEMA, sort_keys=True) + prompt).encode()).hexdigest()[:24]
    cached = CACHE / f"{key}.json"
    if cached.exists():
        ans, cost = json.loads(cached.read_text()), 0.0
    else:
        resp = provider.complete(VisionRequest(prompt=prompt, json_schema=SCHEMA, max_tokens=2048, temperature=0.0))
        ans, cost = resp.parsed or {}, resp.usage.cost_usd
        if resp.parsed:
            CACHE.mkdir(parents=True, exist_ok=True)
            cached.write_text(json.dumps(ans))
    ids = {b["id"] for b in blocks}
    flags = []
    pick = lambda key: [i for i in ans.get(key, []) if i in ids]
    for key in ("title_block_ids", "standfirst_block_ids", "byline_block_ids", "date_block_ids", "clutter_block_ids"):
        if len(pick(key)) != len(ans.get(key, [])):
            flags.append(f"model referred to unknown blocks in {key}")

    title_printed = (ans.get("title_printed") or cat.get("title") or "").strip()
    title = (ans.get("title_display") or "").strip()
    if not title or not case_only_change(title, title_printed):
        flags.append("display title rejected: it changed more than letter case")
        title = title_printed

    body_ids = (
        set(ids)
        - set(pick("title_block_ids"))
        - set(pick("standfirst_block_ids"))
        - set(pick("byline_block_ids"))
        - set(pick("date_block_ids"))
    )
    clutter = set(pick("clutter_block_ids")) & body_ids
    proposals = {"protected": [], "over_cap": [], "refused": []}
    protected = {b["id"] for b in blocks if b["kind"] == "footnote" or b.get("src")} | after_references(blocks)
    if clutter & protected:
        flags.append("model marked footnotes or references as clutter; kept them")
        proposals["protected"] = [
            {"id": b["id"], "kind": b["kind"], "text": block_text(b)[:200]} for b in blocks if b["id"] in clutter & protected
        ]
        clutter -= protected
    refused = {b["id"] for b in blocks if b["id"] in clutter and not looks_like_clutter(b)}
    if refused:
        proposals["refused"] = [
            {"id": b["id"], "kind": b["kind"], "text": block_text(b)[:200]} for b in blocks if b["id"] in refused
        ]
        clutter -= refused
    body_words = sum(len(words(block_text(b))) for b in blocks if b["id"] in body_ids)
    clutter_words = sum(len(words(block_text(b))) for b in blocks if b["id"] in clutter)
    if body_words and clutter_words > 0.3 * body_words:
        flags.append(f"clutter removal rejected: it would drop {clutter_words} of {body_words} words")
        proposals["over_cap"] = [
            {"id": b["id"], "kind": b["kind"], "text": block_text(b)[:200]} for b in blocks if b["id"] in clutter
        ]
        clutter = set()
    body = [b for b in blocks if b["id"] in body_ids - clutter]
    body, tidy_drops = tidy_structure(body, title_printed, ans.get("authors") or [])
    clutter |= {b["id"] for b in tidy_drops}
    ov = OVERRIDES.get(wid, {})
    if ov.get("keep_from") or ov.get("keep_until"):
        start = next((i for i, b in enumerate(body) if block_text(b).startswith(ov.get("keep_from", ""))), None)
        end = next((i for i, b in enumerate(body) if ov.get("keep_until") and block_text(b).startswith(ov["keep_until"])), None)
        if start is None or (ov.get("keep_until") and end is None):
            flags.append("override markers not found; whole document kept")
        else:
            end = len(body) - 1 if end is None else end
            outside = body[:start] + body[end + 1 :]
            body = body[start : end + 1]
            outside_ids = {b["id"] for b in outside}
            clutter |= outside_ids  # recorded below as dropped
            flags.append(f"override applied: kept blocks {start}-{end}; {ov.get('note', '')}")

    # Audit, region by region: every source region is published, used as metadata, folded into a
    # figure, or dropped with a reason; none is published twice; and a published text region keeps
    # every source word (hyphen repairs aside).
    src_text = " ".join(
        " ".join(span_text(l["spans"]) for l in (r.get("text_block") or {}).get("lines", []))
        for p in dom["pages"]
        for r in p["regions"]
    )
    base_id = lambda region: region.split("#")[0]
    source = {r["id"]: r for p in dom["pages"] for r in p["regions"] if r.get("text_block") or r.get("table")}
    published = Counter(base_id(b["region"]) for b in body)
    split = {base_id(b["region"]) for b in body if "#" in b["region"]}
    accounted = set(published) | {base_id(b["region"]) for b in blocks if b not in body} | {d["region"] for d in dropped}
    unaccounted = [
        rid
        for rid, r in source.items()
        if rid not in accounted
        and " ".join(s["text"] for l in (r.get("text_block") or {}).get("lines", []) for s in l["spans"]).strip()
    ]
    twice = [rid for rid, c in published.items() if c > 1 and rid not in split]
    word_problems = []
    for rid in published:
        r = source.get(rid)
        if not r or r["region_type"] not in ("text", "section_header", "list", "footnote", "caption"):
            continue
        src_w = Counter(words(" ".join(span_text(l["spans"]) for l in r["text_block"]["lines"])))
        out_w = Counter(
            words(
                " ".join(
                    [block_text(b) for b in blocks if base_id(b["region"]) == rid]
                    + [d["text"] for d in dropped if base_id(d["region"]) == rid]
                )
            )
        )
        gone, new = src_w - out_w, out_w - src_w
        new = [w for w in new if not any(w.startswith(m) or w.endswith(m) for m in gone if len(m) > 1)]
        lost = [
            w
            for w in gone
            if not any(w.startswith(m) or w.endswith(m) or m.startswith(w) or m.endswith(w) for m in new + list(out_w))
        ]
        if new or lost:
            word_problems.append(rid)
    if unaccounted or twice or word_problems:
        flags.append(
            f"audit: {len(unaccounted)} regions unaccounted {unaccounted[:5]}, {len(twice)} published twice {twice[:5]}, "
            f"{len(word_problems)} with changed words {word_problems[:5]}"
        )

    authors = [fix_author(a, src_text) for a in (ans.get("authors") or ["Sashi Sivramkrishna"])]
    for a in authors:
        if a.startswith("?"):
            flags.append(f"author not found in the document: {a[1:]}")
    authors = [a.lstrip("?") for a in authors]

    meta = {
        "work_id": int(wid),
        "title": title,
        "title_printed": title_printed,
        "authors": authors,
        "date": ans.get("date"),
        "venue": ans.get("venue") or cat.get("venue"),
        "kind": ans.get("kind"),
        "standfirst": " ".join(block_text(b) for b in blocks if b["id"] in set(pick("standfirst_block_ids"))) or None,
        "source_url": cat.get("url"),
        "academia": cat,
        "flags": flags + [f"indica review: {x.get('reason') or x}" for x in dom.get("review_items", [])],
        "dropped": dropped
        + [
            {"page": b["page"], "region": b["region"], "kind": b["kind"], "text": block_text(b)[:300], "why": "clutter"}
            for b in blocks
            if b["id"] in clutter
        ],
        "rejected_clutter": proposals,
        "cost_usd": cost,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{wid}.json").write_text(json.dumps({"meta": meta, "blocks": body}, ensure_ascii=False, indent=1))
    (OUT / f"{wid}.md").write_text(render_md(meta, body))
    return wid, meta


def main(only):
    catalog = {str(w["work_id"]): w for w in json.loads(CATALOG.read_text())}
    wids = sorted(p.name for p in SRC.iterdir() if p.is_dir() and (p / f"{p.name}.json").exists())
    if only:
        wids = [w for w in wids if w in only]
    provider = ProviderRegistry().get(MODEL)

    def safe(wid):
        try:
            return clean(wid, provider, catalog)
        except Exception as e:  # keep going; report at the end
            return wid, {"error": f"{type(e).__name__}: {e}"}

    with ThreadPoolExecutor(6) as ex:
        results = list(ex.map(safe, wids))
    errors = [(w, m["error"]) for w, m in results if "error" in m]
    flagged = [(w, m["flags"]) for w, m in results if "error" not in m and m["flags"]]
    cost = sum(m.get("cost_usd") or 0 for _, m in results if "error" not in m)
    for w, e in errors:
        print("ERROR", w, e)
    for w, f in flagged:
        print("FLAG ", w, "; ".join(f))
    print(f"cleaned {len(results) - len(errors)}, flagged {len(flagged)}, errors {len(errors)}, model cost ${cost:.3f}")


if __name__ == "__main__":
    main(set(sys.argv[1:]))
