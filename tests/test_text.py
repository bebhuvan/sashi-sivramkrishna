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
    assert not build.continues("Some long running text that ends without a full stop and keeps going on 2018",
                               "Table 3: Real wages in Mysore, 1800")
