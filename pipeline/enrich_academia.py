"""Add publication facts and subjects to every cleaned work: data/clean/works.json.

- Academia work pages (cached in data/academia/work_pages/) give citation_* meta tags and the
  abstract. A date printed in the document beats the work page, which beats the profile's year.
- Original article URLs found in print-to-PDF text layers are kept only when the URL slug
  matches the article's title (a column can cite someone else's article).
- Subjects come from a fixed list so the index stays consistent; Gemini picks 1-3 per work
  from the title, standfirst and opening text, plus free-form names of people and places.
"""

import hashlib
import html
import json
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from curl_cffi import requests

from indica.providers.base import VisionRequest
from indica.providers.registry import ProviderRegistry

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean" / "academia"
PAGES = ROOT / "data" / "academia" / "work_pages"
CACHE = ROOT / "data" / "clean" / "_model_cache"
OUT = ROOT / "data" / "clean" / "works.json"

SUBJECTS = [
    "Modern Money Theory",
    "Fiscal policy and deficits",
    "Central banks and monetary policy",
    "Banking and credit",
    "The rupee and monetary history",
    "Gold",
    "Digital money and crypto",
    "The dollar and the world economy",
    "Country crises and sectoral balances",
    "India's economy and budgets",
    "Iron, steel and forests",
    "Francis Buchanan and Mysore",
    "The Great Divergence",
    "Gold mining in Nilgiri-Wayanad",
    "Development and poverty",
    "Agriculture and contract farming",
    "Industry, firms and markets",
    "Environmental history",
    "Economic thought and economists",
]

SCHEMA = {
    "type": "object",
    "properties": {
        "subjects": {"type": "array", "items": {"type": "string", "enum": SUBJECTS}, "minItems": 1, "maxItems": 3},
        "names": {
            "type": "array",
            "items": {"type": "string"},
            "description": "People, places, institutions and events the piece is substantially about (not passing mentions). Up to 8.",
        },
        "summary": {
            "type": "string",
            "description": "Two plain sentences on what the piece argues, for a reader deciding whether to read it. No hype.",
        },
    },
    "required": ["subjects", "names", "summary"],
}
PROMPT = """This is a piece by the economist and historian Sashi Sivramkrishna.
Title: {title}
Venue: {venue} ({date})
Standfirst: {standfirst}

Opening text:
{text}

Choose 1-3 subjects from the list that the piece is mainly about, name the people, places and
institutions it is substantially about, and summarise its argument in two plain sentences."""


def fetch_pages(works):
    PAGES.mkdir(parents=True, exist_ok=True)
    s = requests.Session(impersonate="chrome")
    for w in works:
        dest = PAGES / f"{w['work_id']}.html"
        if dest.exists() or not w.get("url"):
            continue
        for attempt in range(1):
            try:
                r = s.get(w["url"], timeout=60)
                if r.status_code == 200 and "Just a moment" not in r.text[:3000]:
                    dest.write_text(r.text)
                    break
            except Exception:
                pass
            time.sleep(10 * (attempt + 1))
        time.sleep(2)


def page_meta(wid):
    f = PAGES / f"{wid}.html"
    if not f.exists():
        return {}
    t = f.read_text()
    tags = {}
    for name, content in re.findall(r'<meta name="(citation_[a-z_]+)" content="([^"]*)"', t):
        tags.setdefault(name, []).append(html.unescape(content))
    ld = re.search(
        r'<script type="application/ld\+json">(\{"@context":"https://schema.org","@type":"ScholarlyArticle".*?)</script>', t, re.S
    )
    abstract = None
    if ld:
        try:
            abstract = html.unescape(html.unescape(json.loads(ld.group(1)).get("abstract") or "")) or None
        except json.JSONDecodeError:
            pass
    return {"citation": {k: v if len(v) > 1 else v[0] for k, v in tags.items()}, "abstract": abstract}


def slug_words(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"[a-z]{4,}", s)}


def repair_url(url):
    """Undo print-to-PDF damage: soft hyphens for slashes' neighbours, page counters glued on."""
    url = url.replace("\u00ad", "-")
    url = re.sub(r"/?\d+/\d+[^/]*/?$", "", url)  # "...class1/10India", ".../1/10×The/" page counters
    if "newsclick.in" in url:
        url = re.sub(r"(?<=[a-z])\d$", "", url)  # newsclick slugs never end in a page digit
    return url.rstrip("/") + ("/" if "thewire.in" in url else "")


URL_CHECKS = ROOT / "data" / "academia" / "original_url_checks.json"


def verified_url(wid, title, candidates, session, checks):
    """Keep an original URL only if it resolves and the live page's title matches the work's."""
    url = candidates.get(str(wid))
    if not url:
        return None
    url = repair_url(url)
    if url not in checks:
        try:
            r = session.get(url, timeout=40, allow_redirects=True)
            page_title = (
                html.unescape(re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I).group(1)).strip()
                if r.status_code == 200 and re.search(r"<title", r.text, re.I)
                else None
            )
            checks[url] = {"status": r.status_code, "final_url": str(r.url), "page_title": page_title}
        except Exception as e:
            checks[url] = {"status": None, "error": str(e)[:200]}
        time.sleep(2)
    c = checks[url]
    if c.get("status") != 200 or not c.get("page_title"):
        return None
    t, p = slug_words(title), slug_words(c["page_title"])
    return c["final_url"] if t and len(t & p) >= max(2, int(0.6 * len(t))) else None


