"""Build the culture-spending panel: committed spending on culture and in total per
municipality and year, 2005-2024, split by half (idea 0025).

Contract of the output: data/contracts/culture_spending_panel.md. Decisions 0003 and 0011.

Inputs: the `tesouro_finbra` acquire (FINBRA Access databases, 2005-2012), the four
`tesouro_siconfi_dca_*` acquires (Siconfi DCA Annex I-E, 2013-2024, written by
`terrain.siconfi`), the built `municipalities` table and `ibge_population_annual`.

What one town-year holds, from either source (committed spending, despesa empenhada, outside
the intra-budget part):
- `total_spending`: all functions (FINBRA "Despesas por Função"; Siconfi "Despesas Exceto
  Intraorçamentárias").
- `culture`: function 13 "Cultura"; `difusao_cultural`: subfunction 13.392.
A town that declared the year but no culture line spent nothing on it (0). A town that did not
declare the year has `reported` false and null amounts, never zeros.

Codes: FINBRA keys a town by its state code and the 4-digit IBGE number without the check
digit; Siconfi by the 7-digit IBGE code. Both are matched to `municipalities` by code, and
the name each source gives is compared with the IBGE name. More than 1% of a year's declaring
rows with no matching code, or with another name, stops the build.

Money: a FINBRA cell is text ("34,802,916.32"). A cell that does not read as a number becomes
null, its text is kept in `<column>_raw`, and more than 1% of a year's declaring rows with such
a cell, in any of the three columns, stops the build. Siconfi gives numbers; the same rule
applies to a value that is not one.

Rows of exploration-half municipalities (both exploration lists) go to the derived folder;
every other row goes to a sealed folder this build only creates in and never reads.
"""

from __future__ import annotations

import gzip
import json
import re
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

import polars as pl

import terrain.siconfi as siconfi_acquire
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "culture_spending_panel"
FINBRA_YEARS = tuple(range(2005, 2013))
SICONFI_YEARS = tuple(range(2013, 2025))
YEARS = FINBRA_YEARS + SICONFI_YEARS
MAX_UNMATCHED = 0.01  # share of a year's declaring rows whose code matches no town
MAX_NAME_MISMATCH = 0.01  # share of a year's matched rows whose name is not the IBGE name
MAX_BAD_VALUES = 0.01  # share of a year's declaring rows with a money cell that is not a number
MAX_DUPLICATES = 0.01  # share of a year's declaring rows with a line given twice

