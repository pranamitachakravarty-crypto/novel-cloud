"""
DOWNLOAD BOOKS: save Gutenberg's catalog and some books into data/, so the app has them even when
Gutenberg is down. Run on your own computer, then upload the data folder with the app.

    python download_books.py              the catalog + the featured books in settings.py
    python download_books.py 98 145 2600  the catalog + these book IDs
"""
import sys

import requests

import analysis
import settings as S

S.DATA_DIR.mkdir(exist_ok=True)
S.TEXTS_DIR.mkdir(exist_ok=True)

catalog_file = S.DATA_DIR / "pg_catalog.csv.gz"
try:
    r = requests.get(S.CATALOG_URL, timeout=60)
    r.raise_for_status()
    catalog_file.write_bytes(r.content)
    print(f"catalog   saved to {catalog_file} ({len(r.content) / 1e6:.1f} MB)")
except requests.RequestException as e:
    print(f"catalog   could not be downloaded ({e}); try again later")

ids = [int(a) for a in sys.argv[1:]] or list(S.FEATURED_BOOKS)
for book_id in ids:
    if analysis.local_text(book_id) is not None:
        print(f"book {book_id:>6}  already in {S.TEXTS_DIR}")
        continue
    try:
        text = analysis.download_text(book_id)      # also saves it into data/texts/
        print(f"book {book_id:>6}  " + ("saved" if text else "no server answered; try again later"))
    except analysis.NoTextFile:
        print(f"book {book_id:>6}  has no plain-text file on Gutenberg")
