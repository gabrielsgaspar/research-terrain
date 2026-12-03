"""Service-claim ballot names: the rule-based measure of idea 0021.

A council or mayoral candidate may put a service they deliver into the
ballot name (`nm_urna_candidato`): "Zé da Ambulância", "Maria do Posto",
"João do Transporte". This module says whether a ballot name makes such a
claim, and of which service, by a fixed list of words that follow a
preposition ("da", "do", "das", "dos", "de"). The list was fixed on
2026-12-03, before any name was read (decided by the planner under Gabriel's
delegation of 2026-12-03, `research/ideas/0021-brokers-on-the-ballot.md`);
changing it changes the measure, so it is pinned by tests.

Names are compared without accents, case or punctuation. The module never
logs or returns a name: only a category and the matched word.
"""

from __future__ import annotations

import re
import unicodedata

HEALTH = "health"
OTHER = "other"

# Words (after folding) that claim a health service. "POSTO" can also be a
# petrol station; `classify` reports the word so callers can count it apart.
HEALTH_WORDS = (
    "AMBULANCIA",
    "POSTO",
    "POSTINHO",
    "SAUDE",
    "FARMACIA",
    "DROGARIA",
    "REMEDIO",
    "REMEDIOS",
    "HOSPITAL",
    "CLINICA",
    "SAMU",
    "UBS",
    "PSF",
)
# Words that claim another public-type service delivered in person
# (transport, water): the within-town control of idea 0021.
OTHER_WORDS = (
    "TRANSPORTE",
    "VAN",
    "ONIBUS",
    "KOMBI",
    "ESCOLAR",
    "AGUA",
    "CAMINHAO PIPA",
    "CARRO PIPA",
    "PIPA",
    "CISTERNA",
)
AMBIGUOUS_WORDS = frozenset({"POSTO"})  # health post or petrol station

_PREPOSITION = r"(?:DA|DO|DAS|DOS|DE)"


def _pattern(words: tuple[str, ...]) -> re.Pattern[str]:
    # Longest first, so "CAMINHAO PIPA" wins over "PIPA".
    alternatives = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf"\b{_PREPOSITION} ({alternatives})\b")


_HEALTH = _pattern(HEALTH_WORDS)
_OTHER = _pattern(OTHER_WORDS)
_NOT_ALNUM = re.compile(r"[^A-Z0-9]+")


def fold(name: str) -> str:
    """Upper case, no accents, every run of other characters one space."""
    decomposed = unicodedata.normalize("NFKD", name)
    plain = "".join(c for c in decomposed if not unicodedata.combining(c)).upper()
    return _NOT_ALNUM.sub(" ", plain).strip()


def classify(name: str | None) -> tuple[str | None, str | None]:
    """(category, word) of a ballot name: (HEALTH, word), (OTHER, word) or (None, None).

    A name with both kinds of word counts as health.
    """
    if not name:
        return None, None
    text = fold(name)
    hit = _HEALTH.search(text)
    if hit:
        return HEALTH, hit.group(1)
    hit = _OTHER.search(text)
    if hit:
        return OTHER, hit.group(1)
    return None, None
