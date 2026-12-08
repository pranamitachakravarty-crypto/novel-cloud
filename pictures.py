"""
PICTURES: everything the app draws from the counts.

    word_colours()  one colour per word, shared by the word cloud and the bar chart
    load_mask()     the genre shape the cloud is drawn inside
    build_cloud()   the word cloud itself, as a PNG
    title_plate()   a cover drawn for books that have no Gutenberg cover
    cover_image()   Gutenberg's cover if there is one, otherwise the title plate

The pictures only display the counts from analysis.count_words(); nothing here changes them.
"""
import io

import numpy as np
import requests
from matplotlib import colormaps
from matplotlib.colors import LinearSegmentedColormap, to_hex, to_rgb
from PIL import Image, ImageDraw, ImageFont
from wordcloud import WordCloud

import settings as S


def word_colours(freqs, style, accent):
    """Give each word a colour by how often it appears: the most frequent word gets the scheme's
    strongest colour, the rarest its lightest. Uses the logarithm of the counts, because a few words
    are far more frequent than the rest; without it almost every word would get the same colour.

    freqs:  [(word, count), ...] most frequent first
    style:  one of settings.COLOUR_STYLES
    accent: the genre colour, used by "Shades of the book's colour"
    """
    if style == "Library palette":
        cmap, lightest = LinearSegmentedColormap.from_list("library", S.LIBRARY_PALETTE), 1.0
    elif style == "Shades of the book's colour":
        pale = to_hex(0.55 * np.array(to_rgb(accent)) + 0.45 * np.array(to_rgb(S.CREAM)))
        cmap, lightest = LinearSegmentedColormap.from_list("shades", [accent, pale]), 1.0
    else:
        cmap, lightest = colormaps[style], S.COLOURMAP_LIGHTEST
    logs = np.log([count for _, count in freqs])
    span = (logs.max() - logs.min()) or 1.0          # all counts equal: avoid dividing by zero
    return {word: to_hex(cmap(lightest * (logs.max() - lc) / span)) for (word, _), lc in zip(freqs, logs)}


def load_mask(shape):
    """Return the shape as an array where 0 = words go here and 255 = keep empty (WordCloud's rule).
    Falls back to the default shape's mask while a genre's mask image is missing; None = rectangle."""
    for name in (shape, S.DEFAULT_SHAPE[0]):
        path = S.ASSETS / "masks" / f"{name}.png"
        if path.exists():
            grey = np.array(Image.open(path).convert("L"))
            return np.where(grey < 128, 0, 255).astype(np.uint8)   # dark pixels = inside the shape
    return None


def build_cloud(freqs, shape, accent, max_words, colours, horizontal):
    """Draw the word cloud and return it as PNG bytes.

    The words and their sizes come only from freqs (the counts), via generate_from_frequencies,
    so the cloud always agrees with the chart and table. WordCloud places the biggest word first,
    then each next word at a random free spot inside the shape, shrinking words that do not fit."""
    mask = load_mask(shape)
    wc = WordCloud(
        width=1200, height=700,                      # used only when there is no mask
        mask=mask,
        background_color=S.CREAM,
        max_words=max_words,
        prefer_horizontal=horizontal,                # share of horizontal words (settings.ANGLES)
        contour_width=2 if mask is not None else 0,  # outline of the shape
        contour_color=accent,
        scale=2,                                     # draw at double size for sharp text
        font_path=str(S.CLOUD_FONT) if S.CLOUD_FONT.exists() else None,
        random_state=S.RANDOM_SEED,
        color_func=lambda word, **kwargs: colours.get(word, S.INK),
    ).generate_from_frequencies(dict(freqs))

    image = wc.to_image()
    if mask is not None:                             # crop the empty bands around wide or tall shapes
        ys, xs = np.where(mask == 0)
        pad = 10
        image = image.crop((max(0, (xs.min() - pad) * 2), max(0, (ys.min() - pad) * 2),
                            min(image.width, (xs.max() + pad) * 2), min(image.height, (ys.max() + pad) * 2)))
    return png_bytes(image)


def title_plate(title, author):
    """Print the title and author inside the blank panel of assets/frame.png (1024 x 1536 pixels).
    The text stays inside the safe area x 170-855, y 300-1220; long titles get a smaller size."""
    image = Image.open(S.ASSETS / "frame.png").convert("RGB")
    draw = ImageDraw.Draw(image)
    centre_x, width = 512, 685

    for size in range(96, 35, -6):                   # largest size at which the title fits
        title_font = ImageFont.truetype(str(S.FONTS / "CrimsonText-SemiBold.ttf"), size)
        lines = wrap(title, title_font, width)
        if len(lines) * size * 1.15 <= 620:
            break
    if len(lines) > 9:                               # very long titles: cut and mark
        lines = lines[:9]
        lines[-1] += " …"
    author_font = ImageFont.truetype(str(S.FONTS / "CrimsonText-Italic.ttf"), 64)
    author_lines = wrap(author, author_font, width) if author else []

    block_height = len(lines) * size * 1.15 + 70 + len(author_lines) * 76
    y = 300 + (920 - block_height) / 2               # centre the block vertically in the panel
    for line in lines:
        draw.text((centre_x, y), line, font=title_font, fill=S.INK, anchor="ma")
        y += size * 1.15
    y += 25
    draw.line((centre_x - 60, y, centre_x + 60, y), fill=S.BRASS, width=3)
    y += 45
    for line in author_lines:
        draw.text((centre_x, y), line, font=author_font, fill=S.INK, anchor="ma")
        y += 76
    return png_bytes(image)


def cover_image(book_id, title, author):
    """Return (image bytes, True) for Gutenberg's own cover, or (title plate, False) if there is none."""
    if S.ALLOW_DOWNLOAD:
        try:
            r = requests.get(S.COVER_URL.format(id=book_id), timeout=15)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
                return r.content, True
        except requests.RequestException:
            pass
    return title_plate(title, author), False


def wrap(text, font, width):
    """Split text into lines no wider than width pixels in this font."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if font.getlength(trial) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + [line] if line else lines


def png_bytes(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
