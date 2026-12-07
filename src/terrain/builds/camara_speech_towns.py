"""Towns named in Câmara speech metadata, per deputy and year (idea 0035).

Contract of the output: data/contracts/camara_speech_towns.md. Decisions 0001 and 0011.

Reads the four `camara_speeches` acquires (legislatures 54-57, 2011-2024), the
`municipalities` build and the two exploration lists. For each speech it finds the town
names that come with a state, in the three official forms idea 0035 lists:

- keywords, older years: `..., MUNICÍPIO, UNAÍ, MG.` (the word, the name, the state);
- keywords, recent years: `Alegrete (RS)`;
- summaries: `no Município de São Miguel do Iguaçu, Estado do Paraná` and
  `no Município gaúcho de Passo Fundo`.

The state comes from its code, its name or its adjective (`gaúcho` = RS). A name is matched
to an IBGE code only by exact equality, within the state, after
`terrain.builds.municipalities.normalise_name` (no accents, case or hyphens). "MUNICÍPIO"
with no state after it is a subject heading and is not counted.

Exploration-half rows only: a town outside both exploration lists is never written
anywhere, and the build creates no sealed folder. The manifest notes count, per year, the
speeches with a town and state and the share of those matched (gate g2 of idea 0035):
measurement counts over all speeches, never attached to any shock.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import polars as pl

from terrain.builds import cell_outcomes, municipalities, place_outcomes, polling_place_tenure
from terrain.builds.cell_outcomes import _upload
from terrain.builds.municipalities import normalise_name
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build", "town_mentions"]

DATASET = "camara_speech_towns"
LEGISLATURES = (54, 55, 56, 57)
YEARS = (2011, 2024)
MAX_SHARE = 0.01  # rows that cannot be used stop the build above this share
TOP_UNMATCHED = 10  # most frequent unmatched (state, name) strings in the notes

CODE_MODULES = (
    Path(__file__),
    Path(municipalities.__file__),
    Path(place_outcomes.__file__),
    Path(polling_place_tenure.__file__),
    Path(cell_outcomes.__file__),
)

SPEECHES_FILE = "/speeches.parquet"
MUNICIPALITIES_FILE = "/municipalities.parquet"
SPEECH_TYPES: dict[str, Any] = {
    "deputy_id": pl.Int64,
    "legislature": pl.Int64,
    "dt_start": pl.Utf8,
    "event_id": pl.Utf8,
    "phase": pl.Utf8,
    "speech_type": pl.Utf8,
    "year": pl.Int64,
    "keywords": pl.Utf8,
    "summary": pl.Utf8,
}
TOWNS_SCHEMA: dict[str, Any] = {
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "speeches": pl.Int64,
}
DEPUTY_YEARS_SCHEMA: dict[str, Any] = {
    "deputy_id": pl.Int64,
    "year": pl.Int64,
    "speeches": pl.Int64,
}
TOWNS = "towns.parquet"
DEPUTY_YEARS = "deputy_years.parquet"

# --- States

STATE_NAMES = {
    "AC": "Acre",
    "AL": "Alagoas",
    "AP": "Amapá",
    "AM": "Amazonas",
    "BA": "Bahia",
    "CE": "Ceará",
    "DF": "Distrito Federal",
    "ES": "Espírito Santo",
    "GO": "Goiás",
    "MA": "Maranhão",
    "MT": "Mato Grosso",
    "MS": "Mato Grosso do Sul",
    "MG": "Minas Gerais",
    "PA": "Pará",
    "PB": "Paraíba",
    "PR": "Paraná",
    "PE": "Pernambuco",
    "PI": "Piauí",
    "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul",
    "RO": "Rondônia",
    "RR": "Roraima",
    "SC": "Santa Catarina",
    "SP": "São Paulo",
    "SE": "Sergipe",
    "TO": "Tocantins",
}
STATE_BY_NAME = {normalise_name(name): uf for uf, name in STATE_NAMES.items()}
# Longest first, so "MATO GROSSO DO SUL" is tried before "MATO GROSSO".
_STATE_KEYS = sorted(STATE_BY_NAME, key=len, reverse=True)

# The adjective of each state, as it follows "Município" (masculine singular). Normalised
# like names, so "sul-mato-grossense" is "SUL MATO GROSSENSE".
STATE_ADJECTIVES = {
    normalise_name(adj): uf
    for adj, uf in (
        ("acreano", "AC"),
        ("alagoano", "AL"),
        ("amapaense", "AP"),
        ("amazonense", "AM"),
        ("baiano", "BA"),
        ("cearense", "CE"),
        ("capixaba", "ES"),
        ("espírito-santense", "ES"),
        ("goiano", "GO"),
        ("maranhense", "MA"),
        ("mato-grossense", "MT"),
        ("sul-mato-grossense", "MS"),
        ("mineiro", "MG"),
        ("paraense", "PA"),
        ("paraibano", "PB"),
        ("paranaense", "PR"),
        ("pernambucano", "PE"),
        ("piauiense", "PI"),
        ("fluminense", "RJ"),
        ("potiguar", "RN"),
        ("norte-rio-grandense", "RN"),
        ("gaúcho", "RS"),
        ("sul-rio-grandense", "RS"),
        ("rondoniense", "RO"),
        ("roraimense", "RR"),
        ("catarinense", "SC"),
        ("paulista", "SP"),
        ("sergipano", "SE"),
        ("tocantinense", "TO"),
    )
}

# --- The parser

_UPPER = "A-ZÀ-ÖØ-Þ"
_LETTERS = r"[^\W\d_]"
# A capitalised word, which may carry hyphenated or apostrophe parts: Embu-Guaçu, Sant'Ana,
# Pau-d'Arco.
_WORD = rf"[{_UPPER}]{_LETTERS}*(?:[-'’]{_LETTERS}+)*"
# Words joined by spaces, by de/da/do/das/dos/del, or by d' glued to the next word
# (Santa Bárbara d'Oeste). "e" never joins: "Município de A e B" is two towns.
_NAME = rf"{_WORD}(?:(?:\s+(?:d[aeo]s?|del)\s+|\s+d['’]|\s+){_WORD})*"
_MUNICIPIO = r"(?i:munic[íi]pio)"
_OF = r"(?:d[aeo]s?)"
# "Município de X" followed by its state: ", (no|na) Estado de Y", " (UF)", ", UF", "-UF" or
# "/UF". The text after "Estado de" is read by `_state_at`.
_SUMMARY_NAMED = re.compile(
    rf"{_MUNICIPIO}\s+{_OF}\s+(?P<name>{_NAME})"
    rf"(?:\s*,\s*(?:(?i:n[oa])\s+)?(?i:estado)\s+(?:{_OF}\s+)?(?P<rest>[^,;.()]*)"
    rf"|\s*\((?P<paren>[A-Z]{{2}})\)"
    rf"|\s*,\s*(?P<comma>[A-Z]{{2}})(?![{_UPPER}a-zà-ÿ])"
    rf"|\s*[-/]\s*(?P<dash>[A-Z]{{2}})(?![{_UPPER}a-zà-ÿ]))"
)
# "Município gaúcho de X": the adjective names the state.
_SUMMARY_ADJECTIVE = re.compile(
    rf"{_MUNICIPIO}\s+(?P<adj>{_LETTERS}+(?:-{_LETTERS}+)*)\s+{_OF}\s+(?P<name>{_NAME})"
)
_KEYWORD_SPLIT = re.compile(r"[,;\r\n]+")
_KEYWORD_PAREN = re.compile(r"^(?P<name>.+?)\s*\((?P<uf>[A-Z]{2})\)$")
_KEYWORD_PREFIX = re.compile(rf"^{_MUNICIPIO}\s+{_OF}\s+")
_UF_SUFFIX = re.compile(r"[-/](?P<uf>[A-Z]{2})$")


def _state_at(text: str) -> str | None:
    """The state whose name starts `text` (as a whole word), or None."""
    norm = normalise_name(text)
    for key in _STATE_KEYS:
        if norm == key or norm.startswith(key + " "):
            return STATE_BY_NAME[key]
    return None


def _state_token(token: str) -> str | None:
    """A keyword token that is a state: its code (`MG`) or its name (`MINAS GERAIS`)."""
    norm = normalise_name(token)
    if norm in STATE_NAMES:
        return norm
    return STATE_BY_NAME.get(norm)


def _keyword_tokens(keywords: str) -> list[str]:
    return [t.strip().rstrip(".").strip() for t in _KEYWORD_SPLIT.split(keywords) if t.strip()]


def keyword_mentions(keywords: str) -> set[tuple[str, str]]:
    """(normalised name, state) pairs in the keywords, in both official forms."""
    found: set[tuple[str, str]] = set()
    tokens = _keyword_tokens(keywords)
    # Older form: MUNICÍPIO, <name>, <state>. A name with no state after it is not counted.
    for i, tok in enumerate(tokens[:-2]):
        if normalise_name(tok) != "MUNICIPIO":
            continue
        uf = _state_token(tokens[i + 2])
        name = normalise_name(tokens[i + 1])
        if uf and name and name not in STATE_NAMES:  # a code where the name should be
            found.add((name, uf))
    # Recent form: <name> (<state code>).
    for tok in tokens:
        m = _KEYWORD_PAREN.match(tok)
        if m and m.group("uf") in STATE_NAMES:
            name = normalise_name(_KEYWORD_PREFIX.sub("", m.group("name")))
            if name:
                found.add((name, m.group("uf")))
    return found


def summary_mentions(summary: str) -> set[tuple[str, str]]:
    """(normalised name, state) pairs in the summary, in both official forms."""
    found: set[tuple[str, str]] = set()
    for m in _SUMMARY_NAMED.finditer(summary):
        name = m.group("name")
        if m.group("rest") is not None:
            uf = _state_at(m.group("rest"))
        else:
            uf = m.group("paren") or m.group("comma") or m.group("dash")
        if uf in STATE_NAMES:
            found.add((normalise_name(name), uf))
    for m in _SUMMARY_ADJECTIVE.finditer(summary):
        uf = STATE_ADJECTIVES.get(normalise_name(m.group("adj")))
        if uf is None:
            continue
        name = m.group("name")
        suffix = _UF_SUFFIX.search(name)  # "Passo Fundo-RS": the code is not the name
        if suffix and suffix.group("uf") in STATE_NAMES:
            name = name[: suffix.start()]
        found.add((normalise_name(name), uf))
    return found


def town_mentions(keywords: str, summary: str) -> set[tuple[str, str]]:
    """Every (normalised name, state) a speech's keywords or summary give a town with."""
    return {(n, uf) for n, uf in keyword_mentions(keywords) | summary_mentions(summary) if n}


