"""Direction B, Editorial: a modern magazine. Instrument Serif display, Inter for the interface, Source Serif 4 to read."""

from content import e, hm
from page import shell

FONTS = "family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400"

TOGGLE = '<button class="toggle" type="button" data-theme-toggle><svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><circle cx="10" cy="10" r="7.25" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M10 2.75a7.25 7.25 0 0 1 0 14.5z" fill="currentColor"/></svg></button>'

CSS = """
:root{
  --bg:#ffffff; --bg-2:#f4f4f7; --ink:#111218; --ink-2:#464854; --ink-3:#6b6d79; --rule:#e6e6ec;
  --accent:#2f3fb0; --band:#141a52; --band-ink:#f2f3ff; --band-2:#a8b2ff;
  --display:"Instrument Serif",Georgia,serif; --sans:"Inter",system-ui,sans-serif; --text:"Source Serif 4",Georgia,serif;
  color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#0b0c14; --bg-2:#14162280; --ink:#f1f1f4; --ink-2:#b9bac6; --ink-3:#8b8d9b; --rule:#23252f;
  --accent:#9fabff; --band:#151b4d; --band-ink:#f2f3ff; --band-2:#a8b2ff; color-scheme:dark}}
:root[data-theme="dark"]{
  --bg:#0b0c14; --bg-2:#141622; --ink:#f1f1f4; --ink-2:#b9bac6; --ink-3:#8b8d9b; --rule:#23252f;
  --accent:#9fabff; --band:#151b4d; --band-ink:#f2f3ff; --band-2:#a8b2ff; color-scheme:dark}

*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);font-size:16px;line-height:1.55;-webkit-font-smoothing:antialiased;transition:background .4s,color .4s}
a{color:inherit;text-decoration:none}
h1,h2,h3,p,ul,ol,figure{margin:0}
ul,ol{list-style:none;padding:0}
img{display:block;max-width:100%}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px}

.page{max-width:84rem;margin:0 auto;padding:0 clamp(16px,4vw,48px)}
.grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));column-gap:clamp(16px,2vw,32px)}

.top{display:flex;align-items:center;justify-content:space-between;padding:22px 0;border-bottom:1px solid var(--rule)}
.mark{font-family:var(--display);font-size:26px;letter-spacing:-.01em;line-height:1}
.top nav{display:flex;align-items:center;gap:28px;font-size:14px;font-weight:500;color:var(--ink-2)}
.top nav a:hover,.top nav a[aria-current]{color:var(--ink)}
.search{display:inline-flex;gap:8px;align-items:center;padding:7px 12px;border:1px solid var(--rule);border-radius:999px;color:var(--ink-3)}
.search kbd{font:500 11px var(--sans);border:1px solid var(--rule);border-radius:4px;padding:1px 5px}
.toggle{background:none;border:0;color:var(--ink-2);cursor:pointer;display:grid;padding:6px;margin:-6px}
@media (max-width:760px){.top nav a.sec{display:none}.search span,.search kbd{display:none}}

/* hero: the name set huge, portrait facing */
.hero{padding:clamp(32px,6vw,72px) 0 clamp(48px,7vw,96px);align-items:end}
.hero .left{grid-column:1/8}
.hero .role{font-size:14px;font-weight:500;letter-spacing:.08em;text-transform:uppercase;color:var(--accent)}
.hero h1{font-family:var(--display);font-weight:400;font-size:clamp(3.4rem,7.6vw,8.25rem);line-height:.88;letter-spacing:-.035em;margin:20px 0 0 -.04em}
.hero h1 em{font-style:italic;display:block;padding-left:.35em}
.hero .lead{font-size:clamp(18px,1.6vw,21px);line-height:1.5;color:var(--ink-2);max-width:32rem;margin-top:36px}
.stats{display:flex;gap:clamp(20px,3.5vw,48px);margin-top:40px;flex-wrap:wrap}
.stats a{display:block}
.stats b{display:block;font-family:var(--display);font-weight:400;font-size:clamp(2.4rem,4vw,3.4rem);line-height:1;font-variant-numeric:lining-nums}
.stats span{font-size:13px;color:var(--ink-3);font-weight:500}
.stats a:hover b{color:var(--accent)}
.hero .photo{grid-column:8/13;position:relative;aspect-ratio:4/5;overflow:hidden;border-radius:4px;background:var(--bg-2)}
.hero .photo img{width:100%;height:100%;object-fit:cover;object-position:50% 60%;transform:scale(1.06);animation:settle 1.6s cubic-bezier(.2,.7,.2,1) forwards}
@keyframes settle{to{transform:scale(1)}}
.hero .photo figcaption{position:absolute;left:14px;bottom:12px;font-size:12px;color:#fff;opacity:.85;text-shadow:0 1px 6px rgba(0,0,0,.5)}
@media (max-width:860px){.hero .left,.hero .photo{grid-column:1/-1}.hero .photo{margin-top:40px;aspect-ratio:4/3}}

/* section heads */
.sec-head{display:flex;justify-content:space-between;align-items:end;gap:24px;padding:20px 0 32px;border-top:1px solid var(--ink)}
.sec-head h2{font-family:var(--display);font-weight:400;font-size:clamp(2.4rem,4.5vw,3.75rem);line-height:1;letter-spacing:-.02em}
.sec-head h2 span{font-family:var(--sans);font-size:13px;font-weight:500;color:var(--ink-3);letter-spacing:.04em;vertical-align:super;margin-left:10px}
.sec-head a{font-size:14px;font-weight:500;white-space:nowrap}
.sec-head a:hover{color:var(--accent)}
section{padding:clamp(56px,8vw,112px) 0 0}

/* writing: one lead story, two beside it, then a quiet list */
.stories{row-gap:40px}
.lead-story{grid-column:1/7}
.side-story{grid-column:span 3;border-left:1px solid var(--rule);padding-left:clamp(16px,2vw,32px)}
.kick{font-size:13px;font-weight:500;color:var(--ink-3);letter-spacing:.01em}
.kick i{font-style:normal;color:var(--accent)}
.lead-story h3{font-family:var(--display);font-weight:400;font-size:clamp(2rem,3.4vw,3rem);line-height:1.04;letter-spacing:-.015em;margin:14px 0 16px;text-wrap:balance}
.lead-story p{font-family:var(--text);font-size:19px;line-height:1.55;color:var(--ink-2)}
.side-story h3{font-family:var(--display);font-weight:400;font-size:clamp(1.5rem,2vw,1.85rem);line-height:1.1;margin:12px 0 12px;text-wrap:balance}
.side-story p{font-family:var(--text);font-size:16px;line-height:1.5;color:var(--ink-2)}
.stories a:hover h3{color:var(--accent)}
@media (max-width:960px){.lead-story{grid-column:1/-1}.side-story{grid-column:span 6;border:0;padding:0}}
@media (max-width:600px){.side-story{grid-column:1/-1}}
.rows{margin-top:56px;columns:2;column-gap:clamp(16px,4vw,64px)}
.rows li{break-inside:avoid}
.rows a{display:grid;grid-template-columns:1fr auto;gap:16px;padding:14px 0;border-top:1px solid var(--rule);align-items:baseline}
.rows .t{font-family:var(--text);font-size:17px;line-height:1.35}
.rows time{font-size:13px;color:var(--ink-3);font-variant-numeric:tabular-nums;white-space:nowrap}
.rows a:hover .t{color:var(--accent)}
@media (max-width:760px){.rows{columns:1}}

/* lectures: an indigo band, edge to edge */
.band{background:var(--band);color:var(--band-ink);margin-top:clamp(72px,10vw,128px);padding:clamp(56px,8vw,104px) 0}
.band .sec-head{border-color:var(--band-ink)}
.band .sec-head span,.band .muted{color:var(--band-2)}
.band .intro{grid-column:1/5;font-family:var(--text);font-size:20px;line-height:1.5;opacity:.9}
.band .intro a{display:inline-block;margin-top:24px;font-family:var(--sans);font-size:14px;font-weight:600;border:1px solid var(--band-ink);border-radius:999px;padding:10px 18px}
.band .intro a:hover{background:var(--band-ink);color:var(--band)}
.parts{grid-column:6/13}
.parts li{display:grid;grid-template-columns:2.5rem 1fr 7rem 3.2rem;gap:16px;align-items:center;padding:14px 0;border-top:1px solid rgba(255,255,255,.16)}
.parts .n{font-family:var(--display);font-size:24px;color:var(--band-2)}
.parts .t{font-family:var(--display);font-size:clamp(20px,2vw,26px);line-height:1.1}
.parts .bar{height:2px;background:rgba(255,255,255,.14);position:relative}
.parts .bar i{position:absolute;inset:0 auto 0 0;background:var(--band-2);width:var(--w);transform-origin:left;transform:scaleX(0);transition:transform 1.2s cubic-bezier(.2,.7,.2,1)}
.parts.on .bar i{transform:scaleX(1)}
.parts li:nth-child(2) i{transition-delay:.08s}.parts li:nth-child(3) i{transition-delay:.16s}.parts li:nth-child(4) i{transition-delay:.24s}.parts li:nth-child(5) i{transition-delay:.32s}.parts li:nth-child(6) i{transition-delay:.4s}.parts li:nth-child(7) i{transition-delay:.48s}
.parts .h{font-size:13px;text-align:right;font-variant-numeric:tabular-nums;color:var(--band-2)}
@media (max-width:900px){.band .intro,.parts{grid-column:1/-1}.parts{margin-top:40px}.parts li{grid-template-columns:2rem 1fr 3.2rem}.parts .bar{display:none}}

/* films */
.films{row-gap:32px}
.film-lead{grid-column:1/8}
.film-lead img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:4px}
.film-lead h3{font-family:var(--display);font-weight:400;font-size:clamp(2rem,3vw,2.75rem);line-height:1.05;margin:18px 0 10px}
.film-lead p{font-family:var(--text);font-size:17px;color:var(--ink-2);max-width:36rem}
.film-more{grid-column:8/13;display:grid;grid-template-columns:1fr 1fr;gap:24px 20px;align-content:start}
.film-more img{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:3px;transition:transform .6s cubic-bezier(.2,.7,.2,1)}
.film-more a{display:block;overflow:hidden}
.film-more a:hover img{transform:scale(1.03)}
.film-more h3{font-family:var(--display);font-weight:400;font-size:20px;line-height:1.15;margin-top:10px}
.films a:hover h3{color:var(--accent)}
@media (max-width:900px){.film-lead,.film-more{grid-column:1/-1}}

/* research with engravings */
.papers{row-gap:48px}
.paper{grid-column:span 4;display:block}
.paper .plate{height:200px;background:var(--accent);-webkit-mask:var(--src) left bottom/contain no-repeat;mask:var(--src) left bottom/contain no-repeat;margin-bottom:24px;opacity:.9}
.paper h3{font-family:var(--display);font-weight:400;font-size:clamp(1.5rem,2vw,1.9rem);line-height:1.1;margin:10px 0;text-wrap:balance}
.paper p{font-family:var(--text);font-size:16px;color:var(--ink-2)}
.paper:hover h3{color:var(--accent)}
@media (max-width:900px){.paper{grid-column:1/-1}.paper .plate{height:140px}}

.chips{display:flex;flex-wrap:wrap;gap:10px}
.chips a{display:inline-flex;gap:8px;align-items:baseline;padding:10px 16px;border:1px solid var(--rule);border-radius:999px;font-size:15px;transition:border-color .2s,background .2s}
.chips a span{font-size:12px;color:var(--ink-3);font-variant-numeric:tabular-nums}
.chips a:hover{border-color:var(--accent);color:var(--accent)}

footer{margin-top:clamp(96px,12vw,160px);padding:48px 0 120px;border-top:1px solid var(--ink)}
footer .grid>*{grid-column:span 6}
footer .mark{font-size:40px}
footer p{font-family:var(--text);font-size:16px;color:var(--ink-2);margin-top:16px;max-width:30rem}
footer ul{display:grid;grid-template-columns:1fr 1fr;gap:8px 24px;font-size:14px;font-weight:500;align-content:start}
footer ul a:hover{color:var(--accent)}
@media (max-width:760px){footer .grid>*{grid-column:1/-1}footer ul{margin-top:32px}}

/* reading page */
.opening{padding:clamp(40px,7vw,96px) 0 clamp(32px,4vw,56px);row-gap:24px}
.opening .crumbs{grid-column:1/-1;font-size:13px;font-weight:500;color:var(--ink-3)}
.opening .crumbs a{color:var(--accent)}
.opening h1{grid-column:1/11;font-family:var(--display);font-weight:400;font-size:clamp(3rem,7.5vw,6.5rem);line-height:.95;letter-spacing:-.03em;text-wrap:balance}
.opening .dek{grid-column:1/8;font-family:var(--text);font-style:italic;font-size:clamp(19px,1.8vw,23px);line-height:1.45;color:var(--ink-2)}
.byline{grid-column:1/-1;display:flex;gap:28px;flex-wrap:wrap;padding-top:24px;border-top:1px solid var(--rule);font-size:14px}
.byline span{color:var(--ink-3)}.byline b{font-weight:500;color:var(--ink);margin-left:6px}
@media (max-width:860px){.opening h1,.opening .dek{grid-column:1/-1}}
.reading{padding-top:clamp(24px,4vw,56px)}
.reading aside{grid-column:1/4;position:sticky;top:24px;align-self:start;font-size:13px;color:var(--ink-3)}
.reading aside h2{font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;margin-bottom:12px;color:var(--ink-2)}
.reading aside li{padding:6px 0;border-top:1px solid var(--rule)}
.reading aside a:hover{color:var(--accent)}
.prose{grid-column:4/10;font-family:var(--text);font-size:20px;line-height:1.7;font-variant-numeric:oldstyle-nums}
.prose p+p{margin-top:1.15em}
.prose>p:first-child{font-size:23px;line-height:1.6}
@media (max-width:960px){.reading aside{display:none}.prose{grid-column:1/-1;max-width:38rem;margin:0 auto}}
.endmatter{grid-column:4/10;margin-top:64px;padding:32px;background:var(--bg-2);border-radius:6px;font-size:14px;line-height:1.6}
.endmatter dl{display:grid;grid-template-columns:8rem 1fr;gap:10px 16px;margin:0}
.endmatter dt{color:var(--ink-3);font-weight:500}.endmatter dd{margin:0;font-family:var(--text);font-size:16px}
.endmatter a{color:var(--accent)}
@media (max-width:960px){.endmatter{grid-column:1/-1}}
.progress{position:fixed;top:0;left:0;right:0;height:3px;background:var(--accent);transform-origin:left;transform:scaleX(0);z-index:20}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}.parts .bar i{transform:none}}
"""


