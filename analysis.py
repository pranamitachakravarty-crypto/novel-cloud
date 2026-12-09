"""
ANALYSIS: from a Gutenberg book ID to a table of word counts, in the order the app runs it.

    STEP 1  load the catalog       (which books exist: ID, title, author, subjects)
    STEP 2  find a book            (browse A-Z or search)
    STEP 3  get the book's text    (local dataset first, then gutenberg.org)
    STEP 4  clean the text         (cut Gutenberg's header and licence)
    STEP 5  count the words        (one count, used by the cloud, the chart and the table)
    STEP 6  pick a genre shape     (from the catalog's subjects)
    STEP 7  describe the text      (vocabulary statistics, and every place a word appears)

Nothing here uses Streamlit, so you can import this file in a notebook (Colab) and run each
step by hand to see exactly what it does:

    import analysis
    catalog, source, problems = analysis.load_catalog()
    raw, source = analysis.get_text(1342)
    text = analysis.strip_boilerplate(raw)
    counts, total = analysis.count_words(text, analysis.stopwords("standard"))
    counts.most_common(10)
"""
import gzip
import io
import re
from collections import Counter

import pandas as pd
import requests
from wordcloud import STOPWORDS

import settings as S

LETTERS = [chr(c) for c in range(ord("A"), ord("Z") + 1)] + ["#"]   # "#" = titles starting with a digit or symbol


# ===========================================================================
# STEP 1. Load the catalog
# ===========================================================================
# The catalog is a table with one row per book. Gutenberg publishes it as pg_catalog.csv
# (columns Text#, Type, Title, Language, Authors, Subjects, Bookshelves, ...). Other datasets
# name the columns differently, so standardise() maps them onto the names this app uses.

ID_COLUMNS = ("text#", "id", "book_id", "gutenberg_id", "etextno")   # accepted names for the ID column


def load_catalog():
    """Return (catalog, source, problems).

    catalog:  a table indexed by book ID, sorted A-Z, or None if no source worked
    source:   where it came from, e.g. "data/pg_catalog.csv"
    problems: what went wrong with the sources tried before it, so a broken local file is not hidden

    Sources are tried in the order settings.PREFER_LOCAL_DATA gives: a catalog file in data/,
    and Gutenberg's online catalog."""
    sources = [read_local_catalog, read_online_catalog]
    if not S.PREFER_LOCAL_DATA:
        sources.reverse()
    problems = []
    for read in sources:
        try:
            found = read()
            if found is None:
                continue
            raw, source = found
            return add_sort_columns(standardise(raw)), source, problems
        except Exception as e:      # a broken file or a failed download: note it, try the next source
            problems.append(f"{read.__name__.replace('_', ' ')}: {e}")
    return None, None, problems


def read_local_catalog():
    for name in S.LOCAL_CATALOG_FILES:
        path = S.DATA_DIR / name
        if path.exists():
            return pd.read_csv(path, dtype=str), f"data/{name}"     # pandas unzips .gz files by itself
    return None


def read_online_catalog():
    if not S.ALLOW_DOWNLOAD:
        return None
    r = requests.get(S.CATALOG_URL, timeout=30)
    r.raise_for_status()
    return pd.read_csv(io.BytesIO(gzip.decompress(r.content)), dtype=str), "gutenberg.org (online)"


def standardise(df):
    """Map any catalog's columns onto: index = ID (a number), Title, Author, Subjects, Bookshelves.
    Keep only texts (not audio) in settings.LANGUAGE."""
    df = df.rename(columns=lambda c: c.strip().lower())
    id_col = next((c for c in ID_COLUMNS if c in df.columns), None)
    if id_col is None or "title" not in df.columns:
        raise ValueError(f"The catalog needs an ID column (one of {ID_COLUMNS}) and a 'title' column.")

    def column(*names, default=""):
        name = next((n for n in names if n in df.columns), None)
        return df[name].fillna("").astype(str) if name else pd.Series(default, index=df.index)

    out = pd.DataFrame({
        # "PG1342" or "1342" -> 1342
        "id": pd.to_numeric(df[id_col].astype(str).str.extract(r"(\d+)")[0], errors="coerce"),
        "Title": column("title").str.split().str.join(" "),          # titles can hold line breaks
        "Author": column("authors", "author").map(nice_author),
        "Subjects": column("subjects", "subject"),
        "Bookshelves": column("bookshelves", "bookshelf"),
        "Language": column("language", "languages", default=S.LANGUAGE),
        "Type": column("type", default="Text"),
    })
    keep = (out["id"].notna()
            & out["Type"].str.lower().eq("text")
            & out["Language"].str.contains(rf"\b{S.LANGUAGE}\b", case=False))
    out = out[keep].astype({"id": int}).drop_duplicates("id").set_index("id")
    return out.drop(columns=["Language", "Type"])


