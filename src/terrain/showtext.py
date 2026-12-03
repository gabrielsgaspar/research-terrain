"""One show or not: the single-show rule for municipal commitments (idea 0015).

A commitment (empenho) of a Paraná municipality carries a free-text description
(`dsHistorico`). This module reads that text, with the commitment's budget codes and
procedure, and decides whether the commitment pays the fee of exactly one show by one
artist. It also extracts the artist's name and, when the text gives one, the show date.

The rule is declared in `data/contracts/tcepr_shows.md` and in
`research/ideas/0015-same-show-different-price.md` before any fee is read. Plain,
deterministic code: no model, no fuzzy matching.

Texts are used in memory only. They may hold names of people and document numbers;
nothing here returns or raises with a description in it, only the artist key, a date and
fixed category names.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

# Verdicts, in the order the rule checks them. Only ONE_SHOW rows enter the analysis.
NOT_SHOW = "not_show"
BUNDLE = "bundle"
MULTI_SHOW = "multi_show"
MULTI_ARTIST = "multi_artist"
NO_ARTIST = "no_artist"
NO_SHOW_ITEM = "no_show_item"
ONE_SHOW = "one_show"
VERDICTS = (NOT_SHOW, BUNDLE, MULTI_SHOW, MULTI_ARTIST, NO_ARTIST, NO_SHOW_ITEM, ONE_SHOW)

# Budget codes of a show item: element 3.3.90.39 (services, legal entity) or 3.3.90.36
# (services, natural person), items 23 (festividades e homenagens), 05 (serviços técnicos
# profissionais) and 99 (demais serviços); or subfunction 392 (difusão cultural).
SHOW_ELEMENTS = frozenset({"36", "39"})
SHOW_ITEMS = frozenset({"05", "23", "99"})
SHOW_SUBFUNCTIONS = frozenset({"392"})

SHOW_WORDS = re.compile(
    r"\b(SHOWS?|APRESENTACA?O(ES)? (ARTISTICAS?|MUSICA(L|IS))|CACHE|"
    r"CONTRATACAO ARTISTICA|ESPETACULOS? MUSICA(L|IS)|SHOW MUSICAL|"
    r"CONTRATACAO D[AEO]S? (CANTORA?|DUPLA|BANDA|GRUPO|ARTISTA|CONJUNTO|TRIO))\b"
)
# Teaching and workshops: music classes mention "apresentações" but buy no show.
TEACHING_WORDS = re.compile(r"\b(AULAS?|ENSINO|OFICINAS?|CURSOS?|CAPACITACAO)\b")
# Words of goods or services other than the artist's performance: the commitment pays
# (also) for infrastructure, so it is not one show's fee.
BUNDLE_WORDS = re.compile(
    r"\b(PALCOS?|SONORIZACAO|SOM E ILUMINACAO|ILUMINACAO|ESTRUTURAS?|TENDAS?|BANHEIROS?|"
    r"GERADOR(ES)?|GRADIL|GRADES|PAINEL DE LED|TELAO|BUFFET|SEGURANCA|DECORACAO|FOGOS|"
    r"PIROTECNIC\w*|LOCACAO|CAMARIM|PAVILHAO|BRINQUEDOS)\b"
)
# The fee includes the artist's travel: kept, and flagged (sensitivity check).
TRAVEL_WORDS = re.compile(
    r"\b(TRANSPORTES?|HOSPEDAGEM|HOSPEDAGENS|ALIMENTACAO|PASSAGENS?|TRANSLADOS?|TRASLADOS?)\b"
)
NUMBER_WORDS = {
    "UM": 1,
    "UMA": 1,
    "DOIS": 2,
    "DUAS": 2,
    "TRES": 3,
    "QUATRO": 4,
    "CINCO": 5,
    "SEIS": 6,
}
COUNTED = re.compile(
    r"\b(\d{1,2}|UMA?|DOIS|DUAS|TRES|QUATRO|CINCO|SEIS)\s*(\(\s*\w+\s*\)\s*)?"
    r"(SHOWS?|APRESENTACA?O(ES)?)\b"
)
PLURAL = re.compile(r"\b(SHOWS|APRESENTACOES)\b")

# Where an artist's name starts: a role word, optionally after "com a/o", "da/do".
ARTIST_START = re.compile(
    r"\b(?:COM (?:A |O |OS |AS )?|DA |DO |DOS |DAS )?"
    r"(DUPLA|BANDA|CANTORA?|GRUPO|ARTISTA|CONJUNTO|TRIO|ORQUESTRA|MUSICO|DJ)\s+"
)
# Without a role word: a name right after "show com" ("show de" is left out: "show de
# natal", "show de prêmios" are not artists).
SHOW_WITH = re.compile(r"\bSHOW (?:ARTISTICO |MUSICAL )?COM (?:A |O |OS |AS )?")
# Where a name ends.
NAME_STOP = re.compile(
    r"\s*(?:[,.;:()\[\]/]|\s-\s|\bPARA\b|\bA SER\b|\bNO DIA\b|\bNOS DIAS\b|\bDIA\b|"
    r"\bNA\b|\bNO\b|\bEM\b|\bDURANTE\b|\bDESTINAD\w*|\bREFERENTE\w*|\bCONFORME\b|"
    r"\bCOM DURACAO\b|\bPOR\b|\bQUE\b|\bE SUA BANDA\b|\bE BANDA\b|\bNESTE\b|\bNESTA\b|"
    r"\bATRAVES\b|\bMEDIANTE\b|\bVALOR\b|\bR\$|\d)"
)
MAX_NAME_WORDS = 6
TABULAR_START = re.compile(r"^CODIGO\s+PRODUTO\s+MARCA\b")

MONTHS = {
    "JANEIRO": 1,
    "FEVEREIRO": 2,
    "MARCO": 3,
    "ABRIL": 4,
    "MAIO": 5,
    "JUNHO": 6,
    "JULHO": 7,
    "AGOSTO": 8,
    "SETEMBRO": 9,
    "OUTUBRO": 10,
    "NOVEMBRO": 11,
    "DEZEMBRO": 12,
}
NUMERIC_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\b")
WORD_DATE = re.compile(
    r"\bDIA\s+(\d{1,2})\s+DE\s+(" + "|".join(MONTHS) + r")(?:\s+DE\s+(\d{4}))?\b"
)


def normalise(text: str) -> str:
    """Upper case, accents stripped, `&` read as `E`, runs of space made one."""
    folded = unicodedata.normalize("NFKD", text)
    plain = "".join(c for c in folded if not unicodedata.combining(c))
    plain = plain.upper().replace("&", " E ").replace("º", " ").replace("ª", " ")
    return re.sub(r"\s+", " ", plain).strip()


def _clean_name(raw: str) -> str | None:
    words = [w for w in re.sub(r"[^A-Z0-9' ]", " ", raw).split() if w]
    while words and words[0] in {"A", "O", "OS", "AS", "DE", "DA", "DO"}:
        words = words[1:]
    while words and words[-1] in {"E", "DE", "DA", "DO", "A", "O", "OS", "AS", "COM"}:
        words = words[:-1]
    if not words or len(words) > MAX_NAME_WORDS:
        return None
    if all(len(w) == 1 for w in words):
        return None
    return " ".join(words)


def _names_after(t: str, starts: re.Pattern[str]) -> list[str]:
    names: list[str] = []
    for m in starts.finditer(t):
        rest = t[m.end() :]
        # a name ends at a stop word or where the next artist starts
        ends = [x.start() for x in (NAME_STOP.search(rest), ARTIST_START.search(rest)) if x]
        name = _clean_name(rest[: min(ends)] if ends else rest)
        if name is not None and name not in names:
            names.append(name)
    return names


def artist_names(text: str) -> list[str]:
    """Every distinct artist name the text names, normalised, in order of appearance.

    A name starts after a role word (dupla, banda, cantor, grupo, artista, ...) and ends
    at punctuation, a number or a word that starts the rest of the sentence ("para", "no
    dia", "na", "em", ...). Only when no role word names anyone, a name may start right
    after "show com". The key is the name alone, without the
    role word, so that "cantor X" and "artista X" in two towns' texts are one artist.
    """
    t = normalise(text)
    return _names_after(t, ARTIST_START) or _names_after(t, SHOW_WITH)


def show_date(text: str, commitment_year: int) -> date | None:
    """The show date the text gives, or None.

    Reads `dd/mm/yyyy`, `dd/mm/yy` and `dia dd de <mês> [de yyyy]` (a missing year is
    the commitment's year). A date that does not exist, or lies outside the commitment
    year and the years next to it, is None. When the text gives several dates, the first
    one counts.
    """
    t = normalise(text)
    found: list[tuple[int, date]] = []
    for m in NUMERIC_DATE.finditer(t):
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        year = year + 2000 if year < 100 else year
        d = _date(year, month, day, commitment_year)
        if d is not None:
            found.append((m.start(), d))
    for m in WORD_DATE.finditer(t):
        year = int(m.group(3)) if m.group(3) else commitment_year
        d = _date(year, MONTHS[m.group(2)], int(m.group(1)), commitment_year)
        if d is not None:
            found.append((m.start(), d))
    return min(found)[1] if found else None


def _date(year: int, month: int, day: int, commitment_year: int) -> date | None:
    if abs(year - commitment_year) > 1:
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _show_count(t: str) -> int:
    counts = []
    for m in COUNTED.finditer(t):
        word = m.group(1)
        counts.append(int(word) if word.isdigit() else NUMBER_WORDS[word])
    if counts:
        return max(counts)
    return 2 if PLURAL.search(t) else 1


@dataclass(frozen=True)
class Verdict:
    """What the rule decided for one commitment. Never holds the description."""

    verdict: str
    artist: str | None
    show_date: date | None
    includes_travel: bool
    tabular_text: bool


def classify(
    text: str,
    *,
    element: str,
    item: str,
    subfunction: str,
    no_bid: bool,
    commitment_year: int,
) -> Verdict:
    """Apply the single-show rule to one commitment.

    In order: the text must name a show and no teaching (`not_show`); it must not name
    infrastructure
    (`bundle`); it must not count more than one show (`multi_show`); it must name exactly
    one artist (`multi_artist`, `no_artist`); and the commitment must be a show item or
    an inexigibilidade (`no_show_item`). What passes is `one_show`.
    """
    t = normalise(text)
    tabular = bool(TABULAR_START.match(t))
    travel = bool(TRAVEL_WORDS.search(t))
    when = show_date(text, commitment_year)

    def out(verdict: str, artist: str | None = None) -> Verdict:
        return Verdict(verdict, artist, when, travel, tabular)

    if not SHOW_WORDS.search(t) or TEACHING_WORDS.search(t):
        return out(NOT_SHOW)
    if BUNDLE_WORDS.search(t):
        return out(BUNDLE)
    if _show_count(t) > 1:
        return out(MULTI_SHOW)
    names = artist_names(text)
    if len(names) > 1:
        return out(MULTI_ARTIST)
    if not names:
        return out(NO_ARTIST)
    show_item = (element in SHOW_ELEMENTS and item in SHOW_ITEMS) or (
        subfunction in SHOW_SUBFUNCTIONS
    )
    if not (show_item or no_bid):
        return out(NO_SHOW_ITEM, names[0])
    return out(ONE_SHOW, names[0])
