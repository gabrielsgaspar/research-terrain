"""Green content in mayoral platform segments: the keyword rule (idea 0023, stage 1).

Idea 0023 (`research/ideas/0023-smoke-green-platforms.md`) needs to know which 2024 mayoral
platforms carried environmental commitments before the smoke of late August and September
2024. Stage 1, the campaign's gate, uses this rule; stage 2 uses idea 0020's classifier
(`platform_adaptation`). Decided by the planner under Gabriel's delegation of 2026-12-03.

A segment (`terrain.platformtext.segments`) is folded first (`fold`): accents removed, lower
case, every character that is not a letter or a digit turned into a space, spaces collapsed.
Then:

1. Phrases that look green but are not environmental policy are blanked (`NOT_THEMES`):
   health surveillance ("vigilância ambiental", "saúde ambiental") and sanitation
   ("saneamento ambiental").
2. Each theme (`THEMES`) is a list of phrases matched as whole words, so "climatização" is
   not "climática".
3. Fire words count only as policy on vegetation fires ("combate às queimadas", "queimadas
   urbanas", "incêndios florestais"), never alone: Queimadas is a town in Paraíba and one in
   Bahia, and "combate a incêndios" alone is the fire brigade's building work.

A platform's green share is its green segments over its segments. A platform is green when
its share is at or above the 75th percentile (`GREEN_QUANTILE`) of the shares of the 2020
exploration-half platforms with text (`cutoff`, from 2020 text only) and above 0, so a
platform without a single green segment is never green.

The phrases were written before any platform was read, from the planner's list (meio
ambiente, desmatamento, queimadas, incêndios florestais, sustentabilidade,
reflorestamento, arborização, áreas verdes, clima, carbono, energia solar) and close
variants.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence

import numpy as np

GREEN_QUANTILE = 0.75

_FIRE = (
    r"(?:queimadas?|incendios? florestais|incendios? (?:em|na|nas) (?:vegetacao|matas?|florestas?))"
)
_ACT = (
    r"(?:combate|combater|combatendo|prevencao|prevenir|controle|controlar|fiscalizacao|"
    r"fiscalizar|reducao|reduzir|evitar|monitoramento|monitorar|enfrentamento)"
)

# Theme -> phrases on folded text (regular expressions; whole words added by `_words`).
THEMES: dict[str, tuple[str, ...]] = {
    "environment": (
        r"meio ambiente",
        r"ambienta(?:l|is)",
        r"ecologic(?:a|as|o|os)",
        r"biodiversidade",
        r"fauna e (?:a )?flora",
        r"(?:preservacao|conservacao|protecao) da natureza",
    ),
    "forest_fire": (
        r"desmatamentos?",
        r"desmatar",
        r"reflorestamentos?",
        r"reflorestar",
        r"recomposicao (?:florestal|da vegetacao)",
        r"matas? ciliar(?:es)?",
        r"(?:recuperacao|protecao|preservacao|revitalizacao|recomposicao) (?:das|de) nascentes",
        r"areas? de preservacao permanente",
        r"unidades? de conservacao",
        rf"{_ACT} (?:(?:a|as|o|os|de|da|das|do|dos|aos?) )?{_FIRE}",
        r"queimadas? (?:urbanas?|irregular(?:es)?|ilega(?:l|is)|criminosas?|floresta(?:l|is))",
        r"incendios? florestais",
        r"focos? de (?:queimadas?|incendios?|calor)",
        r"brigadas? (?:floresta(?:l|is)|ambienta(?:l|is))",
        r"brigadistas? (?:floresta(?:l|is)|ambienta(?:l|is))",
    ),
    "climate": (
        r"climatic(?:a|as|o|os)",
        r"(?:mudancas?|crise|emergencia|alteracoes?) do clima",
        r"aquecimento global",
        r"efeito estufa",
        r"carbono",
        r"descarbonizacao",
    ),
    "sustainability": (
        r"sustentabilidade",
        r"desenvolvimento sustentavel",
        r"(?:cidades?|municipios?) sustentave(?:l|is)",
    ),
    "energy": (
        r"energias? solar(?:es)?",
        r"energias? renovave(?:l|is)",
        r"energias? limpas?",
        r"fotovoltaic(?:a|as|o|os)",
        r"energias? eolicas?",
    ),
    "urban_green": (
        r"arborizacao",
        r"arborizar",
        r"areas? verdes?",
        r"parques? (?:linea(?:r|res)|ecologicos?|ambienta(?:l|is)|natura(?:l|is))",
        r"plantio de (?:arvores|mudas)",
        r"corredor(?:es)? (?:verdes?|ecologicos?)",
        r"cinturao verde",
    ),
    "recycling": (
        r"coleta seletiva",
        r"reciclagem",
        r"reciclave(?:l|is)",
    ),
}

# Phrases blanked before the themes are matched: they look green and are not environmental
# policy (health surveillance and sanitation).
NOT_THEMES: tuple[str, ...] = (
    r"vigilancia (?:em saude )?ambiental",
    r"saude ambiental",
    r"saneamento ambiental",
)


def _words(pattern: str) -> str:
    return rf"(?<![a-z0-9])(?:{pattern})(?![a-z0-9])"


_THEMES = {t: re.compile("|".join(_words(p) for p in ps)) for t, ps in THEMES.items()}
_NOT_THEMES = re.compile("|".join(_words(p) for p in NOT_THEMES))
_NOT_WORD = re.compile(r"[^a-z0-9]+")


def fold(text: str) -> str:
    """Accents removed, lower case, non-alphanumerics as single spaces, stripped."""
    plain = unicodedata.normalize("NFKD", text)
    plain = "".join(c for c in plain if not unicodedata.combining(c)).lower()
    return _NOT_WORD.sub(" ", plain).strip()


def themes(segment: str) -> list[str]:
    """The green themes a segment carries, in `THEMES` order (empty if none)."""
    text = _NOT_THEMES.sub(" ", fold(segment))
    return [t for t, rx in _THEMES.items() if rx.search(text)]


def is_green(segment: str) -> bool:
    """True if the segment carries at least one green theme."""
    return bool(themes(segment))


def green_share(segments: Iterable[str]) -> float | None:
    """Share of a platform's segments that are green; None for a platform without one."""
    flags = [is_green(s) for s in segments]
    return sum(flags) / len(flags) if flags else None


def cutoff(shares_2020: Sequence[float], quantile: float = GREEN_QUANTILE) -> float:
    """The `quantile` (linear interpolation) of the 2020 platforms' green shares."""
    values = np.asarray([s for s in shares_2020 if s is not None], dtype=float)
    if values.size == 0:
        raise ValueError("no 2020 platform share to set the cutoff from")
    return float(np.quantile(values, quantile, method="linear"))


def is_green_platform(share: float | None, cut: float) -> bool:
    """Green: a share at or above the 2020 cutoff and above 0; a platform without text never."""
    return share is not None and share > 0 and share >= cut
