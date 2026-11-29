"""Find words whose PDF text layer lost the letters of an f-ligature, and write the repairs for review.

    .venv/bin/python pipeline/lost_letters.py

Some papers' PDFs drew "fi", "fl", "ff" as one glyph with no text behind it, so their text reads
"irst", "speciic", "diicult", "conlict". A word is repaired only when all of these hold:
- it is lowercase, at least four letters, and not in the dictionary;
- putting back exactly one of "f", "fi", "fl", "ff" somewhere gives a dictionary word (or a word the
  archive uses often), and only one such word.
Fragments of words split by a space ("suf ficient") are too short or too ambiguous to pass.

Writes data/clean/lost_letters.json ({broken: repaired}, with counts) for a person to read before it
is used; site/build.py applies it at display time, leaving the cleaned data untouched. The dictionary
is the system word list (/usr/share/dict); the result is saved so the build does not depend on it.
"""

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
OUT = CLEAN / "lost_letters.json"
DICTS = [
    Path("/usr/share/dict/british-english"),
    Path("/usr/share/dict/american-english"),
    Path("/usr/share/dict/words"),
    Path("/usr/share/dict/cracklib-small"),
]
INSERTS = ("f", "fi", "fl", "ff")
# Read and rejected by a person (2026-11-29): real words the dictionary lacks, or fragments of words split
# by a space whose original cannot be known ("etter" may be "better" or "letter", "ower" "lower" or "power").
REJECTED = {
    "rife",
    "ails",
    "reddy",
    "ated",
    "aded",
    "etter",
    "lats",
    "nial",
    "ning",
    "ower",
    "nger",
    "nite",
    "nitely",
    "rming",
    "lowed",
}


def main():
    dictionary = set()
    for d in DICTS:
        if d.exists():
            dictionary.update(w.strip().lower() for w in d.read_text(errors="ignore").split())
    if not dictionary:
        raise SystemExit("no word list in /usr/share/dict; install one (e.g. cracklib or words) to regenerate")
    archive = Counter()
    for f in CLEAN.glob("academia/*.json"):
        for b in json.loads(f.read_text()).get("blocks", []):
            archive.update(re.findall(r"\b[a-z]+\b", (b.get("text") or "") + " " + " ".join(b.get("items") or [])))
    known = dictionary | {w for w, n in archive.items() if n >= 5 and w in dictionary}
    repairs = {}
    for w, n in archive.items():
        if len(w) < 4 or w in dictionary or w in REJECTED:
            continue
        found = {w[:i] + ins + w[i:] for i in range(len(w) + 1) for ins in INSERTS} & known
        if len(found) == 1:
            repairs[w] = {"to": found.pop(), "count": n}
    OUT.write_text(json.dumps(dict(sorted(repairs.items())), indent=1, ensure_ascii=False) + "\n")
    print(f"{len(repairs)} words, {sum(r['count'] for r in repairs.values())} occurrences -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
