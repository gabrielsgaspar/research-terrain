"""Build the religious-organization panel: openings, closings and stock per municipality and
year, split by half (idea 0022).

Contract of the output: data/contracts/religious_org_panel.md. Decisions 0003 and 0011.

Inputs: the `receita_cnpj_religious` acquire (religious establishments of one CNPJ snapshot,
written by `terrain.cnpj`, and the Receita's municipality table), the built `municipalities`
table, `ibge_population_annual` and `ibge_census_religion_2022` (SIDRA table 9537).

The Receita gives each establishment a 4-digit municipality code of its own. A code is matched
to the IBGE code whose name (no accents, case, hyphens or apostrophes) and state are the
same; the state of a code is the one most of its establishments give. Names the Receita
spells differently, or of towns renamed since, are in NAME_VARIANTS (reviewed by the planner
under Gabriel's delegation of 2026-12-03). An establishment abroad (state EX or code 9707) is
left out and counted.

Two tables, each one row per municipality of `municipalities` (and year):
- `town_year.parquet`: establishments opened (by their data de início), closed (situação 08,
  by its date) and in the stock at the end of the year, all and by kind, and the population.
- `town.parquet`: the Censo 2022 religion counts (persons aged 10 or more) and the stock of
  2022, for the measure's validation (rule k2a of campaign 0023).
A municipality that no Receita code matches has null counts, never zeros.

Rows of exploration-half municipalities (both exploration lists) go to the derived folder;
every other row goes to a sealed folder this build only creates in and never reads. No CNPJ
hash, name or other text of an establishment is written: counts only.
"""

from __future__ import annotations

import gzip
import io
import json
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import polars as pl

import terrain.cnpj as cnpj_acquire
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "religious_org_panel"
FIRST_YEAR = 1995  # first year of town_year; the stock counts every earlier opening too
MIN_YEAR = 1800  # an opening or closing date before this is out of range
ABROAD_UF, ABROAD_CODE = "EX", "9707"
MAX_UNMATCHED = 0.01  # share of the (not abroad) establishments whose code matches no town
MAX_INCONSISTENT = 0.01  # share whose state differs from the matched town's
MAX_BAD_DATES = 0.01  # share of openings (or of closings) with no usable date
MIN_CENSUS_TOWNS = 5500
CENSUS_YEAR = 2022
RELIGIOUS_NATUREZA = cnpj_acquire.RELIGIOUS_NATUREZA
RELIGIOUS_CNAE = cnpj_acquire.RELIGIOUS_CNAE
CLOSED = "08"  # situação cadastral "baixada"
# SIDRA 9537, classification 133 (religião): category -> column.
RELIGIONS = {
    "95278": "persons10_2022",
    "95263": "catholic_2022",
    "95277": "evangelical_2022",
    "2826": "spiritist_2022",
    "2827": "umbanda_candomble_2022",
}

# Reviewed (state, normalised Receita name) -> IBGE code, for names that match no IBGE name of
# the state: spellings (Parati, Brasópolis, ...) and towns renamed since. Listed from the
# Receita's 2026-11 table against the IBGE list on 2026-12-03: each is the one IBGE town of
# the state that no Receita name matched. Reviewed by the planner under Gabriel's delegation of
# 2026-12-03.
NAME_VARIANTS: dict[tuple[str, str], str] = {
    ("MA", "GOVERNADOR EDISON LOBAO"): "2104552",  # renamed Ribeirãozinho do Maranhão
    ("RR", "SAO LUIZ"): "1400605",  # São Luiz do Anauá
    ("TO", "FORTALEZA DO TABOCAO"): "1708254",  # renamed Tabocão
    ("PA", "ELDORADO DOS CARAJAS"): "1502954",  # Eldorado do Carajás
    ("PA", "SANTA ISABEL DO PARA"): "1506500",  # Santa Izabel do Pará
    ("RN", "ARES"): "2401206",  # Arez
    ("RN", "BOA SAUDE"): "2405306",  # renamed Januário Cicco
    ("BA", "MUQUEM DE SAO FRANCISCO"): "2922250",  # Muquém do São Francisco
    ("SE", "AMPARO DE SAO FRANCISCO"): "2800100",  # Amparo do São Francisco
    ("MG", "AMPARO DA SERRA"): "3102506",  # Amparo do Serra
    ("MG", "BRASOPOLIS"): "3108909",  # Brazópolis
    ("RJ", "PARATI"): "3303807",  # Paraty
    ("SC", "BALNEARIO DE PICARRAS"): "4212809",  # Balneário Piçarras
    ("RS", "SANTANA DO LIVRAMENTO"): "4317103",  # Sant'Ana do Livramento
    ("MT", "SANTO ANTONIO DO LEVERGER"): "5107800",  # Santo Antônio de Leverger
    ("TO", "COUTO DE MAGALHAES"): "1706001",  # Couto Magalhães
    ("TO", "SAO VALERIO DA NATIVIDADE"): "1720499",  # renamed São Valério
}

