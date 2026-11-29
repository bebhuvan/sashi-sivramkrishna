"""Direction A, Quiet: a writer's page. One serif (Newsreader), one column, the archive told as sentences."""

from content import e, hm
from page import shell

FONTS = "family=Newsreader:ital,opsz,wght@0,6..72,300..600;1,6..72,300..600"

TOGGLE = '<button class="toggle" type="button" data-theme-toggle><svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><circle cx="10" cy="10" r="7.25" fill="none" stroke="currentColor" stroke-width="1.25"/><path d="M10 2.75a7.25 7.25 0 0 1 0 14.5z" fill="currentColor"/></svg></button>'

CSS = """
:root{
  --bg:#ffffff; --bg-2:#f6f6f9; --ink:#14151c; --ink-2:#4a4c5a; --ink-3:#6c6e7c; --rule:#e8e8ee;
  --accent:#3140a8; --accent-soft:rgba(49,64,168,.14); --wash:rgba(49,64,168,.10);
  --serif:"Newsreader",Georgia,serif; color-scheme:light;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#0f1016; --bg-2:#171822; --ink:#ecebe6; --ink-2:#b4b4bd; --ink-3:#8c8d99; --rule:#25262f;
  --accent:#a9b4ff; --accent-soft:rgba(169,180,255,.22); --wash:rgba(120,135,255,.16); color-scheme:dark}}
:root[data-theme="dark"]{
  --bg:#0f1016; --bg-2:#171822; --ink:#ecebe6; --ink-2:#b4b4bd; --ink-3:#8c8d99; --rule:#25262f;
  --accent:#a9b4ff; --accent-soft:rgba(169,180,255,.22); --wash:rgba(120,135,255,.16); color-scheme:dark}

*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
main{overflow-x:clip}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--serif);font-size:19px;line-height:1.6;
  font-optical-sizing:auto;-webkit-font-smoothing:antialiased;font-variant-numeric:oldstyle-nums;transition:background .4s,color .4s}
a{color:inherit;text-decoration:none}
h1,h2,h3,p,ul,ol,figure{margin:0}
ul,ol{list-style:none;padding:0}
::selection{background:var(--accent-soft)}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px;border-radius:2px}

.wrap{max-width:46rem;margin:0 auto;padding:0 24px}
.wide{max-width:64rem;margin:0 auto;padding:0 24px}

/* top bar */
.bar{display:flex;align-items:center;justify-content:space-between;padding:28px 0;font-size:16px}
.bar .name{font-weight:500;letter-spacing:-.005em}
.bar nav{display:flex;gap:22px;color:var(--ink-3);align-items:center}
.bar nav a:hover,.bar nav a[aria-current]{color:var(--ink)}
.toggle{background:none;border:0;color:var(--ink-3);padding:6px;margin:-6px;cursor:pointer;display:grid}
.toggle:hover{color:var(--accent)}
@media (max-width:640px){.bar nav a:not(.keep){display:none}}

/* an indigo bloom that slowly breathes behind the opening, the one piece of motion on the page */
.open{position:relative;padding-block:12vh 14vh}
.bloom{position:absolute;inset:-10vh -20vw auto auto;width:min(70vw,720px);aspect-ratio:1;pointer-events:none;z-index:-1;
  background:radial-gradient(closest-side,var(--wash),transparent 70%);filter:blur(10px);animation:breathe 14s ease-in-out infinite alternate}
@keyframes breathe{from{transform:translate(0,0) scale(1)}to{transform:translate(-6%,8%) scale(1.15)}}
.open .face{width:76px;height:76px;border-radius:50%;margin-bottom:40px;background:url(../img/sashi.webp) 45% 64%/370% auto;filter:saturate(.9)}
.open h1{font-size:clamp(1.9rem,3.6vw,2.6rem);line-height:1.25;font-weight:350;letter-spacing:-.018em;font-variation-settings:"opsz" 60;text-wrap:pretty}
.open h1 strong{font-weight:500}
.open h1 a{background-image:linear-gradient(var(--accent),var(--accent));background-size:0 1.5px;background-repeat:no-repeat;background-position:0 92%;
  color:var(--accent);animation:underline 1.1s cubic-bezier(.6,0,.2,1) forwards;transition:background-size .3s}
.open h1 a:nth-of-type(2){animation-delay:.25s}.open h1 a:nth-of-type(3){animation-delay:.5s}.open h1 a:nth-of-type(4){animation-delay:.75s}
@keyframes underline{to{background-size:100% 1.5px}}
.open h1 a:hover{background-size:100% 100%;background-image:linear-gradient(var(--accent-soft),var(--accent-soft))}
.open .now{margin-top:48px;font-size:16px;color:var(--ink-3);display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}
.open .now a{color:var(--ink);border-bottom:1px solid var(--rule)}
.open .now a:hover{border-color:var(--accent)}
.dot{width:7px;height:7px;border-radius:50%;background:var(--accent);display:inline-block;transform:translateY(-1px);animation:pulse 2.4s ease-in-out infinite}
@keyframes pulse{50%{opacity:.35}}

/* sections */
section{padding:72px 0;border-top:1px solid var(--rule)}
.sh{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:32px}
.sh h2{font-size:15px;font-weight:500;letter-spacing:.06em;text-transform:uppercase;font-variant-numeric:lining-nums;color:var(--ink-3)}
.sh a{font-size:16px;font-style:italic;color:var(--ink-3)}.sh a:hover{color:var(--accent)}

.feature{display:block;margin-bottom:40px}
.feature .k{font-size:15px;color:var(--ink-3);font-style:italic}
.feature h3{font-size:clamp(1.6rem,3vw,2rem);line-height:1.2;font-weight:400;letter-spacing:-.012em;margin:6px 0 10px;font-variation-settings:"opsz" 48;text-wrap:balance}
.feature p{color:var(--ink-2);font-size:18px;max-width:36rem}
.feature:hover h3{color:var(--accent)}

.list li a{display:grid;grid-template-columns:5.5rem 1fr;gap:16px;padding:12px 0;border-top:1px solid var(--rule);align-items:baseline}
.list li:last-child a{border-bottom:1px solid var(--rule)}
.list time{font-size:15px;color:var(--ink-3);font-variant-numeric:lining-nums tabular-nums}
.list .t{font-size:18px;line-height:1.4}
.list .v{display:block;font-size:15px;font-style:italic;color:var(--ink-3)}
.list a:hover .t{color:var(--accent)}

.course{counter-reset:p}
.course li{display:grid;grid-template-columns:2rem 1fr auto;gap:16px;padding:14px 0;border-top:1px solid var(--rule);align-items:baseline}
.course .n{color:var(--accent);font-style:italic}
.course .t{font-size:19px}
.course .d{font-size:15px;color:var(--ink-3);font-variant-numeric:lining-nums tabular-nums}
.intro{font-size:19px;color:var(--ink-2);margin-bottom:28px;max-width:38rem}

.films{display:grid;grid-template-columns:repeat(5,1fr);gap:16px}
.films a{display:block}
.films img{width:100%;aspect-ratio:4/5;object-fit:cover;border-radius:2px;filter:grayscale(1) contrast(1.05);transition:filter .5s}
.films a:hover img{filter:none}
.films .t{display:block;font-size:16px;line-height:1.3;margin-top:10px}
.films .k{display:block;font-size:14px;font-style:italic;color:var(--ink-3)}
@media (max-width:760px){.films{grid-template-columns:repeat(2,1fr)}.films li:first-child{grid-column:1/-1}.films li:first-child img{aspect-ratio:16/10}}

.subjects{columns:2;column-gap:40px;font-size:17px}
.subjects li{display:flex;justify-content:space-between;gap:12px;padding:6px 0;break-inside:avoid;border-bottom:1px dotted var(--rule)}
.subjects span{color:var(--ink-3);font-variant-numeric:lining-nums tabular-nums}
.subjects a:hover{color:var(--accent)}
@media (max-width:560px){.subjects{columns:1}}

footer{padding:64px 0 120px;border-top:1px solid var(--rule);font-size:16px;color:var(--ink-3)}
footer p{max-width:34rem}
footer ul{display:flex;gap:20px;flex-wrap:wrap;margin-top:20px}
footer a{color:var(--ink-2)}footer a:hover{color:var(--accent)}

/* reading page */
.progress{position:fixed;top:0;left:0;height:2px;background:var(--accent);width:0;z-index:20}
.article-head{padding:10vh 0 48px}
.article-head .k{font-size:16px;color:var(--ink-3)}
.article-head .k a{color:var(--accent)}
.article-head h1{font-size:clamp(2.4rem,6vw,3.6rem);line-height:1.08;font-weight:350;letter-spacing:-.025em;margin:18px 0 22px;font-variation-settings:"opsz" 72;text-wrap:balance}
.article-head .dek{font-size:22px;line-height:1.45;color:var(--ink-2);font-style:italic;font-weight:300;max-width:36rem}
.article-head .by{margin-top:32px;font-size:15px;color:var(--ink-3);display:flex;gap:18px;flex-wrap:wrap;font-variant-numeric:lining-nums}
.prose{font-size:20px;line-height:1.7;max-width:36rem;padding-bottom:64px}
.prose p+p{margin-top:1.1em}
.prose>p:first-child::first-letter{font-size:3.6em;float:left;line-height:.85;padding:.06em .08em 0 0;color:var(--accent);font-weight:400}
.end{border-top:1px solid var(--rule);padding:40px 0 0;font-size:16px;color:var(--ink-2);max-width:36rem}
.end dl{display:grid;grid-template-columns:8rem 1fr;gap:10px 16px;margin:0}
.end dt{color:var(--ink-3);font-style:italic}.end dd{margin:0}
.end a{color:var(--accent)}
.next{margin-top:56px}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}.open h1 a{background-size:100% 1.5px}}
"""


