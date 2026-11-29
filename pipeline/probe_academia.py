import asyncio, re
from playwright.async_api import async_playwright

URL = "https://independent.academia.edu/SashiSivramkrishna"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--disable-blink-features=AutomationControlled"])
        pg = await b.new_page(
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
        )
        reqs = []
        pg.on(
            "response",
            lambda r: reqs.append((r.status, r.url)) if ("work" in r.url or "paper" in r.url or "/v0/" in r.url) else None,
        )
        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(4000)
        print("title", await pg.title())
        prev = 0
        for i in range(60):
            await pg.mouse.wheel(0, 4000)
            await pg.wait_for_timeout(1200)
            # click any "load more"/"see more" buttons
            for sel in ["text=/Load more/i", "text=/See more/i", "text=/Show more/i"]:
                try:
                    el = pg.locator(sel).first
                    if await el.is_visible():
                        await el.click()
                        await pg.wait_for_timeout(1500)
                except Exception:
                    pass
            html = await pg.content()
            n = len(set(re.findall(r"academia\.edu/(\d{6,})/", html)))
            if i % 5 == 0:
                print(i, n)
            if n == prev and i > 10:
                break
            prev = n
        open("data/academia_profile_rendered.html", "w").write(html)
        print("final", n)
        for s, u in reqs[:40]:
            print(s, u[:160])
        await b.close()


asyncio.run(main())
