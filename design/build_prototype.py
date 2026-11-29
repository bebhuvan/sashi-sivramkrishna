"""Generate design/prototype/index.html from the real catalogues (prototype only)."""

import collections
import html
import json
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "design" / "prototype" / "index.html"
works = json.loads((ROOT / "data/academia/catalog.json").read_text())
yt = json.loads((ROOT / "data/youtube/catalog.json").read_text())

NEWS = r"Moneycontrol|Times of India|Deccan Herald|Livemint|Mint|Newsclick|Business World|Econfinity|The Wire"
e = lambda s: html.escape(s or "", quote=True)
columns = [w for w in works if re.search(NEWS, (w["venue"] or "") + " " + w["title"])]
papers = [w for w in works if w not in columns and w["title"]]


def plate(name, label, extra=""):
    w, h = Image.open(ROOT / f"design/prototype/img/{name}.png").size
    return f'<div class="plate{extra}" role="img" aria-label="{e(label)}" style="--src:url(img/{name}.png); aspect-ratio: {w} / {h}"></div>'


# Writing, by year
def nice(t):
    t = t.strip()
    return t[0].upper() + t[1:]


by_year = collections.defaultdict(list)
for w in columns:
    if w["year"]:
        by_year[w["year"]].append(w)
writing = ""
for y in sorted(by_year, reverse=True)[:2]:
    rows = "".join(
        f'<li><a href="paper.html">{e(nice(w["title"]))}</a><i>{e(w["venue"].split(",")[0])}</i></li>' for w in by_year[y][:5]
    )
    writing += f'<div class="year"><h3>{y}</h3><ul class="entries">{rows}</ul></div>'

# Lectures
parts = collections.OrderedDict()
for v in yt["videos"]:
    s = v.get("series") or {}
    if s.get("part"):
        p = parts.setdefault(s["part"], {"t": s["part_title"], "n": 0, "sec": 0, "first": (999, None)})
        p["n"] += 1
        p["sec"] += v["duration"] or 0
        p["first"] = min(p["first"], (s.get("lecture") or 999, v["id"]))
maxsec = max(p["sec"] for p in parts.values())
words = ["one", "two", "three", "four", "five", "six", "seven"]


def hm(sec):
    h, m = divmod(round(sec / 60), 60)
    return f"{h}:{m:02d}" if h else f"0:{m:02d}"


syl = "".join(
    f'<li><a href="https://www.youtube.com/watch?v={p["first"][1]}"><span class="n">{k}</span><span class="t">{e(p["t"])}</span>'
    f'<span class="c">{p["n"]} lecture{"s" if p["n"] > 1 else ""}</span><span class="h"><b style="width:{round(4.5 * p["sec"] / maxsec, 2)}rem"></b>{hm(p["sec"])}</span></a></li>'
    for k, p in sorted(parts.items())
)
n_lec = sum(p["n"] for p in parts.values())
hours = round(sum(p["sec"] for p in parts.values()) / 3600)

# Index: subject terms counted over titles
terms = {
    "Ambedkar, B. R.": r"Ambedkar",
    "Argentina": r"Argentin",
    "austerity": r"austerity",
    "bank crises": r"bank crises|bank failures|fragile",
    "banking": r"[Bb]ank",
    "Bengal famine of 1770": r"Bengal Famine",
    "Bitcoin": r"Bitcoin",
    "BRICS": r"BRIC",
    "Buchanan, Francis": r"Buchanan",
    "budgets, Union": r"Budget",
    "central bank digital currency": r"CBDC|[Dd]igital [Cc]urrenc|Digital Rupee",
    "China": r"China|Evergrande|yuan",
    "colonial forest law": r"[Ff]orest",
    "cryptocurrency": r"[Cc]rypto|Bitcoin",
    "demonetisation": r"[Dd]emonetis|Rs 500|2000.rupee",
    "dollar, US": r"[Dd]ollar",
    "East India Company": r"East India Company",
    "fiscal deficits": r"[Dd]eficit|fiscal",
    "gold": r"[Gg]old",
    "Great Divergence": r"Divergence",
    "inflation targeting": r"[Ii]nflation",
    "iron smelting": r"[Ii]ron",
    "Japan": r"Japan",
    "Modern Money Theory": r"MMT|Modern Mone",
    "Mysore": r"Mysore",
    "Nilgiri–Wayanad gold rush": r"Nilgiri|Wayanad|Pandalur",
    "Norway": r"Norway",
    "Pakistan": r"Pakistan",
    "poverty": r"[Pp]overty",
    "Rajan, Raghuram": r"Rajan",
    "rupee": r"[Rr]upee",
    "sectoral financial balances": r"[Ss]ectoral",
    "shadow banking": r"[Ss]hadow [Bb]anking",
    "Sri Lanka": r"Sri Lanka",
    "steel": r"[Ss]teel",
    "Turkey": r"Turk",
    "US Federal Reserve": r"\bFed\b",
    "wootz": r"wootz",
}
counts = {k: sum(1 for w in works if re.search(p, w["title"] or "")) for k, p in terms.items()}
groups = collections.OrderedDict()
for k in sorted((k for k, c in counts.items() if c), key=str.lower):
    groups.setdefault(k[0].upper(), []).append(k)
