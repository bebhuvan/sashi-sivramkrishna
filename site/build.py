"""Build the static site into dist/ from the cleaned data.

    .venv/bin/python site/build.py            # build
    .venv/bin/python site/build.py --serve    # build, then serve dist/ on http://127.0.0.1:8770

Inputs: data/clean/works.json (+ academia/<id>.json bodies), data/clean/lectures.json,
data/clean/figures/, site/static/ (fonts from pipeline/fonts.py). Every work becomes a reading page
at /writing/<slug>/ (columns and notes) or /research/<slug>/ (papers), with a plain-text twin
(index.md) for machines and a 1200x630 card for link previews (card.png).

Speed: the stylesheet is inlined into every page; fonts, plates and the portrait are fingerprinted
under /static/ (cached for a year, see _headers); plates ship as small 16-level alpha masks.
Machines: JSON-LD @graph on every page (Person, WebSite, Article/ScholarlyArticle, VideoObject,
Course, BreadcrumbList), citation_* tags, llms.txt, llms-full.txt, sitemap with lastmod, Atom feed.
"""

import datetime as dt
import functools
import base64
import hashlib
import html
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
STATIC = SITE / "static"
DIST = ROOT / "dist"
DATA = ROOT / "data" / "clean"
CACHE = ROOT / "data" / ".cache" / "site"
# Where the site is served. Set SITE_URL at build time (site/deploy.sh does); the default is a placeholder
# until a domain is chosen. SITE_NOINDEX=1 builds a preview that search engines and AI crawlers skip.
BASE_URL = os.environ.get("SITE_URL", "https://sashisivramkrishna.com").rstrip("/")
NOINDEX = os.environ.get("SITE_NOINDEX") == "1"
PERSON = {
    "name": "Sashi Sivramkrishna",
    "youtube": "https://www.youtube.com/@sashisivramkrishna",
    "academia": "https://independent.academia.edu/SashiSivramkrishna",
    "udemy": "https://www.udemy.com/course/macroeconomics-a-modern-money-theory-perspective/",
    "blog": "https://francisbuchanan.blogspot.com/",
}
PERSON_ID, SITE_ID = BASE_URL + "/#person", BASE_URL + "/#website"
LEAD = (
    "Economist and historian. He writes about how money works, where the rupee came from, and what the "
    "iron, forests and gold of southern India tell us about its economic past."
)
BIO = (
    "Sashi Sivramkrishna took his MA in economics at the University of Bombay and his PhD at Cornell. "
    "He chairs the Foundation to Aid Industrial Recovery in New Delhi and Bengaluru."
)
COURSE = "Macroeconomics: a Modern Money Theory perspective"

PLATES = {  # engravings only where the subject is Buchanan's world
    "Iron, steel and forests": ("furnace", "Iron furnaces and bellows, in section and plan. Plate XXI"),
    "Environmental history": ("forge", "Iron furnaces of Mysore in section and plan. Plate VI"),
    "Gold mining in Nilgiri-Wayanad": ("forge", "Iron furnaces of Mysore in section and plan. Plate VI"),
    "Francis Buchanan and Mysore": ("bull", "Seringapatam bull. Plate XV"),
    "The Great Divergence": ("cart", "Cart of Mysore. Plate V"),
    "Agriculture and contract farming": ("plough", "Ploughs and harrow. Plate XIX"),
}
PLATE_ALT = {
    "furnace": "Engraving of iron furnaces and bellows",
    "forge": "Engraving of Mysore iron furnaces",
    "bull": "Engraving of a humped Mysore bull",
    "cart": "Engraving of a Mysore bullock cart",
    "plough": "Engraving of ploughs and a harrow",
    "oil-mill": "Engraving of a Mysore oil mill",
}
PLATE_SIZES = {"sm": 400, "lg": 800}  # longest side in px: home frames (11rem) and reading-page plates (25rem), at 2x
FIGURE_MAX = 1600  # widest figure we ship; the reading column is ~700px

COLUMN_KINDS = {"column", "note", "other", "book_review"}
# Works kept off the site until their text can be trusted (bad data is held back, never published as a guess)
HELD = {
    "5471579": "From merchant to merchant-ruler (Business History, 2013): the paragraph after each page break lost "
    "the letters f h i l m n r w in extraction; re-extract before publishing (review 0001, finding 4)",
}
INK, INK2, INK3, INDIGO, RULE = (20, 21, 28), (70, 72, 85), (107, 109, 122), (44, 60, 150), (231, 231, 237)


def slugify(text, limit=72):
    # Curly quotes count as the straight ones they replaced at build, so addresses and anchors made
    # before curl() existed stay the same ("India’s" -> "india-s", as "India's" always did).
    text = re.sub(r"[‘’“”]", "'", text)
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:limit].rsplit("-", 1)[0] if len(s) > limit else s


# PDF text carries presentation-form ligatures (so "ﬁscal" never matches a search for "fiscal"), soft
# hyphens, and private-use code points from Symbol/Wingdings bullets and web icon fonts that no font can draw.
TIDY = str.maketrans(
    {
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
        "\ufb05": "st",
        "\ufb06": "st",
        "\u00ad": None,
        "\u200b": None,
        "\uf0b7": "•",
        "\uf0a7": "▪",
        "\uf0d8": "•",
        "\uf0fc": "✓",
    }
)


LIGATURE_GAP = re.compile(r"(\w*)([\ufb00-\ufb04]) ([a-z]\w*)")


@functools.lru_cache(maxsize=1)
def vocabulary():
    """Words the archive itself uses (plus the system word list where there is one), for deciding
    whether 'ﬁ nancial' is one word broken by the PDF's text layer or two words ('oﬀ their')."""
    words = set()
    for f in [*(DATA / "academia").glob("*.json"), DATA / "works.json"]:
        words.update(w.lower() for w in re.findall(r"[A-Za-z]+", f.read_text().translate(TIDY)))
    for d in (Path("/usr/share/dict/british-english"), Path("/usr/share/dict/american-english")):
        if d.exists():
            words.update(w.strip().lower() for w in d.read_text(errors="ignore").split())
    return words


def tidy(text):
    def join(m):
        whole = m.group(1) + m.group(2).translate(TIDY) + m.group(3)
        return whole if whole.lower() in vocabulary() else m.group(0)

    text = LIGATURE_GAP.sub(join, text or "")
    return smart_quotes(re.sub(r"[\ue000-\uf8ff]", "", text.translate(TIDY)))


def curl(text):
    """Straight quotes -> typographic ones: apostrophes inside words, opening quotes after a space or
    bracket, closing quotes everywhere else ("world's" -> "world’s", 'the 'excessive' debt' -> ‘…’)."""
    text = re.sub(r"(?<=[A-Za-z0-9])'(?=[A-Za-z])", "’", text)
    text = re.sub(r"'(?=\d\ds?\b)", "’", text)  # decades: "the late ’80s"
    text = re.sub(r"(^|(?<=[\s(\[—–]))'(?=\S)", "‘", text)
    text = re.sub(r"(^|(?<=[\s(\[—–]))\"(?=\S)", "“", text)
    return text.replace("'", "’").replace('"', "”")


@functools.lru_cache(maxsize=1)
def lost_letters():
    """Reviewed repairs for words whose PDF lost an f-ligature ("speciic" -> "specific"); see pipeline/lost_letters.py."""
    f = DATA / "lost_letters.json"
    return {k: v["to"] for k, v in json.loads(f.read_text()).items()} if f.exists() else {}


# "Th" lost the same way: "h e impact", or a sentence that starts "he gross revenue".
TH_SPLIT = {
    "e": "he",
    "ese": "hese",
    "ere": "here",
    "ey": "hey",
    "is": "his",
    "at": "hat",
    "us": "hus",
    "en": "hen",
    "eir": "heir",
    "ough": "hough",
    "erefore": "herefore",
    "ose": "hose",
    "em": "hem",
    "ird": "hird",
    "ree": "hree",
    "rough": "hrough",
    "ings": "hings",
    "ereby": "hereby",
    "ereafter": "hereafter",
}
TH_START = {"he", "hese", "here", "hey", "his", "hat", "hus", "hen", "heir", "hough", "herefore", "hose", "hanks", "hird"}
ABBREVIATION = re.compile(r"\b(?:e\.g|i\.e|cf|viz|etc|al|Mr|Mrs|Dr|p|pp|no|vol|Rs|St|ch)\.$", re.I)


