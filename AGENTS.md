# Sashi Sivramkrishna — canonical archive site

A single, beautifully designed home for everything economist and historian Sashi Sivramkrishna
has published: papers, columns, lectures, films. Every piece is readable as a web page (not a
PDF), with full text exposed for search engines and LLMs, and a clear credit and link to where
it first appeared. Bhuvanesh builds and maintains it; Sashi has given permission (Oct 2026).

## Sources

| Source | What | How we get it |
|---|---|---|
| Academia.edu profile (user id 2241773) | 155 works, 151 with PDFs; ~73 Moneycontrol columns, journal papers, working notes, reviews | `pipeline/academia_catalog.py` (JSON endpoint `/v0/profiles/works`, curl_cffi Chrome impersonation for Cloudflare). All 151 attachments downloaded 2026-10-20 to `data/academia/pdf/` (140 PDF, 10 docx, 1 xlsx; 75 MB; log in `download_log.json`). Downloader runs inside one headed Chrome (`data/.browser` profile) because Academia blocks headless Chrome, rotates its login token, and shows a "confirm you are a human" check every ~40 downloads; the script pauses for a person to solve it. |
| YouTube @sashisivramkrishna | MMT macro lecture series and other videos | `pipeline/youtube_catalog.py`, `pipeline/youtube_transcripts.py` (yt-dlp, native caption tracks; technique borrowed from `../Econ publication/Markets_by_Zerodha/fetch_transcripts.py`) |
| buchanansjourney.com, francisbuchanan.blogspot.com | Documentary films, Buchanan's Journey blog | todo |
| Udemy course | "Macroeconomics: A Modern Money Theory perspective" (23 h) | link only |

## Pipeline

Run in this order (all from the project root with `.venv/bin/python`); each step is resumable and
caches model answers, so re-runs are cheap.

| Step | Script | Output |
|---|---|---|
| Catalogue | `pipeline/academia_catalog.py`, `pipeline/youtube_catalog.py` | `data/academia/catalog.json`, `data/youtube/catalog.json` |
| Acquire | `pipeline/academia_download.py`, `pipeline/youtube_transcripts.py` | `data/academia/pdf/`, `data/youtube/{raw,clean}/` |
| Triage | `pipeline/triage.py` | `data/academia/triage.json` |
| Extract | `pipeline/extract_academia.py` (Indica) | `data/extract/academia/<id>/` |
| Validate | `pipeline/validate_academia.py` (Tesseract cross-read) | `data/extract/academia/_validation.json` |
| Figures | `pipeline/figures_academia.py` | `data/clean/figures.json`, `data/clean/figures/` |
| Tables | `pipeline/table_vote.py <id> <pages> --cols N [--check ...]` | `data/clean/tables/` |
| Clean | `pipeline/clean_academia.py` | `data/clean/academia/<id>.{json,md}` |
| Word media | `pipeline/office_media.py` | `data/clean/office_media/` |
| Enrich | `pipeline/enrich_academia.py` | `data/clean/works.json` |
| Lectures | `pipeline/lectures.py` | `data/clean/lectures.json` |
| Films | `pipeline/films.py [--candidates]` | `data/clean/films.json`, `data/films/stills/` |
| Review | `pipeline/review_queue.py` | `data/clean/academia/_review.md` |
| Fonts (once) | `pipeline/fonts.py` | `site/static/fonts/` (self-hosted Source Serif 4 subsets) |
| Site | `site/build.py [--serve]`, then `pipeline/check_site.py` | `dist/` |
| Deploy | `site/deploy.sh` (builds with `SITE_URL`, then `wrangler deploy`) | https://sashi-sivramkrishna.r-bhuvanesh2007.workers.dev |

