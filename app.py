"""
APP: the Streamlit page. Run it with:  streamlit run app.py

This file only arranges the page. The work happens elsewhere:
    analysis.py      the catalog, getting and cleaning a text, stop words, counting, statistics
    readers.py       text out of uploaded files (PDF, Word, EPUB, plain text, ...)
    pictures.py      colours, the downloadable PNG cloud, covers
    cloud_widget.py  the interactive word cloud
    settings.py      the values you may want to change
    style.css        the look
README.md explains the whole flow, step by step.

Streamlit reruns this whole file top to bottom every time the reader changes a control.
st.cache_data remembers slow results (the catalog, a book, its counts) so a rerun is quick.
"""
import base64
import html
from collections import Counter

import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

import analysis
import cloud_widget
import pictures
import readers
import settings as S

# ---------------------------------------------------------------------------
# Cached versions of the slow steps (errors are not cached, so a failed download is retried)
# ---------------------------------------------------------------------------

@st.cache_data(ttl=7 * 24 * 3600, show_spinner="Loading the Gutenberg catalog…")
def cached_catalog():
    return analysis.load_catalog()


@st.cache_data(show_spinner=False)
def cached_book(book_id):
    raw, source = analysis.get_text(book_id)
    return analysis.strip_boilerplate(raw), source


@st.cache_data(show_spinner=False)
def cached_upload(name, data):
    return readers.read_document(name, data)


@st.cache_data(show_spinner=False)
def cached_counts(text, stop):
    return analysis.count_words(text, stop)


@st.cache_data(show_spinner=False)
def cached_names(text):
    return frozenset(analysis.proper_nouns(text))


@st.cache_data(show_spinner=False)
def cached_stats(text):
    return analysis.text_stats(text)


@st.cache_data(show_spinner=False)
def cached_contexts(text, words):
    return analysis.contexts_for(text, words)


@st.cache_data(show_spinner=False)
def cached_all_frequencies(text):
    """Counts of every word, stop words included, most frequent first (for the Zipf chart)."""
    return [c for _, c in Counter(analysis.tokenize(text)).most_common()]


@st.cache_data(show_spinner=False)
def cached_png(freqs, shape, accent, max_words, colours, horizontal):
    return pictures.build_cloud(freqs, shape, accent, max_words, colours, horizontal)


@st.cache_data(show_spinner=False)
def cached_cover(book_id, title, author):
    if book_id is None:
        return pictures.title_plate(title, author), False
    return pictures.cover_image(book_id, title, author)


@st.cache_data
def page_css():
    def data_url(path):
        return f"data:image/webp;base64,{base64.b64encode(path.read_bytes()).decode()}"
    css = (S.ROOT / "style.css").read_text(encoding="utf-8")
    return (css.replace("%%PAPER%%", data_url(S.ASSETS / "paper.webp"))
               .replace("%%BANNER%%", data_url(S.ASSETS / "banner.webp")))


# ---------------------------------------------------------------------------
# Page parts, top to bottom
# ---------------------------------------------------------------------------

def hero():
    st.markdown(f"<style>{page_css()}</style>", unsafe_allow_html=True)
    st.markdown("""
<section class="hero enter">
  <div>
    <p class="eyebrow">Word frequency &middot; text analysis</p>
    <h1>Word clouds for any book</h1>
    <p class="sub">Choose one of 60,000 Project Gutenberg titles or upload your own PDF, Word file, EPUB or plain text.
    See which words carry it, how often, and where they appear.</p>
  </div>
  <div class="art" role="img" aria-label="Engraving of open books on a library desk, their pages turning into birds"></div>
</section>""", unsafe_allow_html=True)


def step(number, title):
    st.markdown(f'<div class="step"><span class="n">{number}</span><h2>{html.escape(title)}</h2></div>',
                unsafe_allow_html=True)