MUNICIPALITY_COLUMNS = ("cd_ibge", "uf", "name_ibge")
POPULATION_COLUMNS = ("ano", "id_municipio", "populacao")
ESTABLISHMENT_COLUMNS = (
    "matriz_filial",
    "situacao",
    "data_situacao",
    "data_inicio",
    "cnae_principal",
    "cnae_9491_secundaria",
    "uf",
    "municipio_rf",
    "natureza",
)
COUNT_KINDS = ("all", "matriz", "natureza_3220", "cnae_9491")
TOWN_YEAR_SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "year": pl.Int64,
    "covered": pl.Boolean,
    **{f"opened_{k}": pl.Int64 for k in COUNT_KINDS},
    "closed_all": pl.Int64,
    "stock_all": pl.Int64,
    "population": pl.Int64,
}
TOWN_SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "covered": pl.Boolean,
    **{c: pl.Int64 for c in RELIGIONS.values()},
    "evangelical_share_2022": pl.Float64,
    "catholic_share_2022": pl.Float64,
    "population_2022": pl.Int64,
    "stock_2022": pl.Int64,
}
OUTPUTS = ("town_year.parquet", "town.parquet")

# Every module whose code decides what this build writes: this file and the acquire that wrote
# the establishments (its columns and codes).
CODE_MODULES = (Path(__file__), Path(cnpj_acquire.__file__))


# --- Municipality codes ---------------------------------------------------------------