Key decisions and why:
- Extraction: Indica (`../Indica doc parse`, editable install; `.env` symlinks to Indica's) with
  `gemini-3.1-flash-lite`. 92% of text comes from PDF text layers at no cost. Gemini withholds
  published pages with finish reason RECITATION (3.1 Flash Lite and 3.8 Flash both do; 2.5 Flash
  does not); Indica used to "repair" that empty reply into invented filler and now falls back to
  2.5 Flash (Indica CHANGELOG, 2026-10-21). After such fixes clear `.indica_cache/`.
  Free opencode models and DeepSeek make silent word/number swaps on newsprint; not used as readers.
- Cleaning: code builds every paragraph from Indica's DOM; Gemini only labels blocks (title,
  standfirst, byline, date, clutter) and code holds it to rules (ids only; titles may change case
  only; authors must match the most-printed spelling; footnotes, figures and References never
  clutter; long prose never dropped on the model's word; 30% cap). Structure by rule: bold short
  lines are subheads, numbered short lines are headings, author-name and repeated lines are
  running heads. A region-level audit checks every source region is published, metadata, folded
  into a figure, or dropped with a reason, none twice, and published text keeps its words.
- Figures: image regions are cropped from the PDF; vector charts (born-digital Word/Excel) are
  found from the PDF's drawing clusters and their axis-label lines are dropped line by line.
  Gemini classifies each crop: charts, diagrams, maps and table images are published; photos are
  held for a rights check (some are Sashi's own field photos, e.g. 40843226); stock images, logos
  and ads are dropped.
- Scanned numeric tables: 4 readers from two families (Gemini 3.1 Flash Lite, 2.5 Flash; Qwen
  3.7/3.8 Flash via OpenRouter), cell vote, split cells settled only by the table's own arithmetic,
  human checks in `OVERRIDES`. Two families matter: both Gemini models misread Uruguay's 0.736.
- Editorial overrides a person made: `data/clean/overrides.json` (e.g. keep only Sashi's review
  on a shared journal page).
- Enrichment: date printed in the document > Academia `citation_publication_date` > year;
  original article URLs are kept only if the live page's title matches; 19 fixed subjects.
- Films (`/films/`, added 2026-10-21 at Bhuvanesh's request): The Incidents at Pawgur, 1830 (2026
  docufiction; Vimeo trailer, official site theincidentsatpawgur1830.in), The Indigo Factory, The Curse of
  Talakad, A Looming Past (all on the fairblr YouTube channel) and Yes We Can (2013, PSBT). Titles,
  years and credits are curated in `pipeline/films.py` with their sources; synopses and screenings
  are the uploader's own description text, quoted. A year is shown only where a source states it.
  Stills are single frames cut at hand-picked times (`STILL_AT`), because YouTube offers only 480x360
  letterboxed thumbnails; Pawgur uses Vimeo's poster, since Vimeo streams need a login. Players are
  click-to-load (youtube-nocookie, Vimeo with dnt=1). Each film is a schema.org Movie with Sashi as
  director; search hits on the films page link to the matching film.
- Lectures: transcripts are YouTube auto-captions, tidied mechanically (his misheard name, fillers);
  titles and summaries are written by Gemini from the transcript and labelled as such on the page.

## Site

`site/build.py` (Jinja2 templates in `site/templates/`, CSS and images in `site/static/`) writes
`dist/`: home, `/writing/`, `/research/`, `/subjects/` and `/subjects/<slug>/`, `/lectures/`, a reading
page per work and per lecture, each with an `index.md` twin and a 1200x630 `card.png` for link
previews (cached in `data/.cache/site/cards/`); `404.html`, `llms.txt`, `llms-full.txt`,
`sitemap.xml` (lastmod tracked per page in `data/.cache/site/sitemap.json`), `feed.xml`,
`robots.txt`, `_headers`. `BASE_URL` comes from `SITE_URL` at build time (placeholder default).

Hosting: Cloudflare Worker `sashi-sivramkrishna` serving `dist/` as static assets (`wrangler.jsonc`,
no server code; Workers reads `_headers`, and unknown paths get `404.html`). Live since 2026-10-21 at
https://sashi-sivramkrishna.r-bhuvanesh2007.workers.dev as a preview for Sashi, built with
`SITE_NOINDEX=1`: robots.txt disallows everything and every response carries `X-Robots-Tag: noindex`,
so the workers.dev address never competes with the real domain in search. When a domain is chosen:
attach it to the Worker, then `SITE_URL=https://<domain> SITE_NOINDEX=0 site/deploy.sh`.
`pipeline/check_site.py` (needs `site/build.py --serve` running) opens every page at phone width and
reports console errors, 404s, broken images and horizontal overflow (must be zero before publishing).

- Speed: CSS is inlined into every page (about 6 KB compressed); fonts, plates and the portrait are
  fingerprinted under `/static/` and `_headers` caches them for a year (Cloudflare Pages / Netlify
  format; other hosts need the same rules). Fonts are self-hosted, two preloaded core subsets of
  80 to 86 KB; an extended subset (Greek, Latin Extended, maths) loads only on pages that use it. Fallback
  `@font-face` rules are metric-matched, so the swap causes no layout shift. Plates ship as 16-level
  alpha PNGs at 400 and 800 px (10 to 80 KB, from 0.2 to 0.9 MB); the portrait as AVIF/WebP at three
  widths; figures wider than 1600 px are downsized. Off-screen home sections and year groups use
  `content-visibility: auto`, so full-page screenshots must scroll first. Lighthouse
  (2026-10-21, local, mobile throttled): home 97, column 99, paper 98, lecture 98; 100 for
  accessibility, best practices and SEO; CLS 0 everywhere.
- Search and machines: JSON-LD `@graph` on every page (Person with a stable `@id`, WebSite,
  BreadcrumbList; OpinionNewsArticle for columns, ScholarlyArticle for papers, Article otherwise;
  VideoObject with duration and transcript; Course for the lecture series; ProfilePage on home);
  `citation_*` tags for Google Scholar; Open Graph and Twitter cards; descriptions clipped at 158
  characters on a word boundary; `llms.txt` follows llmstxt.org (bio, how to cite, sections, every
  piece linked to its `.md`); tables in the `.md` twins are Markdown tables.
- Search: `/search/` (linked from the masthead on every page; `/` jumps to it from anywhere) runs on
  Pagefind (`pagefind[extended]` in `.venv`), which build.py runs over `dist/` as its last step.
  Only reading pages and lecture pages are indexed (`data-pagefind-body`); meta, contents, plates,
  video and end matter are ignored. Filters: section (Writing, Research, Lectures), subject, year.
  Metadata: a kicker line (venue and date, or lecture and part). Sort: date. The index is chunked,
  so a first query fetches about 260 KB and later ones far less. The UI is our own (search.html), not
  Pagefind's widget. It keeps the query in the URL (`?q=…&in=Lectures`, so WebSite JSON-LD carries a
  SearchAction), drops Pagefind's loose fallback matches (a result must have a highlighted word or
  title word sharing its first letters with a query word, so "zzqqxx" finds nothing), and also
  searches the British/Indian or American spelling of each word (demonetisation/demonetization,
  labour/labor, centre/center) and merges the results. The page is noindex and kept out of the
  sitemap. Note: `data-pagefind-ignore="all"` also drops filters and meta inside it; use plain
  `data-pagefind-ignore` on the hidden filter block.
