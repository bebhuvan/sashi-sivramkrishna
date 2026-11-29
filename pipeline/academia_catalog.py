"""Build data/academia/catalog.json: every work on Sashi's Academia.edu profile.

Academia.edu sits behind Cloudflare, so we use curl_cffi's Chrome impersonation.
The profile lazy-loads works from /v0/profiles/works in pages of 20.
"""
import html as htmllib
import json
import re
import time
from pathlib import Path

from curl_cffi import requests

USER_ID = 2241773
PROFILE = "https://independent.academia.edu/SashiSivramkrishna"
API = "https://independent.academia.edu/v0/profiles/works"
OUT = Path(__file__).resolve().parent.parent / "data" / "academia" / "catalog.json"


def text(fragment):
    return htmllib.unescape(re.sub(r"<[^>]+>", "", fragment or "")).strip()


def parse_strip(h):
    g = lambda pat: (m.group(1) if (m := re.search(pat, h, re.S)) else None)
    title_a = g(r'wp-workCard--title">\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>')
    url = g(r'wp-workCard--title">\s*<a[^>]*href="([^"]+)"')
    title = g(r'wp-workCard--title">\s*<a[^>]*>(.*?)</a>')
    meta_div = g(r'wp-workCard--title">.*?</div>\s*<div class="wp-workCard_item">(.*?)</div>')
    meta = [text(s) for s in re.findall(r"<span>(.*?)</span>", meta_div or "")]
    meta = [m.strip(" ,") for m in meta if m.strip(" ,")]
    year = next((m for m in reversed(meta) if re.fullmatch(r"\d{4}", m)), None)
    venue = ", ".join(m for m in meta if m != year) or None
    abstract = g(r'js-work-more-abstract-untruncated hidden">(.*?)</span>') or g(
        r'wp-workCard_item">\s*<span>(.*?)</span>\s*</div>\s*<div class="wp-workCard_item wp-workCard--actions')
    att = g(r"&quot;attachment_id&quot;:(\d+)")
    return {
        "work_id": int(g(r'data-work-id="(\d+)"')),
        "title": text(title),
        "url": url,
        "venue": venue,
        "year": int(year) if year else None,
        "abstract": text(abstract) or None,
        "attachment_id": int(att) if att else None,
        "download_url": g(r'href="(https://www\.academia\.edu/attachments/[^"]+)"'),
        "thumbnail": g(r'class="work-thumbnail" src="([^"]+)"'),
    }


def main():
    s = requests.Session(impersonate="chrome")
    s.get(PROFILE, timeout=30)
    hdr = {"Accept": "application/json", "X-Requested-With": "XMLHttpRequest", "Referer": PROFILE}
    works, offset = [], 0
    while True:
        r = s.get(API, params={"subdomain_param": "api", "user_id": USER_ID, "per_page": 20, "offset": offset},
                  headers=hdr, timeout=30)
        r.raise_for_status()
        batch = r.json().get("works", [])
        if not batch:
            break
        works += [parse_strip(w["html"]) for w in batch]
        offset += 20
        time.sleep(1)
    seen, unique = set(), []
    for w in works:
        if w["work_id"] not in seen:
            seen.add(w["work_id"]); unique.append(w)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(unique, indent=1, ensure_ascii=False))
    print(f"{len(unique)} works -> {OUT}")


if __name__ == "__main__":
    main()
