"""Culture-war content in mayoral platform segments: the keyword rule (idea 0024, stage 1).

Idea 0024 (`research/ideas/0024-culture-war-normalisation.md`) needs to know which mayoral
platforms carry national culture-war content. Stage 1, the campaign's gate, uses this rule;
a model-labelled classifier may replace it later (stage 2, decision 0018).

A segment (`terrain.platformtext.segments`) is folded first (`fold`): accents removed, lower
case, every character that is not a letter or a digit turned into a space, spaces collapsed.
Then:

1. Phrases that look like a theme but are not culture-war content are blanked (`NOT_THEMES`):
   the Partido Comunista's name, medical "tratamento conservador", the "conservador
   restaurador" profession, the legal abortion service ("aborto legal", "aborto previsto em
   lei", "aborto seguro"). "Família" alone never matches, so the "Bolsa Família" and "Saúde
   da Família" programmes cannot.
2. Each theme (`THEMES`) is a list of phrases matched as whole words. "desarmamento" is not
   "armamento".
3. The arms theme does not count in a segment that names the municipal guard or the police:
   arming the guarda municipal is a local-security proposal, not armed self-defence.

The phrases were written before any platform was read, from the planner's list ("ideologia
de gênero", "Escola sem Partido", "família tradicional", "valores cristãos", "doutrinação",
"kit gay", "aborto", "armamento", "anticomunis-", "conservador") and close variants.
"""

from __future__ import annotations

import re
import unicodedata

# Theme -> phrases on folded text (regular expressions; whole words added by `_words`).
THEMES: dict[str, tuple[str, ...]] = {
    "gender": (
        r"ideologias? de generos?",
        r"kit gay",
        r"(?:erotizacao|sexualizacao) (?:precoce|infantil|de criancas|das criancas)",
    ),
    "school": (
        r"escola sem partido",
        r"doutrinac(?:ao|oes)",
        r"doutrinar",
    ),
    "family_religion": (
        r"familias? tradicional(?:is)?",
        r"defesa da familia",
        r"(?:valores|principios) (?:judaico )?cristaos",
        r"deus patria (?:e )?familia",
        r"deus acima de todos",
    ),
    "abortion": (
        r"abortos?",
        r"(?:defesa|direito) da vida desde a concepcao",
    ),
    "arms": (
        r"armamentos?",
        r"(?:porte|posse) de armas?",
        r"legitima defesa",
        r"cidadaos? armados?",
    ),
    "anticommunism": (
        r"anticomunis\w*",
        r"comunismo",
        r"marxismo cultural",
        r"ameaca comunista",
    ),
    "conservative": (r"conservador(?:a|as|es)?", r"conservadorismo"),
}

# Phrases blanked before the themes are matched: they look like a theme and are not one.
NOT_THEMES: tuple[str, ...] = (
    r"partido comunista",
    r"(?:tratamento|manejo|cirurgia) conservador(?:a|as|es)?",
    r"conservador(?:a|as|es)? restaurador(?:a|as|es)?",
    r"restaurador(?:a|as|es)? conservador(?:a|as|es)?",
    r"abortos? (?:legal|legais|seguro|previsto em lei|nos casos previstos em lei)",
)

# A segment naming the municipal guard or the police: the arms theme does not count there.
SECURITY_FORCES = (
    r"guardas? (?:civil |civis )?municipa(?:l|is)|gcm|policias?|policiais|forcas de seguranca"
)


def _words(pattern: str) -> str:
    return rf"(?<![a-z0-9])(?:{pattern})(?![a-z0-9])"


_THEMES = {t: re.compile("|".join(_words(p) for p in ps)) for t, ps in THEMES.items()}
_NOT_THEMES = re.compile("|".join(_words(p) for p in NOT_THEMES))
_FORCES = re.compile(_words(SECURITY_FORCES))
_NOT_WORD = re.compile(r"[^a-z0-9]+")


def fold(text: str) -> str:
    """Accents removed, lower case, non-alphanumerics as single spaces, stripped."""
    plain = unicodedata.normalize("NFKD", text)
    plain = "".join(c for c in plain if not unicodedata.combining(c)).lower()
    return _NOT_WORD.sub(" ", plain).strip()


def themes(segment: str) -> list[str]:
    """The culture-war themes a segment carries, in `THEMES` order (empty if none)."""
    text = _NOT_THEMES.sub(" ", fold(segment))
    found = [t for t, rx in _THEMES.items() if rx.search(text)]
    if "arms" in found and _FORCES.search(text):
        found.remove("arms")
    return found


def is_culture_war(segment: str) -> bool:
    """True if the segment carries at least one culture-war theme."""
    return bool(themes(segment))
