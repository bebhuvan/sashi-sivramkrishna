"""Direction D, Quiet + Index, third pass (review notes in feedback.md).

One structure ties the page together: the opening carries a numbered contents (I Writing ... V Index) and
every section head repeats its numeral. Everything is typography, set in Newsreader; metadata is italic grey;
indigo is for links and accents only; hairline rules; one 12-column grid with section heads in columns 1-3.
"""

import re
from collections import defaultdict

from content import duration, e, themes
from page import shell

FONTS = "family=Newsreader:ital,opsz,wght@0,6..72,300..600;1,6..72,300..600"

ICON_SEARCH = '<svg viewBox="0 0 20 20" width="19" height="19" aria-hidden="true"><circle cx="8.75" cy="8.75" r="5.5" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="m13 13 4 4" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>'
ICON_THEME = (
    '<svg viewBox="0 0 20 20" width="19" height="19" aria-hidden="true">'
    '<path class="moon" d="M15.5 12.6A6.5 6.5 0 0 1 7.4 4.5a6.5 6.5 0 1 0 8.1 8.1z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/>'
    '<g class="sun" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"><circle cx="10" cy="10" r="3.4"/>'
    '<path d="M10 2.5v1.6M10 15.9v1.6M2.5 10h1.6M15.9 10h1.6M4.7 4.7l1.1 1.1M14.2 14.2l1.1 1.1M4.7 15.3l1.1-1.1M14.2 5.8l1.1-1.1"/></g></svg>'
)

ROMAN = ["I", "II", "III", "IV", "V"]
SECTIONS = [("writing", "Writing"), ("lectures", "Lectures"), ("films", "Films"), ("research", "Research"), ("index", "Index")]