# --- Hashing


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    spec = f"legislatures={LEGISLATURES};years={YEARS};max_share={MAX_SHARE}"
    return content_hash(shas, ",".join(split_shas), spec, *sources)


# --- Reading


def read_speeches(path: Path) -> pl.DataFrame:
    """The columns of one `camara_speeches` file the build uses, typed."""
    schema = pl.read_parquet_schema(path)
    missing = [c for c in SPEECH_TYPES if c not in schema]
    if missing:
        raise BuildError(f"{path.name} lacks {len(missing)} columns the build needs: {missing}")
    frame = pl.read_parquet(path, columns=list(SPEECH_TYPES))
    try:
        return frame.select([pl.col(c).cast(t) for c, t in SPEECH_TYPES.items()])
    except pl.exceptions.PolarsError as err:
        raise BuildError(f"{path.name}: a cell cannot be read as its type") from err


def town_key(munis: pl.DataFrame) -> dict[tuple[str, str], str]:
    """(normalised IBGE name, state) -> 7-digit IBGE code. Stops if a key repeats."""
    for col in ("cd_ibge", "uf", "name_ibge"):
        if col not in munis.columns:
            raise BuildError(f"municipalities lacks the column {col}")
    key: dict[tuple[str, str], str] = {}
    for code, uf, name in munis.select("cd_ibge", "uf", "name_ibge").iter_rows():
        k = (normalise_name(str(name)), str(uf).strip().upper())
        if k in key:
            raise BuildError("municipalities: two towns share a state and a normalised name")
        key[k] = str(code)
    return key