def choose_text():
    """Step 1, on the main page: a Gutenberg book, an uploaded file or pasted text.
    Returns a dict (id, title, author, subjects, shelves, text, source, notes) or None."""
    step("1", "Choose a text")
    mode = st.radio("Source", ["Gutenberg library", "Upload a file", "Paste text"], horizontal=True,
                    label_visibility="collapsed")

    if mode == "Gutenberg library":
        catalog, source, problems = cached_catalog()
        for problem in problems:
            st.caption(f"Catalog source skipped — {problem}")
        if catalog is None:
            st.warning("The Gutenberg catalog could not be loaded, so only a few classics are listed.")
            catalog = analysis.featured_catalog()
        c1, c2 = st.columns([3, 2])
        query = c1.text_input("Search by title, author or Gutenberg ID",
                              placeholder="e.g. Middlemarch, Dickens or 1342").strip()
        if query:
            books = analysis.search(catalog, query)
            label = f"{len(books):,} matching books, A–Z"
        else:
            letter = c2.selectbox("Or browse titles A–Z", analysis.LETTERS,
                                  index=analysis.LETTERS.index(S.DEFAULT_LETTER),
                                  format_func=lambda c: "Other (0–9, symbols)" if c == "#" else c)
            books = analysis.books_under(catalog, letter)
            label = f"{len(books):,} books under {letter}, A–Z"
        if books.empty:
            st.info(f'No English texts match "{query}". Try part of the title or the author\'s surname.')
            return None
        ids = list(books.index)
        book_id = st.selectbox(label, ids, index=ids.index(S.DEFAULT_BOOK_ID) if S.DEFAULT_BOOK_ID in ids else 0,
                               format_func=lambda i: f"{books.at[i, 'Title'][:90]} — {books.at[i, 'Author']} · #{i}")
        st.caption(f"Catalog: {source} · {len(catalog):,} English books")
        row = catalog.loc[book_id]
        try:
            with st.spinner("Fetching the book from Project Gutenberg…"):
                text, where = cached_book(book_id)
        except analysis.NoTextFile:
            st.warning(f"Book {book_id} has no plain-text file on Project Gutenberg; some books are only audio "
                       "or page images. Try another edition of the same title.")
            return None
        except analysis.GutenbergUnreachable:
            st.image(str(S.ASSETS / "closed.webp"), width=260)
            st.error("This book is not saved in the app and Project Gutenberg is not responding. "
                     "Try again in a few minutes, or upload the book as a file.")
            st.button("Try again")          # clicking reruns the page; the failed download was not cached
            return None
        return {"id": int(book_id), "title": row["Title"], "author": row["Author"], "subjects": row["Subjects"],
                "shelves": row["Bookshelves"], "text": text, "source": f"text from {where}", "notes": []}

    if mode == "Upload a file":
        file = st.file_uploader("Upload a document", type=readers.SUPPORTED,
                                help="PDF, Word (.docx), OpenDocument (.odt), EPUB, RTF, HTML or plain text. "
                                     "Scanned PDFs need OCR first: they contain pictures of pages, not text.")
        if file is None:
            return None
        with st.spinner(f"Reading {file.name}…"):
            try:
                doc = cached_upload(file.name, file.getvalue())
            except Exception as e:                       # a damaged or unusual file
                st.error(f"{file.name} could not be read ({type(e).__name__}). "
                         "Try saving it as PDF or plain text and upload it again.")
                return None
        return {"id": None, "title": doc["title"], "author": doc["author"], "subjects": "", "shelves": "",
                "text": analysis.strip_boilerplate(doc["text"]), "source": f"uploaded {doc['kind']} file",
                "notes": doc["notes"]}

    title = st.text_input("Title", placeholder="What is this text called?")
    pasted = st.text_area("Paste the text", height=200, placeholder="Paste a chapter, an essay, a whole book…")
    if not pasted.strip():
        return None
    return {"id": None, "title": title.strip() or "Pasted text", "author": "", "subjects": "", "shelves": "",
            "text": analysis.strip_boilerplate(pasted), "source": "pasted text", "notes": []}


def word_settings():
    """Sidebar: which words to leave out. Returns (list key, hide names?, words to add, words to keep)."""
    st.sidebar.subheader("Words to leave out")
    list_key = st.sidebar.selectbox(
        "Stop-word list", list(S.STOPWORD_LISTS), index=list(S.STOPWORD_LISTS).index(S.DEFAULT_STOPWORD_LIST),
        format_func=S.STOPWORD_LISTS.get,
        help="Stop words are very common words (the, of, which) left out before counting. There is no "
             "universal list: each is a choice, so pick the one that fits your question. Use None for "
             "questions of style, where these small words are the evidence. The About tab explains each list.")
    hide_names = st.sidebar.toggle(
        "Hide character and place names", value=False,
        help="Names often fill a novel's top words. This removes words that are almost always capitalised "
             "mid-sentence. It is a guess: it can also catch words like 'God' or 'Sunday'.")
    extra = st.sidebar.text_input("Also leave out", S.DEFAULT_EXCLUDED, placeholder="e.g. elizabeth, darcy")
    keep = st.sidebar.text_input("Keep, even if the list removes them", S.DEFAULT_KEPT,
                                 placeholder="e.g. she, her, not",
                                 help="Pronouns and negations are on most lists, yet they matter for questions "
                                      "about gender or tone.")
    split = lambda s: tuple(w.strip() for w in s.split(",") if w.strip())
    return list_key, hide_names, split(extra), split(keep)