entries = "".join(
    f'<li class="group"><span class="letter">{L}</span><ul>'
    + "".join(f'<li><a href="#">{e(k)}</a>, <span>{counts[k]}</span></li>' for k in ks)
    + "</ul></li>"
    for L, ks in groups.items()
)

page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sashi Sivramkrishna</title>
<meta name="description" content="Sashi Sivramkrishna, economist and historian: columns, papers, lectures and films on money, the rupee, Modern Money Theory, and the iron, forests and gold of southern India.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,opsz,wght@0,8..60,300..700;1,8..60,300..700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="site.css">
<script>try{{const t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
</head>
<body>
<div class="page">
  <header class="mast grid">
    <a class="home" href="index.html">Sashi Sivramkrishna</a>
    <nav aria-label="Sections"><a href="#writing">Writing</a><a href="#research">Research</a><a href="#lectures">Lectures</a><a href="#films">Films</a><a href="#index">Index</a></nav>
    <button class="theme-toggle" type="button" aria-label="Switch to dark theme"><svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><circle cx="10" cy="10" r="7.25" fill="none" stroke="currentColor" stroke-width="1.25"/><path d="M10 2.75a7.25 7.25 0 0 1 0 14.5z" fill="currentColor"/></svg></button>
  </header>

  <main>
    <section class="spread grid">
      <figure class="portrait"><img src="img/sashi.jpg" width="720" height="1200" alt="Sashi Sivramkrishna sitting at the foot of a tall standing stone in dry open country"></figure>
      <div class="title">
        <h1>Sashi Sivramkrishna</h1>
        <p class="lead">Economist and historian. He writes about how money works, where the rupee came from, and what the iron, forests and gold of southern India tell us about its economic past.</p>
        <nav class="contents" aria-label="Contents">
          <h2>Contents</h2>
          <ul>
            <li><a href="#writing">Writing<span>{len(columns)} columns</span></a></li>
            <li><a href="#research">Research<span>{len(papers)} papers and notes</span></a></li>
            <li><a href="#lectures">Lectures<span>{n_lec} lectures, {hours} hours</span></a></li>
            <li><a href="#films">Films<span>Buchanan’s Journey</span></a></li>
            <li><a href="#index">Index<span>{sum(1 for c in counts.values() if c)} subjects</span></a></li>
          </ul>
        </nav>
      </div>
    </section>

    <section class="section grid" id="writing">
      <header><h2>Writing</h2><p>Columns for Moneycontrol, the Times of India, Deccan Herald, Mint and others, in full.</p><a href="#">All columns</a></header>
      <div class="body">{writing}</div>
    </section>

    <section class="section grid" id="lectures">
      <header><h2>Lectures</h2><p>Macroeconomics from a Modern Money Theory perspective. Every lecture has a transcript.</p><a href="#">All lectures</a></header>
      <div class="body">
        <p class="syllabus-intro">A complete course in {n_lec} short lectures. It starts with what money is, works through fiscal policy, banking and central banks, and ends with crises in other countries read through their sectoral balances.</p>
        <ol class="syllabus">{syl}</ol>
      </div>
    </section>

    <section class="section grid" id="research">
      <header><h2>Research</h2><p>Journal articles, working papers and reviews, each readable as a page.</p><a href="#">All papers</a></header>
      <div class="body chapters">
        <article class="chapter">
          <div class="frame">{plate("forge", "Engraving of Mysore iron furnaces in section and plan")}</div>
          <div><h3>Iron, forests and empire</h3><p>Traditional iron smelting on the Deccan, the charcoal it burned, and the colonial forest laws that ended it.</p>
          <ul class="papers">
            <li><a href="paper.html">Unearthing the roots of colonial forest laws: iron smelting and the state in pre- and early colonial India<i>Economic &amp; Political Weekly</i></a></li>
            <li><a href="paper.html">Production cycles and decline in traditional iron smelting in the Maidan, southern India<i>Environment and History</i></a></li>
            <li><a href="paper.html">Black earth and smelting locations<i>Deccan Herald, 2011</i></a></li>
          </ul></div>
        </article>
        <article class="chapter">
          <div class="frame">{plate("cart", "Engraving of a Mysore bullock cart")}</div>
          <div><h3>Buchanan’s Mysore and the Great Divergence</h3><p>Living standards, farming and gold mining in southern India around 1800, read from Francis Buchanan’s survey.</p>
          <ul class="papers">
            <li><a href="paper.html">Ascertaining living standards in erstwhile Mysore, southern India, from Francis Buchanan’s Journey<i>Journal of the Economic and Social History of the Orient</i></a></li>
            <li><a href="paper.html">George Gunton’s divergent view on the origin of the Great Divergence<i>Essays in Economic &amp; Business History, 2023</i></a></li>
            <li><a href="paper.html">Gold mining institutions in Nilgiri–Wayanad: a historical–institutional perspective<i>Working paper</i></a></li>
          </ul></div>
        </article>
        <article class="chapter">
          <div class="frame">{plate("oil-mill", "Engraving of a sugar mill at Chinapatam worked by two men")}</div>
          <div><h3>Money, the rupee and crises</h3><p>How the rupee became modern money, and country crises read through who saves and who spends.</p>
          <ul class="papers">
            <li><a href="paper.html">India’s failed transition to a gold currency in the 1860s<i>Economic &amp; Political Weekly</i></a></li>
            <li><a href="paper.html">Paradox of plenty: Norway’s macroeconomic policy dilemmas during the oil price crash<i>Journal of Post Keynesian Economics, 2018</i></a></li>
            <li><a href="paper.html">The crux of the Argentine paradox: a sectoral financial balances perspective<i>NMIMS Journal of Economics &amp; Public Policy, 2019</i></a></li>
          </ul></div>
        </article>
      </div>
    </section>

    <section class="section grid" id="films">
      <header><h2>Films</h2><p>Documentaries made while retracing Buchanan’s journey of 1800.</p><a href="#">All films</a></header>
      <div class="body films">
        <div>
          <p>Two centuries after Francis Buchanan surveyed Mysore, Canara and Malabar for the East India Company, Sashi set out to follow his route. The documentaries that came out of it have been screened at international festivals, including the Royal Anthropological Institute’s.</p>
          <blockquote>Although I have done parts of it in bits and pieces, I still have a long way to go.<footer>On retracing Buchanan’s Journey</footer></blockquote>
        </div>
        <figure>{plate("bull", "Engraving of a humped Mysore bull")}<figcaption>Seringapatam bull. Francis Buchanan, <i>A Journey from Madras through the Countries of Mysore, Canara and Malabar</i>, 1807.</figcaption></figure>
      </div>
    </section>

    <section class="section grid" id="index">
      <header><h2>Index</h2><p>Every subject he has written on, with the number of pieces.</p></header>
      <div class="body"><ul class="index">{entries}</ul></div>
    </section>
  </main>

  <footer class="colophon grid">
    <h2>Colophon</h2>
    <div class="text">
      <p>Sashi Sivramkrishna took his MA in economics at the University of Bombay and his PhD at Cornell. He chairs the Foundation to Aid Industrial Recovery in New Delhi and Bengaluru.</p>
      <p>Every piece here links to where it first appeared and is reproduced with his permission. Engravings are from Buchanan’s <i>Journey</i> (1807), digitised by the Wellcome Collection. Set in Source Serif.</p>
    </div>
    <ul class="links"><li><a href="#">YouTube</a></li><li><a href="#">Academia.edu</a></li><li><a href="#">Udemy course</a></li><li><a href="#">Full text for machines</a></li></ul>
  </footer>
</div>
<script>
const btn=document.querySelector(".theme-toggle"),root=document.documentElement;
const dark=()=>(root.dataset.theme||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"))==="dark";
const label=()=>{{btn.setAttribute("aria-label",dark()?"Switch to light theme":"Switch to dark theme")}};
btn.addEventListener("click",()=>{{const n=dark()?"light":"dark";root.dataset.theme=n;try{{localStorage.setItem("theme",n)}}catch(e){{}}label()}});label();
</script>
</body>
</html>
"""
OUT.write_text(page)
print(len(columns), "columns", len(papers), "papers", n_lec, "lectures", sum(1 for c in counts.values() if c), "index terms")
