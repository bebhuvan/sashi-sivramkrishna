"""Read a scanned numeric table with several independent models and vote cell by cell.

Small numerals in old scans are where single models silently misread digits (two Gemini models
disagreed in over half the rows of the 2002 HDI tables). Each reader returns rows as
"label | n1 | n2 | ...". A cell's value is accepted when at least MAJORITY readers agree, or when two or more agree and no
other value has as many; completed rows must also pass the table's own arithmetic checks.
Otherwise the cell is left for a person, with every reading shown. Optional row checks (e.g. HDI = mean
of the three indices) are applied to the voted values.

    python pipeline/table_vote.py 1831701 5-8 --cols 14 --check hdi_mean
Output: data/clean/tables/<work_id>_p<pages>.json
"""

import argparse
import base64
import json
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pymupdf
from dotenv import dotenv_values
from google import genai
from google.genai import types

ROOT = Path(__file__).resolve().parent.parent
ENV = dotenv_values(ROOT / ".env")
OUT = ROOT / "data" / "clean" / "tables"
READERS = ["gemini-3.1-flash-lite", "gemini-2.5-flash", "qwen/qwen3.7-flash", "qwen/qwen3.8-flash"]
MAJORITY = 3

PROMPT = (
    "This page has one data table. Output ONLY its data rows, one per line: the row label, then "
    "the {n} numbers in order, all separated by ' | '. Copy every digit and minus sign exactly as "
    "printed. No header row, no commentary, no code fences."
)

# Arithmetic the printed table must satisfy, as (columns involved, test). Columns are 0-based.
CHECKS = {
    # Adjusted HDI tables (Sivramkrishna & Panigrahi 2002): C4 = mean(C1..C3) to 3 decimals;
    # C11 = C10 - C5 and C14 = C13 - C8 (rank changes).
    "hdi_mean": [
        ((0, 1, 2, 3), lambda v: abs((v[0] + v[1] + v[2]) / 3 - v[3]) <= 0.0015),
        ((4, 9, 10), lambda v: v[1] - v[0] == v[2]),
        ((7, 12, 13), lambda v: v[1] - v[0] == v[2]),
    ],
}


# Cells a person settled by looking at the scan: {work_id: {(page, row label, column): (value, note)}}
OVERRIDES = {
    "1831701": {
        (8, "Uruguay", 12): (
            "0.736",
            "checked by eye against the 300/400 dpi scan, 2026-10-21; both Gemini readers had 0.756, both Qwen readers 0.736",
        )
    },
}


def read(model, png, n):
    prompt = PROMPT.format(n=n)
    if model.startswith("gemini"):
        c = genai.Client(api_key=ENV["GEMINI_API_KEY"])
        r = c.models.generate_content(
            model=model, contents=[types.Part.from_bytes(data=png, mime_type="image/png"), prompt], config={"temperature": 0}
        )
        reason = str(r.candidates[0].finish_reason) if r.candidates else "none"
        return r.text or "", reason
    err = None
    for attempt in range(4):
        try:
            r = httpx.post(
                "https://openrouter.ai/api/v1/chat/completions",
                timeout=300,
                headers={"Authorization": f"Bearer {ENV['OPENROUTER_API_KEY']}"},
                json={
                    "model": model,
                    "temperature": 0,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "image_url",
                                    "image_url": {"url": "data:image/png;base64," + base64.b64encode(png).decode()},
                                },
                                {"type": "text", "text": prompt},
                            ],
                        }
                    ],
                },
            )
            j = r.json()
            if "choices" in j and j["choices"][0]["message"].get("content"):
                return j["choices"][0]["message"]["content"], j["choices"][0].get("finish_reason")
            err = j.get("error", {}).get("message", r.status_code)
        except Exception as e:  # network errors, bad JSON
            err = str(e)
        time.sleep(5 * 2**attempt)
    return "", f"error {err}"


def key(label):
    return re.sub(r"[^a-z]", "", label.lower())


def parse(text, n):
    rows = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        if len(parts) == n + 1 and key(parts[0]):
            rows.append((parts[0], [p.replace("−", "-").replace("–", "-") for p in parts[1:]]))
    return rows


def same_row(a, b):
    """Readers spell labels differently ("Republic of Iraq" / "Iraq", "Korea, Republic of")."""
    import difflib

    ta, tb = set(re.findall(r"[a-z]+", a.lower())), set(re.findall(r"[a-z]+", b.lower()))
    if ta and tb and (ta <= tb or tb <= ta):
        return True
    return difflib.SequenceMatcher(None, key(a), key(b)).ratio() >= 0.8


