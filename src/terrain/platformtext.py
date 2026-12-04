"""Mayoral platform texts: masking, segments and keys (idea 0020, decision 0018).

The text a PDF gives (`terrain.platforms`) is a stream of wrapped lines: items open with a
bullet glyph, an enumerator or a heading, and a sentence often runs over several lines. This
module turns one platform's text into segments of one or two sentences, the unit a model
labels and the classifier predicts. The rules, fixed before any platform was read:

1. ID-shaped digits are masked first (`mask`): CPF and CNPJ shapes, runs of 11 or more
   digits, a voter ID written in three groups of four, and e-mail addresses.
2. Lines are joined into units (`units`). A unit ends at a blank line or a page break, after
   a line that ends in `. ; : ! ?`, and before a line that opens with a bullet glyph or an
   enumerator (`1.`, `2)`, `a)`, `iv.`), which is removed. A line in capitals with at most
   `HEADING_WORDS` words is a heading: it is dropped and ends the unit, unless most of the
   text's letters are capitals (`CAPS_SHARE`; then no line is a heading). So is a line that
   opens a unit, has at most `TITLE_WORDS` words and no end punctuation, and is followed by
   a line that opens with a capital or a bullet (a title such as "Saúde"). A line broken after
   a hyphen inside a word is joined without the hyphen.
3. A unit is split into sentences (`sentences`) after `. ! ?` followed by a space and a
   capital, digit, quote or bracket, and after `;` followed by a space and a capital.
4. Segments (`segments`): a sentence with fewer than `MIN_WORDS` words or `MIN_CHARS`
   non-space characters is dropped. A sentence with fewer than `SHORT_WORDS` words is
   joined with the next sentence of its unit (so a segment holds one or two sentences).
   Each segment is masked again, since joining lines and collapsing spaces can make an ID
   shape the first mask missed (a CPF written "123.456.789 - " at a line's end and "01" on
   the next). A segment over `MAX_CHARS` characters is then cut at the last space before the
   limit.
5. A segment's key is the SHA-256 of its text with spaces collapsed, in capitals, cut at
   `MAX_CHARS` (the same rule as `terrain.pixtext.text_key`): labels are stored by key,
   never with their text (decision 0018, point 3).

Texts are used in memory and written only to the build's segment files; never to a note, a
log or an exception message.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter

MIN_WORDS = 3
MIN_CHARS = 15  # non-space characters
SHORT_WORDS = 8
MAX_CHARS = 600
HEADING_WORDS = 10
TITLE_WORDS = 4  # a unit's first line this short, with no end punctuation, may be a title
CAPS_SHARE = 0.5  # a text with more capitals than this among its letters has no headings
CHARS_PER_PAGE = 150  # non-space characters per page for a platform to have extractable text

ID_TOKEN = "[ID]"
EMAIL_TOKEN = "[EMAIL]"
_ID_PATTERNS = (
    # Any whitespace, line breaks included, around a CPF's or CNPJ's "-" and "/".
    re.compile(r"\d{3}\.\d{3}\.\d{3}\s*-\s*\d{2}"),  # CPF
    re.compile(r"\d{2}\.\d{3}\.\d{3}\s*/\s*\d{4}\s*-\s*\d{2}"),  # CNPJ
    re.compile(r"(?<!\d)\d{4} \d{4} \d{4}(?!\d)"),  # voter ID in three groups
    re.compile(r"\d{11,}"),  # any long run of digits
)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# What no output segment may hold after masking: a run of 11 or more digits, or a CPF.
ID_SHAPE = re.compile(r"\d{11,}|\d{3}\.\d{3}\.\d{3}\s?-\s?\d{2}")

_GLYPH = r"[•‣⁃∙▪▫■□●○◦►▶➢➤✓✔❖➔→·*>---]"
_DASH = r"[–—]"
BULLET = re.compile(
    rf"^(?:(?:{_GLYPH}|{_DASH})+\s*"
    r"|\(?\d{1,3}[.)–-]\s+"
    r"|\(?[a-zA-Z][.)]\s+"
    r"|\(?[ivxlcIVXLC]{1,5}[.)]\s+)"
)
_ENDS_UNIT = (".", ";", ":", "!", "?")
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[\"“'(\[0-9A-ZÀ-ÖØ-Þ])|(?<=;)\s+(?=[A-ZÀ-ÖØ-Þ])")


def mask(text: str) -> str:
    """The text with ID-shaped digits and e-mail addresses replaced by tokens."""
    text = _EMAIL.sub(EMAIL_TOKEN, text)
    for pattern in _ID_PATTERNS:
        text = pattern.sub(ID_TOKEN, text)
    return text


def _is_heading(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return (
        bool(letters) and all(c.isupper() for c in letters) and len(line.split()) <= HEADING_WORDS
    )


def _next_line(lines: list[str], i: int) -> str:
    return next((x for x in lines[i + 1 :] if x), "")


def _is_short_title(line: str, following: str) -> bool:
    """A line that opens a unit, has at most `TITLE_WORDS` words and no end punctuation, and
    is followed by a line that opens with a capital or a bullet: a title such as "Saúde"."""
    if len(line.split()) > TITLE_WORDS or line.endswith(_ENDS_UNIT) or not following:
        return False
    return following[:1].isupper() or BULLET.match(following) is not None


def units(text: str, counts: Counter[str] | None = None) -> list[str]:
    """The text's units (items or paragraphs), lines joined, markers and headings removed."""
    counts = Counter() if counts is None else counts
    text = unicodedata.normalize("NFC", text).replace("\r", "\n").replace("\f", "\n\n")
    letters = [c for c in text if c.isalpha()]
    headings = sum(c.isupper() for c in letters) <= CAPS_SHARE * len(letters)
    if not headings:
        counts["texts_in_capitals"] += 1
    out: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current:
            out.append(current)
        current = ""

    lines = [" ".join(raw.split()) for raw in text.split("\n")]
    for i, line in enumerate(lines):
        if not line:
            flush()
            continue
        marker = BULLET.match(line)
        if marker is not None:
            flush()
            line = line[marker.end() :].strip()
            if not line:
                continue
        elif headings and (
            _is_heading(line) or (not current and _is_short_title(line, _next_line(lines, i)))
        ):
            flush()
            counts["headings"] += 1
            continue
        if not current:
            current = line
        elif current.endswith("-") and current[-2:-1].isalpha() and line[:1].islower():
            current = current[:-1] + line
        else:
            current = f"{current} {line}"
        if current.endswith(_ENDS_UNIT):
            flush()
    flush()
    return out


