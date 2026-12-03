"""Religious-titled candidacies: the rule-based treatment of idea 0022's council design.

A candidate may put a religious title into the ballot name (`nm_urna_candidato`): "Pastor
João", "Irmã Maria", "Missionário Paulo", "Padre Zé". Or declare the TSE occupation
"sacerdote ou membro de ordens ou seitas religiosas" (`ds_ocupacao`). This module says whether a
candidacy is religious-titled, and by which word, from fixed lists. The lists were fixed on
2026-12-03, before any ballot name was read for this idea (decided by the planner under
Gabriel's delegation of 2026-12-03, `research/ideas/0022-churches.md`); changing them changes
the treatment, so tests pin them.

Two kinds of title:
- unambiguous words (PASTOR, BISPO, MISSIONÁRIO, ...) count anywhere in the name, as a word;
- words that are also nicknames or abbreviations (IRMÃO, IRMÃ, OBREIRO, PR, PRA, FREI, ...)
  count only as the first word of the name ("Irmão Paulo", not "Paulo do Irmão").

Names are compared without accents, case or punctuation. The module never logs or returns a
name: only a category and the matched word.
"""

from __future__ import annotations

import re

from terrain.servicenames import fold

TITLE = "title"
OCCUPATION = "occupation"

# Titles that count anywhere in the name. EVANGELICAL marks the Protestant ones (the rest are
# Catholic or shared), so a caller can count them apart.
ANYWHERE = (
    "PASTOR",
    "PASTORA",
    "BISPO",
    "BISPA",
    "APOSTOLO",
    "APOSTOLA",
    "MISSIONARIO",
    "MISSIONARIA",
    "EVANGELISTA",
    "PRESBITERO",
    "PRESBITERA",
    "DIACONO",
    "DIACONISA",
    "PADRE",
    "REVERENDO",
    "REVERENDA",
)
# Titles that count only as the first word: also nicknames, surnames or abbreviations.
FIRST_WORD = (
    "IRMAO",
    "IRMA",
    "OBREIRO",
    "OBREIRA",
    "PR",  # "Pr. João": pastor
    "PRA",  # "Pra. Ana": pastora
    "MISS",  # "Miss. Paulo": missionário
    "EV",  # "Ev. Carlos": evangelista
    "FREI",
    "LEVITA",
)
EVANGELICAL = frozenset(
    {
        "PASTOR",
        "PASTORA",
        "BISPO",
        "BISPA",
        "APOSTOLO",
        "APOSTOLA",
        "MISSIONARIO",
        "MISSIONARIA",
        "EVANGELISTA",
        "PRESBITERO",
        "PRESBITERA",
        "REVERENDO",
        "REVERENDA",
        "OBREIRO",
        "OBREIRA",
        "PR",
        "PRA",
        "MISS",
        "EV",
        "LEVITA",
    }
)
# The TSE occupation, folded: the files write it in the plural (as in data/fixtures/tse/);
# the singular is accepted too.
RELIGIOUS_OCCUPATIONS = frozenset(
    {
        "SACERDOTE OU MEMBRO DE ORDENS OU SEITAS RELIGIOSAS",
        "SACERDOTE OU MEMBRO DE ORDEM OU SEITA RELIGIOSA",
    }
)

_ANYWHERE = re.compile(r"\b(" + "|".join(sorted(ANYWHERE, key=len, reverse=True)) + r")\b")
_FIRST = frozenset(FIRST_WORD)


def classify(
    ballot_name: str | None, occupation: str | None = None
) -> tuple[str | None, str | None]:
    """(category, word) of a candidacy: (TITLE, word) for a title in the ballot name,
    (OCCUPATION, None) for the religious occupation without a title, or (None, None)."""
    text = fold(ballot_name or "")
    if text:
        first = text.split(" ", 1)[0]
        if first in _FIRST:
            return TITLE, first
        hit = _ANYWHERE.search(text)
        if hit:
            return TITLE, hit.group(1)
    if occupation and fold(occupation) in RELIGIOUS_OCCUPATIONS:
        return OCCUPATION, None
    return None, None


def is_religious(ballot_name: str | None, occupation: str | None = None) -> bool:
    """Whether the candidacy has a religious title or the religious occupation."""
    return classify(ballot_name, occupation)[0] is not None


def is_evangelical_title(word: str | None) -> bool:
    """Whether a matched title word is a Protestant one."""
    return word in EVANGELICAL