def norm(name: str) -> str:
    """A name without accents, case, hyphens or apostrophes, single-spaced."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    s = s.upper().replace("-", " ").replace("'", " ").replace("`", " ")
    return " ".join(s.split())


def code_states(est: pl.DataFrame) -> dict[str, str]:
    """Receita code -> the state most of its establishments give (ties: the first letters)."""
    counts = (
        est.group_by("municipio_rf", "uf")
        .len()
        .sort(["municipio_rf", "len", "uf"], descending=[False, True, False])
    )
    return dict(counts.group_by("municipio_rf", maintain_order=True).first().select(
        "municipio_rf", "uf"
    ).iter_rows())  # fmt: skip


def crosswalk(
    municipios: list[tuple[str, str]],
    states: dict[str, str],
    munis: pl.DataFrame,
    variants: dict[tuple[str, str], str] = NAME_VARIANTS,
) -> tuple[dict[str, str], Counter[str]]:
    """Receita code -> IBGE code, and counts of how codes were matched.

    A code matches the IBGE town of its state with the same normalised name, else its entry in
    `variants`. A code with no establishment has no state: it matches only a name (or variant)
    that one town (or entry) in the country has. Stops if two codes match one town.
    """
    by_name: dict[str, list[tuple[str, str]]] = {}
    for cd, uf, name in munis.select(MUNICIPALITY_COLUMNS).iter_rows():
        by_name.setdefault(norm(name), []).append((cd, uf))
    variant_names: dict[str, list[str]] = {}
    for (_uf, name), cd in variants.items():
        variant_names.setdefault(name, []).append(cd)
    walk: dict[str, str] = {}
    counts: Counter[str] = Counter()
    for code, raw_name in municipios:
        if code == ABROAD_CODE:
            continue
        name, uf = norm(raw_name), states.get(code)
        towns = [cd for cd, s in by_name.get(name, []) if uf is None or s == uf]
        if len(towns) == 1:
            walk[code] = towns[0]
            counts["by_name"] += 1
            continue
        if not towns:
            if uf is None:
                hit = variant_names.get(name, [])
            else:
                hit = [variants[(uf, name)]] if (uf, name) in variants else []
            if len(hit) == 1:
                walk[code] = hit[0]
                counts["by_variant"] += 1
                continue
        what = "ambiguous" if len(towns) > 1 else "unmatched"
        counts[f"{what}_{'with' if uf is not None else 'without'}_rows"] += 1
    seen: Counter[str] = Counter(walk.values())
    twice = sorted(cd for cd, n in seen.items() if n > 1)
    if twice:
        raise BuildError(f"{len(twice)} IBGE towns are matched by two Receita codes")
    return walk, counts


def locate(
    est: pl.DataFrame, walk: dict[str, str], munis: pl.DataFrame
) -> tuple[pl.DataFrame, dict[str, int]]:
    """The establishments with their `cd_ibge` (abroad ones left out), and the counts.

    Stops, after writing a profile, if more than MAX_UNMATCHED of the establishments match no
    town, or more than MAX_INCONSISTENT give a state other than their town's.
    """
    abroad = (pl.col("uf") == ABROAD_UF) | (pl.col("municipio_rf") == ABROAD_CODE)
    n_abroad = est.filter(abroad).height
    home = est.filter(~abroad)
    table = pl.DataFrame(
        {"municipio_rf": list(walk), "cd_ibge": list(walk.values())},
        schema={"municipio_rf": pl.Utf8, "cd_ibge": pl.Utf8},
    ).join(munis.select("cd_ibge", pl.col("uf").alias("town_uf")), on="cd_ibge", how="left")
    located = home.join(table, on="municipio_rf", how="left")
    unmatched = located.filter(pl.col("cd_ibge").is_null()).height
    total = located.height
    if total and unmatched / total > MAX_UNMATCHED:
        write_profile(
            "receita_municipality",
            [("all", "ok", total - unmatched), ("all", "not_in_reference", unmatched)],
        )
        raise BuildError(
            f"{unmatched} of {total} establishments match no municipality "
            f"(more than {MAX_UNMATCHED:.0%})"
        )
    matched = located.filter(pl.col("cd_ibge").is_not_null())
    inconsistent = matched.filter(pl.col("uf") != pl.col("town_uf")).height
    if matched.height and inconsistent / matched.height > MAX_INCONSISTENT:
        write_profile(
            "receita_municipality_state",
            [("all", "ok", matched.height - inconsistent), ("all", "inconsistent", inconsistent)],
        )
        raise BuildError(
            f"{inconsistent} of {matched.height} establishments give a state other than "
            f"their municipality's (more than {MAX_INCONSISTENT:.0%})"
        )
    counts = {
        "abroad": n_abroad,
        "unmatched": unmatched,
        "inconsistent_state": inconsistent,
        "located": matched.height,
    }
    return matched.drop("town_uf"), counts


# --- Dates ----------------------------------------------------------------------------


def _year(column: str, last_year: int) -> pl.Expr:
    parsed = pl.col(column).str.strptime(pl.Date, "%Y%m%d", strict=False).dt.year()
    return pl.when(parsed.is_between(MIN_YEAR, last_year)).then(parsed).otherwise(None)


def _date_category(column: str, last_year: int) -> pl.Expr:
    text = pl.col(column).fill_null("").str.strip_chars()
    parsed = pl.col(column).str.strptime(pl.Date, "%Y%m%d", strict=False).dt.year()
    return (
        pl.when((text == "") | (text == "0") | (text == "00000000"))
        .then(pl.lit("empty"))
        .when(parsed.is_null())
        .then(pl.lit("unparseable"))
        .when(~parsed.is_between(MIN_YEAR, last_year))
        .then(pl.lit("out_of_range"))
        .otherwise(pl.lit("ok"))
    )


def dated(est: pl.DataFrame, snapshot_year: int) -> tuple[pl.DataFrame, dict[str, int]]:
    """`open_year` and, for closed establishments, `close_year`; stops on too many bad dates.

    A date is usable when it reads as YYYYMMDD in MIN_YEAR..snapshot_year. More than
    MAX_BAD_DATES of the openings, or of the closings, without one stops the build (profile).
    """
    closed = pl.col("situacao") == CLOSED
    out = est.with_columns(
        open_year=_year("data_inicio", snapshot_year),
        close_year=pl.when(closed).then(_year("data_situacao", snapshot_year)).otherwise(None),
        open_cat=_date_category("data_inicio", snapshot_year),
        close_cat=_date_category("data_situacao", snapshot_year),
    )
    checks = {
        "receita_opening_date": out["open_cat"].value_counts(),
        "receita_closing_date": out.filter(closed)["close_cat"].value_counts(),
    }
    counts: dict[str, int] = {}
    for check, vc in checks.items():
        by = {str(c): int(n) for c, n in vc.iter_rows()}
        total, bad = sum(by.values()), sum(n for c, n in by.items() if c != "ok")
        counts[f"{check}_bad"] = bad
        if total and bad / total > MAX_BAD_DATES:
            write_profile(check, [("all", c, n) for c, n in sorted(by.items())])
            raise BuildError(
                f"{bad} of {total} rows have no usable date for {check} "
                f"(more than {MAX_BAD_DATES:.0%})"
            )
    counts["closed_before_opened"] = out.filter(pl.col("close_year") < pl.col("open_year")).height
    return out.drop("open_cat", "close_cat"), counts


# --- Tables -----------------------------------------------------------------------------


def _events(est: pl.DataFrame, year_col: str, name: str, years: list[int]) -> pl.DataFrame:
    """Events of `year_col` per town and year of `years`, those before the first year counted in
    the first year: their running sum over the years is the count up to each year."""
    return (
        est.filter(pl.col(year_col).is_not_null() & (pl.col(year_col) <= years[-1]))
        .with_columns(pl.max_horizontal(pl.col(year_col), pl.lit(years[0])).alias("year"))
        .group_by("cd_ibge", "year")
        .agg(pl.len().cast(pl.Int64).alias(name))
    )


def town_year(
    est: pl.DataFrame,
    munis: pl.DataFrame,
    covered: set[str],
    population: pl.DataFrame,
    years: list[int],
) -> pl.DataFrame:
    """One row per town of `munis` and year of `years` (TOWN_YEAR_SCHEMA)."""
    # Each kind is one boolean per row, summed per town-year. `all` must be a row condition:
    # a bare pl.lit(True) is one value per group, so its sum was 1, not the count (to 2026-12-08).
    kind = {
        "all": pl.col("open_year").is_not_null(),
        "matriz": pl.col("matriz_filial") == "1",
        "natureza_3220": pl.col("natureza") == RELIGIOUS_NATUREZA,
        "cnae_9491": (pl.col("cnae_principal") == RELIGIOUS_CNAE)
        | (pl.col("cnae_9491_secundaria") == "1"),
    }
    opened = (
        est.filter(pl.col("open_year").is_in(years))
        .group_by("cd_ibge", pl.col("open_year").alias("year"))
        .agg([kind[k].sum().cast(pl.Int64).alias(f"opened_{k}") for k in COUNT_KINDS])
    )
    closed = (
        est.filter(pl.col("close_year").is_in(years))
        .group_by("cd_ibge", pl.col("close_year").alias("year"))
        .agg(pl.len().cast(pl.Int64).alias("closed_all"))
    )
    ev_open = _events(est, "open_year", "ev_open", years)
    ev_close = _events(est, "close_year", "ev_close", years)
    grid = munis.select("cd_ibge", "uf").join(
        pl.DataFrame({"year": years}, schema={"year": pl.Int64}), how="cross"
    )
    counts = [*(f"opened_{k}" for k in COUNT_KINDS), "closed_all"]
    out = (
        grid.join(opened, on=["cd_ibge", "year"], how="left")
        .join(closed, on=["cd_ibge", "year"], how="left")
        .join(ev_open, on=["cd_ibge", "year"], how="left")
        .join(ev_close, on=["cd_ibge", "year"], how="left")
        .with_columns(pl.col(*counts, "ev_open", "ev_close").fill_null(0))
        .sort("cd_ibge", "year")
        .with_columns(
            stock_all=(
                pl.col("ev_open").cum_sum().over("cd_ibge")
                - pl.col("ev_close").cum_sum().over("cd_ibge")
            ),
            covered=pl.col("cd_ibge").is_in(sorted(covered)),
        )
        .join(population, on=["cd_ibge", "year"], how="left")
    )
    out = out.with_columns(
        [pl.when(pl.col("covered")).then(pl.col(c)).otherwise(None).alias(c)
         for c in [*counts, "stock_all"]]
    )  # fmt: skip
    return out.select([pl.col(n).cast(t) for n, t in TOWN_YEAR_SCHEMA.items()])


def read_census(data: bytes, min_towns: int = MIN_CENSUS_TOWNS) -> tuple[pl.DataFrame, int]:
    """SIDRA 9537 answer -> one row per town with the RELIGIONS columns; and the null count.

    `-` is zero in SIDRA; any other non-number (`...`, `X`) becomes null.
    """
    items = json.loads(data.decode("utf-8"))
    if not isinstance(items, list) or len(items) < 2:
        raise BuildError("the census religion file is not a SIDRA answer")
    rows: dict[str, dict[str, int | None]] = {}
    nulls = 0
    for item in items[1:]:
        code, cat, value = str(item["D1C"]), str(item["D4C"]), str(item["V"]).strip()
        if cat not in RELIGIONS:
            raise BuildError(f"unexpected religion category {cat}")
        if value == "-":
            number: int | None = 0
        elif value.isdigit():
            number = int(value)
        else:
            number, nulls = None, nulls + 1
        rows.setdefault(code, {})[RELIGIONS[cat]] = number
    if len(rows) < min_towns:
        raise BuildError(f"the census religion file has {len(rows)} towns, fewer than {min_towns}")
    frame = pl.DataFrame(
        [
            {"cd_ibge": code, **{c: v.get(c) for c in RELIGIONS.values()}}
            for code, v in rows.items()
        ],
        schema={"cd_ibge": pl.Utf8, **{c: pl.Int64 for c in RELIGIONS.values()}},
    )
    return frame, nulls


def town_table(
    munis: pl.DataFrame, covered: set[str], census: pl.DataFrame, panel: pl.DataFrame
) -> pl.DataFrame:
    """One row per town of `munis` (TOWN_SCHEMA)."""
    y = panel.filter(pl.col("year") == CENSUS_YEAR).select(
        "cd_ibge",
        pl.col("population").alias("population_2022"),
        pl.col("stock_all").alias("stock_2022"),
    )
    total = pl.col("persons10_2022")
    out = (
        munis.select("cd_ibge", "uf")
        .join(census, on="cd_ibge", how="left")
        .join(y, on="cd_ibge", how="left")
        .with_columns(
            covered=pl.col("cd_ibge").is_in(sorted(covered)),
            evangelical_share_2022=pl.when(total > 0).then(pl.col("evangelical_2022") / total),
            catholic_share_2022=pl.when(total > 0).then(pl.col("catholic_2022") / total),
        )
        .sort("cd_ibge")
    )
    return out.select([pl.col(n).cast(t) for n, t in TOWN_SCHEMA.items()])


# --- Build ------------------------------------------------------------------------------


def code_sources(modules: tuple[Path, ...] = CODE_MODULES) -> list[str]:
    return [m.read_text(encoding="utf-8") for m in sorted(modules)]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], spec: str, code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    return content_hash(
        shas, ",".join(split_shas), spec, *(code_sources() if code is None else code)
    )


def snapshot_year(acquire_manifest: dict[str, Any]) -> int:
    """The year of the snapshot month the acquire read (`sources[0].month`, YYYY-MM)."""
    try:
        return int(str(acquire_manifest["sources"][0]["month"])[:4])
    except (KeyError, IndexError, ValueError) as err:
        raise BuildError("the CNPJ acquire manifest names no snapshot month") from err


def read_establishments(path: Path) -> pl.DataFrame:
    frame = pl.read_csv(gzip.decompress(path.read_bytes()), infer_schema=False)
    missing = [c for c in ESTABLISHMENT_COLUMNS if c not in frame.columns]
    if missing:
        raise BuildError(f"the establishments file lacks {missing}")
    return frame.select(ESTABLISHMENT_COLUMNS)


def read_municipios(path: Path) -> list[tuple[str, str]]:
    frame = pl.read_csv(io.BytesIO(path.read_bytes()), infer_schema=False)
    if list(frame.columns) != list(cnpj_acquire.MUNICIPIO_COLUMNS):
        raise BuildError("the Receita municipality table has unexpected columns")
    return [(str(c), str(n)) for c, n in frame.iter_rows()]


def build(
    store: Store,
    cnpj_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    population_manifest: dict[str, Any],
    census_manifest: dict[str, Any],
    *,
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    first_year: int = FIRST_YEAR,
    min_census_towns: int = MIN_CENSUS_TOWNS,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build both tables, per half; return the manifest. The caller writes it when `status` is
    `created`. The sealed folder is never listed or read. Nothing is uploaded unless every
    check has passed."""
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    est_entry = _file(cnpj_manifest, "/" + cnpj_acquire.ESTABLISHMENTS_FILE)
    mun_entry = _file(cnpj_manifest, "/" + cnpj_acquire.MUNICIPIOS_FILE)
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    pop_entry = _file(population_manifest, "/ibge_population_annual.parquet")
    census_entry = _file(census_manifest, "/census_religion_2022.json")
    entries = [est_entry, mun_entry, muni_entry, pop_entry, census_entry]
    snap = snapshot_year(cnpj_manifest)
    years = list(range(first_year, snap))  # full years only: the snapshot's year is partial
    if CENSUS_YEAR not in years:
        raise BuildError(f"the years {years[0]}-{years[-1]} do not include {CENSUS_YEAR}")
    hashed = input_hash(entries, split_shas, f"years={years[0]}-{years[-1]}")
    derived_prefix, sealed_prefix = f"{derived_root}{hashed}/", f"{sealed_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    tmp_dir.mkdir(parents=True, exist_ok=True)
    munis = _fetch_frame(store, muni_entry, tmp_dir, MUNICIPALITY_COLUMNS)
    population = _fetch_frame(store, pop_entry, tmp_dir, POPULATION_COLUMNS).select(
        pl.col("id_municipio").cast(pl.Utf8).str.zfill(7).alias("cd_ibge"),
        pl.col("ano").cast(pl.Int64).alias("year"),
        pl.col("populacao").cast(pl.Int64).alias("population"),
    )
    est_path, mun_path = _fetch(store, est_entry, tmp_dir), _fetch(store, mun_entry, tmp_dir)
    census_path = _fetch(store, census_entry, tmp_dir)
    try:
        est = read_establishments(est_path)
        municipios = read_municipios(mun_path)
        census, census_nulls = read_census(census_path.read_bytes(), min_census_towns)
    finally:
        for p in (est_path, mun_path, census_path):
            p.unlink(missing_ok=True)

    walk, walk_counts = crosswalk(municipios, code_states(est), munis)
    located, loc_counts = locate(est, walk, munis)
    located, date_counts = dated(located, snap)
    covered = set(walk.values())
    panel = town_year(located, munis, covered, population, years)
    town = town_table(munis, covered, census, panel)

    half = panel.filter(pl.col("cd_ibge").is_in(explore_ids))
    half_town = town.filter(pl.col("cd_ibge").is_in(explore_ids))
    notes = [
        f"snapshot={cnpj_manifest['sources'][0]['month']}; years={years[0]}-{years[-1]}; "
        f"establishments={est.height}; municipios={len(municipios)}; "
        + ", ".join(f"codes_{k}={v}" for k, v in sorted(walk_counts.items())),
        ", ".join(f"{k}={v}" for k, v in loc_counts.items()),
        ", ".join(f"{k}={v}" for k, v in date_counts.items()),
        f"towns={munis.height}, towns_covered={len(covered)}, "
        f"towns_not_covered={munis.height - len(covered & set(munis['cd_ibge']))}, "
        f"census_towns={census.height}, census_null_cells={census_nulls}",
        f"exploration_half: towns={half_town.height}, "
        f"covered={int(half_town['covered'].sum())}, "
        f"with_census={half_town.filter(pl.col('persons10_2022').is_not_null()).height}, "
        f"town_years_with_population={half.filter(pl.col('population').is_not_null()).height}"
        f" of {half.height}",
    ]
    del est, located

    derived_dir, sealed_dir = tmp_dir / "derived", tmp_dir / "sealed"
    derived_dir.mkdir(exist_ok=True)
    sealed_dir.mkdir(exist_ok=True)
    local: list[tuple[Path, Path]] = []
    for name, table in zip(OUTPUTS, (panel, town), strict=True):
        is_explore = table["cd_ibge"].is_in(explore_ids)
        sealed_file, derived_file = sealed_dir / name, derived_dir / name
        table.filter(~is_explore).write_parquet(sealed_file, compression="zstd", statistics=False)
        table.filter(is_explore).write_parquet(derived_file, compression="zstd", statistics=False)
        local.append((sealed_file, derived_file))

    # Every check has passed. Sealed first; the manifest is the caller's last step.
    sealed_files = [_upload(store, sealed_prefix + p.name, p) for p, _ in local]
    files = [_upload(store, derived_prefix + p.name, p) for _, p in local]
    manifest = build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (cnpj_manifest, municipalities_manifest, population_manifest, census_manifest)
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