CSS = """
:root{
  --bg:#ffffff; --bg-2:#f5f5f8; --ink:#14151c; --ink-2:#464855; --ink-3:#6b6d7a; --rule:#e7e7ed; --rule-2:#cfd0d9;
  --accent:#2c3c96; --accent-2:#8f9bd6; --accent-soft:rgba(44,60,150,.10);
  --serif:"Newsreader",Georgia,serif; --head:72px; color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#0f1016; --bg-2:#181922; --ink:#ecebe6; --ink-2:#b7b7c0; --ink-3:#8e8f9b; --rule:#24252f; --rule-2:#383a47;
  --accent:#9cadff; --accent-2:#56609a; --accent-soft:rgba(156,173,255,.14); color-scheme:dark}}
:root[data-theme="dark"]{
  --bg:#0f1016; --bg-2:#181922; --ink:#ecebe6; --ink-2:#b7b7c0; --ink-3:#8e8f9b; --rule:#24252f; --rule-2:#383a47;
  --accent:#9cadff; --accent-2:#56609a; --accent-soft:rgba(156,173,255,.14); color-scheme:dark}

*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-padding-top:calc(var(--head) + 16px)}
@media (prefers-reduced-motion:no-preference){html{scroll-behavior:smooth}}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--serif);font-size:18px;line-height:1.55;
  font-optical-sizing:auto;-webkit-font-smoothing:antialiased;font-variant-numeric:oldstyle-nums proportional-nums;transition:background .4s,color .4s}
main{overflow-x:clip}
a{color:inherit;text-decoration:none}
h1,h2,h3,p,ul,ol,figure,dl,dd{margin:0}
h1,h2,h3{font-weight:400}
ul,ol{list-style:none;padding:0}
img{display:block;max-width:100%}
button{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer}
::selection{background:var(--accent-soft)}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px;border-radius:2px}

.meta{font-style:italic;color:var(--ink-3);font-size:15px;line-height:1.45}
.go{font-style:italic;color:var(--accent);font-size:16px}
.go::after{content:"\\00a0→";font-style:normal;display:inline-block;transition:transform .25s}
.go:hover::after{transform:translateX(4px)}
.lining{font-variant-numeric:lining-nums tabular-nums}

.page{max-width:74rem;margin:0 auto;padding-inline:clamp(20px,4vw,48px)}
.grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));column-gap:clamp(16px,2vw,32px)}
.sub{display:grid;grid-template-columns:repeat(9,minmax(0,1fr));column-gap:clamp(16px,2vw,32px)}

/* masthead: sticky, gains a hairline once the page scrolls */
.mast{position:sticky;top:0;z-index:30;background:color-mix(in srgb,var(--bg) 90%,transparent);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);
  border-bottom:1px solid transparent;transition:border-color .3s,background .4s}
.mast.scrolled{border-bottom-color:var(--rule)}
.mast .grid{height:var(--head);align-items:center}
.mast .name{grid-column:1/4;font-size:17px;font-weight:500;letter-spacing:-.005em}
.mast nav{grid-column:4/10;display:flex;gap:28px;font-size:16px;color:var(--ink-3)}
.mast nav a{position:relative;padding:6px 0;transition:color .2s}
.mast nav a:hover,.mast nav a[aria-current]{color:var(--ink)}
.mast nav a::after{content:"";position:absolute;left:0;right:0;bottom:1px;height:1px;background:var(--accent);transform:scaleX(0);transform-origin:left;transition:transform .3s}
.mast nav a:hover::after,.mast nav a[aria-current]::after{transform:scaleX(1)}
.tools{grid-column:10/13;justify-self:end;display:flex;gap:4px;margin-right:-8px}
.icon{display:grid;place-items:center;width:38px;height:38px;border-radius:50%;color:var(--ink-2);transition:color .2s,background .2s}
.icon:hover{color:var(--accent);background:var(--accent-soft)}
.icon .sun{display:none}
:root[data-theme="dark"] .icon .sun{display:inline}:root[data-theme="dark"] .icon .moon{display:none}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .icon .sun{display:inline}:root:not([data-theme="light"]) .icon .moon{display:none}}
@media (max-width:900px){.mast .name{grid-column:1/9}.mast nav{display:none}.tools{grid-column:9/13}}

/* opening: a title page */
.open{padding-block:clamp(40px,7vh,88px) 0;align-items:stretch}
.open .words{grid-column:1/9;display:flex;flex-direction:column}
.open .role{font-style:italic;color:var(--ink-3);font-size:18px}
.open h1{font-size:clamp(3.2rem,7.4vw,6.6rem);line-height:.94;font-weight:300;letter-spacing:-.04em;font-variation-settings:"opsz" 72;margin:18px 0 0 -.05em}
.open h1 span{display:block}
.open .lede{font-size:clamp(19px,1.7vw,22px);line-height:1.5;color:var(--ink-2);max-width:31rem;margin-top:32px}
.open figure{grid-column:9/13;position:relative;min-height:440px;overflow:hidden;border-radius:2px;background:var(--bg-2)}
.open figure img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:48% 64%;filter:saturate(.85)}
.toc{margin-top:auto;padding-top:48px;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));column-gap:20px}
.toc a{display:block;border-top:1px solid var(--rule-2);padding-top:12px;transition:border-color .3s}
.toc .n{display:block;font-style:italic;font-size:14px;color:var(--accent)}
.toc .t{display:block;font-size:20px;line-height:1.25;margin-top:2px;transition:color .2s}
.toc .c{display:block;font-style:italic;font-size:14px;color:var(--ink-3);margin-top:2px}
.toc a:hover{border-top-color:var(--accent)}
:root[data-theme="dark"] .open figure img,:root[data-theme="dark"] .films img{filter:saturate(.8) brightness(.88)}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .open figure img,:root:not([data-theme="light"]) .films img{filter:saturate(.8) brightness(.88)}}
.toc a:hover .t{color:var(--accent)}
@media (max-width:900px){.open .words,.open figure{grid-column:1/-1}.open figure{order:-1;min-height:0;aspect-ratio:4/3;margin-bottom:32px}.toc{grid-template-columns:repeat(2,minmax(0,1fr));row-gap:16px}}
@media (prefers-reduced-motion:no-preference){
  .rise{animation:rise .9s cubic-bezier(.2,.7,.2,1) both}
  .rise:nth-child(2){animation-delay:.08s}.rise:nth-child(3){animation-delay:.16s}.rise:nth-child(4){animation-delay:.24s}
  .open figure.rise{animation-delay:.12s}
  @keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}}

/* sections: the head stays in view while its section passes */
.sec{margin-top:clamp(112px,12vw,160px);border-top:1px solid var(--rule-2);padding-top:28px}
.head{grid-column:1/4;position:sticky;top:calc(var(--head) + 24px);align-self:start}
.head .n{font-style:italic;color:var(--accent);font-size:16px}
.head h2{font-size:clamp(30px,2.8vw,38px);line-height:1.05;font-weight:350;letter-spacing:-.02em;font-variation-settings:"opsz" 60;margin-top:2px}
.head p{margin-top:14px;max-width:14rem}
.head .go{display:inline-block;margin-top:18px}
.body{grid-column:4/13}
@media (max-width:900px){.head{grid-column:1/-1;position:static;margin-bottom:36px}.head p{max-width:30rem}.body{grid-column:1/-1}}

/* I. Writing: the latest leads, then the archive by year */
.lead{grid-column:1/6;display:block}
.lead h3{font-size:clamp(1.7rem,2.6vw,2.25rem);line-height:1.14;letter-spacing:-.015em;margin:8px 0 14px;font-variation-settings:"opsz" 60;text-wrap:balance;transition:color .2s}
.lead p{font-size:18px;color:var(--ink-2)}
.follow{grid-column:6/10}
.follow a{display:block;padding-bottom:22px}
.follow a+a{border-top:1px solid var(--rule);padding-top:20px}
.follow h3{font-size:20px;line-height:1.25;margin-top:6px;text-wrap:balance;transition:color .2s}
.lead:hover h3,.follow a:hover h3{color:var(--accent)}
@media (max-width:900px){.lead,.follow{grid-column:1/-1}.follow{margin-top:36px}}
.years{margin-top:72px}
.year{padding:22px 0 26px;border-top:1px solid var(--rule)}
.year .y{grid-column:1/3;font-size:34px;line-height:1;font-weight:300;letter-spacing:-.02em;color:var(--ink-3);font-variant-numeric:lining-nums;font-variation-settings:"opsz" 60}
.year ul{grid-column:3/10}
.year li a{display:block;padding:7px 0}
.year li .t{font-size:18px;line-height:1.35;transition:color .2s}
.year li .meta{display:block;font-size:14px}
.year li a:hover .t{color:var(--accent)}
.year .go{display:inline-block;margin-top:8px;font-size:15px}
.earlier{grid-column:3/10;font-size:16px;color:var(--ink-3);font-style:italic}
.earlier a{font-style:normal;color:var(--ink-2);margin-left:12px;white-space:nowrap}
.earlier a sup{font-style:italic;font-size:11px;color:var(--ink-3);margin-left:2px}
.earlier a:hover{color:var(--accent)}
@media (max-width:640px){.year .y{grid-column:1/-1;margin-bottom:10px;font-size:28px}.year ul,.earlier{grid-column:1/-1}}

/* II. Lectures: a course map */
.intro{font-size:20px;line-height:1.5;color:var(--ink-2);max-width:36rem;margin-bottom:40px}
.map{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 clamp(16px,2vw,32px);counter-reset:part}
.map li{border-top:1px solid var(--rule)}
.map a{display:grid;grid-template-columns:3.25rem 1fr;column-gap:12px;padding:18px 0 22px;align-items:start}
.map .n{font-size:44px;line-height:.9;font-weight:300;color:var(--accent-2);font-variant-numeric:lining-nums;font-variation-settings:"opsz" 72;transition:color .3s}
.map .t{font-size:21px;line-height:1.25;transition:color .2s}
.map .meta{display:block;margin-top:6px}
.map a:hover .n{color:var(--accent)}
.map a:hover .t{color:var(--accent)}
.map .begin{display:flex;flex-direction:column;justify-content:center;gap:8px;padding:22px 0 22px 4.0625rem}
.map .begin a{display:inline;padding:0}
@media (max-width:640px){.map{grid-template-columns:1fr}.map .begin{padding-left:0}}

/* III. Films */
.film-lead{display:grid;grid-template-columns:repeat(9,minmax(0,1fr));column-gap:clamp(16px,2vw,32px);align-items:end}
.film-lead .im{grid-column:1/6;overflow:hidden;border-radius:2px}
.film-lead img{width:100%;aspect-ratio:3/2;object-fit:cover}
.film-lead .txt{grid-column:6/10;padding-bottom:4px}
.film-lead h3{font-size:clamp(1.5rem,2.2vw,1.95rem);line-height:1.15;margin:6px 0 12px;text-wrap:balance;transition:color .2s}
.film-lead p{font-size:16px;color:var(--ink-2)}
.film-lead .go{display:inline-block;margin-top:16px}
.film-row{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:clamp(16px,2vw,32px);margin-top:48px}
.film-row .im{overflow:hidden;border-radius:2px}
.film-row img{width:100%;aspect-ratio:3/2;object-fit:cover}
.film-row h3{font-size:17px;line-height:1.3;margin-top:12px;transition:color .2s}
.films img{filter:saturate(.75);transition:filter .6s,transform 1s cubic-bezier(.2,.7,.2,1)}
.films a:hover img{filter:none;transform:scale(1.03)}
.films a:hover h3{color:var(--accent)}
@media (max-width:900px){.film-lead .im,.film-lead .txt{grid-column:1/-1}.film-lead .txt{margin-top:16px}.film-row{grid-template-columns:repeat(2,minmax(0,1fr))}}

/* IV. Research: three themes */
.theme{padding:28px 0 32px;border-top:1px solid var(--rule)}
.theme:first-child{border-top:0;padding-top:4px}
.theme .plate{grid-column:1/3;height:120px;background:var(--accent);opacity:.8;-webkit-mask:var(--src) left top/contain no-repeat;mask:var(--src) left top/contain no-repeat}
.theme .txt{grid-column:3/10}
.theme h3{font-size:23px;line-height:1.2}
.theme .lede{font-size:16px;color:var(--ink-2);margin-top:6px;max-width:34rem}
.theme ul{margin-top:16px}
.theme li a{display:block;padding:6px 0}
.theme li .t{font-size:17px;line-height:1.35;transition:color .2s}
.theme li .meta{display:block;font-size:14px}
.theme li a:hover .t{color:var(--accent)}
@media (max-width:640px){.theme .plate{grid-column:1/-1;height:72px;margin-bottom:16px}.theme .txt{grid-column:1/-1}}

/* V. Index: a book's index, with leaders */
.index{columns:2;column-gap:clamp(24px,4vw,56px)}
.index a{display:flex;align-items:baseline;gap:8px;padding:6px 0;break-inside:avoid;font-size:17px}
.index .name{transition:color .2s}
.index .dots{flex:1;border-bottom:1px dotted var(--rule-2);transform:translateY(-4px);min-width:16px}
.index .c{font-size:15px;color:var(--ink-3);font-variant-numeric:lining-nums tabular-nums}
.index a:hover .name{color:var(--accent)}
@media (max-width:640px){.index{columns:1}}

/* colophon */
footer{margin-top:clamp(120px,13vw,176px);padding-bottom:120px}
footer .grid{border-top:1px solid var(--ink);padding-top:28px;row-gap:16px}
footer .name{grid-column:1/4;font-size:17px;font-weight:500}
footer p{grid-column:4/10;max-width:34rem;color:var(--ink-3);font-size:16px}
footer ul{grid-column:10/13;display:flex;flex-direction:column;gap:2px;font-size:16px;color:var(--ink-2)}
footer a:hover{color:var(--accent)}
@media (max-width:900px){footer .name,footer p,footer ul{grid-column:1/-1}footer ul{flex-direction:row;flex-wrap:wrap;gap:4px 20px}}

/* reading page: one column, centred */
.progress{position:fixed;left:0;top:0;height:2px;width:100%;background:var(--accent);transform-origin:left;transform:scaleX(0);z-index:40}
.col{max-width:38rem;margin:0 auto}
.r-head{padding-block:clamp(48px,9vh,104px) 0}
.r-head .kick{font-style:italic;font-size:16px;color:var(--ink-3)}
.r-head .kick a{color:var(--accent)}
.r-head h1{font-size:clamp(2.4rem,5.6vw,3.5rem);line-height:1.06;font-weight:350;letter-spacing:-.028em;font-variation-settings:"opsz" 72;margin-top:14px;text-wrap:balance}
.r-head .dek{margin-top:20px;font-size:clamp(19px,1.8vw,22px);line-height:1.45;color:var(--ink-2);font-style:italic}
.byline{display:flex;flex-wrap:wrap;gap:4px 10px;margin-top:32px;padding-block:14px;border-block:1px solid var(--rule);font-size:15px;color:var(--ink-3)}
.byline b{font-weight:500;color:var(--ink)}
.byline span+span::before{content:"·";margin-right:10px;color:var(--rule-2)}
.prose{margin-top:40px;font-size:20px;line-height:1.62}
.prose p+p{margin-top:1em}
@supports (initial-letter:2){.prose>p:first-child::first-letter{initial-letter:2;font-weight:500;margin-right:.1em;color:var(--ink)}}
.end{margin-top:56px;padding-top:24px;border-top:1px solid var(--rule)}
.end dl{display:grid;grid-template-columns:7.5rem 1fr;gap:10px 20px;font-size:16px}
.end dt{font-style:italic;color:var(--ink-3)}
.end dd a{color:var(--accent)}
.end .next{margin-top:64px}
.end .next h2{font-size:28px;font-weight:350;letter-spacing:-.015em;margin-bottom:12px}
.end .next a{display:block;padding:10px 0;border-top:1px solid var(--rule)}
.end .next .t{font-size:19px;line-height:1.3;transition:color .2s}
.end .next .meta{display:block}
.end .next a:hover .t{color:var(--accent)}
@media (max-width:640px){.end dl{grid-template-columns:1fr;gap:2px}.end dd{margin-bottom:10px}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

MAST_JS = """<script>
const mast=document.querySelector(".mast");
addEventListener("scroll",()=>mast.classList.toggle("scrolled",scrollY>8),{passive:true});
addEventListener("keydown",ev=>{if(ev.key==="/"&&!/^(INPUT|TEXTAREA)$/.test(ev.target.tagName)){ev.preventDefault()}});
</script>"""


def smart(s):
    """Typographic apostrophes and quotes for display."""
    s = re.sub(r"(?<=\w)'(?=\w)", "’", s)
    s = re.sub(r"(^|[\s(“])'", r"\1‘", s)
    return s.replace("'", "’")


def t(s):
    return e(smart(str(s)))


def tidy_prose(html):
    """Display-only fixes the real build also needs: rejoin a paragraph split at a PDF page break, curly apostrophes."""
    html = re.sub(r"([^.?!:;”’\"])</p>\s*<p>\s*(?=[a-z])", r"\1 ", html)
    return re.sub(r">([^<]+)<", lambda m: ">" + smart(m.group(1)) + "<", html)


def _where(*parts):
    return ", ".join(p for p in parts if p)


def _sentences(text, limit):
    out = ""
    for part in text.replace("\n", " ").split(". "):
        nxt = (out + " " + part.rstrip(".") + ".").strip()
        if out and len(nxt) > limit:
            break
        out = nxt
    return out


def _mast(current=""):
    nav = "".join(f'<a href="index.html#{k}"{" aria-current=page" if current == k else ""}>{n}</a>' for k, n in SECTIONS[:4])
    return f"""<header class="mast"><div class="page grid">
  <a class="name" href="index.html">Sashi Sivramkrishna</a>
  <nav aria-label="Sections">{nav}</nav>
  <div class="tools"><a class="icon" href="#" aria-label="Search (press /)" title="Search (press /)">{ICON_SEARCH}</a><button class="icon" type="button" data-theme-toggle>{ICON_THEME}</button></div>
