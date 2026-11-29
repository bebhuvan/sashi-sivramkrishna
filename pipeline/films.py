"""Films and documentaries: metadata, stills and the catalogue the site builds from.

    .venv/bin/python pipeline/films.py                 # fetch metadata, cut stills, write the catalogue
    .venv/bin/python pipeline/films.py --candidates    # also save 8 candidate frames per film to pick from

Titles, years and credits below are curated from the sources named next to each film; synopsis and
screenings are the uploader's own description text, quoted, never rewritten. Stills are single frames
cut from the films at the time in STILL_AT (chosen by eye from the candidates), because YouTube only
offers 480x360 letterboxed thumbnails for most of them.

Writes data/films/meta/<id>.json (cached), data/films/stills/<key>.jpg and data/clean/films.json.
"""

import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILMS_DIR = ROOT / "data" / "films"
OUT = ROOT / "data" / "clean" / "films.json"
PY = sys.executable

# Order is the order on the site: the newest film leads.
FILMS = [
    {
        "key": "pawgur",
        "title": "The Incidents at Pawgur, 1830",
        "kind": "Docufiction",
        "year": 2026,
        "platform": "vimeo",
        "video": "1206955897",
        "video_label": "Trailer",
        "site": "https://theincidentsatpawgur1830.in/",
        "credit": "Script, screenplay and direction by Sashi Sivramkrishna, who also produced it. Cinematography and editing by Mithun TM.",
        "press": [
            {
                "outlet": "The Hindu",
                "date": "19 September 2026",
                "title": "Fact, fiction and flying objects: This new docufiction journeys across prehistory, colonial records and UFO encounters in Pavagada",
            }
        ],
        "screenings_text": "Selected for OFFNI Cinefest 2026; a screening at the Bangalore International Centre, Bengaluru, is to be announced.",
        "source": "theincidentsatpawgur1830.in (credits, screenings, press); year from The Hindu, September 2026",
    },
    {
        "key": "indigo-factory",
        "title": "The Indigo Factory",
        "kind": "Documentary",
        "year": None,
        "platform": "youtube",
        "video": "NuY-zQCikGU",
        "source": "YouTube, fairblr channel",
    },
    {
        "key": "curse-of-talakad",
        "title": "The Curse of Talakad",
        "kind": "Documentary",
        "year": None,
        "platform": "youtube",
        "video": "CYbmnHXf07g",
        "source": "YouTube, fairblr channel",
    },
    {
        "key": "a-looming-past",
        "title": "A Looming Past",
        "kind": "Documentary",
        "year": None,
        "platform": "youtube",
        "video": "LBTVQmbQz_I",
        "source": "YouTube, fairblr channel",
    },
    {
        "key": "yes-we-can",
        "title": "Yes We Can",
        "kind": "Documentary",
        "year": 2013,
        "platform": "youtube",
        "video": "4YJOWahClok",
        "credit": "Directed by Sashi Sivramkrishna. Produced for the Public Service Broadcasting Trust; producer and commissioning editor Rajiv Mehrotra.",
        "source": "YouTube, PSBT India channel (year and credits from the description)",
    },
]

# Seconds into each video for the still, chosen by eye from the candidate frames (2026-10-21).
# Pawgur has no entry: Vimeo streams need a login, so its still is Vimeo's own poster frame.
STILL_AT = {
    "indigo-factory": 1594,  # foam on an indigo vat
    "curse-of-talakad": 2197,  # the Kaveri at Talakad
    "a-looming-past": 2148,  # a weaver at the loom
    "yes-we-can": 1470,  # an entrepreneur at his desk (one of few frames without burned-in subtitles)
}


def run(*args):
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout


