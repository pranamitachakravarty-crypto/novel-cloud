"""
READERS: get plain text out of any document a reader uploads, so the same analysis runs on it.

    read_document(file_name, file_bytes) -> {"text", "title", "author", "kind", "notes"}

Supported: plain text (.txt .md .csv .tsv), web pages and XML (.html .htm .xhtml .xml), PDF,
Word (.docx), OpenDocument (.odt), EPUB e-books and RTF. Anything else is tried as plain text.

Each reader returns the words as a person would read them, without markup. "notes" lists anything
the reader should know, such as a scanned PDF with no text layer.
"""
import io
import re
import zipfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

PLACEHOLDER_AUTHORS = {"python-docx", "microsoft office user", "user", "admin", "administrator", "author",
                       "unknown", "owner", "windows user", "calibre", "pandoc"}
SUPPORTED = ["txt", "md", "csv", "tsv", "html", "htm", "xhtml", "xml", "pdf", "docx", "odt", "epub", "rtf"]


def read_document(file_name, data):
    """Return {"text", "title", "author", "kind", "notes"} for an uploaded file."""
    suffix = Path(file_name).suffix.lower().lstrip(".")
    reader = {
        "pdf": read_pdf, "docx": read_docx, "odt": read_odt, "epub": read_epub, "rtf": read_rtf,
        "html": read_html, "htm": read_html, "xhtml": read_html, "xml": read_html,
    }.get(suffix, read_plain)
    result = {"title": "", "author": "", "notes": []}
    result.update(reader(data))
    result["kind"] = suffix.upper() or "TEXT"
    if result["author"].strip().lower() in PLACEHOLDER_AUTHORS:     # software defaults, not real authors
        result["author"] = ""
    result["text"] = tidy(result["text"])
    if not result["title"]:
        result["title"] = Path(file_name).stem.replace("_", " ").replace("-", " ").strip() or "Uploaded text"
    return result


def tidy(text):
    """Normalise line endings, join words broken across lines by a hyphen, squeeze blank lines."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00ad", "")   # soft hyphens
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)                 # "exam-\nple" -> "example"
    return re.sub(r"\n{3,}", "\n\n", text).strip()


# ---------------------------------------------------------------------------
# Plain text and web pages
# ---------------------------------------------------------------------------

def decode(data):
    """Bytes to text: UTF-8 first, then the encoding charset-normalizer detects, then Latin-1."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    try:
        from charset_normalizer import from_bytes
        best = from_bytes(data).best()
        if best is not None:
            return str(best)
    except ImportError:
        pass
    return data.decode("latin-1")


def read_plain(data):
    text = decode(data)
    head = text[:6000]
    title = re.search(r"^Title:\s*(.+)", head, re.M)          # a Gutenberg file keeps its header lines
    author = re.search(r"^Author:\s*(.+)", head, re.M)
    return {"text": text, "title": title[1].strip() if title else "", "author": author[1].strip() if author else ""}


class _TextOf(HTMLParser):
    """Collect the visible text of HTML, with a line break at every block element."""
    BLOCKS = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article",
              "blockquote", "pre", "title", "dd", "dt"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip, self.title = [], 0, ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head") and tag != "title":
            self.skip += tag != "head"
        if tag == "title":
            self._in_title = True
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag == "title":
            self._in_title = False
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data)


def html_text(markup):
    parser = _TextOf()
    parser.feed(markup)
    return "".join(parser.parts), " ".join(parser.title.split())


def read_html(data):
    text, title = html_text(decode(data))
    return {"text": text, "title": title}


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def read_pdf(data):
    """Text of every page. Running headers and footers (a line repeated on many pages, such as the
    book's title or a page number) are removed, so they do not inflate the counts."""
    from pypdf import PdfReader
    pdf = PdfReader(io.BytesIO(data))
    notes = []
    if pdf.is_encrypted:
        try:
            pdf.decrypt("")
        except Exception:
            return {"text": "", "notes": ["This PDF is password-protected, so its text cannot be read."]}
    pages = [(page.extract_text() or "") for page in pdf.pages]

    def key(line):
        return re.sub(r"\d+", "#", line.strip().lower())           # "Page 12" and "Page 13" are the same line
    if len(pages) >= 4:
        seen = Counter(k for page in pages for k in {key(l) for l in page.splitlines() if l.strip()})
        repeated = {k for k, n in seen.items() if n >= max(3, 0.3 * len(pages)) and len(k) < 80}
        if repeated:
            pages = ["\n".join(l for l in page.splitlines() if key(l) not in repeated) for page in pages]
            notes.append(f"Removed {len(repeated)} running header or footer line(s) repeated across pages.")
    text = "\n\n".join(pages)
    if len(text.strip()) < 100 * max(1, len(pages)) * 0.2 and len(pages):
        notes.append("This PDF has little or no text layer (it may be scanned images). "
                     "Run it through OCR first, then upload the result.")
    meta = pdf.metadata or {}
    return {"text": text, "title": (meta.get("/Title") or "").strip(),
            "author": (meta.get("/Author") or "").strip(), "notes": notes}


