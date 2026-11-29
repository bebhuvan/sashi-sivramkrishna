"""Direction C, Index: contemporary and exact. Geist throughout, the whole archive as a live, filterable index on the home page."""

import json

from content import e, hm
from page import shell

FONTS = "family=Geist:wght@300..700&family=Geist+Mono:wght@400;500"

TOGGLE = '<button class="toggle" type="button" data-theme-toggle><span class="sw" aria-hidden="true"></span><span class="lbl">Theme</span></button>'

KIND = {"column": "Column", "journal_article": "Paper", "working_paper": "Working paper", "note": "Note", "book_review": "Review"}

CSS = """
:root{
  --bg:#ffffff; --bg-2:#f5f5f6; --ink:#0d0d10; --ink-2:#4b4b55; --ink-3:#71717c; --rule:#ebebee; --rule-2:#d9d9de;
  --accent:#3b46e0; --accent-2:#eef0ff;
  --sans:"Geist",system-ui,sans-serif; --mono:"Geist Mono",ui-monospace,monospace; color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#09090b; --bg-2:#131316; --ink:#f4f4f5; --ink-2:#b0b0b8; --ink-3:#83838d; --rule:#1f1f24; --rule-2:#2d2d33;
  --accent:#8d95ff; --accent-2:#181a33; color-scheme:dark}}
:root[data-theme="dark"]{
  --bg:#09090b; --bg-2:#131316; --ink:#f4f4f5; --ink-2:#b0b0b8; --ink-3:#83838d; --rule:#1f1f24; --rule-2:#2d2d33;
  --accent:#8d95ff; --accent-2:#181a33; color-scheme:dark}

*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);font-size:15px;line-height:1.5;-webkit-font-smoothing:antialiased;transition:background .35s,color .35s}
a{color:inherit;text-decoration:none}
h1,h2,h3,p,ul,ol,figure{margin:0}
ul,ol{list-style:none;padding:0}
img{display:block;max-width:100%}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:3px}
.mono{font-family:var(--mono);font-size:12px;letter-spacing:.01em}

.page{max-width:88rem;margin:0 auto;padding:0 clamp(16px,3vw,40px)}
.grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));column-gap:clamp(12px,1.6vw,24px)}

.top{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));column-gap:clamp(12px,1.6vw,24px);padding:20px 0;align-items:center;font-size:14px}
.top .name{grid-column:1/4;font-weight:600;letter-spacing:-.01em}
.top nav{grid-column:4/10;display:flex;gap:24px;color:var(--ink-3)}
.top nav a:hover,.top nav a[aria-current]{color:var(--ink)}
.top .tools{grid-column:10/13;justify-self:end;display:flex;gap:16px;align-items:center;color:var(--ink-3)}
.toggle{display:inline-flex;align-items:center;gap:8px;background:none;border:0;color:inherit;font:inherit;cursor:pointer;padding:0}
.toggle .sw{width:26px;height:14px;border-radius:999px;background:var(--rule-2);position:relative;transition:background .3s}
.toggle .sw::after{content:"";position:absolute;top:2px;left:2px;width:10px;height:10px;border-radius:50%;background:var(--bg);transition:transform .3s cubic-bezier(.3,.7,.2,1)}
:root[data-theme="dark"] .toggle .sw{background:var(--accent)}:root[data-theme="dark"] .toggle .sw::after{transform:translateX(12px)}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .toggle .sw{background:var(--accent)}:root:not([data-theme="light"]) .toggle .sw::after{transform:translateX(12px)}}
@media (max-width:760px){.top .name{grid-column:1/9}.top nav{display:none}.top .tools{grid-column:9/13}.toggle .lbl{display:none}}

/* hero: a statement and a status line */
.hero{padding:clamp(48px,9vw,128px) 0 clamp(40px,6vw,80px);align-items:end;row-gap:40px}
.hero h1{grid-column:1/10;font-weight:450;font-size:clamp(2.2rem,5.2vw,4.75rem);line-height:1.02;letter-spacing:-.045em;text-wrap:balance}
.hero h1 .soft{color:var(--ink-3)}
.hero figure{grid-column:10/13;aspect-ratio:3/4;overflow:hidden;border-radius:6px;background:var(--bg-2)}
.hero figure img{width:100%;height:100%;object-fit:cover;object-position:50% 55%;filter:grayscale(1) contrast(1.05);transition:filter .7s}
.hero figure:hover img{filter:none}
@media (max-width:860px){.hero h1{grid-column:1/-1}.hero figure{grid-column:1/7;aspect-ratio:1}}
.status{border-top:1px solid var(--rule);border-bottom:1px solid var(--rule)}
.status>*{grid-column:span 3;padding:18px 0;display:flex;flex-direction:column;gap:6px}
.status b{font-weight:450;font-size:clamp(1.6rem,2.6vw,2.25rem);letter-spacing:-.03em;line-height:1;font-variant-numeric:tabular-nums}
.status .mono{color:var(--ink-3);text-transform:uppercase}
.status a:hover b{color:var(--accent)}
@media (max-width:760px){.status>*{grid-column:span 6}}

.label{font-family:var(--mono);font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--ink-3)}
section{padding:clamp(56px,8vw,112px) 0 0}
.sh{grid-column:1/4}
.sh h2{font-size:15px;font-weight:600;letter-spacing:-.01em}
.sh p{margin-top:8px;color:var(--ink-3);max-width:18rem}
.sb{grid-column:4/13}
@media (max-width:900px){.sh,.sb{grid-column:1/-1}.sh{margin-bottom:24px}}

/* latest: three cards */
.latest{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:clamp(12px,1.6vw,24px)}
.latest a{display:flex;flex-direction:column;gap:14px;padding:24px;border:1px solid var(--rule);border-radius:10px;min-height:260px;transition:border-color .25s,transform .25s,background .25s}
.latest a:hover{border-color:var(--accent);transform:translateY(-2px)}
.latest h3{font-size:clamp(1.2rem,1.6vw,1.45rem);font-weight:500;line-height:1.2;letter-spacing:-.02em;text-wrap:balance}
.latest p{color:var(--ink-2);font-size:14px;margin-top:auto}
@media (max-width:900px){.latest{grid-template-columns:1fr}.latest a{min-height:0}}

/* the index */
.controls{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:16px}
.controls button{font:500 13px var(--sans);color:var(--ink-2);background:none;border:1px solid var(--rule-2);border-radius:999px;padding:7px 13px;cursor:pointer;transition:all .2s}
.controls button span{font-family:var(--mono);font-size:11px;color:var(--ink-3);margin-left:4px}
.controls button[aria-pressed="true"]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.controls button[aria-pressed="true"] span{color:inherit;opacity:.6}
.controls input{margin-left:auto;font:400 14px var(--sans);color:var(--ink);background:var(--bg-2);border:1px solid transparent;border-radius:8px;padding:8px 12px;width:min(100%,260px)}
.controls input:focus{outline:none;border-color:var(--accent);background:var(--bg)}
@media (max-width:640px){.controls input{margin-left:0;width:100%}}
.table{border-top:1px solid var(--ink)}
.row{display:grid;grid-template-columns:5.5rem minmax(0,1fr) 12rem 6.5rem;column-gap:16px;padding:13px 0;border-bottom:1px solid var(--rule);align-items:baseline;transition:background .15s,padding .2s}
.row .mono{color:var(--ink-3)}
.row .t{font-weight:450;letter-spacing:-.01em;font-size:15px}
.row .sf{grid-column:2/3;color:var(--ink-2);font-size:14px;max-height:0;overflow:hidden;opacity:0;transition:max-height .35s,opacity .3s}
.row:hover{background:var(--bg-2);padding-left:10px;padding-right:10px}
.row:hover .t{color:var(--accent)}
.row:hover .sf{max-height:6em;opacity:1;margin-top:6px}
.row .v{color:var(--ink-2);font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
@media (max-width:760px){.row{grid-template-columns:3.5rem minmax(0,1fr)}.row .v,.row .k{display:none}.row .sf{display:none}}
.more{margin-top:20px;font:500 13px var(--sans);color:var(--ink);background:none;border:1px solid var(--rule-2);border-radius:999px;padding:9px 16px;cursor:pointer}
.more:hover{border-color:var(--accent);color:var(--accent)}
.empty{padding:32px 0;color:var(--ink-3)}

/* course: proportional strip */
.strip{display:flex;height:56px;gap:3px;border-radius:8px;overflow:hidden}
.strip a{flex:var(--s) 1 0;background:var(--accent-2);position:relative;transition:background .25s}
.strip a:nth-child(odd){background:color-mix(in srgb,var(--accent) 22%,var(--bg))}
.strip a:hover{background:var(--accent)}
.strip a span{position:absolute;left:10px;top:8px;font-family:var(--mono);font-size:11px;color:var(--ink-2)}
.strip a:hover span{color:var(--bg)}
.parts{margin-top:24px;display:grid;grid-template-columns:repeat(auto-fill,minmax(15rem,1fr));gap:0 24px}
.parts li{display:grid;grid-template-columns:2rem 1fr auto;gap:8px;padding:12px 0;border-top:1px solid var(--rule);align-items:baseline}
.parts .t{font-weight:450}
.parts .mono{color:var(--ink-3)}

.films{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:clamp(12px,1.6vw,24px)}
.films img{width:100%;aspect-ratio:3/4;object-fit:cover;border-radius:6px;transition:transform .5s cubic-bezier(.2,.7,.2,1)}
.films a{display:block}
.films .im{overflow:hidden;border-radius:6px}
.films a:hover img{transform:scale(1.04)}
.films h3{font-size:15px;font-weight:500;margin-top:12px;letter-spacing:-.01em;line-height:1.25}
.films .mono{color:var(--ink-3);display:block;margin-top:4px}
@media (max-width:900px){.films{grid-template-columns:repeat(2,minmax(0,1fr))}}

.subjects{display:grid;grid-template-columns:repeat(auto-fill,minmax(16rem,1fr));gap:0 24px}
.subjects a{display:flex;justify-content:space-between;padding:10px 0;border-top:1px solid var(--rule)}
.subjects a:hover{color:var(--accent)}
.subjects .mono{color:var(--ink-3)}

footer{margin-top:clamp(80px,10vw,140px);border-top:1px solid var(--rule);padding:40px 0 120px;color:var(--ink-3);font-size:14px}
footer .grid>p{grid-column:1/7;max-width:34rem}
footer ul{grid-column:7/13;display:flex;gap:20px;flex-wrap:wrap;justify-content:flex-end}
footer a{color:var(--ink-2)}footer a:hover{color:var(--accent)}
@media (max-width:760px){footer .grid>p,footer ul{grid-column:1/-1;justify-content:flex-start;margin-top:16px}}

/* reading */
.r-head{padding:clamp(40px,7vw,96px) 0 clamp(32px,4vw,48px);row-gap:28px}
.r-head .meta{grid-column:1/4;display:flex;flex-direction:column;gap:14px;align-self:end}
.r-head .meta div{display:flex;flex-direction:column;gap:2px}
.r-head .meta span{font-size:14px}
.r-head .meta a{color:var(--accent)}
.r-head .ttl{grid-column:4/12}
.r-head h1{font-weight:500;font-size:clamp(2.4rem,5.6vw,4.5rem);line-height:1;letter-spacing:-.045em;text-wrap:balance}
.r-head .dek{margin-top:24px;font-size:clamp(18px,1.6vw,21px);line-height:1.5;color:var(--ink-2);max-width:40rem;font-weight:400}
@media (max-width:900px){.r-head .meta,.r-head .ttl{grid-column:1/-1}.r-head .meta{order:2;flex-direction:row;flex-wrap:wrap;gap:20px;padding-top:20px;border-top:1px solid var(--rule)}}
.r-body{border-top:1px solid var(--ink);padding-top:clamp(32px,5vw,64px)}
.r-body .side{grid-column:1/4;position:sticky;top:24px;align-self:start}
.r-body .side .bar{height:2px;background:var(--rule);margin:12px 0 8px;max-width:12rem}
.r-body .side .bar i{display:block;height:100%;width:0;background:var(--accent)}
.prose{grid-column:4/10;font-size:18px;line-height:1.72;font-weight:380;letter-spacing:-.003em}
.prose p+p{margin-top:1.15em}
@media (max-width:900px){.r-body .side{display:none}.prose{grid-column:1/-1;max-width:38rem}}
.end{grid-column:4/10;margin-top:56px;border-top:1px solid var(--rule)}
.end .row{grid-template-columns:9rem 1fr}
.end .row:hover{background:none;padding-left:0;padding-right:0}
@media (max-width:900px){.end{grid-column:1/-1}.end .row{grid-template-columns:1fr}}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""


def _top(current=""):
    nav = "".join(
        f'<a href="#"{" aria-current=page" if current == n else ""}>{n}</a>'
        for n in ("Writing", "Research", "Lectures", "Films", "Index")
    )
    return f'<header class="top"><a class="name" href="index.html">Sashi Sivramkrishna</a><nav aria-label="Sections">{nav}</nav><div class="tools"><a href="#">Search <span class="mono">/</span></a>{TOGGLE}</div></header>'


FOOT = """<footer><div class="page grid"><p>Sashi Sivramkrishna, economist and historian. MA, University of Bombay; PhD, Cornell. Every piece links to where it first appeared and is reproduced with his permission.</p>
<ul><li><a href="#">YouTube</a></li><li><a href="#">Academia.edu</a></li><li><a href="#">Udemy</a></li><li><a href="#">RSS</a></li><li><a href="#">llms.txt</a></li></ul></div></footer>"""


def home(d):
    c = d["counts"]
    latest = "".join(
        f'<a href="essay.html"><span class="label">{e(w["venue"])} · {e(w["date"])}</span><h3>{e(w["title"])}</h3><p>{e(w["standfirst"][:150].rsplit(" ", 1)[0])}…</p></a>'
        for w in d["latest"]
    )
    data = [
        {"y": w["year"], "t": w["title"], "v": w["venue"], "k": KIND.get(w["kind"], "Other"), "s": w["standfirst"][:220]}
        for w in d["archive"]
    ]
    kinds = {}
    for x in data:
        kinds[x["k"]] = kinds.get(x["k"], 0) + 1
    buttons = f'<button type="button" aria-pressed="true" data-k="">All<span>{len(data)}</span></button>' + "".join(
        f'<button type="button" aria-pressed="false" data-k="{e(k)}">{e(k)}s<span>{n}</span></button>'
        for k, n in sorted(kinds.items(), key=lambda x: -x[1])
    )
    total = sum(p["seconds"] for p in d["course"])
    strip = "".join(
        f'<a href="#" style="--s:{p["seconds"]}" title="{e(p["title"])}"><span>{p["part"]}</span></a>' for p in d["course"]
    )
    parts = "".join(
        f'<li><span class="mono">{p["part"]:02d}</span><span class="t">{e(p["title"])}</span><span class="mono">{hm(p["seconds"])}</span></li>'
        for p in d["course"]
    )
    films = "".join(
        f'<li><a href="#"><div class="im"><img src="../img/{f["key"]}.webp" alt="" loading="lazy"></div><h3>{e(f["title"])}</h3><span class="mono">{e(f["kind"])}{" · " + str(f["year"]) if f["year"] else ""} · {f["minutes"]} min</span></a></li>'
        for f in d["films"]
    )
    subjects = "".join(f'<li><a href="#"><span>{e(s)}</span><span class="mono">{n}</span></a></li>' for s, n in d["subjects"])
    archive_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    body = f"""
