"""Build data/youtube/catalog.json: every video on Sashi's YouTube channels, plus external talks.

Per-video metadata is cached in data/youtube/meta/<id>.json so reruns are cheap; pass --refresh to refetch.
"""

import argparse
import json
import re
import shutil
import time
from pathlib import Path

import yt_dlp

CHANNELS = [
    {
        "key": "sashi",
        "url": "https://www.youtube.com/@sashisivramkrishna",
        "role": "Sashi's own channel (MMT macroeconomics course and talks)",
    },
    {
        "key": "fair",
        "url": "https://www.youtube.com/@fairblr",
        "role": "Foundation to Aid Industrial Recovery (FAIR): documentaries directed/produced by Sashi",
    },
]
EXTERNAL = {
    "0oVSzMKM7Gc": "Lecture: Intro to Modern Money Theory, YSI South Asia (2023)",
    "guVu5WAKLrs": "Talk: Economics of Digital Money, Centre for Budget Studies, CUSAT",
    "8B018lVRWQM": "Talk: Retracing Buchanan's Journey, Bangalore International Centre (2022)",
    "Th8l4WKn8o0": "Panel clip: Deciphering the Budget 2022, Dayananda Sagar University",
    "YHBNcYftCaw": "Panel clip: Deciphering the Budget 2022, Dayananda Sagar University",
}
ROOT = Path(__file__).resolve().parent.parent / "data" / "youtube"
META = ROOT / "meta"
SERIES = re.compile(r"Part (\d+): (.+?) - Lecture (\d+)", re.I)


def ydl(flat_mode):
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "ignoreerrors": True}
    if flat_mode:
        opts["extract_flat"] = "in_playlist"
    if shutil.which("node"):
        opts["js_runtimes"] = {"node": {}}
    return yt_dlp.YoutubeDL(opts)


def flat(url):
    with ydl(True) as y:
        info = y.extract_info(url, download=False)
    return (info or {}).get("entries") or []


def tab(url):
    try:
        return flat(url)
    except yt_dlp.utils.DownloadError:
        return []


def video_meta(vid, refresh):
    path = META / f"{vid}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())
    for attempt in range(5):
        with ydl(False) as y:
            info = y.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
        if info:
            break
        time.sleep(30 * 2**attempt)
    else:
        return None
    auto = info.get("automatic_captions") or {}
    rec = {
        "id": vid,
        "title": info.get("title"),
        "upload_date": info.get("upload_date"),
        "duration": info.get("duration"),
        "description": info.get("description"),
        "thumbnail": info.get("thumbnail"),
        "view_count": info.get("view_count"),
        "like_count": info.get("like_count"),
        "channel": info.get("channel"),
        "channel_id": info.get("channel_id"),
        "channel_url": info.get("channel_url"),
        "language": info.get("language"),
        "chapters": [{k: c[k] for k in ("start_time", "end_time", "title")} for c in info.get("chapters") or []],
        "captions": {
            "manual": sorted(info.get("subtitles") or {}),
            "auto_orig": sorted(k for k in auto if k.endswith("-orig")),
            "auto_translated": len([k for k in auto if not k.endswith("-orig")]),
        },
    }
    META.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    time.sleep(1.5)
    return rec


def series(title):
    if m := SERIES.search(title or ""):
        return {"part": int(m[1]), "part_title": m[2].strip(), "lecture": int(m[3])}
    if (title or "").strip().lower() == "introduction to the course":
        return {"part": 0, "part_title": "Introduction", "lecture": 0}
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()

    channels, playlists, order, kind = [], [], {}, {}
    for ch in CHANNELS:
        ids = []
        for t in ("videos", "shorts", "streams"):
            for e in tab(f"{ch['url']}/{t}"):
                if e.get("id") and e["id"] not in ids:
                    ids.append(e["id"])
                    kind[e["id"]] = t.rstrip("s")
        pls = [e for e in tab(f"{ch['url']}/playlists") if e.get("id") and not e["id"].startswith(("FL", "LL"))]
        for p in pls:
            members = flat(f"https://www.youtube.com/playlist?list={p['id']}")
            playlists.append(
                {
                    "id": p["id"],
                    "title": p.get("title"),
                    "channel": ch["key"],
                    "video_ids": [e["id"] for e in members if e.get("id")],
                }
            )
            for e in members:
                if e.get("id") and e["id"] not in ids:
                    ids.append(e["id"])
            time.sleep(1)
        for i in ids:
            order.setdefault(i, ch["key"])
        channels.append({**ch, "video_count": len(ids), "playlist_count": len(pls)})
        print(f"{ch['key']}: {len(ids)} videos, {len(pls)} playlists")

    membership = {}
    for p in playlists:
        for idx, vid in enumerate(p["video_ids"], 1):
            membership.setdefault(vid, []).append({"id": p["id"], "title": p["title"], "index": idx})

    videos, external = [], []
    all_ids = list(order) + [v for v in EXTERNAL if v not in order]
    for n, vid in enumerate(all_ids, 1):
        rec = video_meta(vid, args.refresh)
        if not rec:
            print(f"  [{n}/{len(all_ids)}] {vid} unavailable")
            continue
        rec = {**rec, "playlists": membership.get(vid, []), "series": series(rec["title"])}
        if vid in order:
            videos.append({**rec, "source": order[vid], "kind": kind.get(vid, "video")})
        else:
            external.append({**rec, "source": "external", "note": EXTERNAL[vid]})
        if n % 20 == 0:
            print(f"  {n}/{len(all_ids)}")

    titles = {}
    for v in videos:
        if v["series"]:
            titles.setdefault(v["series"]["part"], []).append(v["series"]["part_title"])
    for v in videos:
        if v["series"]:
            t = titles[v["series"]["part"]]
            v["series"]["part_title"] = max(set(t), key=t.count)

    out = {
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "channels": channels,
        "playlists": playlists,
        "videos": videos,
        "external": external,
    }
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / "catalog.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"{len(videos)} channel videos, {len(external)} external, {len(playlists)} playlists -> {ROOT / 'catalog.json'}")


if __name__ == "__main__":
    main()