def cloud_settings(doc):
    """Sidebar: the cloud's look. Returns (max_words, colour scheme, horizontal share, shape, accent)."""
    st.sidebar.divider()
    st.sidebar.subheader("The cloud")
    low, high, start = S.MAX_WORDS
    max_words = st.sidebar.slider("Words in the cloud", low, high, start, step=25)
    colour_style = st.sidebar.selectbox("Colour scheme", S.COLOUR_STYLES,
                                        help="Stronger colours mark more frequent words. The bar chart uses the same colours.")
    angle = st.sidebar.selectbox("Word angles", list(S.ANGLES),
                                 help="How many words run vertically. Words are drawn flat or vertical only.")
    auto, _ = analysis.pick_shape(doc["subjects"], doc["shelves"])
    shapes = {shape: colour for _, shape, colour in S.GENRE_RULES} | {S.DEFAULT_SHAPE[0]: S.DEFAULT_SHAPE[1]}
    shape = st.sidebar.selectbox(
        "Shape", list(shapes), index=list(shapes).index(auto),
        format_func=lambda s: s.replace("_", " ").capitalize() + (" (from the book's subjects)" if s == auto and doc["subjects"] else ""))
    return max_words, colour_style, S.ANGLES[angle], shape, shapes[shape]


def text_header(doc, stats):
    left, right = st.columns([1, 4], gap="large")
    with left:
        cover, is_gutenberg_cover = cached_cover(doc["id"], doc["title"], doc["author"])
        st.image(cover, width="stretch")
    with right:
        chips = [f'<span class="chip">{html.escape(doc["source"])}</span>']
        if doc["id"] is not None:
            chips.append(f'<span class="chip">Gutenberg #{doc["id"]} &middot; '
                         f'<a href="https://www.gutenberg.org/ebooks/{doc["id"]}" target="_blank">open ↗</a></span>')
        by = f'<p class="by">{html.escape(doc["author"])}</p>' if doc["author"] else ""
        st.markdown(f'<div class="doc-head enter"><h2>{html.escape(doc["title"])}</h2>{by}'
                    f'<div class="chips">{"".join(chips)}</div></div>', unsafe_allow_html=True)
        cards = [(f'{stats["tokens"]:,}', "words in total"),
                 (f'{stats["types"]:,}', "different words"),
                 (f'{stats["sttr"]:.2f}', f"lexical diversity (per {S.STTR_CHUNK:,} words)"),
                 (f'{stats["hapax"]:,}', "words used only once")]
        st.markdown('<div class="stats">' + "".join(f'<div class="stat"><b>{v}</b><span>{k}</span></div>' for v, k in cards)
                    + "</div>", unsafe_allow_html=True)
        for note in doc["notes"]:
            st.markdown(f'<p class="note">{html.escape(note)}</p>', unsafe_allow_html=True)
        if doc["subjects"]:
            st.caption("Subjects: " + doc["subjects"].replace(";", " ·"))


def cloud_tab(doc, counts, total, top, colours, shape, accent, horizontal, max_words):
    contexts = cached_contexts(doc["text"], tuple(w for w, _ in top))
    words = [(w, c, c / total * 10_000, colours[w], contexts.get(w, [])) for w, c in top]
    components.html(cloud_widget.cloud_html(words, shape, accent, horizontal), height=700, scrolling=True)
    st.caption("Word size shows how often a word appears. Hover for the count; click a word to read its passages.")
    if st.button("Make a print-quality PNG"):
        with st.spinner("Drawing the PNG…"):
            png = cached_png(tuple(top), shape, accent, max_words, colours, horizontal)
        st.download_button("Download the PNG", png, file_name=f"word_cloud_{doc['id'] or 'text'}.png", mime="image/png")