# FINBRA: table and column names (checked on 2005, 2008, 2010 and 2012).
FINBRA_TABLE = "DSubFuncao"
FINBRA_NAMES = "Cod IBGE Mun"
FINBRA_COLUMNS = {
    "total_spending": "Despesas por Função",
    "culture": "Cultura",
    "difusao_cultural": "Difusão Cultural",
}
# Reviewed (IBGE code, normalised source name) pairs whose name is not today's IBGE name:
# older spellings and towns renamed since (comment: the IBGE name; the FINBRA years).
# Every FINBRA code 2005-2012 matched an IBGE code; the first 62 pairs are every FINBRA name
# that differed, listed from the files on 2026-12-04 by the designer (w-festivals), each the
# same town under an older or other spelling. Of the Siconfi `entes` names (5,570), 13
# differed on 2026-12-04: 12 are in the FINBRA list, the last pair below is the 13th.
NAME_VARIANTS: frozenset[tuple[str, str]] = frozenset(
    {
        ("2405306", "BOA SAUDE"),  # JANUARIO CICCO; Siconfi entes
        ("1101104", "JAMARI"),  # ITAPUA DO OESTE; 2005-2005 (1 yrs)
        ("1400605", "SAO LUIZ"),  # SAO LUIZ DO ANAUA; 2005-2012 (8 yrs)
        ("1502954", "ELDORADO DOS CARAJAS"),  # ELDORADO DO CARAJAS; 2005-2012 (8 yrs)
        ("1506500", "SANTA ISABEL DO PARA"),  # SANTA IZABEL DO PARA; 2005-2012 (8 yrs)
        ("1600154", "AMAPARI"),  # PEDRA BRANCA DO AMAPARI; 2005-2005 (1 yrs)
        ("1706001", "COUTO DE MAGALHAES"),  # COUTO MAGALHAES; 2005-2012 (8 yrs)
        ("1708254", "FORTALEZA DO TABOCAO"),  # TABOCAO; 2005-2012 (8 yrs)
        ("1713809", "MOSQUITO"),  # PALMEIRAS DO TOCANTINS; 2005-2005 (1 yrs)
        ("1720499", "SAO VALERIO DA NATIVIDADE"),  # SAO VALERIO; 2005-2012 (8 yrs)
        ("2104552", "GOVERNADOR EDISON LOBAO"),  # RIBEIRAOZINHO DO MARANHAO; 2005-2011 (7 yrs)
        ("2306306", "ITAPAGE"),  # ITAPAJE; 2005-2012 (8 yrs)
        ("2400208", "ACU"),  # ASSU; 2005-2012 (8 yrs)
        ("2401206", "ARES"),  # AREZ; 2005-2012 (8 yrs)
        ("2401305", "AUGUSTO SEVERO"),  # CAMPO GRANDE; 2006-2011 (6 yrs)
        ("2401305", "CAMPO GRANDE ANTIGO AUGUSTO SEVERO"),  # CAMPO GRANDE; 2005-2005 (1 yrs)
        ("2408706", "ESPIRITO SANTO DO OESTE"),  # PARAU; 2005-2005 (1 yrs)
        ("2410306", "PRESIDENTE JUSCELINO"),  # SERRA CAIADA; 2006-2012 (7 yrs)
        ("2412559", "SAO MIGUEL DE TOUROS"),  # SAO MIGUEL DO GOSTOSO; 2005-2005 (1 yrs)
        ("2513158", "SANTA CECILIA DE UMBUZEIRO"),  # SANTA CECILIA; 2005-2005 (1 yrs)
        ("2513653", "SANTAREM"),  # JOCA CLAUDINO; 2005-2012 (8 yrs)
        ("2513968", "SAO DOMINGOS DE POMBAL"),  # SAO DOMINGOS; 2005-2012 (8 yrs)
        ("2515401", "SERIDO"),  # SAO VICENTE DO SERIDO; 2006-2012 (7 yrs)
        ("2516409", "CAMPO DE SANTANA"),  # TACIMA; 2006-2012 (7 yrs)
        ("2601607", "BELEM DE SAO FRANCISCO"),  # BELEM DO SAO FRANCISCO; 2005-2012 (8 yrs)
        ("2603926", "CARNAUBEIRAS DA PENHA"),  # CARNAUBEIRA DA PENHA; 2005-2005 (1 yrs)
        ("2606903", "IGUARACI"),  # IGUARACY; 2005-2012 (8 yrs)
        ("2607604", "ITAMARACA"),  # ILHA DE ITAMARACA; 2005-2005 (1 yrs)
        ("2608503", "LAGOA DO ITAENGA"),  # LAGOA DE ITAENGA; 2005-2012 (8 yrs)
        ("2800100", "AMPARO DE SAO FRANCISCO"),  # AMPARO DO SAO FRANCISCO; 2005-2012 (8 yrs)
        ("2802601", "GRACHO CARDOSO"),  # GRACCHO CARDOSO; 2005-2012 (8 yrs)
        ("2919504", "LIVRAMENTO DO BRUMADO"),  # LIVRAMENTO DE NOSSA SENHORA; 2005-2005 (1 yrs)
        ("2922250", "MUQUEM DE SAO FRANCISCO"),  # MUQUEM DO SAO FRANCISCO; 2006-2012 (7 yrs)
        ("2928505", "SANTA TERESINHA"),  # SANTA TEREZINHA; 2006-2012 (7 yrs)
        ("3105509", "BARAO DE MONTE ALTO"),  # BARAO DO MONTE ALTO; 2005-2012 (7 yrs)
        ("3108909", "BRASOPOLIS"),  # BRAZOPOLIS; 2005-2012 (8 yrs)
        ("3122900", "DONA EUSEBIA"),  # DONA EUZEBIA; 2006-2012 (7 yrs)
        ("3127602", "GOUVEA"),  # GOUVEIA; 2005-2005 (1 yrs)
        ("3131802", "ITABIRINHA DE MANTENA"),  # ITABIRINHA; 2005-2005 (1 yrs)
        ("3153806", "QUELUZITA"),  # QUELUZITO; 2005-2005 (1 yrs)
        ("3159407", "SANTA RITA DO IBITIPOCA"),  # SANTA RITA DE IBITIPOCA; 2005-2005 (1 yrs)
        ("3165206", "SAO THOME DAS LETRAS"),  # SAO TOME DAS LETRAS; 2006-2012 (7 yrs)
        ("3300233", "ARMACAO DE BUZIOS"),  # ARMACAO DOS BUZIOS; 2005-2005 (1 yrs)
        ("3303807", "PARATI"),  # PARATY; 2005-2012 (8 yrs)
        ("3305901", "TRAJANO DE MORAIS"),  # TRAJANO DE MORAES; 2005-2012 (8 yrs)
        ("3507803", "BRODOSQUI"),  # BRODOWSKI; 2005-2005 (1 yrs)
        ("3515004", "EMBU"),  # EMBU DAS ARTES; 2005-2012 (8 yrs)
        ("3516101", "FLORINIA"),  # FLORINEA; 2005-2012 (8 yrs)
        ("3520905", "IPAUCU"),  # IPAUSSU; 2005-2005 (1 yrs)
        ("3530607", "MOJI DAS CRUZES"),  # MOGI DAS CRUZES; 2005-2005 (1 yrs)
        ("3530706", "MOJI GUACU"),  # MOGI GUACU; 2005-2005 (1 yrs)
        ("3530805", "MOJI MIRIM"),  # MOGI MIRIM; 2005-2012 (8 yrs)
        ("3550001", "SAO LUIS DO PARAITINGA"),  # SAO LUIZ DO PARAITINGA; 2005-2012 (8 yrs)
        ("4102752", "BELA VISTA DO CAROBA"),  # BELA VISTA DA CAROBA; 2005-2005 (1 yrs)
        ("4128625", "VILA ALTA"),  # ALTO PARAISO; 2005-2005 (1 yrs)
        ("4212809", "PICARRAS"),  # BALNEARIO PICARRAS; 2005-2005 (1 yrs)
        ("4213906", "PRESIDENTE CASTELO BRANCO"),  # PRESIDENTE CASTELLO BRANCO; 2005-2005 (1 yrs)
        ("4217204", "SAO MIGUEL D OESTE"),  # SAO MIGUEL DO OESTE; 2005-2005 (1 yrs)
        ("4305405", "CHIAPETA"),  # CHIAPETTA; 2005-2005 (1 yrs)
        ("4317103", "SANTANA DO LIVRAMENTO"),  # SANT ANA DO LIVRAMENTO; 2005-2012 (8 yrs)
        ("5002001", "BATAIPORA"),  # BATAYPORA; 2005-2005 (1 yrs)
        ("5107008", "POXOREO"),  # POXOREU; 2005-2012 (8 yrs)
        ("5107800", "SANTO ANTONIO DO LEVERGER"),  # SANTO ANTONIO DE LEVERGER; 2005-2009 (4 yrs)
    }
)
# Siconfi: the column of committed spending, and how lines are told apart.
SICONFI_STAGE = "Despesas Empenhadas"
TOTAL_LABEL = "DESPESASEXCETOINTRAORCAMENTARIAS"  # letters of the total's name, normalised
CULTURE_LINE = re.compile(r"^13\s*-\s")
DIFUSAO_LINE = re.compile(r"^13\.392\s*-\s")