def best_date(doc_date, cit, year):
    for d in (doc_date, (cit or {}).get("citation_publication_date")):
        if d and re.match(r"\d{4}", str(d)):
            d = str(d).replace("/", "-")
            d = re.sub(r"-01-01$", "", d) if d == f"{d[:4]}-01-01" else d  # Academia stores bare years as Jan 1
            return d
    return str(year) if year else None


def classify(provider, meta, body_text):
    prompt = PROMPT.format(
        title=meta["title"],
        venue=meta.get("venue"),
        date=meta.get("date"),
        standfirst=meta.get("standfirst") or "",
        text=body_text[:6000],
    )
    key = hashlib.sha256(("subjects-v1" + prompt).encode()).hexdigest()[:24]
    f = CACHE / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text())
    r = provider.complete(VisionRequest(prompt=prompt, json_schema=SCHEMA, max_tokens=800, temperature=0))
    ans = r.parsed or {"subjects": [], "names": [], "summary": ""}
    ans["subjects"] = [x for x in ans.get("subjects", []) if x in SUBJECTS][:3]
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(ans))
    return ans


def main():
    catalog = json.loads((ROOT / "data" / "academia" / "catalog.json").read_text())
    fetch_pages(catalog)
    candidates = json.loads((ROOT / "data" / "academia" / "original_url_candidates.json").read_text())
    provider = ProviderRegistry().get("gemini-3.1-flash-lite")
    session = requests.Session(impersonate="chrome")
    checks = json.loads(URL_CHECKS.read_text()) if URL_CHECKS.exists() else {}
    urls = {}
    for d in (json.loads(f.read_text()) for f in sorted(CLEAN.glob("[0-9]*.json"))):
        urls[d["meta"]["work_id"]] = verified_url(d["meta"]["work_id"], d["meta"]["title"], candidates, session, checks)
    URL_CHECKS.write_text(json.dumps(checks, indent=1, ensure_ascii=False))
    docs = [json.loads(f.read_text()) for f in sorted(CLEAN.glob("[0-9]*.json"))]

    def one(d):
        m = d["meta"]
        pm = page_meta(m["work_id"])
        text = " ".join((b.get("text") or "") for b in d["blocks"] if b["kind"] in ("text", "section_header"))
        ans = classify(provider, m, text)
        cit = pm.get("citation", {})
        return {
            "work_id": m["work_id"],
            "title": m["title"],
            "title_printed": m["title_printed"],
            "authors": m["authors"],
            "date": best_date(m.get("date"), cit, m["academia"].get("year")),
            "venue": m.get("venue") or cit.get("citation_journal_title"),
            "kind": m.get("kind"),
            "standfirst": m.get("standfirst"),
            "abstract": pm.get("abstract"),
            "summary": ans["summary"],
            "subjects": ans["subjects"],
            "names": ans.get("names", [])[:8],
            "original_url": urls.get(m["work_id"]),
            "academia_url": m["academia"].get("url"),
            "words": len(text.split()),
            "flags": m["flags"],
        }

    with ThreadPoolExecutor(6) as ex:
        works = list(ex.map(one, docs))
    for w in works:
        if (w.get("venue") or "").strip().lower() in ("more", ""):
            w["venue"] = None
    # Academia sometimes holds two uploads of one piece: keep the fuller one, note the other.
    by_title = {}
    for w in sorted(works, key=lambda w: (-(w.get("words") or 0), w["venue"] is None)):
        key = re.sub(r"[^a-z0-9]", "", w["title"].lower())
        if key in by_title:
            by_title[key].setdefault("duplicates", []).append({"work_id": w["work_id"], "academia_url": w["academia_url"]})
        else:
            by_title[key] = w
    works = list(by_title.values())
    # Word files (pandoc Markdown): metadata from the Academia catalogue, subjects from the same classifier.
    cat_by_id = {str(w["work_id"]): w for w in catalog}
    for f in sorted((ROOT / "data" / "extract" / "academia_office").glob("*.md")):
        c = cat_by_id.get(f.stem, {})
        text = re.sub(r"[*_<>#\[\]]", "", f.read_text())
        title = (c.get("title") or f.stem).strip()
        meta = {
            "title": title,
            "venue": c.get("venue") if c.get("venue") not in ("more", "") else None,
            "date": c.get("year"),
            "standfirst": None,
        }
        ans = classify(provider, meta, text)
        pm = page_meta(f.stem)
        works.append(
            {
                "work_id": int(f.stem),
                "title": title[0].upper() + title[1:],
                "title_printed": title,
                "authors": ["Sashi Sivramkrishna"],
                "date": best_date(None, pm.get("citation"), c.get("year")),
                "venue": meta["venue"],
                "kind": "note",
                "standfirst": None,
                "abstract": pm.get("abstract"),
                "summary": ans["summary"],
                "subjects": ans["subjects"],
                "names": ans.get("names", [])[:8],
                "original_url": None,
                "academia_url": c.get("url"),
                "words": len(text.split()),
                "flags": [],
                "format": "docx",
                "source_file": str(f.relative_to(ROOT)),
            }
        )
    OUT.write_text(json.dumps(works, indent=1, ensure_ascii=False))
    from collections import Counter

    print(
        f"{len(works)} works; dated to the day: {sum(1 for w in works if w['date'] and len(w['date']) == 10)}, "
        f"to the month: {sum(1 for w in works if w['date'] and len(w['date']) == 7)}, year only: "
        f"{sum(1 for w in works if w['date'] and len(w['date']) == 4)}, undated: {sum(1 for w in works if not w['date'])}"
    )
    print("verified original URLs:", sum(1 for w in works if w["original_url"]), "of", len(candidates), "candidates")
    print("subjects:", Counter(s for w in works for s in w["subjects"]).most_common())


if __name__ == "__main__":
    main()
