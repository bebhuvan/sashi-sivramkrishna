"""Withhold email addresses in the cleaned data, the last step of the pipeline.

    .venv/bin/python pipeline/withhold_emails.py

Papers print their authors' email addresses (Sashi's, co-authors', students'). The site does not need
them and the cleaned data is published in a public repository, so every address in data/clean/ is
replaced by "[email address withheld]", and mailto: links are unwrapped. The raw sources (data/academia,
data/youtube) are left untouched and stay out of git. site/build.py withholds addresses again at display
time (EMAIL there is the same pattern), in case new data arrives without this step.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
MAILTO = re.compile(r"<a\s+href=\"mailto:[^\"]*\"[^>]*>(.*?)</a>", re.S)
SUFFIXES = {".json", ".md", ".html", ".txt"}


def withhold(text):
    return EMAIL.sub("[email address withheld]", MAILTO.sub(r"\1", text))


def scrub(value):
    """Every string inside a JSON value, scrubbed; structure untouched (never regex over JSON text, where
    a "\\n" before an address would lose its "n")."""
    if isinstance(value, str):
        return withhold(value)
    if isinstance(value, list):
        return [scrub(v) for v in value]
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items()}
    return value


def main(root=CLEAN):
    changed = 0
    for f in sorted(root.rglob("*")):
        if not f.is_file() or f.suffix not in SUFFIXES or "_model_cache" in f.parts:
            continue
        text = f.read_text()
        if f.suffix == ".json":
            data = json.loads(text)
            if scrub(data) == data:
                continue
            new = json.dumps(
                scrub(data), ensure_ascii=False, indent=1 if text.startswith("[\n") or text.startswith("{\n") else None
            )
            if text.endswith("\n"):
                new += "\n"
        else:
            new = withhold(text)
        if new != text:
            f.write_text(new)
            changed += 1
    print(f"emails withheld in {changed} files under {root}")


if __name__ == "__main__":
    import sys

    main(Path(sys.argv[1]) if len(sys.argv) > 1 else CLEAN)