def sentences(unit: str) -> list[str]:
    return [s.strip() for s in _SENTENCE.split(unit) if s.strip()]


def _cut(text: str, limit: int = MAX_CHARS) -> list[str]:
    pieces = []
    while len(text) > limit:
        at = text.rfind(" ", 0, limit + 1)
        at = limit if at <= 0 else at
        pieces.append(text[:at].strip())
        text = text[at:].strip()
    if text:
        pieces.append(text)
    return pieces


def _too_short(sentence: str) -> bool:
    return len(sentence.split()) < MIN_WORDS or len(re.sub(r"\s", "", sentence)) < MIN_CHARS


def segments(text: str, counts: Counter[str] | None = None) -> list[str]:
    """One platform's segments, in order, after masking. Counts what was dropped or cut."""
    counts = Counter() if counts is None else counts
    out: list[str] = []
    for unit in units(mask(text), counts):
        kept = []
        for s in sentences(unit):
            if _too_short(s):
                counts["short_dropped"] += 1
            else:
                kept.append(s)
        i = 0
        while i < len(kept):
            seg = kept[i]
            if len(seg.split()) < SHORT_WORDS and i + 1 < len(kept):
                seg = f"{seg} {kept[i + 1]}"
                i += 1
            i += 1
            pieces = _cut(mask(seg))
            if len(pieces) > 1:
                counts["cut_long"] += 1
            out.extend(pieces)
    return out


def norm_text(text: str) -> str:
    """Spaces collapsed, capitals, cut at `MAX_CHARS` (as `terrain.pixtext.norm_text`)."""
    return " ".join(text.split()).upper()[:MAX_CHARS]


def text_key(text: str) -> str:
    """SHA-256 (hex) of the normalised text: how a label is stored without its text."""
    return hashlib.sha256(norm_text(text).encode("utf-8")).hexdigest()


def has_text(chars: int, pages: int) -> bool:
    """A platform has extractable text if it has pages and `CHARS_PER_PAGE` non-space
    characters per page."""
    return pages > 0 and chars >= CHARS_PER_PAGE * pages
