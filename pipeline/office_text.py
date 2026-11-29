"""Convert the Word notes to HTML and plain text once, so the site build needs neither pandoc nor the
raw .docx files (which stay local; they carry personal details such as an email link).

    .venv/bin/python pipeline/office_text.py

Reads data/academia/pdf/<id>.docx for every work with format "docx" in data/clean/works.json and writes
data/clean/office/<id>.html (pandoc's HTML5) and <id>.txt (plain text). Images are prepared separately
by pipeline/office_media.py. Run pipeline/withhold_emails.py afterwards. Needs pandoc (mise.toml).
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "academia" / "pdf"
OUT = ROOT / "data" / "clean" / "office"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    works = [w for w in json.loads((ROOT / "data" / "clean" / "works.json").read_text()) if w.get("format") == "docx"]
    for w in works:
        docx = SRC / f"{w['work_id']}.docx"
        html = subprocess.run(["pandoc", str(docx), "-t", "html5"], capture_output=True, text=True, check=True).stdout
        plain = subprocess.run(
            ["pandoc", str(docx), "-t", "plain", "--wrap=none"], capture_output=True, text=True, check=True
        ).stdout
        (OUT / f"{w['work_id']}.html").write_text(html)
        (OUT / f"{w['work_id']}.txt").write_text(plain)
    print(f"{len(works)} Word notes -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