- Text tidying at build (display only, the cleaned data is untouched): PDF ligatures (ﬁ, ﬂ, ﬀ, ﬃ)
  become letters, and a ligature split by a stray space ("ﬁ nancial") is rejoined only when the result
  is a word in the archive's own vocabulary or the system word list ("oﬀ their" stays two words); soft
  hyphens, zero-width spaces and private-use icon-font code points are dropped (Symbol bullets become
  •). Venue names lose Academia's trailing dates and ".com", and all-caps duplicates take the
  mixed-case spelling. Headings over 120 characters render as bold paragraphs; the contents list
  skips headings over 80 characters, lead-ins ending in a colon, formulae and repeats. Lists whose items
  all start "1.", "2." render as numbered lists.

Open questions for Sashi: photo rights and credit (portrait, field photos), dates for the 10 Word
notes, model-written lecture titles.

## Design

Prototype in `design/prototype/` (open `index.html`, `paper.html`); screenshots via
`pipeline/shoot.py` into `design/shots/`.

- Indigo as the only accent (Sashi researched the history of indigo): ink on clean white; dark
  mode is a deep indigo night, not black.
- One family, Source Serif 4 (chosen by side-by-side test in `design/type/specimen.html`; Literata
  read too heavy on screen), self-hosted because Google's cut drops `onum`, so old-style figures
  never rendered. Italics, not a sans, for metadata. Old-style figures in text, lining tabular in
  tables and timings. Greys meet WCAG AA (lightest text grey 5.3:1).