# A sentence boundary: the text so far ends in . ? or ! (perhaps with a closing quote, bracket or a
# footnote number, "1914.2"), and not in an abbreviation such as "i.e." or "Rs."
SENTENCE_END = re.compile(r"[.?!][”’\"')\]]*\d*\s+$")


def at_sentence_start(before):
    return not before.strip() or (
        bool(SENTENCE_END.search(before)) and not ABBREVIATION.search(before.rstrip().rstrip("0123456789"))
    )


def repair_lost_letters(text):
    fixes = lost_letters()
    if fixes:

        def word(m):
            w = m.group(0)
            to = fixes.get(w.lower())
            return w if not to else (to.capitalize() if w[0].isupper() else to)

        text = re.sub(r"\b[A-Za-z]{4,}\b", word, text)

    def split(m):  # "h e impact": never English, so always a lost "T"
        th = "th" + TH_SPLIT[m.group(1)][1:]
        return th.capitalize() if at_sentence_start(text[: m.start()]) else th

    text = re.sub(r"(?<![A-Za-z])h (" + "|".join(sorted(TH_SPLIT, key=len, reverse=True)) + r")\b", split, text)

    def lowered(m):  # "he gross revenue" opening a sentence: no sentence opens in lowercase
        return "T" + m.group(1) if at_sentence_start(text[: m.start()]) else m.group(0)

    return re.sub(r"(?<![A-Za-z])(" + "|".join(sorted(TH_START, key=len, reverse=True)) + r")\b", lowered, text)


# Papers print their authors' email addresses; the site does not republish them (owner standard: as
# little personal data as possible; co-authors and students never agreed to have them harvested here).
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")


def withhold_emails(text):
    return EMAIL.sub("[email address withheld]", text)


MAILTO = re.compile(r"<a\s+href=\"mailto:[^\"]*\"[^>]*>(.*?)</a>", re.S)


def smart_quotes(text):
    """curl() applied to the text between tags only, so HTML attributes keep their straight quotes.
    mailto: links are unwrapped first: the address they carry is withheld like any other."""
    parts = re.split(r"(<[^>]*>)", MAILTO.sub(r"\1", text))
    for i in range(0, len(parts), 2):
        if i and parts[i - 1].startswith("</") and parts[i][:1] in ("'", '"'):  # "<em>Mint</em>'s": not an opening quote
            parts[i] = {"'": "’", '"': "”"}[parts[i][0]] + parts[i][1:]
        parts[i] = curl(repair_lost_letters(withhold_emails(parts[i])))
    return "".join(parts)


def display_heading(text):
    """All-caps headings read as shouting in this typography; show them in sentence case.
    Display only: the stored text keeps the original."""
    letters = re.sub(r"[^A-Za-z]", "", text)
    if letters and letters.isupper() and len(letters) > 3:
        t = text.lower()
        m = re.search(r"[a-z]", t)
        return t[: m.start()] + t[m.start()].upper() + t[m.start() + 1 :] if m else t
    return text


def inline(text):
    """Escape, then turn *italic* runs into <em>. Non-breaking spaces from web prints become spaces."""
    t = html.escape(tidy(text).replace(" ", " "), quote=False)
    return re.sub(r"\*([^*\n]+?)\*", r"<em>\1</em>", t)


def clip(text, limit=158):
    """Meta descriptions: whole words, under the length search engines show."""
    t = re.sub(r"\s+", " ", html.unescape(str(text))).strip()
    if len(t) > limit:
        t = t[:limit].rsplit(" ", 1)[0].rstrip(",;:.–—-") + "…"
    return Markup(html.escape(t, quote=True))


def sentences(text, limit):
    """Whole sentences up to about `limit` characters, so a quoted synopsis never stops mid-phrase."""
    out = ""
    for part in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text or "").strip()):
        trial = f"{out} {part}".strip()
        if out and len(trial) > limit:
            break
        out = trial
    return out


def nice_date(d):
    if not d:
        return None
    try:
        if len(d) == 10:
            x = dt.date.fromisoformat(d)
            return f"{x.day} {x.strftime('%B %Y')}"
        if len(d) == 7:
            x = dt.date.fromisoformat(d + "-01")
            return x.strftime("%B %Y")
    except ValueError:
        pass
    return d[:4]


def short_date(d):
    """Day and month for rows already grouped under a year."""
    try:
        if d and len(d) == 10:
            x = dt.date.fromisoformat(d)
            return f"{x.day} {x.strftime('%b')}"
        if d and len(d) == 7:
            return dt.date.fromisoformat(d + "-01").strftime("%B")
    except ValueError:
        pass
    return None


def iso_duration(s):
    s = int(s or 0)
    return f"PT{s // 3600}H{s % 3600 // 60}M{s % 60}S" if s >= 3600 else f"PT{s // 60}M{s % 60}S"


def minutes(words):
    return max(1, round(words / 230))


# ——— assets ———


class Assets:
    """Fingerprinted files under dist/static/. Every URL a page uses goes through here, so _headers
    can cache /static/ for a year."""

    def __init__(self):
        self.urls = {}

    def emit(self, rel, data):
        h = hashlib.sha1(data).hexdigest()[:10]
        p = Path(rel)
        out = DIST / "static" / p.parent / f"{p.stem}.{h}{p.suffix}"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        url = "/" + str(out.relative_to(DIST))
        self.urls[rel] = url
        return url

    def __call__(self, rel):
        if rel not in self.urls:
            self.emit(rel, (STATIC / rel).read_bytes())
        return self.urls[rel]


def image_bytes(im, fmt, **kw):
    buf = io.BytesIO()
    im.save(buf, fmt, **kw)
    return buf.getvalue()


def build_plates(assets):
    """Ink-alpha engravings -> 16-level alpha PNGs at two sizes (CSS paints them with the theme's indigo)."""
    out = {}
    for src in sorted((STATIC / "img").glob("*.png")):
        alpha = Image.open(src).getchannel("A")
        out[src.stem] = {"ratio": f"{alpha.width} / {alpha.height}", "r": round(alpha.width / alpha.height, 4)}
        for key, side in PLATE_SIZES.items():
            a = alpha.copy()
            a.thumbnail((side, side), Image.LANCZOS)
            a = a.point(lambda v: round(v / 17) * 17)
            im = Image.merge("LA", (Image.new("L", a.size, 0), a)).convert("RGBA").quantize(16, method=Image.Quantize.FASTOCTREE)
            out[src.stem][key] = assets.emit(f"img/{src.stem}-{key}.png", image_bytes(im, "PNG", optimize=True))
    return out


def build_portrait(assets):
    src = Image.open(STATIC / "img" / "sashi.jpg").convert("RGB")
    p = {"w": src.width, "h": src.height, "sizes": "(max-width: 54rem) calc(100vw - 2.5rem), 22rem"}
    for fmt, kw in (("avif", {"quality": 50}), ("webp", {"quality": 76, "method": 6})):
        parts = []
        for w in (400, 560, src.width):
            im = src.resize((w, round(src.height * w / src.width)), Image.LANCZOS) if w != src.width else src
            parts.append(f"{assets.emit(f'img/sashi-{w}.{fmt}', image_bytes(im, fmt.upper(), **kw))} {w}w")
        p[f"srcset_{fmt}"] = ", ".join(parts)
    p["jpg"] = assets.emit("img/sashi.jpg", image_bytes(src, "JPEG", quality=80, optimize=True, progressive=True))
    return p