def check_speeches(speeches: pl.DataFrame) -> tuple[pl.DataFrame, int, int]:
    """Drop rows with no deputy or a year outside 2011-2024, and exact duplicates.

    Above MAX_SHARE of the rows, the bad rows stop the build (profile
    `camara_speech_towns_key`). Returns the rows kept, the bad rows and the duplicates.
    """
    bad = (
        pl.col("deputy_id").is_null()
        | pl.col("year").is_null()
        | ~pl.col("year").is_between(*YEARS)
    ).fill_null(True)
    flagged = speeches.with_columns(bad.alias("_bad"))
    n_bad = int(flagged["_bad"].sum())
    if speeches.height and n_bad / speeches.height > MAX_SHARE:
        period = (
            pl.when(pl.col("year").is_between(1900, 2100))
            .then(pl.col("year").cast(pl.Utf8))
            .otherwise(pl.lit("all"))
        )
        grouped = flagged.group_by(period.alias("p"), pl.col("_bad")).len()
        write_profile(
            "camara_speech_towns_key",
            {
                (r["p"], "out_of_range" if r["_bad"] else "ok"): int(r["len"])
                for r in grouped.iter_rows(named=True)
            },
        )
        raise BuildError(
            f"{n_bad} of {speeches.height} speeches have no deputy or a year outside "
            f"{YEARS[0]}-{YEARS[1]} (more than {MAX_SHARE:.0%})"
        )
    kept = flagged.filter(~pl.col("_bad")).drop("_bad")
    unique = kept.unique(maintain_order=True)
    return unique, n_bad, kept.height - unique.height


