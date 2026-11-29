"""Burst / repeatability test: N concurrent transcriptions of one page on one free model.

Shows (a) whether OpenCode's free tier rate-limits a modest parallel batch and
(b) run-to-run variance of fidelity (free models are sampled; one lucky run proves little).

Usage: .venv/bin/python pipeline/experiments/burst_test.py opencode/deepseek-v4.1-flash-free E_toi_column 8
"""

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from oc_client import OpenCodeClient  # noqa: E402
from run_vision import PROMPT, gemini_call  # noqa: E402
from score import ref_for, score  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
model, page, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
img = next((ROOT / "data/experiments/vision/pages").glob(f"{page}.*g"))
out = ROOT / "data/experiments/vision/burst" / model.replace("/", "__")
out.mkdir(parents=True, exist_ok=True)
oc = OpenCodeClient()
ref = ref_for(page)


def one(i: int) -> dict:
    try:
        r = gemini_call(model.split("/", 1)[1], PROMPT, img) if model.startswith("gemini/") else oc.ask(model, PROMPT, img)
    except Exception as e:  # noqa: BLE001
        r = {"text": "", "seconds": None, "error": repr(e)[:200]}
    (out / f"{page}.{i}.md").write_text(r["text"])
    s = score(ref, r["text"]) if r["text"] else {}
    row = {
        "i": i,
        "secs": r.get("seconds"),
        "error": str(r.get("error"))[:200] if r.get("error") else None,
        **{k: s.get(k) for k in ("word", "num", "miss", "extra")},
        "diffs": [d for d in s.get("diffs", []) if not d.startswith("numbers")][:8],
    }
    print(json.dumps(row), flush=True)
    return row


t0 = time.time()
with ThreadPoolExecutor(n) as ex:
    rows = list(ex.map(one, range(n)))
(out / f"{page}.summary.json").write_text(json.dumps({"wall": round(time.time() - t0, 1), "rows": rows}, indent=1))
print("wall", round(time.time() - t0, 1))
