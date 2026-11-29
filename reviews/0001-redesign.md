# Review 0001: redesign, Newsreader fonts, dependency pinning, verify.sh (380614f..bdf5e25)

Reviewed up to: bdf5e253f3ca7bdc637fb4993342acbcebcdac64
Reviewer model: Claude Opus 5.5 (claude-opus-5-5), fresh-eyes subagent
Gates: `./verify.sh` passed at HEAD (5 tests passed; build of 146 works, 125 lectures, 5 talks,
19 subjects; "302 pages checked, 0 with problems" at 390 px; gitleaks "no leaks found" over 5 commits).
The gate itself is incomplete: no format check, lint, typecheck or dependency audit, and no CI (finding 9).

Scope note: while this review ran, uncommitted edits appeared in the working tree (pipeline/fonts.py,
site/static/site.css, site/templates/base.html and lecture.html, new "display" font files) and dist/
was being rebuilt. Those are not reviewed here. Every finding refers to the committed HEAD and to the
dist/ built from it at 11:05.

## In plain words
The redesign builds cleanly and passes its own checks, but on phones and tablets (anything 860 px wide
or narrower) the section menu is gone: away from the home page a reader has no way to reach Writing,
Lectures, Films, Research or the Index, and the search page loses its "search in" filter. That should be
fixed before anything goes public. The new curly-quote rule quietly changed the web address of 11 pieces,
with no redirects, so any preview links already shared break. The relaxed paragraph-joining rule fixes
a few real breaks but merges more page footers and footnote numbers into body text than it fixes. Two
older text problems are also visible to readers: one paper is largely garbled, and five papers are
missing "fi" and "Th" letters.

## Findings

### 1. [high] Below 861 px wide there is no site navigation, and search loses its scope filter
- Where: `site/static/site.css:109` (`.mast nav { display: none; }`), `site/static/site.css:251`
  (`.listing > .side { display: none; }`)
- Failure: open any reading page on a phone or a 768 px tablet. The only section link on the page is
  the kicker (checked with Playwright at 390 and 800 px on `/writing/200-years-later/`: the visible
  section links were just "Note"; on `/search/?q=rupee`: none, and the `.search-filter` list is inside
  the hidden `.side`). A phone reader can only get to Writing/Lectures/Films/Research/Index by going back
  to the home page and using its contents list. On search they can no longer limit results to Writing,
  Research, Lectures or Films. The old CSS kept the nav as a second masthead row
  (`380614f:site/static/site.css:476-486`) and the search filter as a row
  (`380614f:site/static/site.css:468-472`).
- Rule: CLAUDE.md, Design, Pages: "Masthead: … nav (Writing, Lectures, Films, Research, Index …)".
  Nothing records a decision to drop it on phones.
- Fix: show the nav on small screens, for example as a second, scrollable row under the wordmark, as
  before. Restore the `.side:has(.search-filter)` override so the search scopes show as a row. Extend
  `check_site.py` to assert the nav links are visible at 390 px.
- Resolution (2026-11-29): Fixed. Below 861 px the nav is a second masthead row that scrolls sideways (the masthead is not sticky there); the search scopes show as a row. `check_site.py` now fails any page that does not show all five section links, or the search scopes, at 390 px.

### 2. [medium] Curling quotes before slugify changed 11 published URLs, with no redirects
- Where: `site/build.py:592` (`w[k] = tidy(w[k])` on the title) followed by `site/build.py:594`
  (`slugify(w["title"])`); `tidy` now ends in `smart_quotes` (`site/build.py:111`)
- Failure: `slugify` drops the curly apostrophe, where it used to turn the straight one into a hyphen.
  `/research/india-s-failed-transition-to-a-gold-currency-in-the-1860s/` became
  `/research/indias-failed-…`, and the same happened to 10 more pieces (computed by slugifying each
  title before and after `tidy`). The workers.dev preview sent to Sashi still has the old addresses.
  Once deployed, those links return 404, and nothing in `_headers` or a `_redirects` file maps them.
  Heading anchors (`#…`) that contain apostrophes changed the same way.