AMOUNTS = tuple(FINBRA_COLUMNS)
MUNICIPALITY_COLUMNS = ("cd_ibge", "uf", "name_ibge")
POPULATION_COLUMNS = ("ano", "id_municipio", "populacao")
SICONFI_TARGETS = tuple(str(y) for y in SICONFI_YEARS)  # one acquire target per year
TOWN_YEAR_SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "year": pl.Int64,
    "source": pl.Utf8,
    "reported": pl.Boolean,
    **{c: pl.Float64 for c in AMOUNTS},
    "population": pl.Int64,
    **{f"{c}_raw": pl.Utf8 for c in AMOUNTS},
}
OUTPUTS = ("town_year.parquet",)

# Every module whose code decides what this build writes: this file and the Siconfi acquire
# that wrote the rows it reads.
CODE_MODULES = (Path(__file__), Path(siconfi_acquire.__file__))


# --- Names and numbers ------------------------------------------------------------------


def norm(name: str) -> str:
    """A name without accents, case, hyphens or apostrophes, single-spaced."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    s = s.upper().replace("-", " ").replace("'", " ").replace("`", " ")
    return " ".join(s.split())


def letters(text: str) -> str:
    """Only the letters of `norm(text)`."""
    return re.sub(r"[^A-Z]", "", norm(text))


def money(cell: object) -> tuple[float | None, str | None]:
    """A money cell as a number, or (None, its text) when it is not one; None stays None.

    FINBRA text uses thousands commas and a decimal point ("1,234.50"); a number passes.
    """
    if cell is None:
        return None, None
    if isinstance(cell, bool):
        return None, str(cell)
    if isinstance(cell, int | float):
        return float(cell), None
    text = str(cell).strip()
    if re.fullmatch(r"-?\d{1,3}(,\d{3})*(\.\d+)?|-?\d+(\.\d+)?", text):
        return float(text.replace(",", "")), None
    return None, text


# --- FINBRA -------------------------------------------------------------------------------


def read_mdb(path: Path) -> tuple[dict[str, list[Any]], dict[str, list[Any]]]:
    """The function table and the code-name table of one FINBRA Access database."""
    from access_parser import AccessParser  # read only here: the package is slow to import

    db = AccessParser(str(path))
    return db.parse_table(FINBRA_TABLE), db.parse_table(FINBRA_NAMES)


def finbra_rows(
    table: dict[str, list[Any]], names: dict[str, list[Any]], year: int
) -> list[dict[str, Any]]:
    """One dict per row of the function table: 6-digit code, source name, amounts and raws."""
    missing = [c for c in ("UF", "Cod Mun", *FINBRA_COLUMNS.values()) if c not in table]
    if missing:
        raise BuildError(f"FINBRA {year}: {FINBRA_TABLE} lacks {missing}")
    if [c for c in ("CD_UF", "CD_MUN", "MUNICIPIO") if c not in names]:
        raise BuildError(f"FINBRA {year}: {FINBRA_NAMES} lacks a column")
    name_of = {
        (int(u), int(m)): str(n)
        for u, m, n in zip(names["CD_UF"], names["CD_MUN"], names["MUNICIPIO"], strict=True)
        if u is not None and m is not None and n is not None
    }
    rows: list[dict[str, Any]] = []
    for i in range(len(table["UF"])):
        uf, mun = table["UF"][i], table["Cod Mun"][i]
        if uf is None or mun is None:
            raise BuildError(f"FINBRA {year}: a row has no state or municipality number")
        key = (int(uf), int(mun))
        row: dict[str, Any] = {
            "code6": f"{key[0]:02d}{key[1]:04d}",
            "source_name": name_of.get(key),
        }
        for out, col in FINBRA_COLUMNS.items():
            row[out], row[f"{out}_raw"] = money(table[col][i])
        rows.append(row)
    return rows


# --- Siconfi ------------------------------------------------------------------------------


def siconfi_rows(
    lines: list[dict[str, Any]], entes: dict[int, str], year: int
) -> tuple[list[dict[str, Any]], int]:
    """One dict per declaring town (code7, source name, amounts, raws) and the number of towns
    whose answer gives one of the three lines twice (those amounts are null)."""
    by_town: dict[int, list[dict[str, Any]]] = {}
    for line in lines:
        if line.get("coluna") == SICONFI_STAGE:
            by_town.setdefault(int(line["cod_ibge"]), []).append(line)
    rows: list[dict[str, Any]] = []
    duplicated = 0
    for code, town_lines in sorted(by_town.items()):
        found: dict[str, list[Any]] = {c: [] for c in AMOUNTS}
        for line in town_lines:
            conta = str(line.get("conta") or "").strip()
            if letters(conta) == TOTAL_LABEL:
                found["total_spending"].append(line.get("valor"))
            elif CULTURE_LINE.match(conta):
                found["culture"].append(line.get("valor"))
            elif DIFUSAO_LINE.match(conta):
                found["difusao_cultural"].append(line.get("valor"))
        row: dict[str, Any] = {"code7": f"{code:07d}", "source_name": entes.get(code)}
        twice = False
        for col in AMOUNTS:
            values = found[col]
            if len(values) > 1:
                twice = True
                row[col], row[f"{col}_raw"] = None, None
            elif not values:
                # no total: unknown; no culture line: nothing spent on it
                row[col], row[f"{col}_raw"] = (None if col == "total_spending" else 0.0), None
            else:
                row[col], row[f"{col}_raw"] = money(values[0])
        duplicated += twice
        rows.append(row)
    return rows, duplicated


def read_jsonl_gz(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in gzip.decompress(path.read_bytes()).splitlines() if line]


# --- Checks -------------------------------------------------------------------------------


def match_year(
    rows: list[dict[str, Any]],
    year: int,
    source: str,
    munis: pl.DataFrame,
    renamed: frozenset[tuple[str, str]] = NAME_VARIANTS,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Give each row its 7-digit `cd_ibge`; stop (after a profile) when more than MAX_UNMATCHED
    of the year's rows match no town or more than MAX_NAME_MISMATCH of the matched ones give a
    name other than the IBGE name.

    `code6` rows match on the first six digits of `cd_ibge`, `code7` rows on all seven.
    """
    by7 = {cd: norm(name) for cd, _uf, name in munis.select(MUNICIPALITY_COLUMNS).iter_rows()}
    by6: dict[str, list[str]] = {}
    for cd in by7:
        by6.setdefault(cd[:6], []).append(cd)
    out: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    for row in rows:
        if "code7" in row:
            cd = row["code7"] if row["code7"] in by7 else None
        else:
            hits = by6.get(row["code6"], [])
            cd = hits[0] if len(hits) == 1 else None
        if cd is None:
            counts["not_in_reference"] += 1
            continue
        name = row.get("source_name")
        if name is None:
            counts["empty"] += 1  # no name to compare
        elif norm(name) == by7[cd] or (cd, norm(name)) in renamed:
            counts["ok"] += 1
        else:
            counts["inconsistent"] += 1  # another name than the IBGE name
        out.append({**row, "cd_ibge": cd})
    total = len(rows)
    matched = total - counts["not_in_reference"]
    profile = [(str(year), k, n) for k, n in sorted(counts.items())]
    if total and counts["not_in_reference"] / total > MAX_UNMATCHED:
        write_profile(f"{source}_municipality", profile)
        raise BuildError(
            f"{source} {year}: {counts['not_in_reference']} of {total} rows match no "
            f"municipality (more than {MAX_UNMATCHED:.0%})"
        )
    if matched and counts["inconsistent"] / matched > MAX_NAME_MISMATCH:
        write_profile(f"{source}_municipality_name", profile)
        raise BuildError(
            f"{source} {year}: {counts['inconsistent']} of {matched} matched rows give another "
            f"name than the IBGE name (more than {MAX_NAME_MISMATCH:.0%})"
        )
    seen = Counter(r["cd_ibge"] for r in out)
    twice = sorted(cd for cd, n in seen.items() if n > 1)
    if twice:
        raise BuildError(f"{source} {year}: {len(twice)} municipalities have two rows")
    return out, dict(counts)


