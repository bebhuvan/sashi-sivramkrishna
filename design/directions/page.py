"""Page shell shared by the three prototypes: head, theme toggle, a switcher between directions."""

from content import e

THEME_BOOT = '<script>try{const t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}catch(e){}</script>'

THEME_JS = """<script>
const root=document.documentElement;
const isDark=()=>(root.dataset.theme||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"))==="dark";
for(const b of document.querySelectorAll("[data-theme-toggle]")){
  const label=()=>b.setAttribute("aria-label",isDark()?"Switch to light theme":"Switch to dark theme");
  b.addEventListener("click",()=>{const n=isDark()?"light":"dark";root.dataset.theme=n;try{localStorage.setItem("theme",n)}catch(e){}label()});label();
}
</script>"""

DIRECTIONS = [("d", "D · Quiet + Index"), ("a", "A"), ("b", "B"), ("c", "C")]


def switcher(current, page):
    links = "".join(
        f'<a href="../{k}/{page}"{" aria-current=page" if k == current else ""}>{label}</a>' for k, label in DIRECTIONS
    )
    other = "essay.html" if page == "index.html" else "index.html"
    other_label = "Reading page" if page == "index.html" else "Home page"
    return f"""<aside class="proto-switch" aria-label="Prototype switcher">{links}<a href="{other}">{other_label} →</a></aside>
<style>
.proto-switch{{position:fixed;z-index:50;left:50%;bottom:16px;transform:translateX(-50%);display:flex;gap:2px;padding:4px;border-radius:999px;
  background:rgba(20,20,28,.88);backdrop-filter:blur(8px);font:500 12px/1 system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.18);white-space:nowrap}}
.proto-switch a{{color:#c9cbd6;padding:8px 12px;border-radius:999px;text-decoration:none}}
.proto-switch a:hover{{color:#fff}}
.proto-switch a[aria-current]{{background:#fff;color:#111}}
@media (max-width:520px){{.proto-switch a{{padding:8px 8px}}}}
@media print{{.proto-switch{{display:none}}}}
</style>"""


def shell(*, title, fonts, css, body, current, page, extra_js=""):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="robots" content="noindex">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?{fonts}&display=swap">
{THEME_BOOT}
<style>{css}</style>
</head>
<body>
{body}
{switcher(current, page)}
{THEME_JS}
{extra_js}
</body>
</html>
"""
