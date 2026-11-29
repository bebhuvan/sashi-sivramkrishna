"""Self-hosted Newsreader for the site: subset, trimmed to the weights the CSS uses, woff2.

    .venv/bin/python pipeline/fonts.py

Source: Google Fonts' variable TTFs (google/fonts, ofl/newsreader; SIL Open Font License, copy in
data/fonts/Newsreader-OFL.txt), kept in data/fonts/. Both axes stay variable: weight, trimmed to
300-600, and optical size (6-72), so display headings and body text each get their own cut.

Newsreader's default figures are old-style, which the text wants. Google's build has lining shapes
(zero.lf ... nine.lf) but no lnum feature to reach them, so this script adds one; the CSS asks for
lining figures in tables, timings and years.

Each style is split in two: "core" (Latin-1, punctuation, rupee sign; preloaded) and "ext" (Latin
Extended, Greek, maths; fetched only by pages that use those characters, via unicode-range).
Writes site/static/fonts/ and prints the unicode-range strings the CSS must carry.
"""
import io
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "fonts"
OUT = ROOT / "site" / "static" / "fonts"

CORE = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+20B9,U+2122,U+2190-2193,U+2212,U+2215,U+FEFF,U+FFFD"
EXT = "U+0100-0130,U+0132-0151,U+0154-024F,U+0370-03FF,U+1E00-1EFF,U+2070-209F,U+2100-2121,U+2123-218F,U+2194-21FF,U+2200-2211,U+2213-2214,U+2216-22FF"
FEATURES = ["kern", "liga", "lnum", "pnum", "tnum", "case", "ccmp", "locl", "mark", "mkmk", "rvrn", "sups", "ordn"]
WEIGHTS = (300, 600)  # the CSS uses 300 (display) to 600
DIGITS = "zero one two three four five six seven eight nine".split()
STYLES = (("Newsreader[opsz,wght].ttf", "roman"), ("Newsreader-Italic[opsz,wght].ttf", "italic"))


def ranges(spec):
    out = []
    for part in spec.split(","):
        a, _, b = part[2:].partition("-")
        out.extend(range(int(a, 16), int(b or a, 16) + 1))
    return out


def add_lnum(font):
    """Append an lnum feature (default digits -> .lf lining digits) to every script and language."""
    glyphs = set(font.getGlyphOrder())
    missing = [d for d in DIGITS if f"{d}.lf" not in glyphs]
    if missing:
        raise SystemExit(f"no lining glyphs for {missing}; check the source font")
    gsub = font["GSUB"].table
    st = otTables.SingleSubst()
    st.mapping = {d: f"{d}.lf" for d in DIGITS}
    lookup = otTables.Lookup()
    lookup.LookupType, lookup.LookupFlag, lookup.SubTable, lookup.SubTableCount = 1, 0, [st], 1
    gsub.LookupList.Lookup.append(lookup)
    gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
    feature = otTables.Feature()
    feature.FeatureParams, feature.LookupListIndex, feature.LookupCount = None, [gsub.LookupList.LookupCount - 1], 1
    record = otTables.FeatureRecord()
    record.FeatureTag, record.Feature = "lnum", feature
    gsub.FeatureList.FeatureRecord.append(record)
    gsub.FeatureList.FeatureCount = len(gsub.FeatureList.FeatureRecord)
    index = gsub.FeatureList.FeatureCount - 1
    for script in gsub.ScriptList.ScriptRecord:
        langs = [script.Script.DefaultLangSys] + [r.LangSys for r in script.Script.LangSysRecord]
        for lang in filter(None, langs):
            lang.FeatureIndex.append(index)
            lang.FeatureCount = len(lang.FeatureIndex)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.woff2"):
        old.unlink()
    for name, style in STYLES:
        font = instancer.instantiateVariableFont(TTFont(SRC / name), {"wght": WEIGHTS})
        add_lnum(font)
        buf = io.BytesIO()
        font.save(buf)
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
            path = OUT / f"newsreader-{style}-{cut}.woff2"
            work.flavor = "woff2"
            work.save(path)
            print(f"{path.name}: {path.stat().st_size // 1024} KB")
    print("core unicode-range:", CORE)
    print("ext unicode-range:", EXT)


if __name__ == "__main__":
    main()