def check_values(rows: list[dict[str, Any]], year: int, source: str, duplicated: int) -> int:
    """Stop (after a profile) when more than MAX_BAD_VALUES of the year's rows have a money cell
    that is not a number, or more than MAX_DUPLICATES give a line twice; return the bad rows."""
    bad = sum(1 for r in rows if any(r.get(f"{c}_raw") is not None for c in AMOUNTS))
    total = len(rows)
    if total and bad / total > MAX_BAD_VALUES:
        write_profile(
            f"{source}_money_cell",
            [(str(year), "ok", total - bad), (str(year), "unparseable", bad)],
        )
        raise BuildError(
            f"{source} {year}: {bad} of {total} rows have a money cell that is not a number "
            f"(more than {MAX_BAD_VALUES:.0%})"
        )
    if total and duplicated / total > MAX_DUPLICATES:
        write_profile(
            f"{source}_duplicate_line",
            [(str(year), "ok", total - duplicated), (str(year), "duplicate", duplicated)],
        )
        raise BuildError(
            f"{source} {year}: {duplicated} of {total} towns give a line twice "
            f"(more than {MAX_DUPLICATES:.0%})"
        )
    return bad


# --- Table --------------------------------------------------------------------------------


def town_year(
    by_year: dict[int, list[dict[str, Any]]], munis: pl.DataFrame, population: pl.DataFrame
) -> pl.DataFrame:
    """One row per town of `munis` and year of YEARS (TOWN_YEAR_SCHEMA)."""
    cols = ["cd_ibge", *AMOUNTS, *(f"{c}_raw" for c in AMOUNTS)]
    schema = {c: TOWN_YEAR_SCHEMA[c] for c in cols}
    declared = pl.concat(
        [
            pl.DataFrame([{c: r.get(c) for c in cols} for r in rows], schema=schema).with_columns(
                year=pl.lit(year, pl.Int64)
            )
            for year, rows in sorted(by_year.items())
        ]
        or [pl.DataFrame(schema={**schema, "year": pl.Int64})]
    ).with_columns(reported=pl.lit(True))
    grid = munis.select("cd_ibge", "uf").join(
        pl.DataFrame({"year": list(YEARS)}, schema={"year": pl.Int64}), how="cross"
    )
    out = (
        grid.join(declared, on=["cd_ibge", "year"], how="left")
        .join(population, on=["cd_ibge", "year"], how="left")
        .with_columns(
            reported=pl.col("reported").fill_null(False),
            source=pl.when(pl.col("year") <= FINBRA_YEARS[-1])
            .then(pl.lit("finbra"))
            .otherwise(pl.lit("siconfi")),
        )
        .sort("cd_ibge", "year")
    )
    return out.select([pl.col(n).cast(t) for n, t in TOWN_YEAR_SCHEMA.items()])


