# Project Gutenberg Word Clouds

A Streamlit web app that takes any English book in Project Gutenberg, counts its words, and shows the
counts three ways: a word cloud shaped by the book's genre, a bar chart, and a table you can download.

## The files

| File | What it holds | Open it when you want to… |
| --- | --- | --- |
| `settings.py` | Every value you might change: stop-word lists, colours, genre rules, word limits, data folders | change how the app behaves |
| `style.css` | The look: colours, type, buttons, tabs, cards, the phone layout | change how the app looks |
| `analysis.py` | Steps 1–7 below: catalog, finding a book, getting and cleaning the text, stop words, counting, statistics | understand or change how words are counted |
| `readers.py` | Text out of uploaded files: PDF, Word, ODT, EPUB, RTF, HTML, plain text | add a file type |
| `cloud_widget.py` | The interactive word cloud: hover for counts, click for passages | change how the cloud behaves |
| `pictures.py` | Word colours, the print-quality PNG cloud, the title plate, covers | change the downloadable picture |
| `app.py` | The page: choosing a text, the side panel, the header and the four tabs | move things around on the page |
| `check.py` | Tests for each step | check nothing broke after a change (`python check.py`) |
| `download_books.py` | Saves the catalog and chosen books into `data/` | keep books working when Gutenberg is down |
| `assets/` | Banner, paper texture, logo, frame, owl, the 12 cloud shapes, fonts | swap an image |
| `data/` | The saved catalog and book texts | add or update saved books |
| `.streamlit/config.toml` | The theme Streamlit uses for its own controls | change the theme |

## How it works, step by step

The app runs these steps in this order every time a reader picks a book or changes a setting.
Each step's output is the next step's input.

**Step 1. Load the catalog** (`analysis.load_catalog`).
The catalog is a table with one row per book: its Gutenberg ID, title, author, subjects and bookshelves.
The app reads it from `data/` if the class dataset is there, otherwise from Gutenberg's website.
It keeps only English texts (not audio books), turns "Austen, Jane, 1775-1817" into "Jane Austen",
and sorts titles the way a library does, ignoring a leading *The*, *A* or *An*.
*Why:* the reader needs a list to choose from, and the subjects decide the cloud's shape in step 6.

**Step 2. Choose a text** (`app.choose_text`, `analysis.books_under`, `analysis.search`, `readers.read_document`).
Three sources, chosen at the top of the page:
- **Gutenberg library.** With the search box empty, every book under one letter, A–Z, as
  "Title — Author · #ID". Typing finds books by title, author or exact ID.
- **Upload a file.** PDF, Word (.docx), OpenDocument (.odt), EPUB, RTF, HTML or plain text in any common
  encoding. `readers.py` takes the words out as a person would read them: a PDF loses its running headers
  and page numbers, words split by a hyphen at a line end are joined, and an EPUB is read in chapter order.
  A scanned PDF holds pictures of pages, not text: the app says so, and it needs OCR first.
- **Paste text.** Any text, with a title.
*Why:* the same analysis should work on any text, not only Gutenberg's.

**Step 3. Get the book's text** (`analysis.get_text`).
The app looks for the book's file in `data/texts/` first. If it is not there, it tries each address in
`settings.TEXT_URLS` in turn: Gutenberg's own servers, then mirrors (copies of the whole collection on
other servers). A downloaded book is saved into `data/texts/` so it is not fetched twice. The page shows
where the text came from.
*Why:* Gutenberg is sometimes down. Books in `data/texts/` always work, and the mirrors cover the rest.

**Step 4. Clean the text** (`analysis.strip_boilerplate`).
Every Gutenberg file starts with a header and ends with a long licence. The app keeps only what lies
between the `*** START OF …` and `*** END OF …` lines, and removes illustrated editions' picture captions
(`[Illustration: …]`), which are the edition's words, not the author's.
*Why:* otherwise "gutenberg", "license" and "illustration" would rank among the book's top words.