def frequency_tab(counts, total, colours, file_stem):
    low, high, start = S.CHART_WORDS
    n = st.slider("Words to show", low, high, start)
    kept = sum(counts.values())
    st.caption(f"After leaving out stop words, {kept:,} words ({kept / total:.0%} of the text) are counted, "
               f"across {len(counts):,} different words.")
    df = pd.DataFrame(counts.most_common(n), columns=["Word", "Count"])
    df["per10k"] = (df["Count"] / total * 10_000).round(1)
    df["colour"] = df["Word"].map(colours).fillna(S.INK)

    hover = alt.selection_point(on="mouseover", fields=["Word"], empty=True, clear="mouseout")
    base = alt.Chart(df).encode(
        x=alt.X("Count:Q", title="Occurrences"),
        y=alt.Y("Word:N", sort="-x", title=None),
        tooltip=[alt.Tooltip("Word:N"), alt.Tooltip("Count:Q", format=","),
                 alt.Tooltip("per10k:Q", title="Per 10,000 words")])
    bars = base.mark_bar(cornerRadiusEnd=4).encode(
        color=alt.Color("colour:N", scale=None, legend=None),
        opacity=alt.condition(hover, alt.value(1), alt.value(0.35))).add_params(hover)
    labels = base.mark_text(align="left", dx=5, font="Inter", fontSize=12, color=S.INK).encode(text=alt.Text("Count:Q", format=","))
    st.altair_chart(styled((bars + labels).properties(height=26 * len(df) + 30)), width="stretch")

    table = df.drop(columns="colour").rename(columns={"per10k": "Per 10,000 words"})
    table.insert(0, "Rank", range(1, len(table) + 1))
    st.dataframe(table, hide_index=True, width="stretch")
    every_word = pd.DataFrame(counts.most_common(), columns=["Word", "Count"])
    every_word.insert(0, "Rank", range(1, len(every_word) + 1))
    every_word["Per 10,000 words"] = (every_word["Count"] / total * 10_000).round(2)
    st.download_button("Download every count (CSV)", every_word.to_csv(index=False),
                       file_name=f"word_counts_{file_stem}.csv", mime="text/csv")


def context_tab(text, counts, total):
    suggestions = [w for w, _ in counts.most_common(12)]
    picked = st.pills("Frequent words", suggestions, selection_mode="single")
    typed = st.text_input("Or type any word", placeholder="e.g. pride").strip()
    word = typed or picked
    if not word:
        st.caption("Pick or type a word to see every passage it appears in.")
        return
    lines, found = analysis.concordance(text, word, limit=60)
    key = analysis.tokenize(word)[0] if analysis.tokenize(word) else word.lower()
    ranks = {w: i for i, (w, _) in enumerate(counts.most_common(), start=1)}
    where = (f"rank {ranks[key]:,} of the counted words" if key in ranks
             else "left out of the counts (a stop word, a hidden name or one of your own exclusions)" if found
             else "not in this text")
    st.markdown(f"**{html.escape(word)}** appears **{found:,}** times ({found / total * 10_000:.1f} per 10,000 words); {where}."
                + (f" Showing the first {len(lines)}." if found > len(lines) else ""))
    rows = "".join(f"<tr style='animation-delay:{min(i, 20) * 25}ms'><td class='l'><span>{html.escape(a)}</span></td>"
                   f"<td class='w'>{html.escape(b)}</td><td class='r'>{html.escape(c)}</td></tr>"
                   for i, (a, b, c) in enumerate(lines))
    if rows:
        st.markdown(f"<table class='kwic'>{rows}</table>", unsafe_allow_html=True)