def _bar(current=""):
    nav = "".join(
        f'<a href="#"{" aria-current=page" if current == n else ""}>{n}</a>' for n in ("Writing", "Research", "Lectures", "Films")
    )
    return f'<header class="bar"><a class="name" href="index.html">Sashi Sivramkrishna</a><nav aria-label="Sections">{nav}<a class="keep" href="#">Search</a>{TOGGLE}</nav></header>'


FOOT = """<footer><div class="wrap"><p>Sashi Sivramkrishna took his MA in economics at the University of Bombay and his PhD at Cornell. Every piece here links to where it first appeared and is reproduced with his permission.</p>
<ul><li><a href="#">YouTube</a></li><li><a href="#">Academia.edu</a></li><li><a href="#">Udemy course</a></li><li><a href="#">Feed</a></li><li><a href="#">llms.txt</a></li></ul></div></footer>"""


def home(d):
    c = d["counts"]
    latest, *rest = d["latest"]
    features = "".join(
        f'<a class="feature" href="essay.html"><span class="k">{e(w["venue"])}, {e(w["date_text"])}</span><h3>{e(w["title"])}</h3><p>{e(w["standfirst"])}</p></a>'
        for w in d["latest"]
    )
    recent = "".join(
        f'<li><a href="essay.html"><time>{e(w["date_text"].rsplit(" ", 1)[0])}</time><span><span class="t">{e(w["title"])}</span><span class="v">{e(w["venue"])}</span></span></a></li>'
        for w in d["recent"][:6]
    )
    course = "".join(
        f'<li><span class="n">{p["part"]}</span><span class="t">{e(p["title"])}</span><span class="d">{p["n"]} · {hm(p["seconds"])}</span></li>'
        for p in d["course"]
    )
    films = "".join(
        f'<li><a href="#"><img src="../img/{f["key"]}.webp" alt="" loading="lazy"><span class="t">{e(f["title"])}</span><span class="k">{e(f["kind"])}{", " + str(f["year"]) if f["year"] else ""}</span></a></li>'
        for f in d["films"]
    )
    research = "".join(
        f'<li><a href="essay.html"><time>{w["year"]}</time><span><span class="t">{e(w["title"])}</span><span class="v">{e(w["venue"])}</span></span></a></li>'
        for w in d["research"]
    )
    subjects = "".join(f'<li><a href="#">{e(s)}</a><span>{n}</span></li>' for s, n in d["subjects"])
    body = f"""
<div class="wrap">{_bar()}</div>
<main>
<div class="wrap open">
  <div class="bloom" aria-hidden="true"></div>
  <div class="face" role="img" aria-label="Sashi Sivramkrishna"></div>
  <h1><strong>Sashi Sivramkrishna</strong> is an economist and historian. He writes about how money works, where the rupee came from, and what the iron, forests and gold of southern India tell us about its past. Here are his <a href="#writing">{c["writing"]} columns and essays</a>, <a href="#research">{c["research"]} papers</a>, <a href="#lectures">a {c["hours"]}-hour course</a> on Modern Money Theory and <a href="#films">{c["films"]} films</a>.</h1>
  <p class="now"><span class="dot" aria-hidden="true"></span><span>Latest</span><a href="essay.html">{e(latest["title"])}</a><span>{e(latest["venue"])}, {e(latest["date_text"])}</span></p>
</div>

<section id="writing"><div class="wrap">
  <div class="sh"><h2>Writing</h2><a href="#">All {c["writing"]} →</a></div>
  {features}
  <ul class="list">{recent}</ul>
</div></section>

<section id="lectures"><div class="wrap">
  <div class="sh"><h2>Lectures</h2><a href="#">All {c["lectures"]} →</a></div>
  <p class="intro">Macroeconomics from a Modern Money Theory perspective: {c["lectures"]} short lectures, every one with a full transcript.</p>
  <ol class="course">{course}</ol>
</div></section>

<section id="films"><div class="wide">
  <div class="sh"><h2>Films</h2><a href="#">All films →</a></div>
  <ul class="films">{films}</ul>
</div></section>

<section id="research"><div class="wrap">
  <div class="sh"><h2>Research</h2><a href="#">All {c["research"]} →</a></div>
  <ul class="list">{research}</ul>
</div></section>

<section id="index"><div class="wrap">
  <div class="sh"><h2>Subjects</h2></div>
  <ul class="subjects">{subjects}</ul>
</div></section>
</main>
{FOOT}"""
    return shell(title="Sashi Sivramkrishna · A Quiet", fonts=FONTS, css=CSS, body=body, current="a", page="index.html")