# --- Matching and the tables


def match(
    speeches: pl.DataFrame, key: dict[tuple[str, str], str]
) -> tuple[list[tuple[int, str, int]], dict[int, Counter[str]], Counter[tuple[str, str]]]:
    """Matched (deputy, IBGE code, year) per speech, counts per year, unmatched strings.

    Per year: `speeches`, `with_town_state` (at least one name with a state), `matched` (at
    least one of them matched), `strings` and `strings_matched` (distinct pairs per speech).
    """
    mentions: list[tuple[int, str, int]] = []
    per_year: dict[int, Counter[str]] = {}
    unmatched: Counter[tuple[str, str]] = Counter()
    for deputy, year, keywords, summary in speeches.select(
        "deputy_id", "year", "keywords", "summary"
    ).iter_rows():
        counts = per_year.setdefault(int(year), Counter())
        counts["speeches"] += 1
        found = town_mentions(keywords or "", summary or "")
        if not found:
            continue
        counts["with_town_state"] += 1
        codes = set()
        for pair in found:
            counts["strings"] += 1
            code = key.get(pair)
            if code is None:
                unmatched[(pair[1], pair[0])] += 1
            else:
                counts["strings_matched"] += 1
                codes.add(code)
        if codes:
            counts["matched"] += 1
        mentions.extend((int(deputy), code, int(year)) for code in sorted(codes))
    return mentions, per_year, unmatched


def towns_table(mentions: list[tuple[int, str, int]], explore: frozenset[str]) -> pl.DataFrame:
    """One row per (deputy, exploration-half town, year): the speeches naming the town."""
    frame = pl.DataFrame(
        mentions, schema={"deputy_id": pl.Int64, "cd_ibge": pl.Utf8, "year": pl.Int64}, orient="row"
    )
    out = (
        frame.filter(pl.col("cd_ibge").is_in(sorted(explore)))
        .group_by("deputy_id", "cd_ibge", "year")
        .len()
        .rename({"len": "speeches"})
    )
    return out.select([pl.col(c).cast(t) for c, t in TOWNS_SCHEMA.items()]).sort(
        "deputy_id", "cd_ibge", "year"
    )


def deputy_years(speeches: pl.DataFrame) -> pl.DataFrame:
    """Speeches per deputy and year (all speeches; no town)."""
    out = speeches.group_by("deputy_id", "year").len().rename({"len": "speeches"})
    return out.select([pl.col(c).cast(t) for c, t in DEPUTY_YEARS_SCHEMA.items()]).sort(
        "deputy_id", "year"
    )


def check_outputs(towns: pl.DataFrame, dy: pl.DataFrame, explore: frozenset[str]) -> None:
    if towns.columns != list(TOWNS_SCHEMA) or dy.columns != list(DEPUTY_YEARS_SCHEMA):
        raise BuildError("an output's columns differ from the contract")
    if towns.select(pl.struct("deputy_id", "cd_ibge", "year").is_duplicated().any()).item():
        raise BuildError("towns: a deputy, town and year appear twice")
    if not towns["cd_ibge"].is_in(sorted(explore)).all():
        raise BuildError("towns: a town outside the exploration half")
    if dy.select(pl.struct("deputy_id", "year").is_duplicated().any()).item():
        raise BuildError("deputy_years: a deputy and year appear twice")


