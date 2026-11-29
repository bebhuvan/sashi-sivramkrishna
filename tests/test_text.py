"""Display-text rules in site/build.py: typographic quotes and rejoining paragraphs split by a PDF page break."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("build", Path(__file__).resolve().parent.parent / "site" / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def test_apostrophes_inside_words_curl():
    assert build.curl("the world's annual output") == "the world’s annual output"
    assert build.curl("India's 1990's boom") == "India’s 1990’s boom"


def test_quotes_open_after_a_space_and_close_elsewhere():
    assert build.curl("the dangers of 'excessive' debt") == "the dangers of ‘excessive’ debt"
    assert build.curl('he called it "modern money".') == "he called it “modern money”."
    assert build.curl("'Tis") == "‘Tis"


def test_html_attributes_keep_straight_quotes():
    html = "<a href='x' title=\"y\">it's</a>"
    assert build.smart_quotes(html) == "<a href='x' title=\"y\">it’s</a>"


def test_paragraph_split_after_a_number_is_rejoined():
    # "85-90 / percent." in "All debt is not the same": the PDF changed page after a number
    a = "India presently has a general government debt to GDP ratio of around 85-90"
    assert build.continues(a, "percent. In spite of this, it is national internal debt which bears the brunt")


def test_new_sentences_and_captions_stay_apart():
    a = "This is a complete sentence that ends the paragraph properly and is long enough."
    assert not build.continues(a, "The next paragraph starts here with a capital letter.")
    assert not build.continues(
        "Some long running text that ends without a full stop and keeps going on 2018", "Table 3: Real wages in Mysore, 1800"
    )


def test_first_row_of_th_becomes_a_header():
    html = "<table><tr><th>Year</th><th>Wage</th></tr><tr><th>1800</th><td>3.5</td></tr></table>"
    assert build.table_headers(html) == (
        '<table><thead><tr><th scope="col">Year</th><th scope="col">Wage</th></tr></thead>'
        '<tbody><tr><th scope="row">1800</th><td>3.5</td></tr></tbody></table>'
    )


def test_tables_without_a_header_row_are_left_alone():
    html = "<table><tr><td>a</td><td>b</td></tr></table>"
    assert build.table_headers(html) == html
    assert (
        build.table_headers("<table><thead><tr><th>x</th></tr></thead></table>")
        == "<table><thead><tr><th>x</th></tr></thead></table>"
    )


# Pairs from the archive (review 0001, finding 3): a break after a number is rejoined only when the
# number belongs to the sentence, not when it is a footnote marker, a page number or a footer.
JOINS = [
    ("India presently has a general government debt to GDP ratio of around 85-90", "percent.  In spite of this, it is national"),
    ("trade in India rose six-fold, from a mere £7 million to a whopping £40", "million in a matter of just three years."),
    ("Moreover, Shah and Sambaraju (1997) report at average cost of Rs.5", "per kg. At this average cost, private firms"),
    ("H undertakes to pay H the incentive y. With marginal cost to F1", "now equal to MC1, it will undertake to cultivate"),
]
APART = [
    (
        "Lord George Hamilton, Secretary of State for (British) India, in the interests of the Government whose servant I am.40",
        "h ough foresters like Strettell had obviously recognised the problem",
    ),
    (
        "the current account balance of Norway’s Changing SFB. JOURNAL OF POST KEYNESIAN ECONOMICS 19",
        "current account surplus (see last three columns of the table)",
    ),
    (
        "Turkey’s macroeconomic policy challenges in the aftermath of the 2018 crisis 127",
        "deficit (G – T) remains within reasonable limits throughout",
    ),
    (
        "Downloaded from https://www.tandfonline.com/eprint/ABCDEF/full?target=10.1080/x 6/56",
        "and the company’s merchants were obliged to trade",
    ),
]


def test_breaks_after_a_number_in_the_sentence_are_rejoined():
    for a, b in JOINS:
        assert build.continues(a, b), a


def test_footnote_markers_page_numbers_and_footers_are_not_joined():
    for a, b in APART:
        assert not build.continues(a, b), a


def test_addresses_ignore_curly_quotes():
    # pages published before curl() keep their addresses (review 0001, finding 2)
    assert build.slugify("India’s failed transition to a gold currency") == build.slugify(
        "India's failed transition to a gold currency"
    )
    assert build.slugify("India’s failed transition") == "india-s-failed-transition"


def test_decades_and_quotes_after_a_closing_tag_are_apostrophes():
    # review 0001, finding 5
    assert build.curl("in the late '80s and '90s") == "in the late ’80s and ’90s"
    assert build.smart_quotes("<em>Mint</em>'s editor") == "<em>Mint</em>’s editor"
    assert build.smart_quotes('<p>"Money" is</p>') == "<p>“Money” is</p>"


def test_letters_lost_with_ligatures_are_restored():
    # review 0001, finding 4: PDFs that drew "fi"/"Th" as one glyph with no text behind it
    fixes = build.lost_letters()
    assert fixes["speciic"] == "specific" and fixes["inancial"] == "financial"
    assert build.repair_lost_letters("a signiicant and diicult year") == "a significant and difficult year"
    assert build.repair_lost_letters("between 1835 and 1914.2 h e periods") == "between 1835 and 1914.2 The periods"
    assert build.repair_lost_letters("revenue. he gross revenue is now close") == "revenue. The gross revenue is now close"
    assert build.repair_lost_letters("as said in h e report") == "as said in the report"


def test_real_words_and_abbreviations_are_left_alone():
    assert build.repair_lost_letters("it is rife with ails") == "it is rife with ails"
    assert build.repair_lost_letters("grew by 3.5 per cent and he said so") == "grew by 3.5 per cent and he said so"
    assert build.repair_lost_letters("some officials, i.e. he and his staff") == "some officials, i.e. he and his staff"
    assert build.repair_lost_letters("Thus he argued that his view held") == "Thus he argued that his view held"


def test_email_addresses_are_withheld():
    assert build.tidy("Email: someone.else@gmail.com; author@example.edu") == (
        "Email: [email address withheld]; [email address withheld]"
    )
    assert (
        build.smart_quotes('<p><a\nhref="mailto:x@y.org"><strong>x@y.org</strong></a></p>')
        == "<p><strong>[email address withheld]</strong></p>"
    )
