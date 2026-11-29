"""Prepare lectures and talks for the site: data/clean/lectures.json.

Transcripts are YouTube's automatic captions, so the only edits are mechanical: his name as
spoken back by the recogniser ("Shivramkrishna", "Sraam Krishna") is corrected, and filler
sounds ("uh", "um") are removed. Each video also gets a real title and a two-sentence summary
written by Gemini 3.1 Flash Lite from its transcript, because the uploads are titled only
"Part 1: ... - Lecture 4". Model-written titles are labelled as such in the data.
"""

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from indica.providers.base import VisionRequest
from indica.providers.registry import ProviderRegistry

ROOT = Path(__file__).resolve().parent.parent
YT = ROOT / "data" / "youtube"
CACHE = ROOT / "data" / "clean" / "_model_cache"
OUT = ROOT / "data" / "clean" / "lectures.json"

NAME = re.compile(
    r"\b(?:Sashi|Shashi|Sasi|Sashe)?\s*(?:Shiv|Siv|Sriv|Shriv)[a-z]*\s*[Rr]am\s*[Kk]rish?na\b|\bSraam Krishna\b|\bShivramkrishna\b",
    re.I,
)
FILLER = re.compile(r"(?:(?<=\s)|^)(?:uh|um|uhm|erm)(?:,)?\s+", re.I)

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {
            "type": "string",
            "description": "A plain, specific title for this lecture in sentence case, at most 9 words. No 'Lecture N', no colon-subtitle unless needed.",
        },
        "summary": {"type": "string", "description": "Two plain sentences on what the lecture covers."},
    },
    "required": ["title", "summary"],
}
PROMPT = """Below is the start of an automatically transcribed video by the economist Sashi Sivramkrishna.
Video title on YouTube: {title}
Course part: {part}

Write a plain, specific title for what this video covers and a two-sentence summary.

Transcript:
{text}"""


INTRO = re.compile(r"\b(I'm|I am|this is|my name is)\s+(?:[A-Z][a-z]+\s+){0,2}[A-Za-z]*\s?[Kk]rishnan?\b")


def tidy(text):
    text = NAME.sub("Sashi Sivramkrishna", text)
    text = INTRO.sub(lambda m: f"{m.group(1)} Sashi Sivramkrishna", text)  # "I'm Shashidhar Krishna"
    text = re.sub(r"\bSashi Sashi Sivramkrishna\b", "Sashi Sivramkrishna", text)
    return re.sub(r"\s{2,}", " ", FILLER.sub("", text)).strip()


def main():
    cat = json.loads((YT / "catalog.json").read_text())
    videos = cat["videos"] + [{**v, "source": v.get("source", "external")} for v in cat.get("external", [])]
    provider = ProviderRegistry().get("gemini-3.1-flash-lite")

    def one(v):
        f = YT / "clean" / f"{v['id']}.json"
        tr = json.loads(f.read_text()) if f.exists() else None
        segs = [{"start": s["start"], "end": s["end"], "text": tidy(s["text"])} for s in (tr or {}).get("segments", [])]
        rec = {
            "id": v["id"],
            "youtube_title": v["title"],
            "upload_date": v.get("upload_date"),
            "duration": v.get("duration"),
            "source": v.get("source", "own"),
            "series": v.get("series"),
            "description": v.get("description"),
            "thumbnail": v.get("thumbnail"),
            "caption_track": (tr or {}).get("track"),
            "segments": segs,
        }
        if segs and (v.get("series") or v.get("source") == "external"):
            text = " ".join(s["text"] for s in segs)[:7000]
            prompt = PROMPT.format(title=v["title"], part=(v.get("series") or {}).get("part_title"), text=text)
            key = hashlib.sha256(("lecture-v1" + prompt).encode()).hexdigest()[:24]
            cf = CACHE / f"{key}.json"
            if cf.exists():
                ans = json.loads(cf.read_text())
            else:
                r = provider.complete(VisionRequest(prompt=prompt, json_schema=SCHEMA, max_tokens=400, temperature=0))
                ans = r.parsed or {}
                if ans:
                    CACHE.mkdir(parents=True, exist_ok=True)
                    cf.write_text(json.dumps(ans))
            rec["title"], rec["summary"], rec["title_by"] = ans.get("title"), ans.get("summary"), "gemini-3.1-flash-lite"
        else:
            rec["title"], rec["summary"], rec["title_by"] = v["title"], None, "youtube"
        return rec

    with ThreadPoolExecutor(6) as ex:
        recs = list(ex.map(one, videos))
    OUT.write_text(json.dumps(recs, indent=1, ensure_ascii=False))
    course = [r for r in recs if r["series"] and r["series"].get("part")]
    print(f"{len(recs)} videos; {len(course)} course lectures; {sum(1 for r in recs if r['segments'])} with transcripts")
    for r in sorted(course, key=lambda r: (r["series"]["part"], r["series"].get("lecture") or 0))[:12]:
        print(f"  P{r['series']['part']} L{r['series'].get('lecture')}: {r['title']}")


if __name__ == "__main__":
    main()