def about_tab(text, list_key, stop, names):
    st.markdown(f"""
#### How the counts are made
1. **Clean.** Gutenberg's header and licence are cut off; an uploaded PDF loses its running headers and page numbers.
2. **Split into words.** A word is a run of letters, apostrophes allowed (*don't*). Everything is lower-cased and a
   possessive *'s* is dropped, so *Elizabeth's* counts as *elizabeth*. Word forms stay separate: *walk*, *walked* and *walking* are three words.
3. **Leave out stop words** (below), plus your own words and, if hidden, names. Words under {S.MIN_WORD_LENGTH} letters are dropped.
4. **Count once.** One count feeds the cloud, the chart and the table, so they always agree.
5. **Compare fairly.** *Per 10,000 words* divides by the whole text's length. Lexical diversity averages equal
   {S.STTR_CHUNK:,}-word chunks, because the plain ratio of different words to all words falls as a text gets longer.

#### Stop words: what they are, and why the choice is yours
Stop words are very common words, such as *the*, *of* and *which*, that are left out before counting so that
the words about the text's subject stand out. The idea comes from information retrieval in the 1950s, where
these words were judged too common to help find a document. There is no universal list and no agreed rule
for making one: every list is a choice made for a purpose, and lists disagree in surprising ways.

| List | Words | Use it when |
| --- | --- | --- |
| None | 0 | You study **style**: small function words are what stylometry measures, so removing them removes the evidence. |
| Minimal | 25 | You want almost every word. From Manning, Raghavan and Schütze, *Introduction to Information Retrieval* (2008). It removes *he* but not *she*, a bias from the news corpus it was built on. |
| Standard | about 190 | You want the subject words of a modern text. The wordcloud package's list, close to NLTK's. |
| Fiction | about 270 | You read older novels: Standard plus archaic forms (*thee*, *hath*), dialogue tags (*said*), titles (*mr*, *sir*). |

Use **Keep** to bring back words a list removes when they matter to your question (*she*, *her*, *not*),
and say which list you used when you report results.
""")
    with st.expander(f"The {len(stop):,} words being left out now ({S.STOPWORD_LISTS[list_key]})"):
        if names:
            st.caption(f"Including {len(names):,} names found in this text.")
        st.write(", ".join(sorted(stop)) or "None: every word is counted.")
    all_freq = cached_all_frequencies(text)
    zipf = pd.DataFrame({"Rank": range(1, len(all_freq) + 1), "Count": all_freq}).head(2000)
    line = alt.Chart(zipf).mark_line(color=S.OXBLOOD).encode(
        x=alt.X("Rank:Q", scale=alt.Scale(type="log"), title="Rank of word (log scale)"),
        y=alt.Y("Count:Q", scale=alt.Scale(type="log"), title="Occurrences (log scale)"), tooltip=["Rank:Q", "Count:Q"])
    st.markdown("#### Zipf's law\nIn almost every text a word's count falls roughly in proportion to its rank: the 2nd word "
                "appears about half as often as the 1st, the 10th about a tenth as often. On log scales that is a near-straight "
                "line. All words are included here, stop words too.")
    st.altair_chart(styled(line.properties(height=260)), width="stretch")


def styled(chart):
    """The house style for every chart: transparent background, ink text, no grid or frame."""
    return (chart.configure(background="transparent")
            .configure_axis(labelFont="Inter", titleFont="Inter", labelColor=S.INK, titleColor=S.INK,
                            labelFontSize=13, grid=False, domainColor="#C9B79C", tickColor="#C9B79C")
            .configure_view(stroke=None))


# ---------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------

def main():
    st.set_page_config(page_title="Word clouds for any book", page_icon=Image.open(S.ASSETS / "favicon.png"),
                       layout="wide")
    hero()
    st.sidebar.image(str(S.ASSETS / "logo.png"), width=72)
    list_key, hide_names, extra, keep = word_settings()

    doc = choose_text()
    st.caption("Stop words, names and the cloud's look are in the side panel (» at the top left on a phone).")
    if doc is None:
        st.stop()

    text = doc["text"]
    names = cached_names(text) if hide_names else frozenset()
    stop = analysis.stopwords(list_key, extra, names, keep)
    counts, total = cached_counts(text, stop)
    if total < S.MIN_BOOK_WORDS or not counts:
        st.warning(f"This text has only {total:,} words, which is too short to analyse. Try a longer text.")
        st.stop()
    max_words, colour_style, horizontal, shape, accent = cloud_settings(doc)

    step("2", "Read the results")
    text_header(doc, cached_stats(text))
    top = counts.most_common(max_words)
    colours = pictures.word_colours(top, colour_style, accent)     # one colour scale for the cloud and the chart
    file_stem = doc["id"] or "text"
    tabs = st.tabs(["Word cloud", "Frequency", "In context", "About the method"])
    with tabs[0]:
        cloud_tab(doc, counts, total, top, colours, shape, accent, horizontal, max_words)
    with tabs[1]:
        frequency_tab(counts, total, colours, file_stem)
    with tabs[2]:
        context_tab(text, counts, total)
    with tabs[3]:
        about_tab(text, list_key, stop, names)

    st.divider()
    st.caption("Texts from Project Gutenberg (gutenberg.org) or uploaded by you; uploads are read in memory and not stored. "
               "Counts use the plain text, with Gutenberg's header and licence removed.")


if __name__ == "__main__":
    main()
