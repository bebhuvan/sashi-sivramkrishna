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
| Word text | `pipeline/office_text.py` (pandoc) | `data/clean/office/<id>.{html,txt}` |
| Word media | `pipeline/office_media.py` | `data/clean/office_media/` |
| Enrich | `pipeline/enrich_academia.py` | `data/clean/works.json` |
| Lectures | `pipeline/lectures.py` | `data/clean/lectures.json` |
| Films | `pipeline/films.py [--candidates]` | `data/clean/films.json`, `data/films/stills/` |
| Review | `pipeline/review_queue.py` | `data/clean/academia/_review.md` |
| Lost letters | `pipeline/lost_letters.py` (then read the list) | `data/clean/lost_letters.json` |
| Withhold emails (last) | `pipeline/withhold_emails.py` | rewrites `data/clean/` in place |
| Fonts (once) | `pipeline/fonts.py` | `site/static/fonts/` (three self-hosted Newsreader cuts, with an added `lnum`) |
| Site | `site/build.py [--serve]`, then `pipeline/check_site.py` | `dist/` |
| Deploy | `site/deploy.sh` (runs `verify.sh`, builds for the domain, then `wrangler deploy`) | https://sashisivramkrishna.com |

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
no server code; Workers reads `_headers`, and unknown paths get `404.html`). Live at
https://sashisivramkrishna.com since 2026-11-29 (a workers.dev preview ran from 2026-10-21 and is retired:
`workers_dev: false`). Both the bare domain and www are Worker custom domains; a zone redirect rule
(phase `http_request_dynamic_redirect`) sends www to the bare domain with a 301, and the zone's Always
Use HTTPS is on. `SITE_NOINDEX=1` still builds a copy kept out of search engines (robots.txt disallows
everything, every response carries `X-Robots-Tag: noindex`), for a test Worker.
Cloudflare Web Analytics is on (Bhuvanesh's decision, 2026-11-29): the zone's RUM setting (`cf zones rum
edit --value on`; changes take a minute or two) makes Cloudflare inject its cookieless beacon for
browsers. The CSP allows the script from `static.cloudflareinsights.com`; it reports to the site's own
`/cdn-cgi/rum` (covered by `'self'`), with `cloudflareinsights.com` also allowed. It is the only
third-party script on the site.
`pipeline/check_site.py` (needs a server on the built site; `--port N`, default 8770) opens every page at
phone width and reports console errors, Content-Security-Policy violations, 404s, broken images,
horizontal overflow, any element running into the page margin (overflow the page clips never shows as
scrolling), and any page that does not show all five section links (and, on search, its scopes).
`./verify.sh` runs `ruff format --check`, `ruff check` (bug-finding rules only: E9, F, B, PLW1510), the
tests, `pip-audit` over the locked dependencies (needs the network), a full build, that check on all
~300 pages served on a free port, and gitleaks; it must pass before anything is called done. CI runs it
on every push (github.com/bebhuvan/sashi-sivramkrishna, Actions), and `site/deploy.sh` runs it before
every deploy.

- Speed (2026-11-29, after review 0001): Lighthouse 13.6, mobile, simulated slow 4G, served with
  brotli and the `_headers` cache rules as Cloudflare does: home, column, paper, lecture, Writing and
  Lectures 100, Films 99; accessibility, best practices and SEO 100 on all; CLS 0; blocking time 0 to
  40 ms (it was 470 to 1,430 ms before these changes). What it took:
  - Fonts: three cuts of Newsreader (`pipeline/fonts.py`) instead of the full variable font: text
    (37 KB), italic (23 KB) and display (50 KB), all preloaded; 110 KB instead of 264 KB. Extended
    subsets (Greek, Latin Extended, maths) load only on pages that use them. Fallback `@font-face`
    rules are scaled to Newsreader (Georgia 91.2%, Times 100.6%), so the swap barely moves text.
  - `content-visibility: auto` on home sections, list years, course parts, films, research themes and
    every paragraph of long texts, with `contain-intrinsic-block-size` (height only: a single
    `contain-intrinsic-size` value also sets the width and broke the course map on phones).
  - The masthead reads the scroll position after the first paint, not during load (that forced a
    full layout: 290 ms on the home page).
  - Lecture pages show a typographic play panel instead of YouTube's thumbnail, so nothing is fetched
    from Google until someone presses play (privacy, and the page's largest image is no longer remote).
  - Speculation rules prerender a same-site page when its link is hovered, so most clicks feel instant.
  - CSS stays inlined (26 KB, 6 KB compressed). A page is 14 to 17 KB gzip, less with brotli. Fonts,
    plates and the portrait are fingerprinted under `/static/` and cached for a year (`_headers`).
- Security headers: each page carries a Content-Security-Policy `<meta>` that allows exactly its own
  inline scripts by SHA-256 hash (computed at build in `with_csp()`; lecture pages differ), self-hosted
  everything else, WebAssembly for Pagefind, and frames only from youtube-nocookie and player.vimeo.
  `_headers` adds `frame-ancestors 'none'`, X-Frame-Options, HSTS, COOP, Permissions-Policy, nosniff and
  Referrer-Policy. Styles stay inline by design (`'unsafe-inline'` for styles only).
- Search and machines: JSON-LD `@graph` on every page (Person with a stable `@id`, WebSite,
  BreadcrumbList; OpinionNewsArticle for columns, ScholarlyArticle for papers, Article otherwise;
  VideoObject with duration and transcript; Course for the lecture series; ProfilePage on home);
  `citation_*` tags for Google Scholar; Open Graph and Twitter cards; descriptions clipped at 158
  characters on a word boundary; `llms.txt` follows llmstxt.org (bio, how to cite, sections, every
  piece linked to its `.md`); tables in the `.md` twins are Markdown tables.
- Search: `/search/` (linked from the masthead on every page; `/` jumps to it from anywhere) runs on
  Pagefind (`pagefind[extended]` in `.venv`), which build.py runs over `dist/` as its last step.
  Only reading pages and lecture pages are indexed (`data-pagefind-body`); meta, contents, plates,
  video and end matter are ignored. Filters: section (Writing, Research, Lectures, Films), subject, year.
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
  all start "1.", "2." render as numbered lists. Straight quotes become typographic ones (`curl()`:
  "world's" -> "world’s", 'excessive' -> ‘excessive’), on text only, never inside HTML tags; lecture
  titles, summaries and transcripts and film text get the same (subject names are curled only where shown,
  since they are lookup keys); addresses and anchors are made as if the quotes were straight, so no URL
  changed. Letters lost with ligatures are restored from a list a person read
  (`data/clean/lost_letters.json`: 156 words, 543 places, "speciic" -> "specific"), and a lost "Th" is
  restored where the text proves it ("h e impact", or "he gross revenue" opening a sentence). Page
  titles over about 48 characters drop the " | Sashi Sivramkrishna" suffix; lecture titles that repeat
  get "(part 2, lecture 14)" in the page title. Word-note images carry a plain alt text. Tests in
  `tests/test_text.py`. Email addresses printed in papers (authors' and co-authors') are withheld
  from every page, twin and `llms-full.txt`, and `mailto:` links are unwrapped.
- Held back (`HELD` in build.py): work 5471579, *From merchant to merchant-ruler* (Business History,
  2013): after every page break its extraction lost eight letters, so it is unreadable; re-extract it
  before publishing.

Open questions for Sashi: photo rights and credit (portrait, field photos), dates for the 10 Word
notes, model-written lecture titles.

## Design

Redesigned 2026-11-29 ("Quiet + Index"). Three directions were prototyped from the real data in
`design/directions/` (A Quiet, B Editorial, C Index; `python3 design/directions/build.py`, serve that
folder): Bhuvanesh chose A's typography and calm on C's organisation, then reviewed it in two rounds
(notes and how each was handled: `design/directions/feedback.md`). Direction D there is the reference
for the live templates. The October design (Source Serif 4, broadsheet-like frontispiece, indigo-tint
lecture band) is in git history; it read as a generic academic template.

Rules every element follows:
- Everything is typography. No pills, boxes, cards, uppercase labels or chart widgets: filters,
  counts and durations are set as words. Bhuvanesh rejected Index's pills, search box, boxed cards
  and colour-block course strip as clashing with the quiet style.
- One voice per job: section titles in Newsreader's display cut (light, opsz 60-72); metadata in
  grey italic (`.meta`); links to more in indigo italic with an arrow (`.go`); indigo only for links,
  numerals and accents. Old-style figures in text, lining tabular figures in tables, timings and years.
- Hairline rules, spacing in steps of 8px, one 12-column grid; section heads hang in columns 1-3,
  content in 4-12, on the home page and every list page alike.
- Indigo (`#2c3c96`, a little bluer than before; Bhuvanesh found the violet haze annoying) as the
  only accent: ink on clean white; dark mode is a near-black night (`#0f1016`), photos dimmed in it.
- One family, Newsreader (Production Type, OFL), self-hosted from Google's variable files. It has no
  `lnum`, so `pipeline/fonts.py` adds one (its lining digits exist as `zero.lf` …).

Pages:
- Masthead: sticky (not on phones, where the nav is a second row that scrolls sideways), gains a hairline once scrolled; wordmark, nav (Writing, Lectures, Films, Research,
  Index; the current one underlined in indigo), and a matching pair of icon buttons, search and a
  moon that turns into a sun in dark mode (Bhuvanesh: the old search word and half-circle "suck").
- Home is a title page: italic role, his name in two lines (Newsreader 300, about 6.6rem), a one-line
  lede, and a numbered contents set into the same column (I Writing, II Lectures, III Films,
  IV Research, V Index), with the portrait facing it. Each section repeats its numeral; its head stays
  in view (sticky) while the section scrolls. A slow fade-in on load is the only motion (an indigo
  glow was tried and dropped). Writing: the latest piece with a standfirst leads, two follow, then
  the archive by year (the year set large and grey in the margin, four pieces each, "n more from
  2025", earlier years as a line of links). Lectures: a course map in two columns with large light
  numerals. Films: the newest leads with its synopsis cut at a whole sentence, four follow. Research:
  the three themes, each beside its engraving, two papers each. Index: two columns with dot leaders,
  sorted as an index reads ("The Great Divergence" under G). A separate filterable "Everything"
  archive and a running-text subject list were tried and rejected as clumsy and noisy.
- List pages (Writing, Research, each subject, Lectures, Films, Index, Search) share one head: the
  section's numeral (none on a subject page or search) and an italic count in columns 1-3, a large light title and lede in 4-12, then a
  hairline. Below, a sticky side list (subjects, the course's parts, or search scopes; the current
  one in indigo) and the entries, grouped by year with the year in the margin (anchors `#y2025`).
- Reading pages are one centred column (38rem at 20px, line height 1.62; Bhuvanesh found the earlier
  left-of-centre column lopsided): engraving (Buchanan subjects only), italic kicker ("Column in
  Moneycontrol"), title stepping down in size over 64 and 110 characters, italic standfirst, one
  byline row, a drop cap on writing (set with `initial-letter`, so it sits on the second line;
  browsers without it show none), spaced paragraphs (book-style indents were rejected), end matter
  with first publication, subjects, citation and Read next. A hairline at the top shows progress.
  Long papers get "In this piece" in the left margin from 1180px wide; lecture timestamps hang in
  the same margin. The right margin is kept free for footnotes as sidenotes (not built yet; they sit
  under Notes at the end).
- Paragraphs wrap normally: no `text-wrap: pretty`, which in Chrome breaks long paragraphs early
  and leaves a stepped right edge. Headings keep `text-wrap: balance`.
- Text joins at build (display only): a paragraph split where the PDF changed page or column is
  rejoined when the next one starts in lowercase (the first may end in a letter, digit or comma:
  "85-90" / "percent." was missed until 2026-11-29), or the first ends on a connective ("and", "of",
  "the") and the next starts with a capitalised word; captions, numbered items and short lines are
  never joined. A word hyphenated across the break loses its hyphen only if the joined word is in
  the vocabulary. Journal running heads are kept out of the contents list.
- Imagery: Sashi's portrait (YouTube avatar for now, `data/portrait/`; ask him for originals and a
  photo credit), and public-domain engravings from Buchanan's *Journey* (1807, Wellcome scan on
  Internet Archive `b30455091_0001/0002`). `pipeline/plates.py` turns plates into ink-alpha masks;
  CSS paints them with the accent so one file serves both themes. Masks need HTTP, not `file://`.
- Link-preview cards (`card.png`) are drawn in Newsreader too (`CARD_VERSION` 3).
- Earlier design records: `design/prototype/`, `design/v1/` and `design/build_prototype.py` belong to
  the October design and are kept for reference only.

## Conventions

- Python via `.venv`, built by `uv sync` from `pyproject.toml` / `uv.lock` (exact versions; the site
  build and its checks; the extraction pipeline's own packages are not listed). `pandoc` 3.8 comes from
  `mise.toml` and is used by the pipeline only (`office_text.py`); the build reads its output. Never
  print keys; model keys load from an env file.
- Public repository (github.com/bebhuvan/sashi-sivramkrishna). What goes in: code, docs, design, and
  the cleaned data with email addresses withheld. What stays out (`.gitignore`): the raw PDFs and Word
  files, YouTube metadata, the browser profile, model caches, `dist/`, screenshots. Commits use the
  GitHub noreply address.
- Git since 2026-11-29. CI: `.github/workflows/verify.yml` runs `./verify.sh` on every push (actions
  pinned to commits, gitleaks checked by checksum). Locally, `.git/hooks/pre-commit` runs
  `gitleaks protect --staged` (hooks are not versioned; recreate it on a new clone: see README).
- `./verify.sh` before calling anything done.
- `data/.browser/` holds the logged-in Chrome profile; never commit it.
- Never invent content about Sashi. Prototype placeholders are labelled on the page.