# --- Build --------------------------------------------------------------------------------


def code_sources(modules: tuple[Path, ...] = CODE_MODULES) -> list[str]:
    return [m.read_text(encoding="utf-8") for m in sorted(modules)]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    return content_hash(shas, ",".join(split_shas), *(code_sources() if code is None else code))


def _finbra_year(store: Store, entry: dict[str, Any], year: int, tmp_dir: Path):
    zpath = _fetch(store, entry, tmp_dir)
    try:
        with zipfile.ZipFile(zpath) as zf:
            members = [n for n in zf.namelist() if n.lower().endswith(".mdb")]
            if len(members) != 1:
                raise BuildError(f"FINBRA {year}: expected one .mdb in the zip")
            mdb = Path(zf.extract(members[0], tmp_dir / f"finbra_{year}"))
        try:
            table, names = read_mdb(mdb)
        finally:
            mdb.unlink(missing_ok=True)
    finally:
        zpath.unlink(missing_ok=True)
    return finbra_rows(table, names, year)


def build(
    store: Store,
    finbra_manifest: dict[str, Any],
    siconfi_manifests: list[dict[str, Any]],
    municipalities_manifest: dict[str, Any],
    population_manifest: dict[str, Any],
    *,
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the table, per half; return the manifest. The caller writes it when `status` is
    `created`. The sealed folder is never listed or read. Nothing is uploaded unless every
    check has passed."""
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    finbra_entries = {y: _file(finbra_manifest, f"/finbra_{y}.zip") for y in FINBRA_YEARS}
    siconfi_entries: dict[int, dict[str, Any]] = {}
    entes_entries: list[dict[str, Any]] = []
    for m in siconfi_manifests:
        entes_entries.append(_file(m, "/entes.json"))
        for f in m["files"]:
            hit = re.search(r"/dca_(\d{4})\.jsonl\.gz$", f["path"])
            if hit:
                if int(hit.group(1)) in siconfi_entries:
                    raise BuildError(f"Siconfi {hit.group(1)}: two files")
                siconfi_entries[int(hit.group(1))] = f
    if sorted(siconfi_entries) != list(SICONFI_YEARS):
        raise BuildError(f"Siconfi years {sorted(siconfi_entries)}, expected 2013-2024")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    pop_entry = _file(population_manifest, "/ibge_population_annual.parquet")
    entries = [
        *finbra_entries.values(),
        *siconfi_entries.values(),
        *entes_entries,
        muni_entry,
        pop_entry,
    ]
    hashed = input_hash(entries, split_shas)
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
    entes: dict[int, str] = {}
    for entry in entes_entries:
        path = _fetch(store, entry, tmp_dir)
        for e in json.loads(path.read_text(encoding="utf-8")):
            entes[int(e["cod_ibge"])] = str(e.get("ente") or "")
        path.unlink(missing_ok=True)

    by_year: dict[int, list[dict[str, Any]]] = {}
    notes: list[str] = []
    for year in YEARS:
        if year in finbra_entries:
            source, duplicated = "finbra", 0
            raw = _finbra_year(store, finbra_entries[year], year, tmp_dir)
        else:
            source = "siconfi"
            path = _fetch(store, siconfi_entries[year], tmp_dir)
            try:
                raw, duplicated = siconfi_rows(read_jsonl_gz(path), entes, year)
            finally:
                path.unlink(missing_ok=True)
        rows, counts = match_year(raw, year, source, munis)
        bad = check_values(rows, year, source, duplicated)
        by_year[year] = rows
        no_total = sum(1 for r in rows if r["total_spending"] is None)
        notes.append(
            f"{year} {source}: declaring={len(raw)}, matched={len(rows)}, "
            + ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
            + f", bad_money_rows={bad}, duplicated_lines={duplicated}, no_total={no_total}"
        )

    panel = town_year(by_year, munis, population)
    half = panel.filter(pl.col("cd_ibge").is_in(explore_ids))
    notes.append(
        f"towns={munis.height}, years={YEARS[0]}-{YEARS[-1]}, "
        f"town_years_reported={int(panel['reported'].sum())} of {panel.height}; "
        f"exploration_half: towns={half['cd_ibge'].n_unique()}, "
        f"town_years_reported={int(half['reported'].sum())} of {half.height}, "
        f"with_population={half.filter(pl.col('population').is_not_null()).height}"
    )

    derived_dir, sealed_dir = tmp_dir / "derived", tmp_dir / "sealed"
    derived_dir.mkdir(exist_ok=True)
    sealed_dir.mkdir(exist_ok=True)
    local: list[tuple[Path, Path]] = []
    for name in OUTPUTS:
        is_explore = panel["cd_ibge"].is_in(explore_ids)
        sealed_file, derived_file = sealed_dir / name, derived_dir / name
        panel.filter(~is_explore).write_parquet(sealed_file, compression="zstd", statistics=False)
        panel.filter(is_explore).write_parquet(derived_file, compression="zstd", statistics=False)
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
            for m in (
                finbra_manifest,
                *siconfi_manifests,
                municipalities_manifest,
                population_manifest,
            )
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