def essay(d):
    w = d["essay"]
    subjects = ", ".join(f'<a href="#">{e(s)}</a>' for s in w["subjects"])
    nxt = "".join(
        f'<li><a href="#"><time>{r["year"]}</time><span><span class="t">{e(r["title"])}</span><span class="v">{e(r["venue"])}</span></span></a></li>'
        for r in d["recent"][:3]
    )
    body = f"""
<div class="progress" aria-hidden="true"></div>
<div class="wrap">{_bar("Writing")}</div>
<main class="wrap">
<header class="article-head">
  <p class="k"><a href="#">Column</a> · <i>{e(w["venue"])}</i></p>
  <h1>{e(w["title"])}</h1>
  <p class="dek">{e(w["standfirst"])}</p>
  <p class="by"><span>Sashi Sivramkrishna</span><span>{e(w["date_text"])}</span><span>{w["minutes"]} min read</span></p>
</header>
<article class="prose">{w["prose"]}</article>
<div class="end"><dl>
  <dt>First published</dt><dd><i>{e(w["venue"])}</i>, {e(w["date_text"])}</dd>
  <dt>Subjects</dt><dd>{subjects}</dd>
  <dt>Cite</dt><dd>Sashi Sivramkrishna. “{e(w["title"])}.” <i>{e(w["venue"])}</i>, {e(w["date_text"])}.</dd>
</dl>
<div class="next"><div class="sh"><h2>Read next</h2></div><ul class="list">{nxt}</ul></div></div>
</main>
<div style="height:64px"></div>
{FOOT}"""
    js = """<script>const pr=document.querySelector(".progress");addEventListener("scroll",()=>{const h=document.documentElement;pr.style.width=(100*h.scrollTop/(h.scrollHeight-h.clientHeight))+"%"},{passive:true})</script>"""
    return shell(title=f"{w['title']} · A Quiet", fonts=FONTS, css=CSS, body=body, current="a", page="essay.html", extra_js=js)