</div></header>"""


FOOT = """<footer class="page"><div class="grid"><span class="name">Sashi Sivramkrishna</span>
<p>Economist and historian. MA in economics, University of Bombay; PhD, Cornell. Every piece here links to where it first appeared and is reproduced with his permission. Engravings from Francis Buchanan’s <i>Journey</i> (1807). Set in Newsreader.</p>
<ul><li><a href="#">YouTube</a></li><li><a href="#">Academia.edu</a></li><li><a href="#">Udemy course</a></li><li><a href="#">Feed</a></li><li><a href="#">Full text for machines</a></li></ul></div></footer>"""


def _section(i, desc, go, body):
    sid, title = SECTIONS[i]
    link = f'<a class="go" href="#">{go}</a>' if go else ""
    return f"""<section class="page" id="{sid}" aria-labelledby="h-{sid}"><div class="grid sec">
  <header class="head"><span class="n">{ROMAN[i]}</span><h2 id="h-{sid}">{title}</h2><p class="meta">{desc}</p>{link}</header>
  <div class="body">{body}</div>
</div></section>"""


def home(d):
    c = d["counts"]
    total = sum(p["seconds"] for p in d["course"])

    toc_items = [
        (f"{c['writing']} pieces"),
        (f"{c['lectures']} lectures"),
        (f"{c['films']} films"),
        (f"{c['research']} papers"),
        (f"{c['subjects']} subjects"),
    ]
    toc = "".join(
        f'<li><a href="#{sid}"><span class="n">{ROMAN[i]}</span><span class="t">{title}</span><span class="c">{toc_items[i]}</span></a></li>'
        for i, (sid, title) in enumerate(SECTIONS)
    )

    # I. Writing
    lead, *follow = d["latest"]
    follow_html = "".join(
        f'<a href="essay.html"><span class="meta">{t(w["venue"])}, {t(w["date_text"])}</span><h3>{t(w["title"])}</h3></a>'
        for w in follow
    )
    shown = {w["title"] for w in d["latest"]}
    by_year = defaultdict(list)
    for w in d["archive"]:
        if w["kind"] in ("column", "note", "book_review") and w["title"] not in shown:
            by_year[w["year"]].append(w)
    years = sorted(by_year, reverse=True)
    blocks = ""
    for y in years[:3]:
        ws = by_year[y]
        items = "".join(
            f'<li><a href="essay.html"><span class="t">{t(w["title"])}</span><span class="meta">{t(_where(w["venue"], w["date_text"].rsplit(" ", 1)[0]))}</span></a></li>'
            for w in ws[:4]
        )
        rest = f'<a class="go" href="#">{len(ws) - 4} more from {y}</a>' if len(ws) > 4 else ""
        blocks += f'<div class="year sub"><span class="y">{y}</span><ul>{items}{rest and f"<li>{rest}</li>"}</ul></div>'
    earlier = "".join(f'<a href="#">{y}<sup>{len(by_year[y])}</sup></a>' for y in years[3:])
    writing = f"""<div class="sub"><a class="lead" href="essay.html"><span class="meta">{t(lead["venue"])}, {t(lead["date_text"])}</span><h3>{t(lead["title"])}</h3><p>{t(lead["standfirst"])}</p></a>
  <div class="follow">{follow_html}</div></div>
