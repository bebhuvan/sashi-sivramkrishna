"""Screenshot pages of the built site (served on :8770) into design/shots/site/."""

import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "design" / "shots" / "site"


async def main(paths, height):
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        for path in paths:
            for scheme, w in (("light", 1440), ("dark", 1440), ("light", 390)):
                pg = await b.new_page(viewport={"width": w, "height": 900}, color_scheme=scheme)
                errors = []
                pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)  # noqa: B023 (page closes this pass)
                pg.on("pageerror", lambda e: errors.append(str(e)))  # noqa: B023 (page closes this pass)
                await pg.goto(f"http://127.0.0.1:8770{path}")
                await pg.wait_for_timeout(600)
                await pg.evaluate(
                    "async () => { for (let y = 0; y < document.body.scrollHeight; y += 800) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 40)); } window.scrollTo(0, 0); }"
                )
                await pg.wait_for_timeout(800)
                name = (path.strip("/").replace("/", "_") or "home")[:60] + f"-{scheme}-{w}"
                await pg.screenshot(
                    path=str(OUT / f"{name}.png"),
                    full_page=height == 0,
                    clip=None if height == 0 else {"x": 0, "y": 0, "width": w, "height": height},
                )
                sw = await pg.evaluate("document.documentElement.scrollWidth")
                if errors or sw > w:
                    print(f"{path} [{scheme} {w}]: errors={errors[:3]} scrollWidth={sw}")
                await pg.close()
        await b.close()


if __name__ == "__main__":
    h = int(sys.argv[1]) if sys.argv[1:] and sys.argv[1].isdigit() else 0
    asyncio.run(main([a for a in sys.argv[1:] if not a.isdigit()], h))