# ---------------------------------------------------------------------------
# Word, OpenDocument, EPUB
# ---------------------------------------------------------------------------

def read_docx(data):
    from docx import Document
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append("  ".join(cell.text for cell in row.cells))
    props = doc.core_properties
    return {"text": "\n".join(parts), "title": props.title or "", "author": props.author or ""}


def read_odt(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        root = ElementTree.fromstring(z.read("content.xml"))
    ns = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    paragraphs = ["".join(el.itertext()) for el in root.iter() if el.tag in (ns + "p", ns + "h")]
    return {"text": "\n".join(paragraphs)}


def read_epub(data):
    """Chapters in reading order (the 'spine' of the book's package file), with title and author."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        container = ElementTree.fromstring(z.read("META-INF/container.xml"))
        opf_path = next(el.get("full-path") for el in container.iter() if el.get("full-path"))
        opf = ElementTree.fromstring(z.read(opf_path))
        base = str(Path(opf_path).parent)
        local = lambda el: el.tag.rsplit("}", 1)[-1]
        manifest = {el.get("id"): el.get("href") for el in opf.iter() if local(el) == "item"}
        spine = [el.get("idref") for el in opf.iter() if local(el) == "itemref"]
        title = next((el.text or "" for el in opf.iter() if local(el) == "title"), "")
        author = next((el.text or "" for el in opf.iter() if local(el) == "creator"), "")
        chapters = []
        for idref in spine:
            href = manifest.get(idref)
            if not href:
                continue
            name = f"{base}/{href}" if base not in ("", ".") else href
            try:
                chapters.append(html_text(z.read(name).decode("utf-8", errors="replace"))[0])
            except KeyError:
                continue
    return {"text": "\n\n".join(chapters), "title": title.strip(), "author": author.strip()}


# ---------------------------------------------------------------------------
# RTF
# ---------------------------------------------------------------------------

def read_rtf(data):
    """A small RTF reader. RTF is nested {groups} of \\control words and text: walk it once, skip the
    groups that hold no body text (font and colour tables, document info, pictures, {\\* ...}),
    and keep the text, line breaks and special characters."""
    rtf = decode(data)
    skip_groups = {"fonttbl", "colortbl", "stylesheet", "info", "pict", "header", "footer",
                   "listtable", "listoverridetable", "rsidtbl", "generator", "xmlnstbl", "themedata"}
    out, stack, skipping = [], [], False
    token = re.compile(r"\\([a-zA-Z]+)(-?\d+)? ?|\\'([0-9a-fA-F]{2})|\\(.)|([{}])|([^\\{}]+)", re.S)
    unicode_skip = 0
    for m in token.finditer(rtf):
        word, num, hexcode, symbol, brace, text = m.groups()
        if brace == "{":
            stack.append(skipping)
        elif brace == "}":
            skipping = stack.pop() if stack else False
        elif skipping:
            continue
        elif word:
            if word in skip_groups:
                skipping = True
            elif word in ("par", "line", "sect", "page"):
                out.append("\n")
            elif word == "tab":
                out.append("\t")
            elif word == "u" and num:
                out.append(chr(int(num) % 65536))
                unicode_skip = 1                         # the next character is a fallback for old readers
        elif symbol == "*":
            skipping = True                              # {\\* ...}: an optional group, not body text
        elif symbol and symbol in "{}\\":
            out.append(symbol)
        elif hexcode:
            if unicode_skip:
                unicode_skip -= 1
            else:
                out.append(bytes.fromhex(hexcode).decode("cp1252", errors="replace"))
        elif text:
            text = text.replace("\r", "").replace("\n", "")
            if unicode_skip and text:
                text, unicode_skip = text[1:], 0
            out.append(text)
    return {"text": "".join(out)}