- One 12-column grid; section heads hang in columns 1-3, content starts at column 4. Spacing in
  multiples of 8px. The home page opens as a frontispiece spread: on the left an italic indigo
  role line, his name in two lines (Regular, display opsz, about 6rem), a short indigo rule, the lead,
  and the latest column as a quiet link at the foot; the portrait faces it in columns 8-12. A
  broadsheet nameplate with double rules was tried and rejected (2026-10-21) as reading like a
  newspaper. Below, Contents runs across the page as numbered parts (I Writing, II Research,
  III Lectures, IV Index). Then Writing (three recent pieces with standfirsts, then a short list by
  year), Lectures as a syllabus on an edge-to-edge indigo-tint band, Research as three numbered
  chapters each opening with its engraving, Talks as an interlude (large bull plate beside the
  Buchanan quotation), an Index of subjects, and a Colophon.
- List pages (Writing, Research, subjects, Lectures, Index) open with a large title, an italic line of
  description and count, and one ink rule (no double rules), with a sticky left column (subjects, or the course's parts) and a
  catalogue: date in the margin, title, venue, then the publisher's standfirst (the model-written
  summary only where there is none). The whole entry is the link.
- Masthead is a running head: semibold wordmark, nav, a half-filled circle icon for the theme
  toggle, full-width ink rule beneath. Home title is his name on one line (Regular weight).
- Reading page opens as a spread: metadata hangs in columns 1-3, title (Regular, display opsz)
  and standfirst in 4-8, the article's engraving in 9-12, closed by a rule. Then a sticky
  "In this piece" contents in the left margin, ~68ch column at 20px,
  spaced paragraphs (Bhuvanesh rejected book-style indents), end matter with first-publication
  details and a citation. v1 is kept in `design/v1/` for comparison.
- `design/build_prototype.py` generates the home page from the real catalogues.
- Imagery: Sashi's portrait (YouTube avatar for now, `data/portrait/`; ask him for originals and
  a photo credit), and public-domain engravings from Buchanan's *Journey* (1807, Wellcome scan on
  Internet Archive `b30455091_0001/0002`). `pipeline/plates.py` turns plates into ink-alpha
  masks; CSS paints them with `var(--indigo)` so one file serves both themes. Masks need HTTP,
  not `file://` (serve with `python3 -m http.server` from `design/prototype`).
- Footnotes from papers go in the right margin as sidenotes (inline on phones); not built yet,
  they sit under Notes at the end.
- Refinement pass (2026-10-21): reading-page titles step down in size by length (over 64 and over 110
  characters); quotations are a hairline indigo rule, not a tinted box with a large quote mark; list
  pages are a catalogue (date in the margin, title, venue, summary) with subjects in the left column;
  the home Writing rows show day and month instead of a repeated venue; the contents list highlights
  the section being read; a print stylesheet keeps only the article and its credits.
- Polish pass (2026-10-21): home portrait matches the height of the title column; reading-page
  plates are sized by their own proportions (no empty band under wide plates); lecture timestamps
  hang in the left margin on wide screens; lecture meta says "Watch: On YouTube" instead of repeating
  the course name; home recent-writing standfirsts are cut at a word, not clamped mid-word; list
  pages name co-authors without Sashi (any spelling of his name); home Talks lists only talks of
  5 min or more; `build.py --serve` serves 404.html like Cloudflare does.
- Text joins at build (display only): a paragraph split where the PDF changed page or column is
  rejoined when the next one starts in lowercase, or the first ends on a connective ("and", "of",
  "the") and the next starts with a capitalised word (628 joins; captions, numbered items and short
  lines are never joined). A word hyphenated across the break loses its hyphen only if the joined
  word is in the vocabulary. Journal running heads ("Sivramkrishna: George Gunton on …") are kept
  out of the contents list; they still appear in the body until the cleaner drops them.
- Paragraphs wrap normally: no `text-wrap: pretty`, which in Chrome breaks long paragraphs early
  and leaves a stepped, wedge-shaped right edge. Headings keep `text-wrap: balance`.

## Conventions

- Python via `.venv` (uv). Never print keys; model keys load from an env file.
- `data/.browser/` holds the logged-in Chrome profile; never commit it.
- Never invent content about Sashi. Prototype placeholders are labelled on the page.
