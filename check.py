"""
CHECK: run each step of the analysis on a small sample and test that it does what README.md says.

    python check.py

Every line starting with "ok" is a passed test. Run it after you change settings.py or analysis.py.
"""
import pandas as pd

import analysis
import pictures
import settings as S

SAMPLE = """The Project Gutenberg eBook of A Sample
Title: A Sample
*** START OF THE PROJECT GUTENBERG EBOOK A SAMPLE ***
Elizabeth’s sister and Elizabeth walked to the house. It is a fine day, said Mr. Darcy.
*** END OF THE PROJECT GUTENBERG EBOOK A SAMPLE ***
Project Gutenberg license: gutenberg gutenberg license"""

# Step 4: cleaning removes Gutenberg's header and licence
clean = analysis.strip_boilerplate(SAMPLE)
assert "gutenberg" not in clean.lower() and "Elizabeth" in clean
print("ok  step 4  header and licence removed:", repr(clean.strip()[:60]), "...")

# Step 5: counting, with each stop-word choice
counts, total = analysis.count_words(clean, analysis.stopwords("standard", extra=("darcy",)))
assert counts["elizabeth"] == 2, "Elizabeth's should count as elizabeth"
assert "darcy" not in counts, "the reader's own words must be removed"
assert "the" not in counts and "is" not in counts, "stop words must be removed"
assert "said" in counts, "the standard list keeps 'said'"
print(f"ok  step 5  standard list: {total} words in total; counted: {dict(counts.most_common())}")
fiction, _ = analysis.count_words(clean, analysis.stopwords("fiction"))
assert "said" not in fiction and "mr" not in fiction, "the fiction list removes dialogue tags and titles"
everything, _ = analysis.count_words(clean, analysis.stopwords("none"))
assert everything["the"] == 1 and everything["and"] == 1, "'None' keeps every word of 3+ letters"
print("ok  step 5  fiction list removes 'said' and 'mr'; 'None' keeps 'the' and 'and'")
minimal, _ = analysis.count_words(clean, analysis.stopwords("minimal"))
assert "the" not in minimal and "which" not in analysis.stopwords("minimal") and len(analysis.stopwords("minimal")) == 25
kept, _ = analysis.count_words("She said the house was hers and she was not sorry. " * 3,
                               analysis.stopwords("standard", keep=("she", "not")))
assert kept["she"] == 6 and kept["not"] == 3 and "the" not in kept, kept
print("ok  step 5  minimal list has 25 words; kept words ('she', 'not') survive the standard list")

# Step 5: guessing names (capitalised mid-sentence, at least settings.NAME_MIN_COUNT times)
story = ("They met Emma at the ball. Then Emma danced, and later Emma sang. We saw Emma and "
         "her sister. Everyone loved Emma there. The house was warm, said the house keeper. A house stood.")
names = analysis.proper_nouns(story)
assert "emma" in names and "house" not in names and "the" not in names, names
print("ok  step 5  names guessed from capitals mid-sentence:", sorted(names))

# Step 1: a catalog with Gutenberg's column names is standardised, filtered and sorted A-Z
raw = pd.DataFrame({
    "Text#": ["1342", "98", "2000", "9999", "174"],
    "Type": ["Text", "Text", "Text", "Sound", "Text"],
    "Title": ["Pride and Prejudice", "A Tale of Two Cities", "Don Quijote", "An audio book", "The Picture of Dorian Gray"],
    "Language": ["en", "en", "es", "en", "en"],
    "Authors": ["Austen, Jane, 1775-1817", "Dickens, Charles, 1812-1870", "Cervantes", "Reader", "Wilde, Oscar, 1854-1900"],
    "Subjects": ["Love stories", "", "", "", "Horror tales"],
    "Bookshelves": ["", "", "", "", ""],
})
catalog = analysis.add_sort_columns(analysis.standardise(raw))
assert list(catalog.index) == [174, 1342, 98], list(catalog.index)
assert catalog.loc[1342, "Author"] == "Jane Austen"
print("ok  step 1  catalog A-Z, English texts only:", list(catalog["Title"]))

