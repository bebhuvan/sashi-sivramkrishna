# Sashi Sivramkrishna: collected writing, lectures and films

A static website that brings together everything the economist and historian Sashi Sivramkrishna has
published: newspaper columns, journal papers, a 125-lecture course on Modern Money Theory, and his
documentary films. Every piece is a readable web page with its full text, a plain-text twin for
machines, and a credit and link to where it first appeared. Reproduced with his permission.

Preview: https://sashi-sivramkrishna.r-bhuvanesh2007.workers.dev (not indexed by search engines).

## Run it

Needs [uv](https://docs.astral.sh/uv/), [mise](https://mise.jdx.dev/) (for pandoc), and Chromium or
Google Chrome for the checks.

```bash
uv sync                               # Python packages, exact versions from uv.lock
mise install                          # pandoc, pinned in mise.toml
.venv/bin/python site/build.py --serve   # build dist/ and serve it on http://127.0.0.1:8770
./verify.sh                           # tests, full build, every page checked at phone width, secret scan
```

The site is built from the cleaned data in `data/clean/`. Rebuilding that data from the original
PDFs and videos is a separate pipeline (`pipeline/`), described step by step in `CLAUDE.md`.

## Deploy

The site is static files served by a Cloudflare Worker (`wrangler.jsonc`). `site/deploy.sh` builds
with the site's address and runs `wrangler deploy`. With no settings it publishes the preview address,
kept out of search engines:

```bash
site/deploy.sh
```

For a real domain, attach it to the Worker first, then run
`SITE_URL=https://<domain> SITE_NOINDEX=0 site/deploy.sh`.

## Where things are

- `site/build.py`: builds every page, the search index, sitemap, feed and `llms.txt`.
- `site/templates/`, `site/static/site.css`: the design (one stylesheet, inlined into each page).
- `pipeline/`: collecting, extracting, cleaning and checking the source material; `pipeline/fonts.py`
  makes the self-hosted fonts.
- `design/directions/`: the prototypes the current design came from, and the review notes.
- `CLAUDE.md`: how everything works and why each decision was made.

## Licences

The writing, lectures and films are Sashi Sivramkrishna's and are reproduced here with his
permission; they are not covered by any open licence. The engravings are public domain (Francis
Buchanan, *A Journey from Madras*, 1807). Newsreader is under the SIL Open Font License
(`data/fonts/Newsreader-OFL.txt`).