<div class="years">{blocks}<div class="year sub"><span class="y" aria-hidden="true"></span><p class="earlier">Earlier {earlier}</p></div></div>"""

    # II. Lectures
    parts = "".join(
        f'<li><a href="#"><span class="n">{p["part"]}</span><span><span class="t">{t(p["title"])}</span><span class="meta">{p["n"]} lecture{"s" if p["n"] != 1 else ""}, {duration(p["seconds"])}</span></span></a></li>'
        for p in d["course"]
    )
    lectures = f"""<p class="intro">A complete course in macroeconomics from a Modern Money Theory perspective. It starts with what money is, works through fiscal policy, banking and central banks, and ends with crises in other countries read through their sectoral balances.</p>
<ol class="map">{parts}<li class="begin"><a class="go" href="#">Start with the first lecture</a><a class="go" href="#">Take it as a course on Udemy</a></li></ol>"""

    # III. Films
    f0, *fr = d["films"]
    row = "".join(
        f'<a href="#"><div class="im"><img src="../img/{f["key"]}.webp" alt="" loading="lazy"></div><h3>{t(f["title"])}</h3><span class="meta">{t(f["kind"])}{", " + str(f["year"]) if f["year"] else ""}, {f["minutes"]} min</span></a>'
        for f in fr
    )
    films = f"""<div class="films">
  <a class="film-lead" href="#"><div class="im"><img src="../img/{f0["key"]}.webp" alt="A still from {t(f0["title"])}"></div>
    <div class="txt"><span class="meta">{t(f0["kind"])}, {f0["year"]}</span><h3>{t(f0["title"])}</h3><p>{t(_sentences(f0["synopsis"], 230))}</p><span class="go">Watch the trailer</span></div></a>
  <div class="film-row">{row}</div>
