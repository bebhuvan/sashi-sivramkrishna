"""Run Indica over every Academia PDF: data/extract/academia/<work_id>/{json,md,manifest}.

Born-digital pages come from the PDF text layer; scanned pages, vector-outlined text and broken
font encodings go to Gemini 3.1 Flash Lite. Triage decides which pages must be forced through
the vision model (the text layer is missing or garbage there). Resumable; three files at a time.

    python pipeline/extract_academia.py            # everything not yet extracted
    python pipeline/extract_academia.py 48964538   # specific work ids
"""

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "academia" / "pdf"
TRIAGE = ROOT / "data" / "academia" / "triage.json"
OUT = ROOT / "data" / "extract" / "academia"
LOG = OUT / "_runs.jsonl"
MODEL = "gemini-3.1-flash-lite"
INDICA = str(ROOT / ".venv" / "bin" / "indica")


def needs_forced_vlm(row):
    """Text layer absent (outlined glyphs) or unreadable (broken font maps): read the pixels instead."""
    return row["kind"] == "empty" or (row["kind"] == "digital" and row["text_quality"] < 0.5)


def run(row):
    wid = str(row["work_id"])
    out = OUT / wid
    if (out / f"{wid}.md").exists():
        return None
    cmd = [
        INDICA,
        "parse",
        str(SRC / row["file"]),
        "--out",
        str(out),
        "--engine",
        "native",
        "--model",
        MODEL,
        "--format",
        "json,md,manifest",
        "--source-url",
        f"https://www.academia.edu/{wid}",
    ]
    if needs_forced_vlm(row):
        cmd.append("--force-vlm")
    t = time.time()
    # check=False: the return code is recorded per work below, so one failed extraction does not stop the batch
    p = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, "PYTHONWARNINGS": "ignore"}, check=False)
    rec = {
        "work_id": int(wid),
        "ok": p.returncode == 0 and (out / f"{wid}.md").exists(),
        "seconds": round(time.time() - t, 1),
        "forced_vlm": needs_forced_vlm(row),
        "kind": row["kind"],
        "pages": row["pages"],
        "error": p.stderr[-600:] if p.returncode else None,
    }
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"{'ok ' if rec['ok'] else 'ERR'} {wid} {row['kind']:<8} {row['pages']:>3}pp {rec['seconds']}s", flush=True)
    return rec


def main(ids):
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [r for r in json.loads(TRIAGE.read_text()) if r["format"] == "pdf"]
    if ids:
        rows = [r for r in rows if str(r["work_id"]) in ids]
    rows.sort(key=lambda r: r["pages"])  # short columns first, so problems show up early
    with ThreadPoolExecutor(3) as ex:
        results = [r for r in ex.map(run, rows) if r]
    bad = [r for r in results if not r["ok"]]
    print(f"done: {len(results) - len(bad)} ok, {len(bad)} failed, {len(rows) - len(results)} already extracted")


if __name__ == "__main__":
    main(set(sys.argv[1:]))