- Rule: a URL is a public promise; display-only tidying (CLAUDE.md "Text tidying at build (display
  only…)") should not change identifiers.
- Fix: build the slug from the stored title, not the display title (or freeze slugs in data). If the
  new slugs are kept, write a `_redirects` file for the 11 old paths. Add a test that slugs are stable.
- Resolution (2026-11-29): Fixed. `slugify()` treats curly quotes as the straight ones they replaced, so every address and anchor is as before; test `test_addresses_ignore_curly_quotes`.

### 3. [medium] The new "ends in a digit" paragraph join mostly merges page footers and footnote numbers into prose
- Where: `site/build.py:429` (`[A-Za-z0-9,;(\-–]$`)
- Failure: across `data/clean/academia/*.json`, the digit rule adds 43 joins. 30 of them are in
  5471579, where every one swallows the footer "https://www.tandfonline.com/eprint/… 6/56" into the next
  paragraph. Of the other 13, about 4 are right ("£40" + "million", "85-90" + "percent", two in 1867107).
  About 9 are wrong:
  - In 1861868, six paragraphs end in a footnote number ("…the Government whose servant I am.40") and
    the next paragraph starts "he ough foresters…" because its first letter was lost in extraction.
    The two paragraphs are now fused.
  - Running heads and footers are fused into body text: "JOURNAL OF POST KEYNESIAN ECONOMICS 19" in
    38078317, "South Asian Network … 4" in 33135401, and "…in the aftermath of the 2018 crisis 127"
    in 41153911.
- Rule: CLAUDE.md, Text joins: "captions, numbered items and short lines are never joined"; the change
  was justified by one example only.
- Fix: allow a trailing digit only when the previous character is not sentence punctuation (reject
  `[.:;!?]\s?\d+$`, which is a footnote marker) and when `a` does not look like a running head or footer
  (an all-caps run, a URL, or `n/N`). Add the 1861868 and 38078317 pairs to `tests/test_text.py` as
  must-not-join cases.
- Resolution (2026-11-29): Fixed. A trailing number joins only when it belongs to the sentence (85-90, £40, Rs.5, F1); footnote markers after punctuation, a bare page number after a word, n/N counters and URL footers do not. Across the archive the digit rule now makes exactly the 4 right joins (was 45). The 1861868, 38078317 and 41153911 pairs and a tandfonline footer are must-not-join tests.

### 4. [high, existing before this change; reader-visible output] One paper is largely garbled and five are missing letters
- Where: `dist/research/from-merchant-to-merchant-ruler-a-structureconductperformance/` (work 5471579);
  `characterization-of-gold-mining-institutions-in-the-nilgiri-wayanad`,
  `macroeconomic-and-environmental-history-the-impact-of-currency`,
  `history-as-it-was-happening-an-archival-study-of-british-newspaper`,
  `production-cycles-and-decline-in-traditional-iron-smelting-in-the`,
  `the-forest-and-the-trees-delineating-the-protected-area-debate-in-india`
- Failure: in 5471579, the paragraph after each page break has lost the letters f, h, i, l, m, n, r and w
  ("o t e e g tee t ce tu y.", "Co pa y. t t e e y outset …"). At least 12 published paragraphs are
  unreadable, and the publisher's eprint footer appears 30+ times in the body. In the other five papers,
  "fi" and initial "Th" are missing: "irst", "inancial", "signiicant", "he gross revenue", "heir tone".
  That is 5 to 18 hits per page.
- Rule: global standard, "Bad data stops the run or is quarantined, never published as a guess."
- Fix: hold 5471579 back until it is re-extracted (or publish only its clean part with a note). Add a
  build-time check that fails when a page has words that are not in the vocabulary at a high rate, or
  known broken stems ("irst", "inancial", "signiicant", "eneit").
