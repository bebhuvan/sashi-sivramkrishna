"""Download captions for catalogued videos to data/youtube/raw/<id>.vtt and write timestamped
paragraphs to data/youtube/clean/<id>.json.

Track preference: manual English, then native auto English (en-orig), then any manual, then any
native auto track. Native `*-orig` tracks avoid the translation endpoint that YouTube rate-limits.
"""

import argparse
import json
import re
import shutil
import time
from pathlib import Path

import yt_dlp

ROOT = Path(__file__).resolve().parent.parent / "data" / "youtube"
RAW, CLEAN = ROOT / "raw", ROOT / "clean"
TS = r"(\d+):(\d\d):(\d\d)\.(\d{3})"
CUE = re.compile(TS + r" --> " + TS + r"[^\n]*\n(.*?)(?:\n\n|\Z)", re.S)
INLINE = re.compile(r"<" + TS + r">")
PARA_MIN, PARA_MAX, PAUSE = 45.0, 120.0, 1.5


def secs(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def pick_track(caps):
    manual, auto = caps["manual"], caps["auto_orig"]
    en_manual = [l for l in manual if l == "en" or l.startswith("en-")]
    if en_manual:
        return en_manual[0], "manual"
    if "en-orig" in auto:
        return "en-orig", "auto"
    if manual:
        return manual[0], "manual"
    if auto:
        return auto[0], "auto"
    return None, None


def download(vid, lang, kind, tries=6):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "skip_download": True,
        "subtitlesformat": "vtt",
        "subtitleslangs": [lang],
        "writesubtitles": kind == "manual",
        "writeautomaticsub": kind == "auto",
        "outtmpl": str(RAW / vid),
    }
    if shutil.which("node"):
        opts["js_runtimes"] = {"node": {}}
    for attempt in range(tries):
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                y.download([f"https://www.youtube.com/watch?v={vid}"])
            got = RAW / f"{vid}.{lang}.vtt"
            if got.exists():
                got.rename(RAW / f"{vid}.vtt")
                return True
            return False
        except yt_dlp.utils.DownloadError as e:
            if "429" not in str(e) and "Too Many" not in str(e):
                print(f"    error: {str(e)[:200]}")
                return False
            wait = 60 * 2**attempt
            print(f"    429, sleeping {wait}s")
            time.sleep(wait)
    return False


def words(vtt):
    """Timed words. Auto captions carry per-word <ts> tags on the newly spoken line; the other
    rolling cues only repeat text and are skipped. Manual cues are spread evenly over the cue."""
    out, last_end = [], 0.0
    cues = [(secs(*m.groups()[:4]), secs(*m.groups()[4:8]), m.group(9)) for m in CUE.finditer(vtt)]
    auto = any(INLINE.search(c[2]) for c in cues)
    prev = None
    for start, end, body in cues:
        lines = [l for l in body.split("\n") if l.strip()]
        if not lines:
            continue
        if auto:
            line = lines[-1]
            if end - start < 0.05 or re.sub(r"<[^>]+>", "", line).strip() == prev:
                continue
            parts = re.split(r"(<\d+:\d\d:\d\d\.\d{3}>)", line)
            t = start
            for p in parts:
                if m := INLINE.fullmatch(p):
                    t = secs(*m.groups())
                    continue
                for w in re.sub(r"<[^>]+>", "", p).split():
                    out.append((t, w))
            prev = re.sub(r"<[^>]+>", "", line).strip()
        else:
            text = re.sub(r"<[^>]+>", "", " ".join(lines)).strip()
            if text == prev:
                continue
            prev = text
            ws = text.split()
            for i, w in enumerate(ws):
                out.append((start + (end - start) * i / len(ws), w))
        last_end = end
    return out, last_end


def paragraphs(ws, last_end):
    segs, cur = [], []
    for i, (t, w) in enumerate(ws):
        cur.append((t, w))
        nxt = ws[i + 1][0] if i + 1 < len(ws) else None
        if nxt is None:
            break
        span = nxt - cur[0][0]
        boundary = w[-1] in ".?!" or nxt - t > PAUSE
        if span >= PARA_MAX or (span >= PARA_MIN and boundary):
            segs.append((cur, nxt))
            cur = []
    if cur:
        segs.append((cur, max(last_end, cur[-1][0])))
    return [{"start": round(c[0][0], 2), "end": round(e, 2), "text": " ".join(w for _, w in c)} for c, e in segs]


def clean(vid, lang, kind):
    ws, last_end = words((RAW / f"{vid}.vtt").read_text(encoding="utf-8"))
    segs = paragraphs(ws, last_end)
    doc = {"id": vid, "track": lang, "kind": kind, "segments": segs, "text": "\n\n".join(s["text"] for s in segs)}
    (CLEAN / f"{vid}.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    return doc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", help="only these video ids")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--sleep", type=float, default=4.0)
    ap.add_argument("--reclean", action="store_true", help="rebuild clean json from existing raw vtt")
    args = ap.parse_args()

    cat = json.loads((ROOT / "catalog.json").read_text())
    vids = [v for v in cat["videos"] + cat["external"] if not args.ids or v["id"] in args.ids]
    if args.limit:
        vids = vids[: args.limit]
    RAW.mkdir(parents=True, exist_ok=True)
    CLEAN.mkdir(parents=True, exist_ok=True)

    for n, v in enumerate(vids, 1):
        vid = v["id"]
        lang, kind = pick_track(v["captions"])
        if not lang:
            print(f"[{n}/{len(vids)}] {vid} no captions")
            continue
        if not (RAW / f"{vid}.vtt").exists():
            print(f"[{n}/{len(vids)}] {vid} {lang} ({kind}) {v['title'][:60]}")
            ok = download(vid, lang, kind)
            time.sleep(args.sleep)
            if not ok:
                continue
        if args.reclean or not (CLEAN / f"{vid}.json").exists():
            doc = clean(vid, lang, kind)
            print(f"    {len(doc['segments'])} paragraphs, {len(doc['text']):,} chars")


if __name__ == "__main__":
    main()
