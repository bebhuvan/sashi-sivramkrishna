"""Open every page of the built site (served on :8770, or --port N) at phone width and report problems:
console errors, failed requests, broken images, and horizontal overflow."""

import asyncio
import shutil
import sys
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8770
DIST = ROOT / "dist"


CLIPPED = """[...document.querySelectorAll("main *")].filter(el => {
  if (el.closest(".table-wrap, .toc, .listing > .side, [hidden]")) return false;
  const page = el.parentElement.closest(".page"), r = el.getBoundingClientRect();
  if (!page || !r.width || !r.height || getComputedStyle(el).visibility === "hidden") return false;
  const edge = page.getBoundingClientRect().right - parseFloat(getComputedStyle(page).paddingRight);
  return r.right > edge + 1;
}).map(el => el.tagName.toLowerCase() + "." + [...el.classList].join("."))"""


# Every page must offer the five sections at phone width, and search its scopes (review 0001, finding 1).
NAV = """(() => {
  const shown = el => el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== "hidden";
  const nav = [...document.querySelectorAll(".mast nav a")].filter(shown).length;
  const scopes = document.querySelector(".search-filter");
  return nav === 5 && (!scopes || shown(scopes)) ? "" : `nav links shown: ${nav}` + (scopes && !shown(scopes) ? ", search scopes hidden" : "");
})()"""


async def main():
    paths = sorted(
        "/" + str(p.parent.relative_to(DIST)).replace(".", "") + "/" if p.parent != DIST else "/"
        for p in DIST.rglob("index.html")
    )
    paths = [p.replace("//", "/") for p in paths]
    problems = []
    async with async_playwright() as p:
        # Google Chrome where installed, else the system Chromium
        chromium = shutil.which("chromium") or shutil.which("chromium-browser")
        b = await (
            p.chromium.launch(channel="chrome")
            if shutil.which("google-chrome") or not chromium
            else p.chromium.launch(executable_path=chromium)
        )
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        sem = asyncio.Semaphore(6)

        async def one(path):
            async with sem:
                pg = await ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(f"js: {e}"))
                # a script or frame the Content-Security-Policy blocks shows only as a console message
                pg.on("console", lambda m: errs.append(f"csp: {m.text[:120]}") if "Content Security Policy" in m.text else None)
                pg.on(
                    "response", lambda r: errs.append(f"{r.status} {r.url}") if r.status >= 400 and "127.0.0.1" in r.url else None
                )
                await pg.goto(f"http://127.0.0.1:{PORT}{path}", wait_until="load")
                sw = await pg.evaluate("document.documentElement.scrollWidth")
                broken = await pg.evaluate("[...document.images].filter(i => i.complete && i.naturalWidth === 0).map(i => i.src)")
                # Overflow the page clips (overflow-x: clip) never shows in scrollWidth: also look for any
                # visible element running into the page margin, outside the containers meant to scroll.
                clipped = await pg.evaluate(CLIPPED)
                nav = await pg.evaluate(NAV)
                if errs or broken or sw > 391 or clipped or nav:
                    problems.append((path, sw, errs[:3], broken[:3], clipped[:3], nav))
                await pg.close()

        await asyncio.gather(*(one(x) for x in paths))
        await b.close()
    print(f"{len(paths)} pages checked, {len(problems)} with problems")
    for x in problems[:30]:
        print(" ", x)


asyncio.run(main())