- Resolution (2026-11-29): Fixed for the five papers: `pipeline/lost_letters.py` proposes ligature repairs, a person read all 171 and rejected 15 (real words or ambiguous fragments), and the build applies the remaining 156 words (543 places) from `data/clean/lost_letters.json`; a lost "Th" is restored where the text proves it. None of the reported broken stems remain in dist/. 5471579 is held back (`HELD` in build.py) until it is re-extracted. A build-time unknown-word check was not added; the lost-letter script is the tool to rerun after new extractions.

### 5. [low] curl() turns decade apostrophes into opening quotes
- Where: `site/build.py:118`
- Failure: "the late '80s" becomes "the late ‘80s" (it should be ’80s). This happens 10 times on 3
  published pages. By the same rule, `<em>Mint</em>'s` inside table or Word HTML would become ‘s, because
  each text run after a tag starts at `^`. The tests cover neither case.
- Fix: before the opening-quote rule, treat `'` followed by two digits and "s" (or by a digit run) as an
  apostrophe. In `smart_quotes`, do not treat the start of a run that follows a closing tag as an opening
  position when the next character is a letter. Add both cases to the tests.
- Resolution (2026-11-29): Fixed. Decades take an apostrophe (’80s); a quote right after a closing tag is an apostrophe or closing quote; both tested.

### 6. [low] Subject names are the one text left with straight quotes
- Where: `site/build.py:592` (works fields are curled), but subjects come straight from `works.json`
- Failure: "India's economy and budgets" shows with a straight apostrophe in the side list, the Index,
  the subject page h1 and the home index, next to curly quotes everywhere else.
- Fix: curl subject names for display, but keep them as the lookup key and slug source.
- Resolution (2026-11-29): Fixed. Subject names are curled where shown (a `curl` filter) and kept straight as lookup keys and slug sources.

### 7. [low] Course-map numerals are below WCAG contrast in light mode
- Where: `site/static/site.css:30` (`--accent-2: #8f9bd6`), used at `:187` (`.map .n`) and `:265`
  (`.part-head .n`)