def _top(current=""):
    nav = "".join(
        f'<a class="sec" href="#"{" aria-current=page" if current == n else ""}>{n}</a>'
        for n in ("Writing", "Research", "Lectures", "Films", "Index")
    )
    return f'<header class="top"><a class="mark" href="index.html">Sashi Sivramkrishna</a><nav aria-label="Sections">{nav}<a class="search" href="#"><svg width="14" height="14" viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.75" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M12.75 12.75 17 17" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg><span>Search</span><kbd>/</kbd></a>{TOGGLE}</nav></header>'


FOOT = """<footer class="page"><div class="grid"><div><a class="mark" href="index.html">Sashi Sivramkrishna</a>
<p>Economist and historian. MA in economics, University of Bombay; PhD, Cornell. Every piece links to where it first appeared and is reproduced with his permission. Engravings from Francis Buchanan’s <i>Journey</i> (1807).</p></div>
<ul><li><a href="#">YouTube</a></li><li><a href="#">Academia.edu</a></li><li><a href="#">Udemy course</a></li><li><a href="#">RSS feed</a></li><li><a href="#">Full text for machines</a></li></ul></div></footer>"""


def home(d):
    c = d["counts"]
    lead, s1, s2 = d["latest"]
    side = "".join(
        f'<a class="side-story" href="essay.html"><span class="kick"><i>{e(w["venue"])}</i> · {e(w["date_text"])}</span><h3>{e(w["title"])}</h3><p>{e(w["standfirst"][:140].rsplit(" ", 1)[0])}…</p></a>'
        for w in (s1, s2)
    )
    rows = "".join(
        f'<li><a href="essay.html"><span class="t">{e(w["title"])}</span><time>{e(w["date_text"])}</time></a></li>'
        for w in d["recent"]
    )
    longest = max(p["seconds"] for p in d["course"])
    parts = "".join(
        f'<li><span class="n">{p["part"]}</span><span class="t">{e(p["title"])}</span><span class="bar"><i style="--w:{100 * p["seconds"] / longest:.1f}%"></i></span><span class="h">{hm(p["seconds"])}</span></li>'
        for p in d["course"]
    )
    f0, *fr = d["films"]
    more = "".join(
        f'<a href="#"><img src="../img/{f["key"]}.webp" alt="" loading="lazy"><span class="kick">{e(f["kind"])} · {f["minutes"]} min</span><h3>{e(f["title"])}</h3></a>'
        for f in fr
    )
    plates = ["forge", "plough", "furnace"]
    papers = "".join(
        f'<a class="paper" href="essay.html"><div class="plate" style="--src:url(../img/{plates[i]}.png)" aria-hidden="true"></div><span class="kick"><i>{e(w["venue"])}</i> · {w["year"]}</span><h3>{e(w["title"])}</h3><p>{e(w["standfirst"][:150].rsplit(" ", 1)[0])}…</p></a>'
        for i, w in enumerate(d["research"][:3])
    )
    chips = "".join(f'<a href="#">{e(s)}<span>{n}</span></a>' for s, n in sorted(d["subjects"], key=lambda x: -x[1]))
    body = f"""
<div class="page">{_top()}</div>
<main>
<section class="page" style="padding-top:0"><div class="grid hero">
  <div class="left">
    <p class="role">Economist &amp; historian</p>
    <h1>Sashi <em>Sivramkrishna</em></h1>
    <p class="lead">How money works, where the rupee came from, and what the iron, forests and gold of southern India tell us about its past. Columns, papers, lectures and films, all in one place.</p>
    <div class="stats">
      <a href="#writing"><b data-count="{c["writing"]}">{c["writing"]}</b><span>Columns &amp; essays</span></a>
      <a href="#research"><b data-count="{c["research"]}">{c["research"]}</b><span>Papers</span></a>
      <a href="#lectures"><b data-count="{c["lectures"]}">{c["lectures"]}</b><span>Lectures</span></a>
      <a href="#films"><b data-count="{c["films"]}">{c["films"]}</b><span>Films</span></a>
    </div>
  </div>
  <figure class="photo"><img src="../img/sashi.webp" alt="Sashi Sivramkrishna at the foot of a standing stone"></figure>
</div></section>

<section class="page" id="writing">
  <div class="sec-head"><h2>Writing<span>{c["writing"]}</span></h2><a href="#">All writing →</a></div>
  <div class="grid stories">
    <a class="lead-story" href="essay.html"><span class="kick"><i>{e(lead["venue"])}</i> · {e(lead["date_text"])} · Latest</span><h3>{e(lead["title"])}</h3><p>{e(lead["standfirst"])}</p></a>
    {side}
  </div>
  <ul class="rows">{rows}</ul>
</section>

<section class="band" id="lectures"><div class="page">
  <div class="sec-head"><h2>Lectures<span>{c["lectures"]}</span></h2><a href="#">All lectures →</a></div>
  <div class="grid">
    <div class="intro"><p>Macroeconomics from a Modern Money Theory perspective. A complete course in {c["lectures"]} short lectures, about {c["hours"]} hours, from what money is to crises read through sectoral balances. Every lecture has a transcript.</p><a href="#">Start with lecture one</a></div>
    <ol class="parts">{parts}</ol>
  </div>
</div></section>

<section class="page" id="films">
  <div class="sec-head"><h2>Films<span>{c["films"]}</span></h2><a href="#">All films →</a></div>
  <div class="grid films">
    <a class="film-lead" href="#"><img src="../img/{f0["key"]}.webp" alt=""><span class="kick" style="display:block;margin-top:18px"><i>{e(f0["kind"])}</i> · {f0["year"]}</span><h3>{e(f0["title"])}</h3><p>{e(f0["synopsis"][:230].rsplit(" ", 1)[0])}…</p></a>
    <div class="film-more">{more}</div>
  </div>
</section>

<section class="page" id="research">
  <div class="sec-head"><h2>Research<span>{c["research"]}</span></h2><a href="#">All research →</a></div>
  <div class="grid papers">{papers}</div>
</section>

<section class="page" id="index">
  <div class="sec-head"><h2>Subjects<span>{c["subjects"]}</span></h2></div>
  <div class="chips">{chips}</div>
</section>
</main>
{FOOT}"""
    js = """<script>
const parts=document.querySelector(".parts");
new IntersectionObserver((es,o)=>{for(const x of es)if(x.isIntersecting){parts.classList.add("on");o.disconnect()}},{threshold:.3}).observe(parts);
if(!matchMedia("(prefers-reduced-motion: reduce)").matches)for(const b of document.querySelectorAll("[data-count]")){
  const n=+b.dataset.count,t0=performance.now();const step=t=>{const k=Math.min(1,(t-t0)/1400);b.textContent=Math.round(n*(1-Math.pow(1-k,3)));if(k<1)requestAnimationFrame(step)};requestAnimationFrame(step)}
</script>"""
    return shell(
        title="Sashi Sivramkrishna · B Editorial", fonts=FONTS, css=CSS, body=body, current="b", page="index.html", extra_js=js
    )


