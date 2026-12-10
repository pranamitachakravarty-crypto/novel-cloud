"""
SETTINGS: every value you might want to change, in one place.

Change a value here, save, and the app uses it on its next run. You should not need to touch
analysis.py, pictures.py or app.py for any of the choices below. README.md explains what each
part of the app does and in what order.
"""
from pathlib import Path

# ---------------------------------------------------------------------------
# Where things live
# ---------------------------------------------------------------------------
ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"            # images, masks and fonts
FONTS = ASSETS / "fonts"
DATA_DIR = ROOT / "data"            # put the class dataset here (see README, "Using the class dataset")
TEXTS_DIR = DATA_DIR / "texts"      # book texts, one file per book, named by Gutenberg ID (e.g. 1342.txt)

# Catalog files the app looks for in data/, in this order. The first one that exists is used.
LOCAL_CATALOG_FILES = ["pg_catalog.csv", "pg_catalog.csv.gz", "metadata.csv", "catalog.csv"]

# True: use the local dataset first, and only go online for what it does not have.
# False: go online first, and use the local dataset only when Gutenberg cannot be reached.
PREFER_LOCAL_DATA = True

# Set to False to work only from the local dataset (no downloads at all).
ALLOW_DOWNLOAD = True

# Gutenberg's own catalog, updated weekly.
CATALOG_URL = "https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv.gz"

# Where a book's plain text is downloaded from, tried in order until one works.
# {id} is the book ID. {path} is the folder mirrors use: the ID's digits except the last, then the ID
# (book 1342 -> 1/3/4/1342; book 84 -> 8/84). The first two are Gutenberg's own servers; the rest are
# mirrors (copies of the whole collection on other servers), used when gutenberg.org is down.
TEXT_URLS = [
    "https://www.gutenberg.org/cache/epub/{id}/pg{id}.txt",
    "https://gutenberg.pglaf.org/cache/epub/{id}/pg{id}.txt",
    "https://aleph.gutenberg.org/{path}/{id}-0.txt",
    "https://www.mirrorservice.org/sites/ftp.ibiblio.org/pub/docs/books/gutenberg/{path}/{id}-0.txt",
    "https://ftp.nl.freebsd.org/os/Linux/distr/gutenberg/{path}/{id}-0.txt",
    "http://mirror.csclub.uwaterloo.ca/gutenberg/{path}/{id}-0.txt",
    "https://www.mirrorservice.org/sites/ftp.ibiblio.org/pub/docs/books/gutenberg/{path}/{id}.txt",  # older books
]
DOWNLOAD_TIMEOUT = 15               # seconds to wait for each address before trying the next

# Save every downloaded book into data/texts/, so it is not downloaded again while the app runs.
SAVE_DOWNLOADS = True
COVER_URL = "https://www.gutenberg.org/cache/epub/{id}/pg{id}.cover.medium.jpg"

# Only books in this language are listed ("en" = English). The stopword list is English too.
LANGUAGE = "en"

# ---------------------------------------------------------------------------
# Choosing a book
# ---------------------------------------------------------------------------
DEFAULT_BOOK_ID = 1342              # selected when the app opens (Pride and Prejudice)
DEFAULT_LETTER = "P"                # the A-Z list opens at this letter

# Shown when no catalog can be loaded at all, so the app still works.
FEATURED_BOOKS = {
    1342: ("Pride and Prejudice", "Jane Austen"),
    84: ("Frankenstein", "Mary Shelley"),
    11: ("Alice's Adventures in Wonderland", "Lewis Carroll"),
    345: ("Dracula", "Bram Stoker"),
    2701: ("Moby Dick", "Herman Melville"),
    1661: ("The Adventures of Sherlock Holmes", "Arthur Conan Doyle"),
    1400: ("Great Expectations", "Charles Dickens"),
    174: ("The Picture of Dorian Gray", "Oscar Wilde"),
    1260: ("Jane Eyre", "Charlotte Bronte"),
    219: ("Heart of Darkness", "Joseph Conrad"),
}

# ---------------------------------------------------------------------------
# Counting words
# ---------------------------------------------------------------------------
MIN_WORD_LENGTH = 3                 # shorter words ("of", "to") are not counted
DEFAULT_EXCLUDED = ""               # starts in the "Also remove" box; readers can edit it
MIN_BOOK_WORDS = 500                # texts shorter than this are too short to analyse