- Failure: #8f9bd6 on white is 2.68:1, under the 3:1 minimum even for large text. On the home page these
  part numbers are not `aria-hidden` and carry meaning. Dark mode (#56609a on #0f1016) is 3.2:1.
- Fix: darken `--accent-2` in light mode to at least 3:1 (for example around #7383c8, then re-measure).
- Resolution (2026-11-29): Fixed. `--accent-2` is #7383c8 in light mode (3.6:1) and #646fae in dark (4.0:1).

### 8. [low] Play-button label is unreadable on hover when dark mode comes from the OS setting
- Where: `site/static/site.css:299-300`
- Failure: the label turns dark on hover only under `:root[data-theme="dark"]`. With the system in dark
  mode and no toggle used, the hover state is white text on #9cadff, 2.1:1.
- Fix: add the same rule inside `@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) … }`,
  as the file does elsewhere.
- Resolution (2026-11-29): Fixed. The same rule now also sits under `prefers-color-scheme: dark`.

### 9. [medium] verify.sh is missing lint, format, typecheck and dependency audit, and nothing runs it in CI
- Where: `verify.sh`; no `.github/workflows`; CLAUDE.md, Conventions: "No GitHub remote yet"
- Failure: a Python error on a rarely used build path, or a dependency with a known CVE, passes
  `verify`. With no remote there is no off-machine copy of the repository.
- Rule: global CLAUDE.md, Quality gates ("one `verify` command (format check, lint, typecheck, tests,
  dependency audit) and CI runs it on every push") and Git ("Every project is in git with a GitHub
  remote").
- Fix: add `ruff format --check`, `ruff check` and `pip-audit` (or `uv` audit) to verify.sh. Create the
  GitHub remote and a workflow that runs verify.sh with a frozen `uv sync`.
- Resolution (2026-11-29): Partly fixed. verify.sh now runs `ruff format --check`, `ruff check` (E9, F, B, PLW1510; the 20 findings were fixed, including pandoc and tesseract calls that ignored failure) and `pip-audit` (no known vulnerabilities). CI: public repo github.com/bebhuvan/sashi-sivramkrishna with a workflow running verify.sh on every push (first run passed on a clean runner), secret scanning, push protection and Dependabot alerts on, and a gitleaks pre-commit hook.

### 10. [medium, existing before this change] No Content-Security-Policy, and the redesign added more inline script
- Where: `site/build.py:907-922` (`HEADERS`)
- Failure: `_headers` sets only nosniff and Referrer-Policy. Every page has inline scripts (theme, keyboard
  shortcut, reading progress, search module) and no CSP, so any future escaping slip in templates or in
  `d.excerpt` (`site/templates/search.html`, inserted as raw HTML) has no second line of defence.
- Rule: global CLAUDE.md, Security: "Web: strict Content-Security-Policy, security headers".
- Fix: emit a CSP with script hashes computed at build (the scripts are static), `frame-src` limited to
  youtube-nocookie and player.vimeo, `img-src 'self' i.ytimg.com`, `frame-ancestors 'none'`, plus
  `Permissions-Policy`.
- Resolution (2026-11-29): Fixed. Per-page CSP meta with SHA-256 hashes of each inline script, frames limited to youtube-nocookie and player.vimeo, plus frame-ancestors, X-Frame-Options, HSTS, COOP and Permissions-Policy in `_headers`. Checked in a browser: theme toggle, search (WebAssembly), both players and copy citation run with no violations; `check_site.py` now fails on any CSP console message.

### 11. [low] The seven-day dependency age rule lives only in the lockfile
- Where: `uv.lock:10` (`exclude-newer = "2026-11-22T05:29:12Z"`); `pyproject.toml` `[tool.uv]` has no
  `exclude-newer`
- Failure: the next `uv lock` or `uv add` run without the flag can pull a release published hours earlier.
- Rule: global CLAUDE.md: "Latest stable release that is at least 7 days old".
- Fix: set the rule in `pyproject.toml` `[tool.uv]` (or a `uv.toml`), so every resolve applies it.
- Resolution (2026-11-29): Fixed. `exclude-newer = "7 days"` in `[tool.uv]`; re-resolving changed no versions.

### 12. [low] verify.sh silently checks whatever is already listening on port 8770
- Where: `verify.sh:19-22`
- Failure: if another server already holds 8770 (one did during this review, pid 2790205, started from a
  separate `serve()`), verify's own server fails to bind, its error goes to /dev/null, and
  `check_site.py` tests the other server. If that server serves a different folder, verify passes on the
  wrong site.
- Fix: fail if the port is busy before starting, or serve on a free port and pass it to `check_site.py`.
  The site check also runs only at 390 px. Mid widths (600 to 1440 px) were checked by hand in this review
  and showed no overflow, but nothing guards them.
- Resolution (2026-11-29): Fixed. verify.sh serves on a free port it picked and passes it to `check_site.py --port`, and stops if its server did not start. Mid widths are still checked by hand only.

### 13. [low] Docs disagree with the code in small ways
- Where: `CLAUDE.md:118` says search filters are "section (Writing, Research, Lectures)", but the search
  page also offers Films. `CLAUDE.md` says "a page is 12 to 13 KB compressed", but gzip of `dist/index.html`
  is 14.1 KB and a column page is 16.7 KB. The spec says list pages "share one head: the section's numeral",
  but subject and search pages have none.
- Fix: correct the text, or say which compression the size figures assume.
- Resolution (2026-11-29): Fixed in CLAUDE.md (search filters include Films; page sizes stated as gzip, 14 to 17 KB; subject and search pages noted as having no numeral).

### 14. [low] Needless duplicate template variable
- Where: `site/build.py:810`, `site/build.py:877` (`subjects=subjects, subjects_index=subjects`)
- Failure: two names for the same list; a future change to one ordering silently diverges from the other.
- Fix: use one variable.
- Resolution (2026-11-29): Fixed. One `subjects` variable.
