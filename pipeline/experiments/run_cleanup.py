"""Text-only cleanup test: raw pymupdf text (or existing OCR text) -> clean Markdown with free text models.

Inputs:
  T1 mpra_30958 p4  born-digital, running page number, U+2029 junk separators, hard line breaks
  T2 mpra_31793 p3  born-digital, footnote with sub/superscripts, source typos ('countrieson')
  T3 ew1963 p199    archive.org ABBYY OCR of a 1963 scan (noisy OCR; tests OCR-error repair)

Usage: (opencode serve --pure --port 4096 running) .venv/bin/python pipeline/experiments/run_cleanup.py
Outputs: data/experiments/vision/cleanup/<model-slug>/<input>.md + .json
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).parent))
from oc_client import OpenCodeClient  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/experiments/vision/cleanup"

STRICT = """Below is raw text extracted from ONE page of a PDF (between the markers). Convert it to clean GitHub-flavoured Markdown.

- Re-flow hard line breaks into paragraphs; rejoin words hyphenated across lines; replace stray control/separator characters with normal spaces.
- Remove running headers, footers and bare page numbers.
- Mark section headings with ##. Footnotes: [^n] marker in text, [^n]: definition at the end.
- Do NOT add, drop, reorder or reword any words. Do NOT fix spelling or grammar, even obvious typos.
- Do not use any tools. Output only the Markdown, no commentary.

<<<RAW
{raw}
RAW>>>"""

OCRFIX = """Below is OCR text from ONE scanned page of a 1963 economics journal (between the markers). It has three columns already linearised, OCR misreadings, hard line breaks and broken hyphenation. Convert it to clean GitHub-flavoured Markdown.

- Re-flow lines into paragraphs; rejoin words hyphenated across lines (the OCR shows these as '¬' or '-' at line ends).
- Correct ONLY unambiguous OCR character errors (e.g. 'leas' for 'less', 'pea.sants' for 'peasants', 'oi' for 'or'). When unsure, keep the OCR text as is.
- Drop garbage lines that are clearly scanner noise. Keep the 'Notes' section as footnotes ([^n]: ...).
- Do NOT add, drop, reorder or reword any genuine words. Do not modernise spelling.
- Do not use any tools. Output only the Markdown, no commentary.

<<<RAW
{raw}
RAW>>>"""

MODELS = [
    "opencode/deepseek-v4.1-flash-free",
    "opencode/mimo-v2.6-flash-free",
    "opencode/glm-5.3-flash-free",
    "opencode/big-pickle",
    "opencode/minimax-m3.1-flash-free",
]


def inputs() -> dict[str, tuple[str, str]]:
    src = ROOT / "data/test_pdfs"
    t1 = pymupdf.open(src / "mpra_30958.pdf")[3].get_text()
    t2 = pymupdf.open(src / "mpra_31793.pdf")[2].get_text()
    t3 = (ROOT / "data/experiments/vision/pages/D_ew1963_p199.abbyy.txt").read_text()
    return {"T1_mpra30958_p4": (STRICT, t1), "T2_mpra31793_p3": (STRICT, t2), "T3_ew1963_abbyy": (OCRFIX, t3)}


def run_model(model: str, oc: OpenCodeClient) -> None:
    d = OUT / model.replace("/", "__")
    d.mkdir(parents=True, exist_ok=True)
    for name, (tmpl, raw) in inputs().items():
        (OUT / f"{name}.raw.txt").write_text(raw)
        attempts = []
        for attempt in range(3):
            try:
                res = oc.ask(model, tmpl.format(raw=raw))
            except Exception as e:  # noqa: BLE001
                res = {"text": "", "seconds": None, "error": repr(e)[:400]}
            attempts.append({k: v for k, v in res.items() if k != "text"})
            if res["text"].strip() and not res.get("error"):
                break
            time.sleep(20 * (attempt + 1))
        (d / f"{name}.md").write_text(res["text"])
        (d / f"{name}.json").write_text(json.dumps({"model": model, "input": name, "attempts": attempts}, indent=1, default=str))
        print(
            f"{model:40} {name:18} {res.get('seconds')}s chars={len(res['text'])} tries={len(attempts)}"
            f"{' ERR ' + str(res.get('error'))[:120] if res.get('error') else ''}",
            flush=True,
        )


if __name__ == "__main__":
    oc = OpenCodeClient()
    models = sys.argv[1].split(",") if len(sys.argv) > 1 else MODELS
    with ThreadPoolExecutor(len(models)) as ex:
        list(ex.map(lambda m: run_model(m, oc), models))