def nice_author(authors):
    """Gutenberg writes 'Austen, Jane, 1775-1817; ...'. Return 'Jane Austen' (first author only)."""
    first = re.sub(r"\s*\[.*?\]", "", authors.split(";")[0]).strip()   # drop roles like [Editor]
    first = re.sub(r",\s*[^,]*\d[^,]*$", "", first).strip()          # drop life dates
    parts = [p.strip() for p in first.split(",")]
    return f"{parts[1]} {parts[0]}" if len(parts) >= 2 else first   # extra parts are titles, e.g. "graf"


def add_sort_columns(df):
    """Sort titles the way libraries do: ignore a leading The / A / An and punctuation.
    Adds 'sort' (the sort key) and 'letter' (A-Z, or # for digits and symbols)."""
    key = (df["Title"].str.lower()
           .str.replace(r"^[\W_]*(?:the|a|an)\s+", "", regex=True)
           .str.replace(r"^[\W_]+", "", regex=True))
    first = key.str[:1].str.upper()
    df = df.assign(sort=key, letter=first.where(first.isin(LETTERS[:-1]), "#"))
    return df.sort_values("sort", kind="stable")


def featured_catalog():
    """The few books in settings.FEATURED_BOOKS, in the catalog's shape. Used when no catalog loads."""
    df = pd.DataFrame(
        [(i, t, a) for i, (t, a) in S.FEATURED_BOOKS.items()], columns=["id", "Title", "Author"]
    ).set_index("id")
    return add_sort_columns(df.assign(Subjects="", Bookshelves=""))


# ===========================================================================
# STEP 2. Find a book
# ===========================================================================

def books_under(catalog, letter):
    """All books whose title (ignoring The / A / An) starts with this letter, A-Z."""
    return catalog[catalog["letter"] == letter]


def search(catalog, query):
    """Books whose title or author contains the query, or whose ID equals it. Keeps A-Z order."""
    q = query.strip()
    return catalog[catalog["Title"].str.contains(q, case=False, regex=False)
                   | catalog["Author"].str.contains(q, case=False, regex=False)
                   | (catalog.index.astype(str) == q)]


# ===========================================================================
# STEP 3. Get the book's text
# ===========================================================================

class NoTextFile(Exception):
    """Gutenberg has no plain-text file for this book (some books are audio or page images only)."""


class GutenbergUnreachable(Exception):
    """Neither the local dataset nor gutenberg.org could supply the text."""


def get_text(book_id):
    """Return (text, where_it_came_from). Local dataset first if settings.PREFER_LOCAL_DATA."""
    order = [local_text, download_text] if S.PREFER_LOCAL_DATA else [download_text, local_text]
    error = GutenbergUnreachable(f"Book {book_id} is not in the local dataset and could not be downloaded.")
    for fetch in order:
        try:
            text = fetch(book_id)
        except NoTextFile as e:
            error = e
            continue
        if text is not None:
            return text, ("data/texts (saved copy)" if fetch is local_text else "Project Gutenberg online")
    raise error


def local_text(book_id):
    """Look in data/texts/ for the book's file under the names datasets usually use."""
    for name in (f"{book_id}.txt", f"pg{book_id}.txt", f"{book_id}-0.txt",
                 f"PG{book_id}_text.txt", f"PG{book_id}_raw.txt"):
        path = S.TEXTS_DIR / name
        if path.exists():
            return path.read_text(encoding="utf-8", errors="replace")
    return None


def mirror_path(book_id):
    """The folder Gutenberg mirrors keep a book in: its ID's digits except the last, then the ID.
    1342 -> '1/3/4/1342'; 84 -> '8/84'; 5 -> '0/5'."""
    digits = str(book_id)
    folders = "/".join(digits[:-1]) if len(digits) > 1 else "0"
    return f"{folders}/{digits}"