**Step 5. Count the words** (`analysis.tokenize`, `analysis.stopwords`, `analysis.count_words`).
In order: lower-case everything; split the text into words (runs of letters, apostrophes allowed);
turn "elizabeth's" into "elizabeth"; leave out the stop words; drop words shorter than 3 letters.
What is left is counted. The total word count, taken before anything is removed, gives the
"per 10,000 words" rate.
The reader chooses what to leave out in the sidebar:
- **Stop-word list** (`settings.STOPWORD_LISTS`). Stop words are very common words (*the*, *of*, *which*)
  left out before counting so that the subject words stand out. There is no universal list and no agreed
  rule for making one, so the reader chooses, and the About tab shows the list in full:
  *None* (count every word: right for questions of style, since stylometry measures exactly these small
  words); *Minimal* (25 words from Manning, Raghavan and Schütze's *Introduction to Information Retrieval*;
  it removes *he* but not *she*); *Standard* (the wordcloud package's ~190 words, close to NLTK's 179);
  *Fiction*, the default (Standard plus archaic forms such as *thee* and *hath*, dialogue tags such as *said*,
  and titles such as *mr* and *sir*).
- **Keep** brings back words a list removes when they matter, for example *she*, *her* or *not*.
- **Hide character and place names** (`analysis.proper_nouns`). Names often fill a novel's top words.
  A word counts as a name when it is capitalised at least 90% of the times it appears mid-sentence
  (at least 5 times). It is a guess: it can also catch words like *God* or *Sunday*.
- **Also leave out**: any words the reader types.
*Why:* one count feeds the cloud, the chart and the table, so the three always agree.

**Step 6. Pick a genre shape** (`analysis.pick_shape`).
The app reads the book's subjects and takes the first rule in `settings.GENRE_RULES` whose keywords
appear as whole words: a whaling novel gets a ship, a gothic novel a bat. No match gives an open book.
The reader can change the shape in the sidebar.

**Step 7. Describe the text** (`analysis.text_stats`, `analysis.concordance`).
The Word frequency tab reports, over all words: total words (tokens), different words (types), words
used once (hapax legomena), and lexical diversity as a *standardised* type-token ratio, averaged over
1,000-word chunks. The plain ratio falls as a text gets longer, so it cannot compare books of different
lengths. "Look up a word in context" lists every passage where a word appears, because a cloud
shows how often a word appears, not how it is used.

**Step 8. Show the results** (`app.py`, `cloud_widget.py`, `pictures.py`).
Each word gets a colour by how often it appears, strongest for the most frequent (`pictures.word_colours`).
Four tabs:
- **Word cloud** (`cloud_widget.py`): drawn in the browser, most frequent word first and largest, inside
  the genre shape. Hover a word for its count; click it to read passages where it appears. A
  print-quality PNG (`pictures.build_cloud`, the wordcloud package) can be downloaded.
- **Frequency**: a bar chart in the same colours (hover to highlight a word), the table, and a CSV of every count.
- **In context**: every passage where a word appears (a concordance, or keyword in context).
- **About the method**: how the counts are made, the stop-word lists, and Zipf's law.

## Where to change things