</div>"""

    # IV. Research
    research = "".join(
        f"""<div class="theme sub"><div class="plate" style="--src:url(../img/{th["plate"]}.png)" aria-hidden="true"></div><div class="txt">
  <h3>{t(th["title"])}</h3><p class="lede">{t(th["lede"])}</p>
  <ul>{"".join(f'<li><a href="essay.html"><span class="t">{t(w["title"])}</span><span class="meta">{t(w["venue"])}, {w["year"]}</span></a></li>' for w in th["works"][:2])}</ul>
</div></div>"""
        for th in themes(d)
    )

    # V. Index
    subjects = sorted(d["subjects"], key=lambda x: re.sub(r"^The ", "", x[0]).lower())
    index = (
        '<div class="index">'
        + "".join(
            f'<a href="#"><span class="name">{t(s)}</span><span class="dots" aria-hidden="true"></span><span class="c">{n}</span></a>'
            for s, n in subjects
        )
        + "</div>"
    )

    body = f"""
{_mast()}
<main>
<div class="page"><div class="grid open">
  <div class="words">
    <p class="role rise">Economist and historian</p>
    <h1 class="rise"><span>Sashi</span><span>Sivramkrishna</span></h1>
    <p class="lede rise">He writes about how money works, where the rupee came from, and what the iron, forests and gold of southern India tell us about its past.</p>
    <nav class="rise" aria-label="Contents"><ol class="toc">{toc}</ol></nav>
  </div>
  <figure class="rise"><img src="../img/sashi.webp" alt="Sashi Sivramkrishna at the foot of a standing stone"></figure>
