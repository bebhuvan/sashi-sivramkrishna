"""Download every PDF in data/academia/catalog.json using a logged-in Academia.edu session.

Academia.edu needs an account to download, blocks headless Chrome at Cloudflare, and rotates
its login token as you use it, so copying cookies into another HTTP client goes stale after one
request. Everything therefore happens inside one headed Chrome with a persistent profile
(data/.browser). Its window opens on screen; log in there when asked, then leave it alone.

    python pipeline/academia_download.py            # downloads, resumable; asks for login if needed
    python pipeline/academia_download.py --limit 3  # quick test
"""

import argparse
import asyncio
import json
import random
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "academia" / "catalog.json"
PDF_DIR = ROOT / "data" / "academia" / "pdf"
PROFILE_DIR = ROOT / "data" / ".browser"
LOG = ROOT / "data" / "academia" / "download_log.json"


async def logged_in(page):
    for _ in range(3):
        try:
            await page.goto("https://www.academia.edu/", wait_until="domcontentloaded")
            break
        except Exception:  # aborted by a redirect already in flight, e.g. right after login
            await page.wait_for_timeout(2000)
    for _ in range(20):  # Cloudflare's interstitial clears itself in a headed browser
        await page.wait_for_timeout(1500)
        try:
            title = await page.title()
            cls = await page.evaluate("document.body ? document.body.className : ''")
        except Exception:
            continue
        if title and "Just a moment" not in title:
            # the logged-out site marks <body> with "logged_out"; the logged-in app has no body class
            has_token = any(c["name"] == "login_token" for c in await page.context.cookies())
            return has_token and "logged_out" not in cls
    return False


async def ensure_login(page):
    if await logged_in(page):
        return
    await page.goto("https://www.academia.edu/login")
    await page.bring_to_front()
    print("Log in to Academia.edu in the Chrome window. Waiting up to 10 minutes...", flush=True)
    for _ in range(120):
        await page.wait_for_timeout(5000)
        if any(c["name"] == "login_token" for c in await page.context.cookies()) and "/login" not in page.url:
            await page.wait_for_timeout(3000)
            if await logged_in(page):
                print("Logged in.", flush=True)
                return
    raise SystemExit("Timed out waiting for login.")


async def wait_for_human_check(page, dest):
    """Academia shows 'Please confirm you are a human' after a burst of downloads. Wait for a person.

    Solving it can start the pending download straight away, so we also listen for that.
    Returns the Download if one arrived, True if the check cleared, False if there was no check."""
    try:
        text = await page.evaluate("document.body ? document.body.innerText : ''")
    except Exception:
        return False
    if "confirm you are a human" not in text.lower():
        return False
    got = []

    def on_download(d):
        got.append(d)

    page.on("download", on_download)
    await page.bring_to_front()
    print(
        "Academia is asking to confirm you are human. Complete it in the Chrome window; waiting up to 15 minutes...", flush=True
    )
    try:
        for _ in range(180):
            await page.wait_for_timeout(5000)
            if got:
                await got[0].save_as(dest)
                print("Check cleared, continuing.", flush=True)
                return got[0]
            try:
                text = await page.evaluate("document.body ? document.body.innerText : ''")
            except Exception:
                continue
            if "confirm you are a human" not in text.lower():
                print("Check cleared, continuing.", flush=True)
                return True
    finally:
        page.remove_listener("download", on_download)
    raise SystemExit("Timed out waiting for the human check.")


async def fetch(page, w, dest):
    async with page.expect_download(timeout=60_000) as dl:
        try:
            await page.goto(w["download_url"])
        except Exception:
            pass  # navigation is aborted when the response is a download
    d = await dl.value
    await d.save_as(dest)
    return d


async def main(limit):
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    works = [w for w in json.loads(CATALOG.read_text()) if w["download_url"]]
    log = json.loads(LOG.read_text()) if LOG.exists() else {}
    have = {f.stem for f in PDF_DIR.iterdir() if f.suffix in (".pdf", ".doc", ".docx", ".xlsx")}
    todo = [w for w in works if str(w["work_id"]) not in have][:limit]
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            str(PROFILE_DIR),
            channel="chrome",
            headless=False,
            accept_downloads=True,
            args=["--disable-blink-features=AutomationControlled", "--window-size=1100,850"],
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await ensure_login(page)
        print(f"{len(todo)} to download", flush=True)
        for i, w in enumerate(todo, 1):
            dest = PDF_DIR / f"{w['work_id']}.pdf"
            try:
                try:
                    d = await fetch(page, w, dest)
                except Exception:
                    cleared = await wait_for_human_check(page, dest)
                    if not cleared:
                        raise
                    d = cleared if cleared is not True else await fetch(page, w, dest)
                ext = Path(d.suggested_filename).suffix.lower()
                if ext in (".doc", ".docx", ".xlsx"):  # some works were uploaded as Office files
                    dest = dest.rename(dest.with_suffix(ext))
                    ok = True
                else:
                    ok = dest.read_bytes()[:5] == b"%PDF-"
                    if not ok:
                        dest = dest.rename(dest.with_suffix(".bad"))
                log[str(w["work_id"])] = {"ok": ok, "filename": d.suggested_filename, "bytes": dest.stat().st_size}
                print(f"[{i}/{len(todo)}] {'ok ' if ok else 'BAD'} {w['work_id']} {d.suggested_filename}", flush=True)
            except Exception as e:
                log[str(w["work_id"])] = {"ok": False, "error": str(e)[:200], "landed": page.url}
                print(f"[{i}/{len(todo)}] FAIL {w['work_id']} landed on {page.url[:80]}", flush=True)
                if "signup" in page.url or "login" in page.url:
                    await ensure_login(page)
            LOG.write_text(json.dumps(log, indent=1))
            await page.wait_for_timeout(random.uniform(8000, 15000))
        await ctx.close()
    print(f"done: {sum(1 for f in PDF_DIR.iterdir() if f.suffix != '.bad')}/{len(works)} files on disk", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10_000)
    asyncio.run(main(ap.parse_args().limit))