| To change… | Edit | Name |
| --- | --- | --- |
| The words in the *Fiction* and *Minimal* lists | `settings.py` | `FICTION_STOPWORDS`, `MINIMAL_STOPWORDS` |
| Words kept even if a list removes them, at the start | `settings.py` | `DEFAULT_KEPT` |
| Colours, fonts, spacing, the phone layout | `style.css` | the comments name each part |
| File types accepted for upload | `readers.py` | `SUPPORTED` and `read_document` |
| Which stop-word list is selected at the start | `settings.py` | `DEFAULT_STOPWORD_LIST` |
| Words in the "Also remove" box at the start | `settings.py` | `DEFAULT_EXCLUDED` |
| How strict the name guess is | `settings.py` | `NAME_MIN_COUNT`, `NAME_CAPITAL_SHARE` |
| Chunk size for lexical diversity | `settings.py` | `STTR_CHUNK` |
| Shortest word that counts | `settings.py` | `MIN_WORD_LENGTH` |
| Which genre gets which shape and colour | `settings.py` | `GENRE_RULES` (first match wins) |
| The colour schemes | `settings.py` | `COLOUR_STYLES`, `LIBRARY_PALETTE` |
| Book selected when the app opens | `settings.py` | `DEFAULT_BOOK_ID`, `DEFAULT_LETTER` |
| Local dataset first, or online first | `settings.py` | `PREFER_LOCAL_DATA` |
| Work only from the dataset, never download | `settings.py` | `ALLOW_DOWNLOAD = False` |
| What counts as a word | `analysis.py` | `WORD_RE` |
| Cloud size, outline, font | `pictures.py` | `build_cloud` |
| A genre's shape | `assets/masks/<shape>.png` | black shape on white, 1024 × 1024 |

After a change, run `python check.py`. Every line should start with `ok`.

## Using the class dataset

Put the dataset in the `data/` folder:

```
data/
  pg_catalog.csv          the catalog (or pg_catalog.csv.gz, metadata.csv, catalog.csv)
  texts/
    1342.txt              one file per book, named by its Gutenberg ID
    84.txt
```

- **Catalog:** any CSV with an ID column (`Text#`, `id`, `book_id`, `gutenberg_id` or `etextno`) and a
  `title` column works. Gutenberg's own `pg_catalog.csv` works as it is. IDs written as `PG1342` are
  read as 1342.
- **Texts:** files named `1342.txt`, `pg1342.txt`, `1342-0.txt`, `PG1342_text.txt` or `PG1342_raw.txt`
  are found. Books not in `texts/` are downloaded from Gutenberg as usual.
- If a catalog file cannot be read, the sidebar says why and the app uses Gutenberg's online catalog.

## Keep books working when Gutenberg is down

Run this once on your computer, while Gutenberg (or a mirror) is up:

```
python download_books.py
```

It saves Gutenberg's catalog as `data/pg_catalog.csv.gz` and the featured books (`settings.FEATURED_BOOKS`)
into `data/texts/`. Upload the `data` folder with the rest of the app: those books, and the A–Z list,
then work even when every Gutenberg server is down. To add more books, list their IDs:
`python download_books.py 98 145 2600`.

## Run it on your computer

```
pip install -r requirements.txt
streamlit run app.py
```

## Put it online (GitHub + Streamlit Community Cloud)

1. **Unzip** the project. On a Mac, press Cmd + Shift + . in Finder to show the hidden `.streamlit`
   folder; on Windows, turn on View → Show → Hidden items.
2. **Create a repository** on github.com: the **+** menu → **New repository** → a name such as
   `novel-cloud` → **Public** → leave "Add a README" unticked → **Create repository**.
3. **Upload the files**: on the new repository's page, click **uploading an existing file**, then drag
   in everything *inside* the project folder (the `.py` files, `README.md`, `requirements.txt`, and the
   `assets`, `data` and `.streamlit` folders). Click **Commit changes**.
4. **Add the dataset**: put it in `data/` as described above, before uploading or later with
   **Add file → Upload files** inside the `data` folder. The website accepts files up to 25 MB and
   100 files per upload; for a larger dataset, use GitHub Desktop (desktop.github.com), which has no
   per-upload file limit (100 MB per file).
5. **Deploy**: go to share.streamlit.io, sign in with GitHub, click **Create app** → **Deploy a public app
   from GitHub**. Choose your repository, branch `main`, main file `app.py`, pick a web address, and
   click **Deploy**. The first start takes a few minutes while it installs the packages.
6. **Update later**: edit a file on GitHub (the pencil icon) and commit. The app restarts with the
   change within a minute.

Texts from Project Gutenberg (gutenberg.org). The fonts in `assets/fonts` are under the SIL Open Font
License (`OFL.txt`).