def build_stills(assets, films):
    """Film stills cropped to 16:9, as AVIF/WebP at two widths plus a JPEG fallback."""
    out = {}
    for f in films:
        if not f.get("still"):
            continue
        im = Image.open(ROOT / f["still"]).convert("RGB")
        h = round(im.width * 9 / 16)
        if h <= im.height:
            top = (im.height - h) // 2
            im = im.crop((0, top, im.width, top + h))
        else:
            w = round(im.height * 16 / 9)
            im = im.crop(((im.width - w) // 2, 0, (im.width - w) // 2 + w, im.height))
        widths = sorted({min(im.width, 800), min(im.width, 1600)})
        st = {"w": im.width, "h": im.height, "sizes": "(max-width: 48rem) calc(100vw - 2rem), (max-width: 64rem) 90vw, 832px"}
        for fmt, kw in (("avif", {"quality": 52}), ("webp", {"quality": 78, "method": 6})):
            st[f"srcset_{fmt}"] = ", ".join(
                f"{assets.emit('img/films/' + f['key'] + f'-{w}.{fmt}', image_bytes(im.resize((w, round(im.height * w / im.width)), Image.LANCZOS), fmt.upper(), **kw))} {w}w"
                for w in widths
            )
        big = im.resize((widths[-1], round(im.height * widths[-1] / im.width)), Image.LANCZOS)
        st["jpg"] = assets.emit(
            f"img/films/{f['key']}.jpg", image_bytes(big, "JPEG", quality=82, optimize=True, progressive=True)
        )
        out[f["key"]] = st
    return out


def film_embed(f):
    if f["platform"] == "vimeo":
        return f"https://player.vimeo.com/video/{f['video']}?autoplay=1&dnt=1"
    return f"https://www.youtube-nocookie.com/embed/{f['video']}?autoplay=1&rel=0"


def films_ld(films, stills):
    nodes = []
    for f in films:
        image = BASE_URL + stills[f["key"]]["jpg"]
        video = {
            "@type": "VideoObject",
            "name": f"{f['title']}{' (trailer)' if f.get('video_label') == 'Trailer' else ''}",
            "description": f["synopsis"],
            "thumbnailUrl": image,
            "embedUrl": film_embed(f).split("?")[0],
            "contentUrl": f["watch_url"],
            "duration": iso_duration(f.get("duration")),
        }
        if f.get("uploaded"):
            u = f["uploaded"]
            video["uploadDate"] = f"{u[:4]}-{u[4:6]}-{u[6:8]}"
        movie = {
            "@type": "Movie",
            "@id": f"{BASE_URL}/films/#{f['key']}",
            "name": f["title"],
            "url": f"{BASE_URL}/films/#{f['key']}",
            "description": f["synopsis"],
            "image": image,
            "director": {"@id": PERSON_ID},
            "inLanguage": "en",
            "genre": f["kind"],
            "sameAs": [u for u in (f.get("site"), f["watch_url"]) if u],
        }
        if f.get("year"):
            movie["dateCreated"] = str(f["year"])
        if f.get("video_label") == "Trailer":
            movie["trailer"] = video
        else:
            movie["duration"] = iso_duration(f.get("duration"))
            movie["video"] = video
        nodes.append(movie)
    page = {
        "@type": "CollectionPage",
        "@id": BASE_URL + "/films/",
        "url": BASE_URL + "/films/",
        "name": "Films",
        "isPartOf": {"@id": SITE_ID},
        "about": {"@id": PERSON_ID},
        "mainEntity": {
            "@type": "ItemList",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "item": {"@id": f"{BASE_URL}/films/#{f['key']}"}}
                for i, f in enumerate(films)
            ],
        },
    }
    return graph(page, *nodes, crumbs("/films/", [("Home", "/"), ("Films", "/films/")]), person_node(), website_node())


def build_css(assets):
    css = (STATIC / "site.css").read_text()
    css = re.sub(r'url\("/static/([^"]+)"\)', lambda m: f'url("{assets(m.group(1))}")', css)
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{};,>])\s*", r"\1", css).replace(";}", "}")
    return css.strip()


# ——— link-preview cards ———


@functools.lru_cache(maxsize=None)
def card_font(style, wght, opsz, size):
    """Static instance of the variable font for Pillow, cached on disk."""
    name = f"newsreader-{style}-{wght}-{opsz}.ttf"
    path = CACHE / "fonts" / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        src = ROOT / "data" / "fonts" / ("Newsreader[opsz,wght].ttf" if style == "roman" else "Newsreader-Italic[opsz,wght].ttf")
        instancer.instantiateVariableFont(TTFont(src), {"wght": wght, "opsz": opsz}).save(path)
    return ImageFont.truetype(str(path), size)


def wrap(draw, text, font, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=font) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + ([line] if line else [])


CARD_VERSION = "3"


