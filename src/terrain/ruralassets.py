"""Rural land or cattle in a candidate's declared assets: the rule-based measure (idea 0017).

A candidacy's assets come from TSE's `bem_candidato_<year>.zip`, one row per declared item with
a type code (`CD_TIPO_BEM_CANDIDATO`), a free text (`DS_BEM_CANDIDATO`) and a value in reais
(`VR_BEM_CANDIDATO`). The text is used in memory only: it never reaches an output, a note or
an exception message (`data/contracts/candidate_rural_assets.md`).

Two rules, both fixed here before any outcome was read (planner, under Gabriel's delegation of
2026-12-03):

- **Main rule** (`is_rural_item`): the item is type 14 "Terra nua" (from 2012; in 2008 every
  item is type 99), or its normalised text matches `RURAL_PATTERN` after the phrases in
  `NOT_RURAL_PHRASES` are removed, and its type is not one of `NEVER_RURAL_TYPES` (vehicles,
  apartments, shops, deposits, funds, shares and other financial items).
- **Alternative rule** of Caldeira, Moreira and Silva (2023, Revista Brasileira de Ciência
  Política 42) (`is_cms_item`): the text holds one of their words ("fazenda", "gado", "sítio",
  "agropecuária"), any type. A candidacy is ruralist under their rule if its occupation is one
  of `CMS_OCCUPATIONS` or such items sum to more than `CMS_VALUE` reais. The paper lists the
  words "such as"; these four are the ones it names.
"""

from __future__ import annotations

import re
import unicodedata

TERRA_NUA = 14
TERRA_NUA_FROM = 2012  # the 2008 file codes every item as 99 "Outros bens e direitos"

# Type codes whose items are never rural land or cattle under the main rule, whatever their
# text says (a share in "Agropecuária X Ltda", a loan "crédito rural", a pick-up truck).
# Codes as in the 2012-2024 files (the same codes and labels every year).
NEVER_RURAL_TYPES = frozenset(
    {
        11,  # Apartamento
        15,  # Sala ou conjunto
        18,  # Loja
        21,  # Veículo automotor terrestre
        22,  # Aeronave
        23,  # Embarcação
        25,  # Jóia, quadro, objeto de arte
        26,  # Linha telefônica
        31,  # Ações
        32,  # Quotas ou quinhões de capital
        39,  # Outras participações societárias
        41,  # Caderneta de poupança
        45,  # Aplicação de renda fixa
        46,  # Ouro, ativo financeiro
        49,  # Outras aplicações e investimentos
        51,  # Crédito decorrente de empréstimo
        52,  # Crédito decorrente de alienação
        54,  # Poupança para construção ou aquisição de bem imóvel
        59,  # Outros créditos e poupança vinculados
        61,  # Depósito bancário em conta corrente no país
        62,  # Depósito bancário em conta corrente no exterior
        63,  # Dinheiro em espécie, moeda nacional
        64,  # Dinheiro em espécie, moeda estrangeira
        69,  # Outros depósitos à vista e numerário
        71,  # Fundo de curto prazo
        72,  # Fundo de longo prazo
        73,  # Fundo de investimento imobiliário
        74,  # Fundos de ações e outros
        79,  # Outros fundos
        92,  # Título de clube
        95,  # Consórcio não contemplado
        96,  # Leasing
        97,  # VGBL
    }
)

# Words and phrases that mark rural land, farm area or cattle, matched on whole words of the
# normalised text (upper case, no accents, every other character a single space).
_LAND = (
    r"FAZENDAS?",
    r"SITIOS?",
    r"GLEBAS?",
    r"TERRA NUA",
    r"RURAL",  # imóvel, propriedade, área, lote, terreno, chácara or zona rural
    r"RURAIS",
    r"HECTARES?",
    r"ALQUEIRES?",
    r"\d+ HAS?",  # "10 HA", "10,5 HA" (normalised to "10 5 HA"), "10HA" (see _split_units)
)
_HERD = (
    r"GADO",
    r"BOVINOS?",
    r"BOVINAS?",
    r"REBANHOS?",
    r"SEMOVENTES?",
    r"NOVILHAS?",
    r"NOVILHOS?",
    r"BEZERR[OA]S?",
    r"GARROTES?",
    r"VACAS?",
    r"BOIS?",
)
RURAL_PATTERN = re.compile(r"\b(?:" + "|".join(_LAND + _HERD) + r")\b")

# Phrases removed before matching: places and financial items that hold a rural word.
NOT_RURAL_PHRASES = (
    "FAZENDA RIO GRANDE",  # a city in Paraná
    "SITIO CERCADO",  # a district of Curitiba
    "CREDITO RURAL",
    "CEDULA RURAL",
    "CEDULA DE PRODUTO RURAL",
    "CEDULA DE CREDITO RURAL",
    "SINDICATO RURAL",
    "SINDICATO DOS TRABALHADORES RURAIS",
    "COOPERATIVA RURAL",
    "BANCO RURAL",
    "SEGURO RURAL",
    "FINANCIAMENTO RURAL",
    "PRODUTOR RURAL",
    "PRODUTORES RURAIS",
    "TRABALHADOR RURAL",
    "TRABALHADORES RURAIS",
    "ELETRIFICACAO RURAL",
    "RUA FAZENDA",
    "AVENIDA FAZENDA",
    "RUA SITIO",
)

# The alternative rule (Caldeira, Moreira and Silva 2023).
CMS_PATTERN = re.compile(r"\b(?:FAZENDAS?|GADO|SITIOS?|AGROPECUARIAS?)\b")
CMS_OCCUPATIONS = frozenset({"234", "601", "602", "606"})
CMS_VALUE = 500_000.0  # reais, nominal

_NON_WORD = re.compile(r"[^A-Z0-9]+")
_UNITS = re.compile(r"(\d)(HAS?|HECTARES?|ALQUEIRES?)\b")


def normalise(text: str | None) -> str:
    """Upper case, accents removed, every run of other characters one space, trimmed."""
    if not text:
        return ""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    spaced = _NON_WORD.sub(" ", plain.upper()).strip()
    return _UNITS.sub(r"\1 \2", spaced)


def _without_phrases(text: str) -> str:
    out = f" {text} "
    for phrase in NOT_RURAL_PHRASES:
        out = out.replace(f" {phrase} ", " ")
    return out.strip()


def keyword_match(text: str | None) -> bool:
    """The text names rural land, farm area or cattle (main rule's words)."""
    return bool(RURAL_PATTERN.search(_without_phrases(normalise(text))))


def is_rural_item(year: int, type_code: int | None, text: str | None) -> bool:
    """The main rule for one declared item."""
    if type_code == TERRA_NUA and year >= TERRA_NUA_FROM:
        return True
    if type_code in NEVER_RURAL_TYPES:
        return False
    return keyword_match(text)


def is_cms_item(text: str | None) -> bool:
    """An item counted by the alternative rule (any type)."""
    return bool(CMS_PATTERN.search(normalise(text)))


def parse_value(text: str | None) -> float | None:
    """Reais from the TSE value text ("1234,56", no thousands separator); None if it cannot
    be read or is below 0."""
    if text is None:
        return None
    raw = text.strip()
    if not re.fullmatch(r"-?\d+(,\d+)?", raw):
        return None
    value = float(raw.replace(",", "."))
    return value if value >= 0 else None
