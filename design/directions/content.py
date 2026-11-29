"""Real content for the three design-direction prototypes, read from the cleaned data and the built site.

Prototype only: nothing here feeds the production build.
"""

import json
import re
from collections import Counter, defaultdict
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ESSAY_SLUG = "all-debt-is-not-the-same"


def _list(v):
    return v if isinstance(v, list) else []


def _clean(s):
    s = (s or "").strip().strip("*").strip()
    return "" if s == "None" else s


def _date_text(iso):
    if not iso:
        return ""
    months = "January February March April May June July August September October November December".split()
    y, m, d = (iso.split("-") + ["", ""])[:3]
    return f"{int(d)} {months[int(m) - 1]} {y}" if d else y


def _slug(title):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", title.lower())).strip("-")[:72].rstrip("-")


def load():
    works = json.loads((ROOT / "data/clean/works.json").read_text())
    lectures = json.loads((ROOT / "data/clean/lectures.json").read_text())
    films = json.loads((ROOT / "data/clean/films.json").read_text())

    dated = sorted((w for w in works if w.get("date")), key=lambda w: w["date"], reverse=True)
    columns = [w for w in dated if w["kind"] == "column"]
    research = [w for w in dated if w["kind"] in ("journal_article", "working_paper")]

    def card(w):
        return {
            "title": w["title"].strip(),
            "venue": w.get("venue") or "",
            "date": w["date"],
            "date_text": _date_text(w["date"]),
            "year": w["date"][:4],
            "standfirst": _clean(w.get("standfirst")) or _clean(w.get("summary")),
            "kind": w["kind"],
            "subjects": _list(w.get("subjects")),
            "words": w.get("words") or 0,
        }

    parts = defaultdict(lambda: {"n": 0, "seconds": 0, "title": ""})
    for lec in lectures:
        s = lec.get("series") or {}
        if lec.get("source") == "sashi" and s.get("part"):
            p = parts[s["part"]]
            p["n"] += 1
            p["seconds"] += int(lec.get("duration") or 0)
            p["title"] = s["part_title"]
    course = [{"part": k, **v} for k, v in sorted(parts.items())]

    subjects = Counter(s for w in works for s in _list(w.get("subjects")))

    essay_html = (ROOT / f"dist/writing/{ESSAY_SLUG}/index.html").read_text()
    prose = re.search(r'<div class="prose">(.*?)</div>', essay_html, re.S).group(1).strip()
    essay = next(w for w in works if w["title"].startswith("All debt is not the same"))

    return {
        "counts": {
            "writing": len([w for w in works if w["kind"] in ("column", "note", "book_review")]),
            "research": len(research) + len([w for w in works if w["kind"] == "book_review"]),
            "lectures": sum(p["n"] for p in course),
            "hours": round(sum(p["seconds"] for p in course) / 3600),
            "films": len(films),
            "subjects": len(subjects),
            "all": len(works),
        },
        "latest": [card(w) for w in columns[:3]],
        "recent": [card(w) for w in columns[3:11]],
        "archive": [card(w) for w in dated],
        "research": [card(w) for w in research[:5]],
        "course": course,
        "films": [
            {
                "key": f["key"],
                "title": f["title"],
                "kind": f["kind"],
                "year": f.get("year"),
                "minutes": round((f.get("duration") or 0) / 60),
                "synopsis": _clean(f.get("synopsis")),
            }
            for f in films
        ],
        "subjects": sorted(subjects.items()),
        "essay": {
            **card(essay),
            "standfirst": _clean(essay.get("standfirst")),
            "prose": prose,
            "minutes": max(1, round(int(essay.get("words") or 900) / 230)),
        },
    }


def e(s):
    return escape(str(s), quote=True)


def hm(seconds):
    return f"{seconds // 3600}:{(seconds % 3600) // 60:02d}"


# The three research themes, as curated in site/build.py chapters().
THEMES = [
    (
        "Iron, forests and empire",
        "Traditional iron smelting on the Deccan, the charcoal it burned, and the colonial forest laws that ended it.",
        {"Iron, steel and forests", "Environmental history", "Gold mining in Nilgiri-Wayanad"},
        "forge",
    ),
    (
        "Buchanan’s Mysore and the Great Divergence",
        "Living standards, farming and gold mining in southern India around 1800.",
        {"Francis Buchanan and Mysore", "The Great Divergence", "Agriculture and contract farming"},
        "cart",
    ),
    (
        "Money, the rupee and crises",
        "How the rupee became modern money, and country crises read through who saves and who spends.",
        {"The rupee and monetary history", "Country crises and sectoral balances", "Modern Money Theory"},
        "oil-mill",
    ),
]


def themes(d):
    research = [w for w in d["archive"] if w["kind"] in ("journal_article", "working_paper")]
    out, used = [], set()
    for title, lede, subs, plate in THEMES:
        picks = [w for w in research if set(w["subjects"]) & subs and w["title"] not in used][:3]
        used |= {w["title"] for w in picks}
        out.append({"title": title, "lede": lede, "plate": plate, "works": picks})
    return out


def duration(seconds):
    h, m = seconds // 3600, (seconds % 3600) // 60
    return f"{h} h {m:02d} min" if h else f"{m} min"
