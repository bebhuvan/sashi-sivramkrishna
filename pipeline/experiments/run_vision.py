"""Run page-image -> Markdown transcription across free OpenCode models + Gemini baseline.

Usage:
  (in another shell) opencode serve --pure --port 4096
  .venv/bin/python pipeline/experiments/run_vision.py [--models m1,m2] [--pages A,B]

Outputs: data/experiments/vision/out/<model-slug>/<page>.md and .json (timing, tokens, errors).
Keys for Gemini are read from the sibling Indica project's .env (never printed).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
from oc_client import OpenCodeClient  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "data/experiments/vision/pages"
OUT = ROOT / "data/experiments/vision/out"
load_dotenv(ROOT.parent / "Indica doc parse/.env")

PROMPT = """Transcribe the attached page image into clean GitHub-flavoured Markdown.

Rules:
- Reproduce every word exactly as printed, including spelling mistakes; do not correct, summarise, paraphrase or translate.
- Natural reading order: for multi-column layouts read each column top to bottom, left to right.
- Use Markdown headings (#, ##) for titles and section headings; keep bylines and column names as plain lines.
- Join lines into flowing paragraphs; rejoin words hyphenated across line breaks.
- Tables become Markdown tables. Mathematical symbols may be written in LaTeX ($...$).
- Footnotes: put [^n] markers in the text and [^n]: definitions at the end.
- Omit running headers, page numbers, advertisements, photos and their captions.
- Text cut off at the image edge: transcribe what is visible; do not invent the rest.
- Do not use any tools. Output only the Markdown, with no preamble or commentary."""

FREE_VISION = [
    "opencode/mimo-v2.6-flash-free",
    "opencode/nemotron-3.5-super-vl-free",
    "opencode/deepseek-v4.1-flash-free",
    "opencode/glm-5.3-flash-free",
    "opencode/longcat-2.5-preview-free",
    "opencode/minimax-m3.1-flash-free",
]
GEMINI = ["gemini/gemini-2.5-flash", "gemini/gemini-3.1-flash-lite"]


def gemini_call(model_id: str, prompt: str, image: Path) -> dict:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    mime = "image/jpeg" if image.suffix == ".jpg" else "image/png"
    t0 = time.time()
    try:
        r = client.models.generate_content(
            model=model_id,
            contents=[types.Part.from_bytes(data=image.read_bytes(), mime_type=mime), prompt],
            config=types.GenerateContentConfig(temperature=0.0, max_output_tokens=16000),
        )
        u = r.usage_metadata
        return {
            "text": r.text or "",
            "seconds": round(time.time() - t0, 1),
            "tokens": {"input": u.prompt_token_count, "output": u.candidates_token_count, "reasoning": u.thoughts_token_count},
            "error": None,
        }
    except Exception as e:  # noqa: BLE001
        return {"text": "", "seconds": round(time.time() - t0, 1), "tokens": None, "error": repr(e)[:500]}


def run_model(model: str, pages: list[Path], oc: OpenCodeClient | None) -> None:
    slug = model.replace("/", "__")
    d = OUT / slug
    d.mkdir(parents=True, exist_ok=True)
    for img in pages:
        name = img.stem
        attempts = []
        for attempt in range(3):
            if model.startswith("gemini/"):
                res = gemini_call(model.split("/", 1)[1], PROMPT, img)
            else:
                try:
                    res = oc.ask(model, PROMPT, img)
                except Exception as e:  # noqa: BLE001
                    res = {"text": "", "seconds": None, "tokens": None, "error": repr(e)[:500]}
            attempts.append({k: v for k, v in res.items() if k != "text"})
            if res["text"].strip() and not res.get("error"):
                break
            time.sleep(20 * (attempt + 1))
        (d / f"{name}.md").write_text(res["text"])
        (d / f"{name}.json").write_text(json.dumps({"model": model, "page": name, "attempts": attempts}, indent=1, default=str))
        err = res.get("error")
        print(
            f"{model:42} {name:18} {res.get('seconds')}s chars={len(res['text'])} tries={len(attempts)}"
            f"{' ERR ' + str(err)[:120] if err else ''}",
            flush=True,
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(FREE_VISION + GEMINI))
    ap.add_argument("--pages", default="A,B,C,D,E")
    a = ap.parse_args()
    want = set(a.pages.split(","))
    pages = sorted(p for p in PAGES.glob("*.*g") if p.name[0] in want)
    oc = OpenCodeClient()
    models = a.models.split(",")
    with ThreadPoolExecutor(len(models)) as ex:
        list(ex.map(lambda m: run_model(m, pages, oc), models))


if __name__ == "__main__":
    main()
