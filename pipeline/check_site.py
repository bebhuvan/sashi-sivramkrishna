"""Open every page of the built site (served on :8770) at phone width and report problems:
console errors, failed requests, broken images, and horizontal overflow."""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


async def main():
    paths = sorted("/" + str(p.parent.relative_to(DIST)).replace(".", "") + "/" if p.parent != DIST else "/"
                   for p in DIST.rglob("index.html"))
    paths = [p.replace("//", "/") for p in paths]
    problems = []
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        sem = asyncio.Semaphore(6)

        async def one(path):
            async with sem:
                pg = await ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(f"js: {e}"))
                pg.on("response", lambda r: errs.append(f"{r.status} {r.url}") if r.status >= 400 and "127.0.0.1" in r.url else None)
                await pg.goto(f"http://127.0.0.1:8770{path}", wait_until="load")
                sw = await pg.evaluate("document.documentElement.scrollWidth")
                broken = await pg.evaluate("[...document.images].filter(i => i.complete && i.naturalWidth === 0).map(i => i.src)")
                if errs or broken or sw > 391:
                    problems.append((path, sw, errs[:3], broken[:3]))
                await pg.close()
        await asyncio.gather(*(one(x) for x in paths))
        await b.close()
    print(f"{len(paths)} pages checked, {len(problems)} with problems")
    for x in problems[:30]:
        print(" ", x)


asyncio.run(main())