def download_text(book_id):
    """Try each address in settings.TEXT_URLS in turn. Saves the text to data/texts/ if
    settings.SAVE_DOWNLOADS. Raises NoTextFile if every address says 'not found' (404)."""
    if not S.ALLOW_DOWNLOAD:
        return None
    statuses = []
    for url in S.TEXT_URLS:
        try:
            r = requests.get(url.format(id=book_id, path=mirror_path(book_id)), timeout=S.DOWNLOAD_TIMEOUT)
        except requests.RequestException:
            statuses.append(None)                 # server down or no connection: try the next one
            continue
        if r.status_code == 200 and r.text.strip():
            r.encoding = "utf-8"
            if S.SAVE_DOWNLOADS:
                save_text(book_id, r.text)
            return r.text
        statuses.append(r.status_code)
    if statuses and all(s == 404 for s in statuses):
        raise NoTextFile(f"Book {book_id} has no plain-text file on Project Gutenberg.")
    return None


def save_text(book_id, text):
    """Keep a downloaded book in data/texts/<id>.txt. Failing to save never stops the app."""
    try:
        S.TEXTS_DIR.mkdir(parents=True, exist_ok=True)
        (S.TEXTS_DIR / f"{book_id}.txt").write_text(text, encoding="utf-8")
    except OSError:
        pass


# ===========================================================================
# STEP 4. Clean the text
# ===========================================================================
# Every Gutenberg file starts with a header and ends with a long licence. Left in, words like
# "gutenberg", "license" and "electronic" would rank among the book's top words.

def strip_boilerplate(text):
    """Keep only what lies between the '*** START OF ...' and '*** END OF ...' lines."""
    start = re.search(r"\*\*\* ?START OF (THE|THIS) PROJECT GUTENBERG EBOOK.*?\*\*\*", text, re.S)
    if start:
        text = text[start.end():]
    end = re.search(r"\*\*\* ?END OF (THE|THIS) PROJECT GUTENBERG EBOOK", text)
    if end:
        text = text[:end.start()]
    # Illustrated editions describe each picture in square brackets: [Illustration: "Mr. Darcy"].
    # Those are the edition's captions, not the author's words.
    return re.sub(r"\[Illustration[^\]]*\]", " ", text, flags=re.IGNORECASE)


# ===========================================================================
# STEP 5. Count the words
# ===========================================================================
# A "word" is a run of letters, in any alphabet, that may contain apostrophes (don't, o'clock).
# Digits and underscores (Gutenberg's _italics_ marks) are not part of words.
WORD_RE = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")


def tokenize(text):
    """Split text into lower-case words. Curly apostrophes become straight ones, and a possessive
    's is dropped, so "Elizabeth's" counts as "elizabeth"."""
    words = WORD_RE.findall(text.lower().replace("’", "'"))
    return [w[:-2] if w.endswith("'s") else w for w in words]


def stopwords(list_key, extra=(), names=(), keep=()):
    """The set of words to leave out: the chosen list (a key of settings.STOPWORD_LISTS), plus the
    reader's own words, plus character and place names if hidden, minus any words the reader keeps."""
    base = {"none": set(), "minimal": set(S.MINIMAL_STOPWORDS), "standard": set(STOPWORDS),
            "fiction": set(STOPWORDS) | S.FICTION_STOPWORDS}[list_key]
    add = {w.strip().lower() for w in extra if w.strip()} | set(names)
    kept = {w.strip().lower() for w in keep if w.strip()}
    return frozenset((base | add) - kept)


def count_words(text, stop=frozenset()):
    """Return (counts, total).

    counts: how often each word appears after removing the stop words and words shorter than
            settings.MIN_WORD_LENGTH (a Counter; .most_common() lists the most frequent first)
    total:  how many words the text has before anything is removed; used for 'per 10,000 words'"""
    words = tokenize(text)
    counts = Counter(w for w in words if len(w) >= S.MIN_WORD_LENGTH and w not in stop)
    return counts, len(words)


TITLE_RE = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|St|Messrs|Mme|Mlle|Capt|Col|Gen|Rev|Prof|Lt)\.$")


