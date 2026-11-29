# Direction D: review notes (collected, not yet addressed)

1. **Opening, indigo glow.** The purple haze behind the opening sentence is annoying. Remove or rethink.
2. **Opening, overall.** The landing ("Sashi Sivramkrishna writes about…" plus portrait) should be more elegant and stylish.
3. **Contents row** (Writing / Lectures / Films / Research under the opening) feels under-designed and orphaned: it doesn't belong to the opening or to the sections below.
4. **"Everything" section** (the archive with its filter words and list) feels clumsy and clichéd as a whole, not just the filters.
5. **Section heads in the left column** (title, italic description, "All … →" link; e.g. Lectures) need better styling. Applies to every section.
6. **Subjects** (names run as text with superscript counts) is noisy, unstyled and feels orphaned.
7. **Table-like lists, site-wide** (the lecture syllabus, the archive rows, Read next, research paper lists): rows between hairlines are visually flat. Make them more appealing everywhere.
8. **Reading page** (Bhuvanesh asked if I'm happy with it; my own critique):
   - Leading too loose (20px / 1.7): lines float apart. Tighten to about 1.6 and give the body a touch more weight.
   - The text column sits left of centre with columns 10–12 empty, so the page looks lopsided. Balance the measure on the page (or use the right margin for sidenotes, consistently).
   - Drop cap: too tall and too light, doesn't sit on the second line's baseline, and the indigo fights the text. Fix alignment and weight, or drop it.
   - Left margin: "Filed under" list, a short floating hairline and "4 minutes to read" (repeats the header) read as leftovers. Make the margin one deliberate thing.
   - Standfirst in italic 300 weight is too faint.
   - Data (to fix in the real build): straight apostrophes in the source ("world's", "India's") next to curly ones; convert to typographic quotes at build. The "85-90 / percent" paragraph split.
9. **Masthead.** The search link and the theme icon don't match each other (one is a word with a key hint, the other a half-filled circle). The header as a whole needs some styling.
10. **Anything else** I notice while doing the above: improve it too.

## Plan (how each note is handled)

- One structure ties the page together (notes 3, 4, 6): the opening carries a numbered contents (I Writing, II Lectures, III Films, IV Research, V Index), and every section head repeats its numeral. The separate "Everything" section folds into Writing; Subjects becomes the Index, set like a book's index.
- Opening (1, 2): no glow. The name set large and light as a display title, a short lede, the contents beneath, the portrait facing. A gentle fade-in on load replaces the glow as the "life".
- Section heads (5): numeral, title in display size, description, link; the head stays in view (sticky) while its section scrolls past.
- Lists (7): each gets a shape that suits it. Writing archive grouped by year with the year set large in the margin; lectures as a course map (large light numerals, two columns); research by theme; index with dot leaders.
- Reading page (8): one centred reading column, title and meta on the same left edge, tighter leading, properly set drop cap, stronger standfirst, reading-progress line at the top, typographic apostrophes, broken paragraph rejoined.
- Masthead (9): matching icon buttons for search and theme (same size, stroke, hover), sticky header that gains a hairline once you scroll.