def essay(d):
    w = d["essay"]
    subjects = ", ".join(f'<a href="#">{e(s)}</a>' for s in w["subjects"])
    nxt = "".join(f'<li><a href="#">{e(r["title"])}</a></li>' for r in d["recent"][:4])
    body = f"""
<div class="progress" aria-hidden="true"></div>
<div class="page">{_top("Writing")}</div>
<main class="page">
<header class="grid opening">
  <p class="crumbs"><a href="#">Writing</a> · Column</p>
  <h1>{e(w["title"])}</h1>
  <p class="dek">{e(w["standfirst"])}</p>
  <p class="byline"><span>By<b>Sashi Sivramkrishna</b></span><span>Published in<b><i>{e(w["venue"])}</i></b></span><span>Date<b>{e(w["date_text"])}</b></span><span>Length<b>{w["minutes"]} min read</b></span></p>
</header>
<div class="grid reading">
  <aside><h2>Subjects</h2><ul>{"".join(f'<li><a href="#">{e(s)}</a></li>' for s in w["subjects"])}</ul><h2 style="margin-top:32px">Read next</h2><ul>{nxt}</ul></aside>
  <article class="prose">{w["prose"]}</article>
  <div class="endmatter"><dl>
    <dt>First published</dt><dd><i>{e(w["venue"])}</i>, {e(w["date_text"])}</dd>
    <dt>Subjects</dt><dd>{subjects}</dd>
    <dt>Cite</dt><dd>Sashi Sivramkrishna. “{e(w["title"])}.” <i>{e(w["venue"])}</i>, {e(w["date_text"])}.</dd>
  </dl></div>
</div>
</main>
{FOOT}"""
    js = """<script>const pr=document.querySelector(".progress");addEventListener("scroll",()=>{const h=document.documentElement;pr.style.transform="scaleX("+(h.scrollTop/(h.scrollHeight-h.clientHeight))+")"},{passive:true})</script>"""
    return shell(
        title=f"{w['title']} · B Editorial", fonts=FONTS, css=CSS, body=body, current="b", page="essay.html", extra_js=js
    )