def _share(part: int, whole: int) -> str:
    return f"{part / whole:.4f}" if whole else "n/a"


def notes(
    *,
    read: int,
    bad: int,
    duplicates: int,
    per_year: dict[int, Counter[str]],
    unmatched: Counter[tuple[str, str]],
    mentions: int,
    towns: pl.DataFrame,
) -> str:
    parts = [
        f"speeches read={read}",
        f"no deputy or year outside {YEARS[0]}-{YEARS[1]}={bad}",
        f"exact duplicates dropped={duplicates}",
    ]
    total: Counter[str] = Counter()
    for year in sorted(per_year):
        c = per_year[year]
        total.update(c)
        parts.append(
            f"{year}: speeches={c['speeches']}, with_town_state={c['with_town_state']} "
            f"({_share(c['with_town_state'], c['speeches'])}), matched={c['matched']} "
            f"({_share(c['matched'], c['with_town_state'])} of with_town_state), "
            f"strings={c['strings']}, strings_matched={c['strings_matched']}"
        )
    parts.append(
        f"all years: speeches={total['speeches']}, with_town_state={total['with_town_state']} "
        f"({_share(total['with_town_state'], total['speeches'])}), matched={total['matched']} "
        f"({_share(total['matched'], total['with_town_state'])} of with_town_state, gate g2), "
        f"strings={total['strings']}, strings_matched={total['strings_matched']} "
        f"({_share(total['strings_matched'], total['strings'])})"
    )
    top = ", ".join(f"{uf} {name}={n}" for (uf, name), n in unmatched.most_common(TOP_UNMATCHED))
    parts.append(f"top unmatched: {top or 'none'}")
    parts.append(
        f"matched (speech, town) pairs={mentions}; exploration-half rows={towns.height}, "
        f"speeches in them={int(towns['speeches'].sum())}"
    )
    return "; ".join(parts)


# --- Build


def build(
    store: Store,
    speech_manifests: list[dict[str, Any]],
    municipalities_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `towns.parquet` and `deputy_years.parquet` into `<derived_root><hash>/`.

    The caller writes the manifest when `status` is `created`. Everything is built and checked
    locally; nothing is uploaded unless every check has passed, and no sealed folder is
    created or read.
    """
    names = sorted(str(m.get("dataset")) for m in speech_manifests)
    expected = [f"camara_speeches_{n}" for n in LEGISLATURES]
    if names != expected:
        raise BuildError(f"expected the acquires {expected}, got {names}")
    explore, split_shas = read_lists(store)
    speech_entries = [_file(m, SPEECHES_FILE) for m in speech_manifests]
    muni_entry = _file(municipalities_manifest, MUNICIPALITIES_FILE)
    hashed = input_hash([*speech_entries, muni_entry], split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    frames = []
    for e in speech_entries:
        path = _fetch(store, e, tmp_dir)
        try:
            frames.append(read_speeches(path))
        finally:
            path.unlink(missing_ok=True)
    raw = pl.concat(frames)
    if raw.height == 0:
        raise BuildError("camara_speeches holds no rows")
    muni_path = _fetch(store, muni_entry, tmp_dir)
    try:
        key = town_key(pl.read_parquet(muni_path))
    finally:
        muni_path.unlink(missing_ok=True)

    speeches, bad, duplicates = check_speeches(raw)
    mentions, per_year, unmatched = match(speeches, key)
    towns = towns_table(mentions, explore)
    dy = deputy_years(speeches)
    check_outputs(towns, dy, explore)
    text = notes(
        read=raw.height,
        bad=bad,
        duplicates=duplicates,
        per_year=per_year,
        unmatched=unmatched,
        mentions=len(mentions),
        towns=towns,
    )

    out_dir = tmp_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    local: list[Path] = []
    for name, frame in ((TOWNS, towns), (DEPUTY_YEARS, dy)):
        dest = out_dir / name
        frame.write_parquet(dest)
        local.append(dest)

    # Every check has passed. The manifest is the caller's last step.
    files = [_upload(store, derived_prefix + p.name, p) for p in local]
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME for m in [*speech_manifests, municipalities_manifest]
        ],
        notes=text,
        code_commit=code_commit,
        created_at=created_at,
    )
