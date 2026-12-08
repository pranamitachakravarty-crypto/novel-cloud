"""
APP: the Streamlit page. Run it with:  streamlit run app.py

This file only arranges the page: the sidebar controls, the book header, the two tabs.
The work happens in analysis.py (catalog, text, counting) and pictures.py (cloud, colours, covers);
the values you may want to change are in settings.py. README.md explains the whole flow.

Streamlit reruns this whole file top to bottom every time the reader changes a control.
st.cache_data remembers results (the catalog, a downloaded book, a drawn cloud) so a rerun only
redoes the steps whose inputs changed.
"""
import base64

import altair as alt
import pandas as pd
import streamlit as st
from PIL import Image

import analysis
import pictures
import settings as S

# ---------------------------------------------------------------------------
# Cached versions of the slow steps
# ---------------------------------------------------------------------------
# Errors are not cached, so if a download fails, the next rerun tries again.

@st.cache_data(ttl=7 * 24 * 3600, show_spinner="Loading the Gutenberg catalog…")
def cached_catalog():
    return analysis.load_catalog()


@st.cache_data(show_spinner=False)
def cached_text(book_id):
    raw, source = analysis.get_text(book_id)
    return analysis.strip_boilerplate(raw), source


@st.cache_data(show_spinner=False)
def cached_counts(text, extra_words):
    return analysis.count_words(text, extra_words)


@st.cache_data(show_spinner=False)
def cached_cloud(freqs, shape, accent, max_words, colours, horizontal):
    return pictures.build_cloud(freqs, shape, accent, max_words, colours, horizontal)


@st.cache_data(show_spinner=False)
def cached_cover(book_id, title, author):
    return pictures.cover_image(book_id, title, author)


@st.cache_data
def image_as_data_url(path):
    """Embed an image in the page's CSS (used for the banner and paper background)."""
    return f"data:image/webp;base64,{base64.b64encode(path.read_bytes()).decode()}"


# ---------------------------------------------------------------------------
# Page parts
# ---------------------------------------------------------------------------

def page_style_and_banner():
    """Fonts, paper background, and the banner with the app title set over its empty top-left."""
    st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@500;700&family=Inter:wght@400;500;600&display=swap');