def align(readings):
    """Group rows across readers by label similarity, searching near the row's position."""
    groups = []  # list of {reader: (label, values)}
    for m, rows in readings.items():
        start = 0
        for _i, (label, vals) in enumerate(rows):
            hit = None
            for g in groups[max(0, start - 3) : start + 6]:
                if m not in g and any(same_row(label, l) for l, _ in g.values()):
                    hit = g
                    break
            if hit is None:
                hit = {}
                groups.insert(min(start, len(groups)), hit)
            if m not in hit:  # a reader that lists a row twice keeps its first reading
                hit[m] = (label, vals)
            start = groups.index(hit) + 1
    merged = []
    for g in groups:  # one country filed twice: neighbouring groups with the same label and different readers
        prev = merged[-1] if merged else None
        similar_values = prev and any(
            sum(x == y for x, y in zip(va, vb, strict=False)) >= 0.8 * len(va) for _, va in prev.values() for _, vb in g.values()
        )
        if (
            prev
            and not set(prev) & set(g)
            and (similar_values or any(same_row(a, b) for a, _ in prev.values() for b, _ in g.values()))
        ):
            prev.update(g)
        else:
            merged.append(g)
    return merged


def satisfies(check, vals):
    for cols, test in CHECKS.get(check, []):
        try:
            if not test([float(vals[c]) for c in cols]):
                return False
        except (ValueError, TypeError, IndexError):
            return False
    return True


def main(wid, pages, n, check):
    doc = pymupdf.open(ROOT / "data" / "academia" / "pdf" / f"{wid}.pdf")
    lo, hi = (int(x) for x in pages.split("-")) if "-" in pages else (int(pages), int(pages))
    result = {"work_id": wid, "pages": pages, "readers": READERS, "majority": MAJORITY, "rows": [], "reader_status": {}}
    for pno in range(lo, hi + 1):
        png = doc[pno - 1].get_pixmap(dpi=300).tobytes("png")
        with ThreadPoolExecutor(len(READERS)) as ex:
            outs = dict(zip(READERS, ex.map(lambda m: read(m, png, n), READERS), strict=True))  # noqa: B023 (map runs here)
        readings = {m: parse(t, n) for m, (t, _) in outs.items()}
        result["reader_status"][pno] = {m: {"finish": outs[m][1], "rows": len(readings[m])} for m in READERS}
        for g in align(readings):
            labels = Counter(l for l, _ in g.values())
            cells, unresolved, how = [], [], []
            for i in range(n):
                votes = Counter(v[i] for _, v in g.values())
                top = votes.most_common(2)
                val, cnt = top[0]
                clear = cnt >= MAJORITY or (cnt >= 2 and (len(top) == 1 or top[1][1] < cnt))
                cells.append(val if clear else None)
                how.append(("vote" if cnt >= MAJORITY else "plurality") if clear else None)
            # Where the vote is split, keep the candidate values that make every printed check balance.
            open_cols = [i for i, c in enumerate(cells) if c is None]
            if check and open_cols and len(g) >= 2:
                import itertools

                options = [sorted(Counter(v[i] for _, v in g.values())) for i in open_cols]
                fits = []
                for combo in itertools.product(*options):
                    trial = list(cells)
                    for i, val in zip(open_cols, combo, strict=True):
                        trial[i] = val
                    if satisfies(check, trial):
                        fits.append(combo)
                if len(fits) == 1:
                    for i, val in zip(open_cols, fits[0], strict=True):
                        cells[i], how[i] = val, "checksum"
            for (opage, olabel, ocol), (oval, onote) in OVERRIDES.get(wid, {}).items():
                if opage == pno and same_row(olabel, labels.most_common(1)[0][0]) and cells[ocol - 1] is None:
                    cells[ocol - 1], how[ocol - 1] = oval, f"human: {onote}"
            for i, c in enumerate(cells):
                if c is None:
                    unresolved.append({"col": i + 1, "readings": {m: v[i] for m, (_, v) in g.items()}})
            row = {
                "page": pno,
                "label": labels.most_common(1)[0][0],
                "values": cells,
                "how": how,
                "unresolved": unresolved,
                "readers_with_row": len(g),
            }
            if check and None not in cells:
                row["check_ok"] = satisfies(check, cells)
            result["rows"].append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{wid}_p{pages}.json"
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False))

    rows = result["rows"]
    full = [r for r in rows if not r["unresolved"]]
    by_check = sum(1 for r in rows for h in r["how"] if h == "checksum")
    print(
        f"{len(rows)} rows; {len(full)} complete; {by_check} cells settled by the table's own arithmetic; "
        f"{sum(len(r['unresolved']) for r in rows)} cells unresolved"
    )
    if check:
        checked = [r for r in rows if "check_ok" in r]
        print(f"row checks '{check}': {sum(1 for r in checked if r['check_ok'])}/{len(checked)} complete rows pass")
        for r in checked:
            if not r["check_ok"]:
                print(f"  check fails: p{r['page']} {r['label']} {r['values'][:4]}")
    for p, st in result["reader_status"].items():
        print(
            f"  page {p}: "
            + ", ".join(f"{m.split('/')[-1]} {s['rows']} rows ({str(s['finish']).split('.')[-1]})" for m, s in st.items())
        )
    for r in rows:
        for u in r["unresolved"][:2]:
            print(f"  no majority: p{r['page']} {r['label']} col {u['col']}: {u['readings']}")
    print(f"-> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("work_id")
    ap.add_argument("pages")
    ap.add_argument("--cols", type=int, required=True)
    ap.add_argument("--check", choices=list(CHECKS))
    a = ap.parse_args()
    main(a.work_id, a.pages, a.cols, a.check)