# Step 1: a dataset that names its columns differently (e.g. 'id' = 'PG1342', 'author')
other = pd.DataFrame({"id": ["PG1342"], "title": ["Pride and Prejudice"], "author": ["Austen, Jane"],
                      "language": ["['en']"], "subjects": ["{'Love stories'}"], "type": ["Text"]})
assert list(analysis.standardise(other).index) == [1342]
print("ok  step 1  other column names understood (id 'PG1342' -> 1342)")

# Step 2: finding books
assert list(analysis.books_under(catalog, "T").index) == [98]        # "A Tale ..." files under T
assert list(analysis.search(catalog, "dickens").index) == [98]
assert list(analysis.search(catalog, "1342").index) == [1342]
print("ok  step 2  A-Z browsing ignores 'A'/'The'; search by author and by ID works")

# Step 3: the folder mirrors keep a book in
assert analysis.mirror_path(1342) == "1/3/4/1342" and analysis.mirror_path(84) == "8/84" and analysis.mirror_path(5) == "0/5"
print("ok  step 3  mirror folders: 1342 -> 1/3/4/1342, 84 -> 8/84")

# Step 7: vocabulary statistics and word in context
stats = analysis.text_stats("the cat saw the dog " * 300)          # 1,500 words, 4 different words
assert stats["tokens"] == 1500 and stats["types"] == 4 and stats["hapax"] == 0
assert abs(stats["sttr"] - 4 / 1000) < 1e-9, stats                   # one full 1,000-word chunk
lines, found = analysis.concordance("Pride came first. Her pride’s cost; pridefully not counted.", "pride")
assert found == 2 and lines[1][1] == "pride’s", lines
print("ok  step 7  statistics (tokens, types, hapax, STTR) and look-up in context (whole words only)")

# Uploads: every reader returns the words as written
import io, zipfile
import readers
from docx import Document
sample = "It is a truth universally acknowledged, that a single man in possession of a good fortune."
doc = Document(); doc.add_paragraph(sample); doc.core_properties.author = "python-docx"; buf = io.BytesIO(); doc.save(buf)
files = {
    "a.txt": sample.encode("cp1252"),
    "a.html": f"<html><head><title>Truth</title><style>p{{}}</style></head><body><p>{sample}</p></body></html>".encode(),
    "a.docx": buf.getvalue(),
    "a.rtf": ("{\\rtf1\\ansi{\\fonttbl{\\f0 Times;}}" + sample + "}").encode(),
}
for name, data in files.items():
    got = readers.read_document(name, data)
    assert analysis.tokenize(got["text"]) == analysis.tokenize(sample), (name, got["text"][:80])
assert readers.read_document("a.docx", files["a.docx"])["author"] == "", "software names are not authors"
assert readers.read_document("a.html", files["a.html"])["title"] == "Truth"
print("ok  uploads  txt, html, docx and rtf all read back the same words; placeholder authors dropped")

# Passages for the cloud, and illustration captions removed in cleaning
ctx = analysis.contexts_for("The _old_ house. An old man. Old times.", ["old"], per_word=2)
assert len(ctx["old"]) == 2 and ctx["old"][0][1] == "old" and "_" not in ctx["old"][0][0], ctx
assert "Darcy" not in analysis.strip_boilerplate('He left. [Illustration: "Mr. Darcy" bowing] Then.')
print("ok  passages  two examples per word, italics marks removed; [Illustration: ...] captions cut")

# Step 6: genre shapes
assert analysis.pick_shape("Whaling -- Fiction; Sea stories", "")[0] == "ship"
assert analysis.pick_shape("Research -- Methodology", "")[0] == S.DEFAULT_SHAPE[0]   # 'sea' is not in 'research'
print("ok  step 6  genre shapes: whaling -> ship; 'research' does not trigger 'sea'")

# Colours: the most frequent word gets the strongest colour
colours = pictures.word_colours([("a", 10), ("b", 1)], "Library palette", S.INK)
assert colours == {"a": S.LIBRARY_PALETTE[0].lower(), "b": S.LIBRARY_PALETTE[-1].lower()}
print("ok  colours  most frequent word gets", colours["a"], "and the rarest", colours["b"])

print("\nAll checks passed.")