<div class="page">{_top()}</div>
<main class="page">
<div class="grid hero">
  <h1>Sashi Sivramkrishna is an economist and historian. <span class="soft">He writes about how money works, the history of the rupee, and the economic past of southern India.</span></h1>
  <figure><img src="../img/sashi.webp" alt="Sashi Sivramkrishna"></figure>
</div>
<div class="grid status">
  <a href="#archive"><span class="mono">Writing</span><b>{c["writing"]}</b></a>
  <a href="#archive"><span class="mono">Research</span><b>{c["research"]}</b></a>
  <a href="#lectures"><span class="mono">Lectures · {c["hours"]} h</span><b>{c["lectures"]}</b></a>
  <a href="#films"><span class="mono">Films</span><b>{c["films"]}</b></a>
</div>

<section class="grid"><div class="sh"><h2>Latest</h2><p>New columns for Moneycontrol, on money and the world economy.</p></div><div class="sb latest">{latest}</div></section>

<section class="grid" id="archive"><div class="sh"><h2>The archive</h2><p>Everything he has published, newest first. Hover a row for its standfirst.</p></div>
  <div class="sb">
    <div class="controls" role="group" aria-label="Filter">{buttons}<input type="search" placeholder="Filter by title or venue" aria-label="Filter by title or venue"></div>
    <div class="table" aria-live="polite"></div>
    <button class="more" type="button">Show all</button>
  </div>