html, body, [class*="st-"], p, li, label, input, textarea, button {{ font-family: 'Inter', sans-serif; }}
h1, h2, h3, h4 {{ font-family: 'Playfair Display', Georgia, serif !important; color: {S.INK}; }}
[data-testid="stAppViewContainer"] {{ background-image: url('{image_as_data_url(S.ASSETS / "paper.webp")}'); background-size: 1024px; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stMetricValue"], [data-testid="stDataFrame"] {{ font-variant-numeric: tabular-nums; }}
.hero {{ position: relative; height: clamp(190px, 24vw, 330px); margin: -1rem 0 1rem; }}
.hero .art {{ position: absolute; inset: 0; background: url('{image_as_data_url(S.ASSETS / "banner.webp")}') right bottom / auto 100% no-repeat; }}
.hero h1 {{ position: absolute; left: 0; top: 18%; margin: 0; font-size: clamp(1.7rem, 3.4vw, 2.9rem); line-height: 1.1; max-width: 55%; z-index: 1; }}
@media (max-width: 600px) {{
  .hero {{ height: auto; }}
  .hero h1 {{ position: static; max-width: none; margin-bottom: .3rem; }}
  .hero .art {{ position: static; height: 46vw; background-position: center bottom; background-size: cover; }}
}}
</style>
<div class="hero">
  <h1>Project Gutenberg<br>Word Clouds</h1>
  <div class="art" role="img" aria-label="Engraving of open books on a library desk, their pages turning into birds"></div>
</div>
""", unsafe_allow_html=True)


def choose_book(catalog):
    """Sidebar: browse every book A-Z with its ID, or search by title, author or ID.
    Returns the chosen book's catalog row (with .name = its ID), or None."""
    st.sidebar.subheader("Choose a book")
    query = st.sidebar.text_input("Search title, author or Gutenberg ID",
                                  placeholder="e.g. Middlemarch, Dickens, or 1342").strip()
    if query:
        books = analysis.search(catalog, query)
        label = f"{len(books):,} matching books, A–Z"
    else:
        letter = st.sidebar.selectbox(
            "Browse titles starting with", analysis.LETTERS, index=analysis.LETTERS.index(S.DEFAULT_LETTER),
            format_func=lambda c: "Other (0–9, symbols)" if c == "#" else c)
        books = analysis.books_under(catalog, letter)
        label = f"{len(books):,} books under {letter}, A–Z"
    if books.empty:
        st.sidebar.info(f'No books match "{query}".')
        return None

    ids = list(books.index)
    book_id = st.sidebar.selectbox(
        label, ids, index=ids.index(S.DEFAULT_BOOK_ID) if S.DEFAULT_BOOK_ID in ids else 0,
        format_func=lambda i: f"{books.at[i, 'Title'][:80]} — {books.at[i, 'Author']} · #{i}")
    return catalog.loc[book_id]


def cloud_settings():
    """Sidebar controls for the cloud. Returns (max_words, excluded words, colour scheme, horizontal share)."""
    st.sidebar.divider()
    st.sidebar.subheader("Word cloud settings")
    low, high, start = S.MAX_WORDS
    max_words = st.sidebar.slider("Maximum words", low, high, start, step=25)
    excluded = st.sidebar.text_input("Words to exclude (comma-separated)", S.DEFAULT_EXCLUDED)
    colour_style = st.sidebar.selectbox(
        "Colour scheme", S.COLOUR_STYLES,
        help="Stronger colours mark more frequent words. The bar chart uses the same colours.")
    angle = st.sidebar.selectbox(
        "Word angles", list(S.ANGLES),
        help="How many words run vertically. The word cloud library draws only horizontal and vertical words.")
    excluded_words = tuple(w.strip() for w in excluded.split(",") if w.strip())
    return max_words, excluded_words, colour_style, S.ANGLES[angle]


def choose_shape(book):
    """Sidebar: the cloud shape, preselected from the book's subjects (analysis step 6)."""
    auto, _ = analysis.pick_shape(book["Subjects"], book["Bookshelves"])
    shapes = {shape: colour for _, shape, colour in S.GENRE_RULES} | {S.DEFAULT_SHAPE[0]: S.DEFAULT_SHAPE[1]}
    shape = st.sidebar.selectbox(
        "Cloud shape", list(shapes), index=list(shapes).index(auto),
        format_func=lambda s: s.replace("_", " ").capitalize() + (" (chosen from subjects)" if s == auto else ""))
    return shape, shapes[shape]


def book_header(book, total, source):
    left, right = st.columns([1, 3], gap="large")
    with left:
        cover, is_gutenberg_cover = cached_cover(book.name, book["Title"], book["Author"])
        st.image(cover, width="stretch",
                 caption="Cover from Project Gutenberg" if is_gutenberg_cover else f"Title plate for {book['Title']}")
    with right:
        st.header(book["Title"])
        if book["Author"]:
            st.markdown(f"*{book['Author']}*")
        st.markdown(f"**{total:,}** words &nbsp;·&nbsp; Gutenberg ID {book.name} &nbsp;·&nbsp; "
                    f"text from {source} &nbsp;·&nbsp; "
                    f"[Open on gutenberg.org](https://www.gutenberg.org/ebooks/{book.name})")
        if book["Subjects"]:
            st.caption("Subjects: " + book["Subjects"].replace(";", " ·"))


def frequency_tab(counts, total, colours, book_id):
    low, high, start = S.CHART_WORDS
    n = st.slider("Words to show", low, high, start)
    c1, c2 = st.columns(2)
    c1.metric("Total words", f"{total:,}")
    c2.metric("Unique words (after removals)", f"{len(counts):,}")

    df = pd.DataFrame(counts.most_common(n), columns=["Word", "Count"])
    df["per10k"] = (df["Count"] / total * 10_000).round(1)    # how often per 10,000 words of the book
    df["colour"] = df["Word"].map(colours)                     # same colour as in the cloud

    base = alt.Chart(df).encode(
        x=alt.X("Count:Q", title="Occurrences"),
        y=alt.Y("Word:N", sort="-x", title=None),
        tooltip=[alt.Tooltip("Word:N"), alt.Tooltip("Count:Q", format=","),
                 alt.Tooltip("per10k:Q", title="Per 10,000 words")],
    )
    bars = base.mark_bar(cornerRadiusEnd=3).encode(color=alt.Color("colour:N", scale=None, legend=None))
    labels = base.mark_text(align="left", dx=4, font="Inter", fontSize=12, color=S.INK).encode(
        text=alt.Text("Count:Q", format=","))
    chart = ((bars + labels).properties(height=24 * len(df) + 30)
             .configure(background="transparent")
             .configure_axis(labelFont="Inter", titleFont="Inter", labelColor=S.INK, titleColor=S.INK,
                             labelFontSize=13, grid=False)
             .configure_view(stroke=None))
    st.altair_chart(chart, width="stretch")

    table = df.drop(columns="colour").rename(columns={"per10k": "Per 10,000 words"})
    table.insert(0, "Rank", range(1, len(table) + 1))
    st.dataframe(table, hide_index=True, width="stretch")

    every_word = pd.DataFrame(counts.most_common(), columns=["Word", "Count"])
    every_word.insert(0, "Rank", range(1, len(every_word) + 1))
    every_word["Per 10,000 words"] = (every_word["Count"] / total * 10_000).round(2)
    st.download_button("Download CSV (all words)", every_word.to_csv(index=False),
                       file_name=f"word_counts_{book_id}.csv", mime="text/csv")


# ---------------------------------------------------------------------------
# The page, top to bottom
# ---------------------------------------------------------------------------

def main():
    st.set_page_config(page_title="Gutenberg Word Clouds", page_icon=Image.open(S.ASSETS / "favicon.png"),
                       layout="wide")
    page_style_and_banner()
    st.sidebar.image(str(S.ASSETS / "logo.png"), width=96)

    # Step 1: the catalog
    catalog, source, problems = cached_catalog()
    for problem in problems:
        st.sidebar.warning(f"Catalog source skipped — {problem}")
    if catalog is None:
        st.sidebar.warning("No catalog could be loaded, so only a few classics are listed.")
        catalog = analysis.featured_catalog()
    else:
        st.sidebar.caption(f"Catalog: {source} · {len(catalog):,} English books")

    # Step 2: the reader picks a book and the settings
    book = choose_book(catalog)
    max_words, excluded_words, colour_style, horizontal = cloud_settings()
    if book is None:
        st.info("Choose a book in the sidebar: browse A–Z, or search by title, author or Gutenberg ID.")
        st.stop()
    shape, accent = choose_shape(book)

    # Steps 3 and 4: get and clean the text
    try:
        with st.spinner("Fetching the book…"):
            text, source = cached_text(book.name)
    except analysis.NoTextFile:
        st.warning(f"Book {book.name} has no plain-text file on Project Gutenberg; some books are only "
                   "audio or page images. Try searching for another edition of the same title.")
        st.stop()
    except analysis.GutenbergUnreachable:
        st.image(str(S.ASSETS / "closed.webp"), width=300,
                 caption="An owl asleep on a pile of books: the library is closed for now.")
        st.error("This book is not in the local dataset and Project Gutenberg is not responding. "
                 "Please try again in a few minutes.")
        st.button("Retry")    # clicking reruns the page, and the failed download was not cached
        st.stop()

    # Step 5: count
    counts, total = cached_counts(text, excluded_words)
    if total < S.MIN_BOOK_WORDS or not counts:
        st.warning(f"This text has only {total:,} words after removing the Gutenberg header, "
                   "which is too short to analyse. Try another book.")
        st.stop()

    # Show the results
    book_header(book, total, source)
    top = counts.most_common(max_words)
    colours = pictures.word_colours(top, colour_style, accent)     # one colour scale for cloud and chart
    tab_cloud, tab_freq = st.tabs(["Word cloud", "Word frequency"])
    with tab_cloud:
        with st.spinner("Drawing the word cloud…"):
            png = cached_cloud(tuple(top), shape, accent, max_words, colours, horizontal)
        st.image(png, width="stretch",
                 caption="Word size shows how often a word appears. Common words and the words you excluded are removed.")
        st.download_button("Download PNG", png, file_name=f"cloud_{book.name}.png", mime="image/png")
    with tab_freq:
        frequency_tab(counts, total, colours, book.name)

    st.divider()
    st.caption("Texts from Project Gutenberg (gutenberg.org). Word counts use the plain-text edition, "
               "with the Gutenberg header and licence removed.")


if __name__ == "__main__":
    main()