def proper_nouns(text):
    """Guess the names of people and places: words that are capitalised almost every time they
    appear in mid-sentence (settings.NAME_CAPITAL_SHARE, at least settings.NAME_MIN_COUNT times).
    Words at the start of a sentence or line are skipped, since any word is capitalised there.
    A guess, not a dictionary: it can also catch words like "God" or "Sunday"."""
    capitalised, seen = Counter(), Counter()
    text = text.replace("’", "'")
    for m in WORD_RE.finditer(text):
        before = text[max(0, m.start() - 12):m.start()].rstrip(" \t'\"\u201c\u2018_(")
        after_title = TITLE_RE.search(before)                    # "Mr. Collins" is mid-sentence
        if not after_title and (not before or before[-1] in ".!?:;\n\u2014-"):   # sentence or line start
            continue
        word = m.group()
        key = word.lower()[:-2] if word.lower().endswith("'s") else word.lower()
        seen[key] += 1
        capitalised[key] += word[0].isupper()
    return {w for w, n in seen.items()
            if n >= S.NAME_MIN_COUNT and capitalised[w] / n >= S.NAME_CAPITAL_SHARE}


# ===========================================================================
# STEP 7. Describe the text
# ===========================================================================

def text_stats(text):
    """Vocabulary statistics over ALL words (before stop words are removed).

    tokens:  running words in the text
    types:   different words
    hapax:   words used exactly once (hapax legomena)
    sttr:    standardised type-token ratio: the share of different words in each chunk of
             settings.STTR_CHUNK words, averaged. Plain types / tokens falls as a text gets longer,
             so it cannot compare books of different lengths; equal-sized chunks can."""
    words = tokenize(text)
    freq = Counter(words)
    n = S.STTR_CHUNK
    chunks = [words[i:i + n] for i in range(0, len(words) - n + 1, n)]
    if chunks:
        sttr = sum(len(set(c)) for c in chunks) / (len(chunks) * n)
    else:
        sttr = len(freq) / max(len(words), 1)
    return {"tokens": len(words), "types": len(freq),
            "hapax": sum(1 for c in freq.values() if c == 1), "sttr": sttr}


def concordance(text, word, width=70, limit=40):
    """Every place the word appears, as (left context, the word as written, right context), plus the
    total number of matches. Whole words only, any capitalisation, with or without a possessive 's."""
    pattern = re.compile(r"(?<![^\W\d_])" + re.escape(word) + r"(?:['’]s)?(?![^\W\d_'’])",
                         re.IGNORECASE)
    flat = " ".join(text.replace("_", "").split())       # Gutenberg marks _italics_ with underscores
    matches = list(pattern.finditer(flat))
    lines = [(flat[max(0, m.start() - width):m.start()], m.group(), flat[m.end():m.end() + width])
             for m in matches[:limit]]
    return lines, len(matches)


def contexts_for(text, words, per_word=5, width=60):
    """Example passages for many words at once, in one pass through the text:
    {word: [(left context, the word as written, right context), ...]} with up to per_word each.
    Used by the interactive word cloud, where clicking a word shows where it is used."""
    wanted = set(words)
    found = {w: [] for w in wanted}
    flat = " ".join(text.replace("_", "").split())       # Gutenberg marks _italics_ with underscores
    for m in WORD_RE.finditer(flat.replace("\u2019", "'")):
        key = m.group().lower()
        key = key[:-2] if key.endswith("'s") else key
        if key in wanted and len(found[key]) < per_word:
            found[key].append((flat[max(0, m.start() - width):m.start()], flat[m.start():m.end()],
                               flat[m.end():m.end() + width]))
    return found


# ===========================================================================
# STEP 6. Pick a genre shape
# ===========================================================================

def pick_shape(subjects, bookshelves):
    """Return (shape, colour) from the first rule in settings.GENRE_RULES whose keywords appear.
    Keywords must be whole words (a plural 's' is allowed), so 'sea' does not match 'research'."""
    text = f"{subjects} {bookshelves}".lower()
    for keywords, shape, colour in S.GENRE_RULES:
        if re.search(r"\b(?:" + "|".join(map(re.escape, keywords)) + r")s?\b", text):
            return shape, colour
    return S.DEFAULT_SHAPE