# Stop words are very common words (the, of, which) left out before counting. There is no universal
# list and no agreed rule for making one; every list is a choice made for a purpose, so the reader
# picks one, sees it in full, and can keep or add words. README.md, "Stop words", explains the choice.
#
#   None      count every word. Right for style questions: function words (the, of, and) are
#             what stylometry measures, so removing them removes the evidence.
#   Minimal   the 25-word list from Manning, Raghavan and Schutze, Introduction to Information
#             Retrieval (2008), figure 2.5. Note: it removes "he" but not "she", a bias inherited
#             from the news corpus it was built on.
#   Standard  the wordcloud package's English list, about 190 words (close to NLTK's 179).
#   Fiction   Standard, plus what it misses in older novels: archaic forms (thee, hath), dialogue
#             tags (said, replied), forms of address (mr, sir, lady) and more function words.
MINIMAL_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "he", "in", "is", "it",
    "its", "of", "on", "that", "the", "to", "was", "were", "will", "with",
}
FICTION_STOPWORDS = {
    # archaic forms
    "thee", "thou", "thy", "thine", "ye", "hath", "hast", "doth", "dost", "art", "shalt", "wilt",
    "ere", "whilst", "amongst", "upon", "unto", "thus",
    # function words the standard list leaves in
    "one", "ones", "must", "might", "may", "will", "shall", "can", "also", "yet", "still", "though",
    "although", "whether", "either", "neither", "every", "much", "many", "quite", "rather", "perhaps",
    "indeed", "even", "now", "well", "oh", "ah", "aye", "nay", "yes", "us", "without", "within",
    "another", "something", "anything", "nothing", "everything", "every", "whose", "upon", "towards",
    # dialogue tags
    "said", "say", "says", "replied", "cried", "asked", "answered", "exclaimed", "added", "continued",
    # forms of address
    "mr", "mrs", "miss", "sir", "madam", "lady", "lord",
    # book structure
    "chapter", "volume", "illustration",
}
STOPWORD_LISTS = {
    "none": "None: count every word",
    "minimal": "Minimal: 25 words (information retrieval)",
    "standard": "Standard: about 190 common English words",
    "fiction": "Fiction: standard + older-novel words",
}
DEFAULT_STOPWORD_LIST = "fiction"
DEFAULT_KEPT = ""                   # words to keep even if the list removes them, e.g. "she, her, not"

# Character and place names. A word counts as a name when it appears at least NAME_MIN_COUNT times
# away from the start of a sentence, and is capitalised there at least NAME_CAPITAL_SHARE of the time.
NAME_MIN_COUNT = 5
NAME_CAPITAL_SHARE = 0.9

# Lexical diversity is measured over chunks of this many words (standardised type-token ratio).
STTR_CHUNK = 1000

# ---------------------------------------------------------------------------
# Colours (hex codes)
# ---------------------------------------------------------------------------
INK = "#1F1B16"
CREAM = "#F8F2E8"                   # the cloud's background; matches the cards in style.css
OXBLOOD = "#7A1F2B"
GREEN = "#2F4A3A"
BRASS = "#B08D57"

# Colour schemes offered in the sidebar. Each gives the most frequent words the strongest colour.
# "viridis", "cividis", "magma" and "plasma" are matplotlib colour maps, safe for colour-blind readers.
COLOUR_STYLES = ["Library palette", "Shades of the book's colour", "viridis", "cividis", "magma", "plasma"]
LIBRARY_PALETTE = [OXBLOOD, BRASS, GREEN, INK]   # most frequent -> least frequent
COLOURMAP_LIGHTEST = 0.72           # stop before the pale end of a colour map; pale yellow is unreadable on cream

# ---------------------------------------------------------------------------
# Word cloud
# ---------------------------------------------------------------------------
MAX_WORDS = (50, 400, 200)          # slider: lowest, highest, starting value
# Share of words drawn horizontally. The wordcloud library draws only horizontal and vertical words.
ANGLES = {"Mostly horizontal": 0.9, "Mixed": 0.65, "Half vertical": 0.5, "Horizontal only": 1.0}
CLOUD_FONT = FONTS / "CrimsonText-SemiBold.ttf"
RANDOM_SEED = 42                    # same seed = same layout each time for the same settings

# ---------------------------------------------------------------------------
# Genre shapes
# ---------------------------------------------------------------------------
# The app reads a book's Subjects and Bookshelves from the catalog and takes the FIRST rule
# whose keywords appear (as whole words). Order matters: Frankenstein is "Horror" and
# "Science fiction", and gets the bat because horror comes first.
# Each shape needs a mask image at assets/masks/<shape>.png (black shape on white).
GENRE_RULES = [
    (("horror", "gothic", "vampire", "ghost"), "bat", OXBLOOD),
    (("detective", "mystery", "crime"), "magnifying_glass", BRASS),
    (("sea", "ship", "whaling", "pirate"), "ship", GREEN),
    (("love", "romance", "courtship", "manners"), "teacup", OXBLOOD),
    (("children", "fairy", "fantasy"), "pocket_watch", BRASS),
    (("science fiction", "science"), "telescope", GREEN),
    (("poetry", "poems"), "quill", OXBLOOD),
    (("drama", "plays", "tragedy", "comedy"), "theatre_masks", BRASS),
    (("history", "war", "biography"), "laurel_wreath", GREEN),
    (("philosophy", "religion", "ethics"), "candle", BRASS),
    (("adventure", "travel", "exploration"), "compass_rose", GREEN),
]
DEFAULT_SHAPE = ("open_book", INK)  # used when no rule matches, and when a shape's mask is missing

# ---------------------------------------------------------------------------
# Word frequency tab
# ---------------------------------------------------------------------------
CHART_WORDS = (10, 50, 25)          # slider: lowest, highest, starting value
