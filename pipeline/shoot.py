import asyncio, functools, http.server, sys, threading
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    handler = functools.partial(Quiet, directory=str(ROOT / "design/prototype"))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}"


async def main(pages):
    base = serve()
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        for name in pages:
            for scheme in ("light", "dark"):
                for w, h, tag in ((1440, 900, "desk"), (390, 844, "phone")):
                    pg = await b.new_page(viewport={"width": w, "height": h}, color_scheme=scheme, device_scale_factor=1)
                    await pg.goto(f"{base}/{name}.html")
                    await pg.wait_for_timeout(1200)
                    await pg.screenshot(path=str(ROOT / f"design/shots/{name}-{scheme}-{tag}.png"), full_page=True)
                    await pg.close()
        await b.close()


asyncio.run(main(sys.argv[1:] or ["index", "paper"]))
