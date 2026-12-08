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

# Step 5: counting
counts, total = analysis.count_words(clean, extra_stopwords=("said", "mr"))
assert counts["elizabeth"] == 2, "Elizabeth's should count as elizabeth"
assert "said" not in counts and "mr" not in counts, "excluded words must be removed"
assert "the" not in counts and "is" not in counts, "stopwords must be removed"
print(f"ok  step 5  {total} words in total; counted: {dict(counts.most_common())}")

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

# Step 6: genre shapes
assert analysis.pick_shape("Whaling -- Fiction; Sea stories", "")[0] == "ship"
assert analysis.pick_shape("Research -- Methodology", "")[0] == S.DEFAULT_SHAPE[0]   # 'sea' is not in 'research'
print("ok  step 6  genre shapes: whaling -> ship; 'research' does not trigger 'sea'")

# Colours: the most frequent word gets the strongest colour
colours = pictures.word_colours([("a", 10), ("b", 1)], "Library palette", S.INK)
assert colours == {"a": S.LIBRARY_PALETTE[0].lower(), "b": S.LIBRARY_PALETTE[-1].lower()}
print("ok  colours  most frequent word gets", colours["a"], "and the rarest", colours["b"])

print("\nAll checks passed.")