def meta(film):
    path = FILMS_DIR / "meta" / f"{film['video']}.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        if film["platform"] == "youtube":
            d = json.loads(
                run(
                    PY,
                    "-m",
                    "yt_dlp",
                    "--skip-download",
                    "--no-warnings",
                    "-j",
                    f"https://www.youtube.com/watch?v={film['video']}",
                )
            )
            keep = {
                k: d.get(k)
                for k in (
                    "id",
                    "title",
                    "description",
                    "duration",
                    "upload_date",
                    "channel",
                    "channel_url",
                    "width",
                    "height",
                    "playable_in_embed",
                )
            }
        else:
            url = f"https://vimeo.com/api/oembed.json?url=https://vimeo.com/{film['video']}&width=1920"
            d = json.loads(urllib.request.urlopen(url, timeout=30).read())
            keep = {
                "id": film["video"],
                "title": d["title"],
                "description": d.get("description"),
                "duration": d.get("duration"),
                "upload_date": (d.get("upload_date") or "")[:10].replace("-", ""),
                "channel": d.get("author_name"),
                "channel_url": d.get("author_url"),
                "thumbnail_url": d.get("thumbnail_url"),
                "width": d.get("width"),
                "height": d.get("height"),
                "playable_in_embed": True,
            }
        path.write_text(json.dumps(keep, indent=1, ensure_ascii=False))
    return json.loads(path.read_text())


def stream_url(film):
    page = (
        f"https://www.youtube.com/watch?v={film['video']}"
        if film["platform"] == "youtube"
        else f"https://vimeo.com/{film['video']}"
    )
    return run(
        PY, "-m", "yt_dlp", "-g", "--no-warnings", "-f", "bv*[height<=1080][protocol=https]/bv*[height<=1080]/b", page
    ).splitlines()[0]


def frame(url, at, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-ss", str(at), "-i", url, "-frames:v", "1", "-q:v", "2", str(dest)], check=True
    )


def split_description(text):
    """First paragraph is the synopsis; a paragraph mentioning where it was screened is kept as is.
    Hashtag lines, links and long biographies are left out."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    paras = [p for p in paras if not p.startswith("#")]
    synopsis = paras[0] if paras else ""
    # Only a paragraph that lists this film's screenings ("Screened at …", "The Curse of Talakad was
    # screened at: …"), not a biography that mentions another film's.
    screenings = next((p for p in paras[1:] if re.match(r"(screened at|the [^.]{1,60} was screened at)", p, re.I)), None)
    return re.sub(r"\s+", " ", synopsis), (re.sub(r"\s+", " ", screenings) if screenings else None)


def main():
    out = []
    for film in FILMS:
        m = meta(film)
        synopsis, screenings = split_description(m.get("description"))
        if film["key"] == "yes-we-can":  # the description's first line is the synopsis; the rest is a PSBT bio
            synopsis = synopsis.split(" Directed by")[0]
        if "--candidates" in sys.argv:
            url, dur = stream_url(film), int(m["duration"])
            for i in range(1, 9):
                frame(url, dur * i // 9, FILMS_DIR / "candidates" / f"{film['key']}_{dur * i // 9}.jpg")
        still = FILMS_DIR / "stills" / f"{film['key']}.jpg"
        if not still.exists():
            if film["key"] in STILL_AT:
                frame(stream_url(film), STILL_AT[film["key"]], still)
            elif film["platform"] == "vimeo" and m.get("thumbnail_url"):
                still.parent.mkdir(parents=True, exist_ok=True)
                still.write_bytes(urllib.request.urlopen(m["thumbnail_url"], timeout=30).read())
        watch = (
            f"https://www.youtube.com/watch?v={film['video']}"
            if film["platform"] == "youtube"
            else f"https://vimeo.com/{film['video']}"
        )
        out.append(
            {
                **{k: v for k, v in film.items() if k != "screenings_text"},
                "synopsis": synopsis,
                "screenings": film.get("screenings_text") or screenings,
                "duration": m.get("duration"),
                "uploaded": m.get("upload_date"),
                "channel": m.get("channel"),
                "watch_url": watch,
                "still": str(still.relative_to(ROOT)) if still.exists() else None,
            }
        )
        print(f"{film['key']}: {m.get('duration')} s, still {'yes' if still.exists() else 'no'}")
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
