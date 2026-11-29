# Sashi Sivramkrishna: collected writing, lectures and films

A static website that brings together everything the economist and historian Sashi Sivramkrishna has
published: newspaper columns, journal papers, a 125-lecture course on Modern Money Theory, and his
documentary films. Every piece is a readable web page with its full text, a plain-text twin for
machines, and a credit and link to where it first appeared. Reproduced with his permission.

Live at https://sashisivramkrishna.com.

## Run it

Needs [uv](https://docs.astral.sh/uv/), [mise](https://mise.jdx.dev/) (for pandoc), and Chromium or
Google Chrome for the checks.

```bash
uv sync                               # Python packages, exact versions from uv.lock
mise install                          # pandoc, pinned in mise.toml
.venv/bin/python site/build.py --serve   # build dist/ and serve it on http://127.0.0.1:8770
./verify.sh                           # format, lint, tests, audit, build, every page at phone width, secrets
```

The site is built from the cleaned data in `data/clean/`. Rebuilding that data from the original
PDFs and videos is a separate pipeline (`pipeline/`), described step by step in `CLAUDE.md`.

## Deploy

The site is static files served by a Cloudflare Worker (`wrangler.jsonc`) at sashisivramkrishna.com
(www redirects to it). `site/deploy.sh` runs `./verify.sh`, builds for the domain and runs
`wrangler deploy`; a failing check stops the deploy:

```bash
site/deploy.sh
```

## Where things are

- `site/build.py`: builds every page, the search index, sitemap, feed and `llms.txt`.
- `site/templates/`, `site/static/site.css`: the design (one stylesheet, inlined into each page).
- `pipeline/`: collecting, extracting, cleaning and checking the source material; `pipeline/fonts.py`
  makes the self-hosted fonts.
- `design/directions/`: the prototypes the current design came from, and the review notes.
- `CLAUDE.md`: how everything works and why each decision was made.

## Licences

The code is under the MIT License (`LICENSE`). The writing, lectures and films are Sashi Sivramkrishna's and are reproduced here with his
permission; they are not covered by any open licence. The engravings are public domain (Francis
Buchanan, *A Journey from Madras*, 1807). Newsreader is under the SIL Open Font License
(`data/fonts/Newsreader-OFL.txt`).