</section>

<section class="grid" id="lectures"><div class="sh"><h2>Lectures</h2><p>Macroeconomics from a Modern Money Theory perspective. {c["lectures"]} lectures, {hm(total)} hours, each with a transcript.</p></div>
  <div class="sb"><div class="strip" aria-hidden="true">{strip}</div><ol class="parts">{parts}</ol></div>
</section>

<section class="grid" id="films"><div class="sh"><h2>Films</h2><p>Documentaries on the history and people of southern India, and a new docufiction.</p></div>
  <div class="sb"><ul class="films">{films}</ul></div>
</section>

<section class="grid" id="index"><div class="sh"><h2>Subjects</h2><p>{c["subjects"]} subjects across all {c["all"]} pieces.</p></div>
  <div class="sb"><ul class="subjects">{subjects}</ul></div>
</section>
</main>
{FOOT}"""
    js = f"""<script>
const DATA={archive_json};
const table=document.querySelector(".table"),more=document.querySelector(".more"),q=document.querySelector(".controls input");
let kind="",limit=12;
const esc=s=>s.replace(/[&<>"]/g,c=>({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}})[c]);
function draw(){{
  const s=q.value.trim().toLowerCase();
  const rows=DATA.filter(x=>(!kind||x.k===kind)&&(!s||(x.t+" "+x.v).toLowerCase().includes(s)));
  table.innerHTML=rows.slice(0,limit).map(x=>`<a class="row" href="essay.html"><span class="mono">${{x.y}}</span><span class="t">${{esc(x.t)}}</span><span class="v">${{esc(x.v)}}</span><span class="mono k">${{x.k}}</span>${{x.s?`<span class="sf">${{esc(x.s)}}</span>`:""}}</a>`).join("")||'<p class="empty">Nothing matches.</p>';
  more.hidden=rows.length<=limit;more.textContent=`Show all ${{rows.length}}`;
}}
for(const b of document.querySelectorAll(".controls button"))b.addEventListener("click",()=>{{for(const o of document.querySelectorAll(".controls button"))o.setAttribute("aria-pressed",o===b);kind=b.dataset.k;draw()}});
q.addEventListener("input",draw);more.addEventListener("click",()=>{{limit=1e9;draw()}});draw();
</script>"""
    return shell(
        title="Sashi Sivramkrishna · C Index", fonts=FONTS, css=CSS, body=body, current="c", page="index.html", extra_js=js
    )


def essay(d):
    w = d["essay"]
    nxt = "".join(
        f'<a class="row" href="#"><span class="mono">{r["year"]}</span><span class="t">{e(r["title"])}</span></a>'
        for r in d["recent"][:3]
    )
    body = f"""
<div class="page">{_top("Writing")}</div>
<main class="page">
<header class="grid r-head">
  <div class="meta">
    <div><span class="label">Column</span><span><i>{e(w["venue"])}</i></span></div>
    <div><span class="label">Published</span><span>{e(w["date_text"])}</span></div>
    <div><span class="label">Reading time</span><span>{w["minutes"]} min</span></div>
  </div>
  <div class="ttl"><h1>{e(w["title"])}</h1><p class="dek">{e(w["standfirst"])}</p></div>
</header>
<div class="grid r-body">
  <aside class="side"><span class="label">Sashi Sivramkrishna</span><div class="bar"><i></i></div><span class="label pct">0%</span></aside>
  <article class="prose">{w["prose"]}</article>
  <div class="end">
    <div class="row"><span class="label">First published</span><span><i>{e(w["venue"])}</i>, {e(w["date_text"])}</span></div>
    <div class="row"><span class="label">Subjects</span><span>{", ".join(e(s) for s in w["subjects"])}</span></div>
    <div class="row"><span class="label">Cite</span><span>Sashi Sivramkrishna. “{e(w["title"])}.” <i>{e(w["venue"])}</i>, {e(w["date_text"])}.</span></div>
    <div style="margin-top:48px"><span class="label">Read next</span><div style="margin-top:12px;border-top:1px solid var(--ink)">{nxt}</div></div>
  </div>
</div>
</main>
{FOOT}"""
    js = """<script>const bi=document.querySelector(".side .bar i"),pc=document.querySelector(".pct"),pr=document.querySelector(".prose");
addEventListener("scroll",()=>{const r=pr.getBoundingClientRect(),k=Math.max(0,Math.min(1,(innerHeight*.5-r.top)/r.height));bi.style.width=k*100+"%";pc.textContent=Math.round(k*100)+"%"},{passive:true})</script>"""
    return shell(title=f"{w['title']} · C Index", fonts=FONTS, css=CSS, body=body, current="c", page="essay.html", extra_js=js)