</div></div>

{_section(0, "Columns for Moneycontrol, The Wire, Mint, Deccan Herald and others, each in full.", f"All {c['writing']} pieces", writing)}
{_section(1, f"{c['lectures']} short lectures, {duration(total)}. Every one has a full transcript.", "All lectures", lectures)}
{_section(2, "Documentaries on the history and people of southern India, and a new docufiction.", "All films", films)}
{_section(3, "Journal articles and working papers, each readable as a page.", f"All {c['research']} papers", research)}
{_section(4, "Every subject he has written on, with the number of pieces.", None, index)}
</main>
{FOOT}"""
    return shell(
        title="Sashi Sivramkrishna · D", fonts=FONTS, css=CSS, body=body, current="d", page="index.html", extra_js=MAST_JS
    )


def essay(d):
    w = d["essay"]
    subjects = ", ".join(f'<a href="#">{t(s)}</a>' for s in w["subjects"])
    nxt = "".join(
        f'<a href="#"><span class="t">{t(r["title"])}</span><span class="meta">{t(r["venue"])}, {t(r["date_text"])}</span></a>'
        for r in d["recent"][:3]
    )
    body = f"""
<div class="progress" aria-hidden="true"></div>
{_mast("writing")}
<main class="page"><div class="col">
<header class="r-head">
  <p class="kick"><a href="index.html#writing">Column</a> in <i>{t(w["venue"])}</i></p>
  <h1>{t(w["title"])}</h1>
  <p class="dek">{t(w["standfirst"])}</p>
  <p class="byline"><span><b>Sashi Sivramkrishna</b></span><span class="lining">{t(w["date_text"])}</span><span>{w["minutes"]} minute read</span></p>
</header>
<article class="prose">{tidy_prose(w["prose"])}</article>
<div class="end">
  <dl>
    <dt>First published</dt><dd><i>{t(w["venue"])}</i>, {t(w["date_text"])}</dd>
    <dt>Filed under</dt><dd>{subjects}</dd>
    <dt>Cite as</dt><dd>Sashi Sivramkrishna. “{t(w["title"])}.” <i>{t(w["venue"])}</i>, {t(w["date_text"])}. <a href="#">Copy</a></dd>
  </dl>
  <div class="next"><h2>Read next</h2>{nxt}</div>
</div>
</div></main>
{FOOT}"""
    js = (
        MAST_JS
        + """<script>const pr=document.querySelector(".progress"),art=document.querySelector(".prose");
addEventListener("scroll",()=>{const r=art.getBoundingClientRect(),k=Math.max(0,Math.min(1,-r.top/(r.height-innerHeight*.6)));pr.style.transform="scaleX("+k+")"},{passive:true})</script>"""
    )
    return shell(title=f"{smart(w['title'])} · D", fonts=FONTS, css=CSS, body=body, current="d", page="essay.html", extra_js=js)
