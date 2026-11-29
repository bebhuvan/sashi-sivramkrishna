"""Self-hosted Source Serif 4 for the site: subset, trimmed to the weights the CSS uses, woff2.

    .venv/bin/python pipeline/fonts.py

Source: Google Fonts' full variable TTFs (OFL), kept in data/fonts/. Google's own CSS API serves a
cut that drops the onum feature, so old-style figures never rendered; this cut keeps it.
Each style is split in two: "core" (Latin-1, punctuation, rupee sign; preloaded) and "ext" (Latin
Extended, Greek, maths; fetched only by pages that use those characters, via unicode-range).
Writes site/static/fonts/ and prints the unicode-range strings the CSS must carry.
"""
import io
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "fonts"
OUT = ROOT / "site" / "static" / "fonts"

CORE = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+20B9,U+2122,U+2190-2193,U+2212,U+2215,U+FEFF,U+FFFD"
EXT = "U+0100-0130,U+0132-0151,U+0154-024F,U+0370-03FF,U+1E00-1EFF,U+2070-209F,U+2100-2121,U+2123-218F,U+2194-21FF,U+2200-2211,U+2213-2214,U+2216-22FF"
FEATURES = ["kern", "liga", "onum", "lnum", "pnum", "tnum", "ccmp", "locl", "mark", "mkmk"]
WEIGHTS = (400, 600)  # the CSS uses Regular and Semibold only


def ranges(spec):
    out = []
    for part in spec.split(","):
        a, _, b = part[2:].partition("-")
        out.extend(range(int(a, 16), int(b or a, 16) + 1))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for src, style in ((SRC / "SourceSerif4[opsz,wght].ttf", "roman"), (SRC / "SourceSerif4-Italic[opsz,wght].ttf", "italic")):
        buf = io.BytesIO()
        instancer.instantiateVariableFont(TTFont(src), {"wght": WEIGHTS}).save(buf)
        for cut, spec in (("core", CORE), ("ext", EXT)):
            opts = subset.Options()
            opts.layout_features = FEATURES
            opts.hinting = False
            opts.desubroutinize = True
            opts.name_IDs = [1, 2, 3, 4, 6]
            s = subset.Subsetter(opts)
            s.populate(unicodes=ranges(spec))
            buf.seek(0)
            work = TTFont(buf)
            s.subset(work)
            path = OUT / f"source-serif-4-{style}-{cut}.woff2"
            work.flavor = "woff2"
            work.save(path)
            print(f"{path.name}: {path.stat().st_size // 1024} KB")
    print("core unicode-range:", CORE)
    print("ext unicode-range:", EXT)


if __name__ == "__main__":
    main()