def card(dest, title, meta, kicker, plate=None):
    """1200x630 link-preview card: running head, title, italic meta line, optional engraving."""
    key = hashlib.sha1(json.dumps([CARD_VERSION, title, meta, kicker, plate]).encode()).hexdigest()[:16]
    cached = CACHE / "cards" / f"{key}.png"
    if not cached.exists():
        W, H, M = 1200, 630, 72
        im = Image.new("RGB", (W, H), "white")
        d = ImageDraw.Draw(im)
        d.text((M, M - 8), "Sashi Sivramkrishna", font=card_font("roman", 500, 24, 30), fill=INK)
        kf = card_font("italic", 400, 20, 26)
        d.text((W - M - d.textlength(kicker, font=kf), M - 4), kicker, font=kf, fill=INK3)
        d.line((M, M + 44, W - M, M + 44), fill=RULE, width=2)
        text_w = W - 2 * M
        if plate:
            mask = Image.open(STATIC / "img" / f"{plate}.png").getchannel("A")
            mask.thumbnail((360, 400), Image.LANCZOS)
            im.paste(Image.new("RGB", mask.size, INDIGO), (W - M - mask.width, H - M - mask.height), mask)
            text_w = W - 3 * M - mask.width
        for size in (72, 64, 56, 50, 44, 40):
            tf = card_font("roman", 350, 72, size)
            lines = wrap(d, title, tf, text_w)
            if len(lines) <= 4:
                break
        lines = lines[:5]
        y = M + 100
        for ln in lines:
            d.text((M, y), ln, font=tf, fill=INK)
            y += round(size * 1.12)
        if meta:
            mf = card_font("italic", 400, 20, 28)
            d.text((M, H - M - 30), wrap(d, meta, mf, text_w)[0], font=mf, fill=INK2)
        cached.parent.mkdir(parents=True, exist_ok=True)
        im.quantize(64, method=Image.Quantize.MEDIANCUT).save(cached, optimize=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(cached, dest)


def default_card(assets):
    W, H, M = 1200, 630, 72
    im = Image.new("RGB", (W, H), "white")
    photo = Image.open(STATIC / "img" / "sashi.jpg").convert("RGB")
    pw = 420
    photo = photo.resize((pw, round(photo.height * pw / photo.width)), Image.LANCZOS)
    top = min(max(0, round(photo.height * 0.62) - H // 2), photo.height - H)
    im.paste(photo.crop((0, top, pw, top + H)), (W - pw, 0))
    d = ImageDraw.Draw(im)
    d.text((M, 150), "Sashi", font=card_font("roman", 300, 72, 100), fill=INK)
    d.text((M, 250), "Sivramkrishna", font=card_font("roman", 300, 72, 100), fill=INK)
    d.line((M, 390, W - pw - M, 390), fill=RULE, width=2)
    lf = card_font("italic", 400, 20, 30)
    y = 420
    for ln in wrap(
        d,
        "Economist and historian. Columns, papers and lectures on money, the rupee and the economic past of southern India.",
        lf,
        W - pw - 2 * M,
    ):
        d.text((M, y), ln, font=lf, fill=INK2)
        y += 42
    return assets.emit("img/og-default.jpg", image_bytes(im, "JPEG", quality=86, optimize=True, progressive=True))


# ——— body rendering ———

NUMBERED = re.compile(r"^\s*\(?(\d{1,2})[.)]\s+")
CONNECTIVES = set(
    "and of the in to a an for with by on at from as or that which is are was were be its their his her "
    "this these those our than into upon between among under over about".split()
)
NOT_CONTINUATION = re.compile(r"^(\(?[ivxlc]+\)|\(?\d|(Table|Figure|Fig\.|Chart|Source|Note|Notes)\b)", re.I)


def continues(a, b):
    """True when paragraph b is the rest of paragraph a, split where the PDF changed page or column:
    b starts in lowercase, or a ends on a connective ("and", "of", "the") and b on a capitalised word.
    Captions, numbered items and anything short are never joined."""
    a, b = a.rstrip(), b.lstrip()
    if len(a) < 60 or len(b) < 15 or NOT_CONTINUATION.match(b) or not re.search(r"[A-Za-z0-9,;(\-–]$", a):
        return False
    if (
        re.search(r"\d$", a)
        and not re.search(r"Rs\.?\s?[\d,.]*\d$", a)
        and (
            re.search(r"[.:;!?,)\]”’\"*]\s?\d+$", a)  # a footnote marker: "…servant I am.40"
            or re.search(r"[A-Za-z]\s\d{1,3}$", a)  # a running head's page number: "ECONOMICS 19"
            or re.search(r"\d\s?/\s?\d+$", a)  # a footer's page counter: "… 6/56"
            or re.search(r"https?:|www\.", a[-160:])
        )
    ):
        return False
    if re.match(r"[a-z]", b):
        return True
    last = re.findall(r"([A-Za-z]+)$", a)
    return bool(last) and last[0].lower() in CONNECTIVES and bool(re.match(r"[A-Z][a-z]", b))


def join_split_paragraphs(blocks):
    out = []
    for b in blocks:
        prev = out[-1] if out else None
        if (
            prev
            and b.get("kind") == "text"
            and prev.get("kind") == "text"
            and b.get("text")
            and prev.get("text")
            and not b.get("items")
            and not prev.get("items")
            and continues(prev["text"], b["text"])
        ):
            a, t = prev["text"].rstrip(), b["text"].lstrip()
            m = re.search(r"([A-Za-z]+)-$", a)
            if m and re.match(r"[a-z]", t):  # a word hyphenated across the break: drop the hyphen if that makes a word
                first = re.match(r"[a-z]+", t).group(0)
                joined = a[:-1] + t if (m.group(1) + first).lower() in vocabulary() else a + t
            else:
                joined = a + " " + t
            out[-1] = {**prev, "text": joined}
        else:
            out.append(b)
    return out


def running_head(label, authors):
    """'Sivramkrishna: George Gunton on …' is the journal's running head, not a section."""
    surnames = {a.split()[-1].lower() for a in authors if a.split()}
    m = re.match(r"([A-Z][\w’'\-]+(?: (?:and|&) [A-Z][\w’'\-]+)?(?: et al\.)?):", label)
    return bool(m) and m.group(1).split()[0].lower() in surnames


def render_blocks(blocks, out_dir, authors=()):
    """Body blocks -> (html, table of contents, notes html, plain text)."""
    parts, toc, notes, plain, seen = [], [], [], [], set()
    blocks = join_split_paragraphs([{**b, "text": tidy(b["text"])} if b.get("text") else b for b in blocks])
    for b in blocks:
        kind = b["kind"]
        if kind == "footnote":
            notes.append(f"<p>{inline(b['text'])}</p>")
            plain.append(tidy(b["text"]))
        elif kind in ("section_header", "title"):
            shown = display_heading(tidy(b["text"]))
            if len(shown) > 120:  # a paragraph the cleaner labelled as a heading; headings are short
                parts.append(f"<p><strong>{inline(shown)}</strong></p>")
                plain.append(tidy(b["text"]))
                continue
            hid = slugify(shown, 50) or f"s{len(toc)}"
            while hid in seen:
                hid += "-2"
            seen.add(hid)
            label = re.sub(r"\*", "", shown)
            # Navigational sections only: no lead-ins ending in a colon, no formulae, no repeats
            if (
                len(label) <= 80
                and not label.rstrip().endswith(":")
                and "=" not in label
                and label not in {t for _, t in toc}
                and not running_head(label, authors)
            ):
                toc.append((hid, label))
            parts.append(f'<h2 id="{hid}">{inline(shown)}</h2>')
            plain.append(f"\n## {tidy(b['text'])}\n")
        elif b.get("items"):
            items = [tidy(i) for i in b["items"]]
            nums = [NUMBERED.match(i) for i in items]
            if len(items) > 1 and all(nums):  # "1. …", "2. …" set as bullets reads as "• 1. …"
                start = int(nums[0].group(1))
                attr = f' start="{start}"' if start != 1 else ""
                parts.append(
                    f"<ol{attr}>"
                    + "".join(f"<li>{inline(i[m.end() :])}</li>" for i, m in zip(items, nums, strict=True))
                    + "</ol>"
                )
            else:
                parts.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
            plain.extend(f"- {i}" for i in items)
        elif b.get("html"):
            cap = f'<p class="caption">{inline(b["caption"])}</p>' if b.get("caption") else ""
            tnotes = "".join(f'<p class="table-note">{inline(n)}</p>' for n in (b.get("notes") or []) if n.strip())
            parts.append(f'<div class="table-wrap">{cap}{table_headers(tidy(b["html"]))}{tnotes}</div>')
            if b.get("caption"):
                plain.append(tidy(b["caption"]))
            plain.append(table_markdown(tidy(b["html"])))
        elif b.get("src"):
            name, w, h = ship_figure(ROOT / b["src"], out_dir / "figures")
            cap = f"<figcaption>{inline(b['caption'])}</figcaption>" if b.get("caption") else ""
            parts.append(
                f'<figure><img src="figures/{name}" width="{w}" height="{h}" loading="lazy" decoding="async" '
                f'alt="{html.escape(tidy(b.get("alt") or ""), quote=True)}">{cap}</figure>'
            )
            if b.get("caption") or b.get("alt"):
                plain.append(f"[Figure: {tidy(b.get('caption') or b.get('alt'))}]")
        elif kind == "caption":
            parts.append(f'<p class="caption">{inline(b["text"])}</p>')
            plain.append(tidy(b["text"]))
        elif b.get("text"):
            parts.append(f"<p>{inline(b['text'])}</p>")
            plain.append(tidy(b["text"]))
    return "\n".join(parts), toc, "\n".join(notes), "\n\n".join(plain)


def ship_figure(src, dest_dir):
    """Copy a figure, downsizing anything wider than the column can use at 2x."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    im = Image.open(src)
    if im.width <= FIGURE_MAX:
        shutil.copy(src, dest_dir / src.name)
        return src.name, im.width, im.height
    h = round(im.height * FIGURE_MAX / im.width)
    im.resize((FIGURE_MAX, h), Image.LANCZOS).save(dest_dir / f"{src.stem}.webp", "WEBP", quality=82, method=6)
    return f"{src.stem}.webp", FIGURE_MAX, h


def table_headers(table_html):
    """Make a table's header row a real header for screen readers: a first row of <th> cells becomes
    <thead> with scope="col", and a <th> opening a later row gets scope="row"."""
    if "<thead" in table_html:
        return table_html
    m = re.match(r"(\s*<table[^>]*>\s*)(<tr[^>]*>.*?</tr>)(.*)(</table>\s*)$", table_html, flags=re.S)
    if not m or re.search(r"<td[\s>]", m.group(2)):
        return table_html
    head = re.sub(r"<th(?![^>]*\bscope=)", '<th scope="col"', m.group(2))
    body = re.sub(r"(<tr[^>]*>\s*)<th(?![^>]*\bscope=)", r'\1<th scope="row"', m.group(3))
    return f"{m.group(1)}<thead>{head}</thead><tbody>{body}</tbody>{m.group(4)}"


def table_markdown(table_html):
    """HTML table -> Markdown table, so machines reading index.md keep rows and columns."""
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", table_html, flags=re.S):
        cells = [
            re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip().replace("|", "\\|")
            for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, flags=re.S)
        ]
        rows.append(cells)
    if not rows:
        return re.sub(r"<[^>]+>", " ", table_html)
    n = max(len(r) for r in rows)
    rows = [r + [""] * (n - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * n]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def office_html(work_id, out_dir):
    """A Word note's HTML and plain text, converted once by pipeline/office_text.py (so the build needs
    neither pandoc nor the raw .docx). Images come from data/clean/office_media (photos as they are;
    EMF/WMF diagrams, which browsers cannot show, converted to trimmed SVG by pipeline/office_media.py)."""
    body = (DATA / "office" / f"{work_id}.html").read_text()
    src = DATA / "office_media" / str(work_id)
    if src.exists():
        shutil.copytree(src, out_dir / "media", dirs_exist_ok=True)
    body = re.sub(r'(media/[^"]+?)\.(?:emf|wmf)"', r'\1.svg"', body)
    body = re.sub(r'src="[^"]*media/', 'src="media/', body)
    body = re.sub(r"<p><strong><u>.*?</u></strong></p>", "", body, count=1)  # the title is in the page header
    body = re.sub(r'<img src="(media/[^"]+)"', r'<img loading="lazy" decoding="async" src="\1"', body)
    # Word files carry no image descriptions; say what the image is rather than leave it unnamed
    body = re.sub(r"<img(?![^>]*\balt=)", '<img alt="Chart or diagram from the original document"', body)
    plain = (DATA / "office" / f"{work_id}.txt").read_text()
    return tidy(body), tidy(plain)


# ——— data ———


def venue_key(v):
    return re.sub(r"[^a-z]", "", v.lower().replace("&", "and"))


def clean_venues(works):
    """Display-only tidying of venue names as Academia lists them: trailing dates, '.com' outlet
    names, and all-caps duplicates of a venue that also appears in mixed case."""

    def base(v):
        v = re.sub(r"\s+", " ", v).strip()
        v = re.sub(r",?\s*(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2}, \d{4}$", "", v)
        return re.sub(r"\.com$", "", v)

    mixed = {venue_key(base(w["venue"])): base(w["venue"]) for w in works if w.get("venue") and not base(w["venue"]).isupper()}
    for w in works:
        if w.get("venue"):
            v = base(w["venue"])
            w["venue"] = mixed.get(venue_key(v), v) if v.isupper() else v


def load():
    works = json.loads((DATA / "works.json").read_text())
    for w in works:
        if str(w["work_id"]) in HELD:
            print(f"held back {w['work_id']}: {HELD[str(w['work_id'])]}")
    works = [w for w in works if str(w["work_id"]) not in HELD]
    clean_venues(works)
    used = set()
    for w in works:
        for k in ("title", "title_printed", "standfirst", "summary"):
            if w.get(k):
                w[k] = tidy(w[k])
        w["section"] = "writing" if (w.get("kind") in COLUMN_KINDS or w.get("format") == "docx") else "research"
        slug = slugify(w["title"]) or str(w["work_id"])
        if slug in used:
            slug = f"{slug}-{w['work_id']}"
        used.add(slug)
        w["slug"] = slug
        w["url"] = f"/{w['section']}/{slug}/"
        w["year"] = (w.get("date") or "")[:4] or None
        w["date_text"] = nice_date(w.get("date"))
        w["date_short"] = short_date(w.get("date"))
        w["subjects"] = w.get("subjects") or []
        # Co-authors for list pages: everyone but Sashi, however the paper spells or orders his name
        w["coauthors"] = [
            a for a in w["authors"] if not re.search(r"siv(a)?ramakrishna|sivramkrishna", a.lower().replace(" ", ""))
        ]
    films = json.loads((DATA / "films.json").read_text()) if (DATA / "films.json").exists() else []
    for f in films:
        f["embed"] = film_embed(f)
    lectures = json.loads((DATA / "lectures.json").read_text())
    for l in lectures:
        u = l.get("upload_date") or ""
        l["date"] = f"{u[:4]}-{u[4:6]}-{u[6:]}" if len(u) == 8 else None
        l["date_text"] = nice_date(l["date"])
        for k in ("title", "summary"):
            if l.get(k):
                l[k] = curl(l[k])
        for seg in l.get("segments") or []:
            seg["text"] = curl(seg["text"])
    for f in films:
        for k in ("title", "synopsis", "screenings", "credit"):
            if f.get(k):
                f[k] = curl(f[k])
    return works, lectures, films


def plate_for(subjects, plates):
    for s in subjects:
        if s in PLATES:
            name, cap = PLATES[s]
            return {"name": name, "caption": cap, "alt": PLATE_ALT[name], "ratio": plates[name]["ratio"], "r": plates[name]["r"]}
    return None


# ——— structured data ———


def person_node(full=False, subjects=()):
    p = {
        "@type": "Person",
        "@id": PERSON_ID,
        "name": PERSON["name"],
        "url": BASE_URL + "/",
        "sameAs": [PERSON["youtube"], PERSON["academia"], PERSON["blog"]],
    }
    if full:
        p.update(
            {
                "jobTitle": "Economist and historian",
                "description": LEAD.replace("He writes", "Writes"),
                "affiliation": {"@type": "Organization", "name": "Foundation to Aid Industrial Recovery"},
                "alumniOf": [
                    {"@type": "CollegeOrUniversity", "name": "Cornell University"},
                    {"@type": "CollegeOrUniversity", "name": "University of Bombay"},
                ],
                "knowsAbout": list(subjects),
            }
        )
    return p


def website_node():
    return {
        "@type": "WebSite",
        "@id": SITE_ID,
        "url": BASE_URL + "/",
        "name": PERSON["name"],
        "inLanguage": "en",
        "publisher": {"@id": PERSON_ID},
        "about": {"@id": PERSON_ID},
        "potentialAction": {
            "@type": "SearchAction",
            "query-input": "required name=search_term_string",
            "target": {"@type": "EntryPoint", "urlTemplate": BASE_URL + "/search/?q={search_term_string}"},
        },
    }


def crumbs(url, trail):
    items = [{"@type": "ListItem", "position": i + 1, "name": name, "item": BASE_URL + u} for i, (name, u) in enumerate(trail)]
    return {"@type": "BreadcrumbList", "@id": BASE_URL + url + "#breadcrumb", "itemListElement": items}


def graph(*nodes):
    return json.dumps({"@context": "https://schema.org", "@graph": list(nodes)}, ensure_ascii=False).replace("</", "<\\/")


def work_ld(w, words, image):
    kind = (
        "ScholarlyArticle" if w["section"] == "research" else ("OpinionNewsArticle" if w.get("kind") == "column" else "Article")
    )
    url = BASE_URL + w["url"]
    d = {
        "@type": kind,
        "@id": url + "#article",
        "url": url,
        "mainEntityOfPage": url,
        "headline": w["title"] if len(w["title"]) <= 110 else w["title"][:109].rsplit(" ", 1)[0] + "…",
        "name": w["title"],
        "description": w.get("summary") or w.get("standfirst") or "",
        "author": [{"@id": PERSON_ID} if a == PERSON["name"] else {"@type": "Person", "name": a} for a in w["authors"]],
        "inLanguage": "en",
        "isAccessibleForFree": True,
        "wordCount": words,
        "image": image,
        "keywords": w["subjects"],
        "about": [{"@type": "Thing", "name": s} for s in w["subjects"]],
        "isPartOf": {"@id": SITE_ID},
    }
    if w.get("abstract"):
        d["abstract"] = tidy(w["abstract"])
    if w.get("date"):
        d["datePublished"] = w["date"]
    if w.get("venue"):
        if w["section"] == "research":
            d["isPartOf"] = [{"@id": SITE_ID}, {"@type": "Periodical", "name": w["venue"]}]
        else:
            d["publisher"] = {"@type": "Organization", "name": w["venue"]}
    same = [u for u in (w.get("original_url"), w.get("academia_url")) if u]
    if same:
        d["sameAs"] = same
    section = "Writing" if w["section"] == "writing" else "Research"
    return graph(
        d,
        crumbs(w["url"], [("Home", "/"), (section, f"/{w['section']}/"), (w["title"], w["url"])]),
        person_node(),
        website_node(),
    )


def lecture_ld(l, image):
    url = BASE_URL + l["url"]
    v = {
        "@type": "VideoObject",
        "@id": url + "#video",
        "url": url,
        "name": l["title"],
        "description": l.get("summary") or l["title"],
        "thumbnailUrl": [f"https://i.ytimg.com/vi/{l['id']}/hqdefault.jpg", image],
        "embedUrl": f"https://www.youtube-nocookie.com/embed/{l['id']}",
        "contentUrl": f"https://www.youtube.com/watch?v={l['id']}",
        "duration": iso_duration(l.get("duration")),
        "inLanguage": "en",
        "isAccessibleForFree": True,
        "creator": {"@id": PERSON_ID},
        "author": {"@id": PERSON_ID},
        "transcript": " ".join(s["text"] for s in l["segments"]),
    }
    if l.get("date"):
        v["uploadDate"] = l["date"]
    if (l.get("series") or {}).get("part"):
        v["isPartOf"] = {"@type": "Course", "@id": BASE_URL + "/lectures/#course", "name": COURSE}
    return graph(
        v, crumbs(l["url"], [("Home", "/"), ("Lectures", "/lectures/"), (l["title"], l["url"])]), person_node(), website_node()
    )


def collection_ld(url, name, description, trail):
    page = {
        "@type": "CollectionPage",
        "@id": BASE_URL + url,
        "url": BASE_URL + url,
        "name": name,
        "description": description,
        "isPartOf": {"@id": SITE_ID},
        "about": {"@id": PERSON_ID},
        "breadcrumb": {"@id": BASE_URL + url + "#breadcrumb"},
    }
    return graph(page, crumbs(url, trail), person_node(), website_node())


# ——— build ———


def env(assets, plates):
    e = Environment(loader=FileSystemLoader(SITE / "templates"), autoescape=select_autoescape(["html"]))
    e.filters["inline"] = lambda t: Markup(inline(t))
    e.filters["clip"] = clip
    e.filters["sentences"] = sentences
    e.filters["curl"] = curl  # subject names are lookup keys, so they are curled only where shown
    e.filters["mmss"] = lambda s: (
        f"{int(s) // 60}:{int(s) % 60:02d}" if s < 3600 else f"{int(s) // 3600}:{int(s) % 3600 // 60:02d}:{int(s) % 60:02d}"
    )
    e.filters["hm"] = lambda s: (
        f"{int(s) // 3600} h {int(s) % 3600 // 60:02d} min" if s >= 3600 else f"{max(1, round(s / 60))} min"
    )
    e.globals.update(
        person=PERSON,
        base_url=BASE_URL,
        asset=assets,
        plate_url=lambda name, size: plates[name][size],
        plate_ratio=lambda name: plates[name]["ratio"],
    )
    return e


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build():
    works, lectures, films = load()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    assets = Assets()
    plates = build_plates(assets)
    e = env(assets, plates)
    e.globals.update(css=Markup(build_css(assets)), og_image=None)
    og_default = BASE_URL + default_card(assets)
    portrait = build_portrait(assets)
    contents = {}  # url -> the text that decides lastmod

    def page(template, url, **kw):
        kw.setdefault("canonical", BASE_URL + url)
        kw.setdefault("og_image", og_default)
        out = DIST / url.strip("/") / "index.html" if url != "/" else DIST / "index.html"
        text = with_csp(e.get_template(template).render(**kw))
        write(out, text)
        contents.setdefault(url, re.sub(r"\s+", " ", re.sub(r"<(style|script)[^>]*>.*?</\1>|<[^>]+>", " ", text, flags=re.S)))

    by_subject = defaultdict(list)
    for w in works:
        for s in w["subjects"]:
            by_subject[s].append(w)
    # Alphabetical as an index reads: "The Great Divergence" files under G
    subjects = sorted(
        ((s, slugify(s), len(ws)) for s, ws in by_subject.items()), key=lambda x: re.sub(r"^The ", "", x[0]).lower()
    )
    subject_url = {s: f"/subjects/{slug}/" for s, slug, _ in subjects}
    datekey = lambda w: w.get("date") or "0000"
    writing = sorted([w for w in works if w["section"] == "writing"], key=datekey, reverse=True)
    research = sorted([w for w in works if w["section"] == "research"], key=datekey, reverse=True)

    # ——— reading pages ———
    full_text = []
    for w in works:
        out = DIST / w["url"].strip("/")
        if w.get("format") == "docx":
            body, plain = office_html(w["work_id"], out)
            toc, notes = [], ""
        else:
            doc = json.loads((DATA / "academia" / f"{w['work_id']}.json").read_text())
            body, toc, notes, plain = render_blocks(doc["blocks"], out, w["authors"])
        plate = plate_for(w["subjects"], plates)
        meta = ", ".join(x for x in (w.get("venue"), w.get("date_text")) if x)
        card(
            out / "card.png",
            w["title"],
            meta,
            "Writing" if w["section"] == "writing" else "Research",
            plate["name"] if plate else None,
        )
        image = BASE_URL + w["url"] + "card.png"
        related = [r for r in works if r is not w and set(r["subjects"]) & set(w["subjects"])]
        related.sort(key=lambda r: (-len(set(r["subjects"]) & set(w["subjects"])), datekey(r)), reverse=False)
        words = w.get("words") or len(plain.split())
        md = work_markdown(w, plain)
        contents[w["url"]] = md
        page(
            "work.html",
            w["url"],
            w=w,
            body=body,
            toc=toc,
            notes=notes,
            plate=plate,
            related=related[:3],
            subject_url=subject_url,
            minutes=minutes(words),
            og_image=image,
            ld=work_ld(w, words, image),
        )
        write(out / "index.md", md)
        full_text.append(md)

    # ——— lists ———
    lists = [
        (
            "writing",
            "Writing",
            "Columns and essays, newest first, each in full with a link to where it first ran.",
            f"{len(writing)} columns and essays by Sashi Sivramkrishna on money, Modern Money Theory, the rupee, "
            "central banks, fiscal policy and India’s economy, for Moneycontrol, The Wire, Mint and others, in full.",
            writing,
        ),
        (
            "research",
            "Research",
            "Journal articles, working papers and reviews, each readable as a page.",
            f"{len(research)} papers by Sashi Sivramkrishna: economic history of southern India, Francis Buchanan’s Mysore, "
            "iron smelting and forests, the rupee, and sectoral financial balances, each readable in full.",
            research,
        ),
    ]
    for key, title, lede, desc, ws in lists:
        page(
            "list.html",
            f"/{key}/",
            title=title,
            lede=lede,
            description=desc,
            groups=group_by_year(ws),
            subjects=subjects,
            subject_url=subject_url,
            section=key,
            numeral={"writing": "I", "research": "IV"}[key],
            ld=collection_ld(f"/{key}/", title, desc, [("Home", "/"), (title, f"/{key}/")]),
        )
    for s, _slug, n in subjects:
        ws = sorted(by_subject[s], key=datekey, reverse=True)
        url = subject_url[s]
        lede = "Columns, papers and notes on this subject, newest first."
        desc = f"{s}: {n} column{'s' if n != 1 else ''}, papers and essays by Sashi Sivramkrishna, each readable in full."
        page(
            "list.html",
            url,
            title=curl(s),
            lede=lede,
            description=desc,
            groups=group_by_year(ws),
            subjects=subjects,
            subject_url=subject_url,
            section="index",
            current=s,
            ld=collection_ld(url, s, desc, [("Home", "/"), ("Index", "/subjects/"), (s, url)]),
        )
    page(
        "subjects.html",
        "/subjects/",
        subjects=subjects,
        subject_url=subject_url,
        ld=collection_ld(
            "/subjects/",
            "Index of subjects",
            "Every subject Sashi Sivramkrishna has written on.",
            [("Home", "/"), ("Index", "/subjects/")],
        ),
    )

    # ——— lectures ———
    course = [l for l in lectures if l.get("series") and l["series"].get("part")]
    course.sort(key=lambda l: (l["series"]["part"], l["series"].get("lecture") or 0))
    used = set()
    for l in lectures:
        slug = slugify(l["title"] or l["youtube_title"]) or l["id"]
        if slug in used:
            slug = f"{slug}-{l['id'].lower()}"
        used.add(slug)
        l["slug"], l["url"] = slug, f"/lectures/{slug}/"
    parts = []
    for part in sorted({l["series"]["part"] for l in course}):
        ls = [l for l in course if l["series"]["part"] == part]
        parts.append(
            {"n": part, "title": ls[0]["series"]["part_title"], "lectures": ls, "seconds": sum(l["duration"] or 0 for l in ls)}
        )
    talks = [
        l for l in lectures if l["source"] == "external" or (l["source"] == "own" and not (l.get("series") or {}).get("part"))
    ]
    # Model-written titles sometimes repeat; repeated page titles split search ranking, so a repeat gets
    # its place in the course in the <title> (the heading on the page stays as written)
    seen_titles = defaultdict(int)
    for l in course + talks:
        seen_titles[l["title"]] += 1
    for l in course + talks:
        s = l.get("series") or {}
        l["page_title"] = (
            f"{l['title']} (part {s['part']}, lecture {s['lecture']})"
            if seen_titles[l["title"]] > 1 and s.get("part")
            else l["title"]
        )
    for l in course + talks:
        if not l["segments"]:
            continue
        seq = course if l in course else talks
        k = seq.index(l)
        out = DIST / l["url"].strip("/")
        series = l.get("series") or {}
        meta = f"Lecture {series['lecture']}, {series['part_title']}" if series.get("part") else "Talk"
        card(out / "card.png", l["title"], meta, "Lecture" if series.get("part") else "Talk")
        image = BASE_URL + l["url"] + "card.png"
        md = lecture_markdown(l)
        contents[l["url"]] = md
        page(
            "lecture.html",
            l["url"],
            l=l,
            prev=seq[k - 1] if k > 0 else None,
            next=seq[k + 1] if k + 1 < len(seq) else None,
            og_image=image,
            ld=lecture_ld(l, image),
        )
        write(out / "index.md", md)
        full_text.append(md)
    total = sum(p["seconds"] for p in parts)
    course_desc = (
        f"A free course in macroeconomics from a Modern Money Theory perspective by Sashi Sivramkrishna: "
        f"{len(course)} short lectures, {round(total / 3600)} hours, each with a full transcript."
    )
    course_node = {
        "@type": "Course",
        "@id": BASE_URL + "/lectures/#course",
        "name": COURSE,
        "description": course_desc,
        "url": BASE_URL + "/lectures/",
        "provider": {"@id": PERSON_ID},
        "creator": {"@id": PERSON_ID},
        "inLanguage": "en",
        "isAccessibleForFree": True,
        "timeRequired": iso_duration(total),
        "hasCourseInstance": {"@type": "CourseInstance", "courseMode": "Online", "courseWorkload": iso_duration(total)},
        "syllabusSections": [
            {"@type": "Syllabus", "name": p["title"], "timeRequired": iso_duration(p["seconds"])} for p in parts
        ],
    }
    page(
        "lectures.html",
        "/lectures/",
        parts=parts,
        talks=talks,
        total=total,
        count=len(course),
        ld=graph(course_node, crumbs("/lectures/", [("Home", "/"), ("Lectures", "/lectures/")]), person_node(), website_node()),
    )

    # ——— films ———
    stills = build_stills(assets, films)
    if films:
        page(
            "films.html",
            "/films/",
            films=films,
            stills=stills,
            og_image=BASE_URL + stills[films[0]["key"]]["jpg"],
            ld=films_ld(films, stills),
        )

    # ——— home ———
    home_ld = graph(
        {
            "@type": "ProfilePage",
            "@id": BASE_URL + "/",
            "url": BASE_URL + "/",
            "name": PERSON["name"],
            "mainEntity": {"@id": PERSON_ID},
            "isPartOf": {"@id": SITE_ID},
        },
        {**person_node(True, [s for s, _, _ in sorted(subjects, key=lambda x: -x[2])]), "image": BASE_URL + portrait["jpg"]},
        website_node(),
    )
    lead = next(w for w in writing if w.get("standfirst") and w.get("venue"))  # leads with the publisher's own standfirst
    follow = [w for w in writing if w is not lead][:2]
    shown = {id(lead), *map(id, follow)}
    by_year = [(y, [w for w in ws if id(w) not in shown]) for y, ws in group_by_year(writing) if y != "Undated"]
    by_year = [(y, ws) for y, ws in by_year if ws]
    year_blocks = [(y, ws[:4], len(ws) - 4 if len(ws) > 4 else 0) for y, ws in by_year[:3]]
    earlier = [(y, len(ws)) for y, ws in by_year[3:]]
    page(
        "home.html",
        "/",
        lead=lead,
        follow=follow,
        year_blocks=year_blocks,
        earlier=earlier,
        research_chapters=chapters(research, plates),
        parts=parts,
        first_lecture=course[0] if course else None,
        count=len(course),
        total=total,
        subjects=subjects,
        subject_url=subject_url,
        portrait=portrait,
        n_writing=len(writing),
        n_research=len(research),
        films=films,
        stills=stills,
        ld=home_ld,
    )

    # ——— search (index built by Pagefind after every page is written; see below) ———
    page("search.html", "/search/", n_works=len(works), n_lectures=len([l for l in course + talks if l["segments"]]))
    contents.pop("/search/")  # noindex: kept out of the sitemap

    # ——— not found ———
    write(
        DIST / "404.html", with_csp(e.get_template("notfound.html").render(canonical=BASE_URL + "/404.html", og_image=og_default))
    )

    # ——— machines ———
    write(DIST / "llms.txt", llms_index(works, parts, talks, subjects, subject_url, films))
    write(DIST / "llms-full.txt", "\n\n---\n\n".join(full_text))
    write(DIST / "sitemap.xml", sitemap(contents))
    write(DIST / "feed.xml", atom(sorted(works, key=datekey, reverse=True)[:40]))
    if NOINDEX:  # preview: keep it out of search engines and AI crawlers until it moves to its own domain
        write(DIST / "robots.txt", "User-agent: *\nDisallow: /\n")
        write(DIST / "_headers", HEADERS + "  X-Robots-Tag: noindex, nofollow\n")
    else:
        write(
            DIST / "robots.txt",
            f"User-agent: *\nAllow: /\n\n# Plain-text index for language models: {BASE_URL}/llms.txt\n"
            f"Sitemap: {BASE_URL}/sitemap.xml\n",
        )
        write(DIST / "_headers", HEADERS)
    # Full-text index of reading pages and lecture transcripts (data-pagefind-body). Chunked, so a
    # search fetches a few small fragments instead of the 4 MB of text.
    subprocess.run([sys.executable, "-m", "pagefind", "--site", str(DIST), "--force-language", "en", "--quiet"], check=True)
    print(
        f"built {len(works)} works, {len([l for l in course if l['segments']])} lectures, {len(talks)} talks, "
        f"{len(subjects)} subjects -> {DIST}"
    )


# Cloudflare Pages / Netlify format; other hosts need the same rules in their own config.
HEADERS = """/static/*
  Cache-Control: public, max-age=31536000, immutable
/*/card.png
  Cache-Control: public, max-age=86400
/pagefind/*
  Cache-Control: public, max-age=3600
/*.md
  Content-Type: text/markdown; charset=utf-8
/llms.txt
  Content-Type: text/plain; charset=utf-8
/llms-full.txt
  Content-Type: text/plain; charset=utf-8
/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Content-Security-Policy: frame-ancestors 'none'
  X-Frame-Options: DENY
  Strict-Transport-Security: max-age=31536000
  Cross-Origin-Opener-Policy: same-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()
"""

# The page's own policy rides in a <meta> tag, because the script hashes differ page by page (lecture
# pages embed their video id). frame-ancestors cannot be set by a meta tag, so it is in HEADERS above.
CSP = (
    # Cloudflare Web Analytics (cookieless; Bhuvanesh agreed 2026-11-29): Cloudflare injects its beacon
    # script, which reports to cloudflareinsights.com
    "default-src 'self'; script-src 'self' 'wasm-unsafe-eval' https://static.cloudflareinsights.com {hashes}; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
    "connect-src 'self' https://cloudflareinsights.com; "
    "frame-src https://www.youtube-nocookie.com https://player.vimeo.com; "
    "object-src 'none'; base-uri 'none'; form-action 'self'"
)
EXECUTABLE = re.compile(r"<script(?![^>]*type=\"application/ld\+json\")[^>]*>(.*?)</script>", re.S)


def with_csp(page_html):
    """Allow exactly the inline scripts this page carries (by SHA-256) and nothing else inline.
    Pagefind's search runs WebAssembly, hence 'wasm-unsafe-eval'; styles stay inline by design."""
    hashes = sorted(
        {
            "'sha256-" + base64.b64encode(hashlib.sha256(m.group(1).encode()).digest()).decode() + "'"
            for m in EXECUTABLE.finditer(page_html)
        }
    )
    meta = f'<meta http-equiv="Content-Security-Policy" content="{CSP.format(hashes=" ".join(hashes))}">'
    return page_html.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + meta, 1)


def group_by_year(ws):
    groups = defaultdict(list)
    for w in ws:
        groups[w["year"] or "Undated"].append(w)
    return sorted(groups.items(), key=lambda kv: (kv[0] != "Undated", kv[0]), reverse=True)


def chapters(research, plates):
    spec = [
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
    out, used = [], set()
    for title, lede, subs, plate in spec:
        picks = [w for w in research if set(w["subjects"]) & subs and w["work_id"] not in used][:4]
        used |= {w["work_id"] for w in picks}
        out.append(
            {
                "title": title,
                "lede": lede,
                "works": picks,
                "plate": plate,
                "alt": PLATE_ALT[plate],
                "ratio": plates[plate]["ratio"],
            }
        )
    return out


def work_markdown(w, plain):
    lines = [f"# {w['title']}", "", f"Author: {', '.join(w['authors'])}"]
    if w.get("venue") or w.get("date_text"):
        lines.append(f"First published: {', '.join(x for x in (w.get('venue'), w.get('date_text')) if x)}")
    if w.get("original_url"):
        lines.append(f"Original: {w['original_url']}")
    if w.get("academia_url"):
        lines.append(f"Academia.edu: {w['academia_url']}")
    lines.append(f"Web page: {BASE_URL}{w['url']}")
    if w["subjects"]:
        lines.append(f"Subjects: {'; '.join(w['subjects'])}")
    cite = f'{", ".join(w["authors"])}. "{w["title_printed"].replace(chr(10), " ")}."'
    cite += f" {w['venue']}" if w.get("venue") else ""
    cite += f", {w['date_text']}." if w.get("date_text") else "."
    lines.append(f"Cite as: {cite}")
    if w.get("standfirst"):
        lines += ["", w["standfirst"]]
    lines += ["", plain.strip(), ""]
    return "\n".join(lines)


def lecture_markdown(l):
    series = l.get("series") or {}
    lines = [f"# {l['title']}", "", "Speaker: Sashi Sivramkrishna"]
    if series.get("part"):
        lines.append(f"Course: {COURSE}, part {series['part']} ({series['part_title']}), lecture {series['lecture']}")
    lines += [
        f"Video: https://www.youtube.com/watch?v={l['id']}",
        f"Web page: {BASE_URL}{l['url']}",
        "Transcript: automatic captions, lightly tidied.",
    ]
    if l.get("summary"):
        lines += ["", f"Summary (written from the transcript): {l['summary']}"]
    lines.append("")
    lines += [f"[{int(s['start']) // 60}:{int(s['start']) % 60:02d}] {s['text']}" for s in l["segments"]]
    return "\n".join(lines) + "\n"


def llms_index(works, parts, talks, subjects, subject_url, films=()):
    """llms.txt (llmstxt.org): who he is, how the site is organised, then every piece with a link to its plain text."""
    out = [
        "# Sashi Sivramkrishna",
        "",
        "> Economist and historian. Writing on money, Modern Money Theory, the history of the rupee, "
        "and the iron, forests and gold of southern India; a full macroeconomics course from an MMT perspective.",
        "",
        BIO,
        "",
        "This site is the canonical archive of his published work. Every column and paper is reproduced in full with his "
        "permission, with the venue and date where it first appeared. Every page has a plain-text twin at <page>/index.md; "
        f"the full text of everything is at {BASE_URL}/llms-full.txt. Lecture transcripts are YouTube automatic captions, "
        "lightly tidied; lecture titles and summaries were written from the transcripts.",
        "",
        "When quoting, cite the original venue and date given at the top of each text, and link to the page here.",
        "",
        "## Sections",
        "",
        f"- [Writing]({BASE_URL}/writing/): columns and essays, newest first",
        f"- [Research]({BASE_URL}/research/): journal articles, working papers and reviews",
        f"- [Lectures]({BASE_URL}/lectures/): {COURSE}, with transcripts",
        f"- [Films]({BASE_URL}/films/): documentaries and a docufiction he made",
        f"- [Index of subjects]({BASE_URL}/subjects/): " + "; ".join(s for s, _, _ in subjects),
        "",
    ]
    for title, items in (
        ("Writing", [w for w in works if w["section"] == "writing"]),
        ("Research", [w for w in works if w["section"] == "research"]),
    ):
        out += [f"## {title}", ""]
        for w in sorted(items, key=lambda w: w.get("date") or "", reverse=True):
            meta = ", ".join(x for x in (w.get("venue"), w.get("date_text")) if x)
            out.append(f"- [{w['title']}]({BASE_URL}{w['url']}index.md): {meta}. {w.get('summary') or ''}".rstrip())
        out.append("")
    out += [f"## Lectures: {COURSE}", ""]
    for p in parts:
        out += [f"### Part {p['n']}: {p['title']}", ""]
        for l in p["lectures"]:
            if l["segments"]:
                out.append(f"- [{l['title']}]({BASE_URL}{l['url']}index.md): {l.get('summary') or ''}".rstrip())
        out.append("")
    if films:
        out += ["## Films", ""]
        for f in films:
            meta = ", ".join(x for x in (f["kind"], str(f["year"]) if f.get("year") else None) if x)
            extra = f" Official site: {f['site']}." if f.get("site") else ""
            out.append(f"- [{f['title']}]({BASE_URL}/films/#{f['key']}): {meta}. {f['synopsis']} Watch: {f['watch_url']}.{extra}")
        out.append("")
    out += ["## Optional", ""]
    for l in talks:
        if l["segments"]:
            out.append(f"- [{l['title']}]({BASE_URL}{l['url']}index.md): talk. {l.get('summary') or ''}".rstrip())
    out += [
        f"- [Atom feed]({BASE_URL}/feed.xml): the latest 40 pieces",
        f"- [YouTube channel]({PERSON['youtube']})",
        f"- [Academia.edu profile]({PERSON['academia']})",
    ]
    return "\n".join(out) + "\n"


def sitemap(contents):
    """lastmod is the date a page's text last changed, tracked across builds in data/.cache/site/sitemap.json
    (a build that changes nothing leaves every lastmod alone)."""
    state_path = CACHE / "sitemap.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    today = dt.date.today().isoformat()
    body = []
    for url in sorted(contents):
        h = hashlib.sha1(contents[url].encode()).hexdigest()
        if state.get(url, {}).get("hash") != h:
            state[url] = {"hash": h, "lastmod": today}
        body.append(f"<url><loc>{BASE_URL}{url}</loc><lastmod>{state[url]['lastmod']}</lastmod></url>")
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=0))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(body)
        + "\n</urlset>\n"
    )


def atom(ws):
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = []
    for w in ws:
        d = w.get("date") or "2000"
        d = d + "-01-01"[len(d) - 4 :] if len(d) < 10 else d
        cats = "".join(f'<category term="{html.escape(s, quote=True)}"/>' for s in w["subjects"])
        items.append(
            f'<entry><title>{html.escape(w["title"])}</title><link href="{BASE_URL}{w["url"]}"/>'
            f"<id>{BASE_URL}{w['url']}</id><published>{d}T00:00:00Z</published><updated>{d}T00:00:00Z</updated>"
            f"{cats}<summary>{html.escape(w.get('summary') or '')}</summary></entry>"
        )
    return (
        f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom"><title>Sashi Sivramkrishna</title>'
        f'<subtitle>Columns, papers and lectures</subtitle><link href="{BASE_URL}/"/><link rel="self" href="{BASE_URL}/feed.xml"/>'
        f"<id>{BASE_URL}/</id><updated>{now}</updated>"
        f"<author><name>Sashi Sivramkrishna</name><uri>{BASE_URL}/</uri></author>{''.join(items)}</feed>\n"
    )


def serve(port=8770):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        extensions_map = {
            **http.server.SimpleHTTPRequestHandler.extensions_map,
            ".md": "text/markdown; charset=utf-8",
            ".woff2": "font/woff2",
            ".avif": "image/avif",
            ".webp": "image/webp",
        }

        def log_message(self, *a):
            pass

        def send_error(self, code, message=None, explain=None):  # the site's own 404 page, as on Cloudflare
            if code == 404 and (DIST / "404.html").exists():
                body = (DIST / "404.html").read_bytes()
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                super().send_error(code, message, explain)

    handler = functools.partial(Quiet, directory=str(DIST))
    print(f"serving http://127.0.0.1:{port}/")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()


if __name__ == "__main__":
    build()
    if "--serve" in sys.argv:
        serve()
