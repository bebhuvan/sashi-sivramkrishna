"""Collect everything a person should look at before publishing: data/clean/academia/_review.md."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean" / "academia"
VAL = ROOT / "data" / "extract" / "academia" / "_validation.json"

KNOWN = {
    1831701: "Resolved: pages 5-8 tables rebuilt from 4 independent readers (Gemini 3.1 Flash Lite, "
    "2.5 Flash, Qwen 3.7 Flash, Qwen 3.8 Flash) voting cell by cell; all 174 rows pass the "
    "table's three arithmetic checks (data/clean/tables/1831701_p5-8.json). Worth one glance "
    "against the scan before publishing.",
    40957323: "Sashi's Economic History Review review of Kaveh Yazdani's book. The PDF also carries the "
    "next review on the journal page (Matteo Salonia on Janet Hunter's book); remove that part.",
    28419008: "Charts (sectoral financial balances) were read as small tables. Show them as images.",
}


def main():
    val = json.loads(VAL.read_text()) if VAL.exists() else {}
    docs = []
    for f in sorted(CLEAN.glob("*.json")):
        d = json.loads(f.read_text())
        m = d["meta"]
        pages = [r for r in val.get(str(m["work_id"]), []) if r["flags"]]
        odd = sorted({w for r in val.get(str(m["work_id"]), []) for w in r["odd_words"]})
        refused = m["rejected_clutter"]["refused"]
        if m["flags"] or pages or refused or m["work_id"] in KNOWN or odd:
            docs.append((m, pages, odd, refused))
    out = [
        "# Review queue",
        "",
        f"{len(docs)} of {len(list(CLEAN.glob('*.json')))} documents have something to check. "
        "Model-read odd words are words in the model's text that are neither dictionary words "
        "nor seen by Tesseract: most are names, URLs or maths, a few are misreadings.",
        "",
    ]
    for m, pages, odd, refused in sorted(
        docs, key=lambda x: -(len(x[1]) * 10 + len(x[0]["flags"]) + (x[0]["work_id"] in KNOWN) * 50)
    ):
        out.append(f"## {m['title']} ({m['work_id']})")
        out.append(f"{m.get('venue') or ''} {m.get('date') or ''} | {m['academia'].get('url', '')}".strip())
        if m["work_id"] in KNOWN:
            out.append(f"- **Note:** {KNOWN[m['work_id']]}")
        for fl in m["flags"]:
            out.append(f"- Flag: {fl}")
        for r in pages:
            out.append(f"- Page {r['page']}: {', '.join(r['flags'])} (checked against {r['checked_against']})")
        if odd:
            out.append(f"- Odd words: {', '.join(odd[:30])}")
        if refused:
            out.append(
                f"- Kept despite the model calling it clutter ({len(refused)}): "
                + " | ".join(r["text"][:80] for r in refused[:4])
            )
        out.append("")
    (CLEAN / "_review.md").write_text("\n".join(out))
    print(f"{len(docs)} documents in {CLEAN / '_review.md'}")


if __name__ == "__main__":
    main()
