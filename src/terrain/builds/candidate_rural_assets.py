"""Rural land or cattle in mayoral candidates' declared assets, per candidacy (idea 0017).

Contract of the output: data/contracts/candidate_rural_assets.md.

Reads the `*_BRASIL.csv` member of each `bem_candidato_<year>.zip` (`tse_assets`) and the
mayoral candidacies of `tse_candidates` (`cd_cargo` 11, every election of the year, both
halves), and writes one row per mayoral candidacy with counts and reais of its rural items
under the rules of `terrain.ruralassets`. The asset text is read in memory only: no text, and
no value of a single item, is written to an output, a note or a message. No CPF or título is
read.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

import polars as pl

from terrain import ruralassets as ra
from terrain.builds import amendments_panel, cell_outcomes, polling_place_tenure
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "candidate_rural_assets"
YEARS = (2008, 2012, 2016, 2020, 2024)
MAYOR = 11
OUTPUT = "rural_assets.parquet"
CHUNK_BYTES = 1 << 24
MEMBER = "bem_candidato_{year}_BRASIL.csv"
MAX_UNREAD_SHARE = 0.001  # mayoral asset items whose value cannot be read, per year
MIN_DECLARING_SHARE = 0.50  # mayoral candidacies with at least one item, per year

# The asset columns this build reads, by role: the first name found in the header is used.
COLUMNS: dict[str, tuple[str, ...]] = {
    "year": ("ANO_ELEICAO",),
    "election": ("CD_ELEICAO",),
    "unit": ("SG_UE",),
    "candidacy": ("SQ_CANDIDATO",),
    "type_code": ("CD_TIPO_BEM_CANDIDATO",),
    "text": ("DS_BEM_CANDIDATO",),
    "value": ("VR_BEM_CANDIDATO",),
}
CANDIDATE_COLUMNS = (
    "ano_eleicao",
    "cd_eleicao",
    "cd_cargo",
    "sg_ue",
    "sq_candidato",
    "cd_ocupacao",
)

SCHEMA: dict[str, Any] = {
    "ano_eleicao": pl.Int64,
    "cd_eleicao": pl.Int64,
    "sg_ue": pl.Utf8,
    "sq_candidato": pl.Utf8,
    "n_items": pl.Int64,
    "n_rural": pl.Int64,
    "n_rural_keyword": pl.Int64,
    "n_terra_nua": pl.Int64,
    "rural_value": pl.Float64,
    "rural": pl.Boolean,
    "n_value_unread": pl.Int64,
    "farm_occupation": pl.Boolean,
    "cms_value": pl.Float64,
    "cms_ruralist": pl.Boolean,
}

# Every module whose code decides what this build writes.
CODE_MODULES = (
    Path(__file__),
    Path(ra.__file__),
    Path(amendments_panel.__file__),
    Path(cell_outcomes.__file__),
    Path(polling_place_tenure.__file__),
)


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]], years: tuple[int, ...] = YEARS, code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    return content_hash(shas, ",".join(str(y) for y in sorted(years)), *sources)


def _norm(column: str) -> pl.Expr:
    """A TSE code as text without spaces or leading zeros (files pad codes differently)."""
    return pl.col(column).cast(pl.Utf8).str.strip_chars().str.strip_chars_start("0")


# --- Reading


def map_columns(header: list[str], columns: dict[str, tuple[str, ...]] = COLUMNS) -> dict[str, str]:
    """{role: header name} for every role; stops naming the missing roles and the header."""
    found = {role: next((n for n in names if n in header), None) for role, names in columns.items()}
    missing = [role for role, name in found.items() if name is None]
    if missing:
        raise BuildError(
            f"the asset file lacks columns for {missing} (looked for "
            f"{[columns[r] for r in missing]}); columns found: {header}"
        )
    return {role: str(name) for role, name in found.items()}


def read_assets(zip_path: Path, tmp_dir: Path, year: int) -> pl.DataFrame:
    """The mapped columns of the year's BRASIL member, as text, renamed to their roles.

    The member is decoded (Latin-1) in chunks into a temporary UTF-8 file, read and deleted.
    """
    member = MEMBER.format(year=year)
    target = tmp_dir / f"assets_{year}.utf8.csv"
    try:
        with zipfile.ZipFile(zip_path) as zf:
            if member not in zf.namelist():
                raise BuildError(f"{zip_path.name} has no member {member}")
            with zf.open(member) as src, target.open("wb") as out:
                while chunk := src.read(CHUNK_BYTES):
                    out.write(chunk.decode("latin-1").encode("utf-8"))
        header = pl.read_csv(
            target, separator=";", quote_char='"', infer_schema=False, n_rows=0
        ).columns
        mapping = map_columns(header)
        frame = pl.read_csv(
            target,
            separator=";",
            quote_char='"',
            infer_schema=False,
            columns=list(mapping.values()),
        )
    finally:
        target.unlink(missing_ok=True)
    return frame.select(pl.col(name).alias(role) for role, name in mapping.items())


def mayoral_candidacies(attrs: pl.DataFrame, year: int) -> pl.DataFrame:
    """Every mayoral candidacy of `year` (all elections of the year), with normalised keys and
    the farming-occupation flag of the alternative rule."""
    rows = attrs.filter(
        (pl.col("ano_eleicao").cast(pl.Int64, strict=False) == year)
        & (pl.col("cd_cargo").cast(pl.Int64, strict=False) == MAYOR)
    )
    occupation = pl.col("cd_ocupacao").cast(pl.Utf8).str.strip_chars()
    return rows.select(
        pl.col("ano_eleicao").cast(pl.Int64),
        pl.col("cd_eleicao").cast(pl.Int64),
        pl.col("sg_ue").cast(pl.Utf8),
        pl.col("sq_candidato").cast(pl.Utf8),
        _norm("sg_ue").alias("sg_ue_n"),
        _norm("sq_candidato").alias("sq_n"),
        occupation.is_in(list(ra.CMS_OCCUPATIONS)).fill_null(False).alias("farm_occupation"),
        occupation.alias("occupation"),
    )


def classify(items: pl.DataFrame, year: int) -> pl.DataFrame:
    """Add per-item flags and the value: `type`, `rural`, `keyword`, `terra_nua`, `cms`,
    `reais` (null if unreadable or below 0) and `unread`. The text is dropped."""
    types = items["type_code"].cast(pl.Int64, strict=False).to_list()
    texts = items["text"].to_list()
    rural = [ra.is_rural_item(year, t, x) for t, x in zip(types, texts, strict=True)]
    keyword = [
        t not in ra.NEVER_RURAL_TYPES and ra.keyword_match(x)
        for t, x in zip(types, texts, strict=True)
    ]
    cms = [ra.is_cms_item(x) for x in texts]
    reais = [ra.parse_value(v) for v in items["value"].to_list()]
    return (
        items.drop("text", "value")
        .with_columns(
            pl.Series("type", types, dtype=pl.Int64),
            pl.Series("rural", rural, dtype=pl.Boolean),
            pl.Series("keyword", keyword, dtype=pl.Boolean),
            pl.Series("cms", cms, dtype=pl.Boolean),
            pl.Series("reais", reais, dtype=pl.Float64),
        )
        .with_columns(
            ((pl.col("type") == ra.TERRA_NUA) & pl.lit(year >= ra.TERRA_NUA_FROM)).alias(
                "terra_nua"
            ),
            pl.col("reais").is_null().alias("unread"),
        )
    )


def year_table(
    cands: pl.DataFrame, assets: pl.DataFrame, year: int
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """One row per mayoral candidacy with the contract's columns, and counts for the notes."""
    keyed = assets.with_columns(
        _norm("unit").alias("sg_ue_n"),
        _norm("candidacy").alias("sq_n"),
        pl.col("election").cast(pl.Int64, strict=False).alias("cd_eleicao"),
    )
    mine = keyed.join(
        cands.select("cd_eleicao", "sg_ue_n", "sq_n"), on=["cd_eleicao", "sg_ue_n", "sq_n"]
    )
    items = classify(
        mine.select("cd_eleicao", "sg_ue_n", "sq_n", "type_code", "text", "value"), year
    )
    per = items.group_by("cd_eleicao", "sg_ue_n", "sq_n").agg(
        pl.len().cast(pl.Int64).alias("n_items"),
        pl.col("rural").sum().cast(pl.Int64).alias("n_rural"),
        pl.col("keyword").sum().cast(pl.Int64).alias("n_rural_keyword"),
        pl.col("terra_nua").sum().cast(pl.Int64).alias("n_terra_nua"),
        pl.col("reais").filter(pl.col("rural")).sum().alias("rural_value"),
        pl.col("unread").sum().cast(pl.Int64).alias("n_value_unread"),
        pl.col("reais").filter(pl.col("cms")).sum().alias("cms_value"),
    )
    table = (
        cands.join(per, on=["cd_eleicao", "sg_ue_n", "sq_n"], how="left")
        .with_columns(
            *(pl.col(c).fill_null(0) for c in ("n_items", "n_rural", "n_rural_keyword")),
            *(pl.col(c).fill_null(0) for c in ("n_terra_nua", "n_value_unread")),
            pl.col("rural_value").fill_null(0.0),
            pl.col("cms_value").fill_null(0.0),
        )
        .with_columns(
            (pl.col("n_rural") > 0).alias("rural"),
            (pl.col("farm_occupation") | (pl.col("cms_value") > ra.CMS_VALUE)).alias(
                "cms_ruralist"
            ),
        )
    )
    occupations = {
        code: cands.filter(pl.col("occupation") == code).height
        for code in sorted(ra.CMS_OCCUPATIONS)
    }
    duplicate = table.height - table.unique(subset=["cd_eleicao", "sg_ue_n", "sq_n"]).height
    counts = {
        "candidacies": table.height,
        "declaring": table.filter(pl.col("n_items") > 0).height,
        "items": items.height,
        "unread": int(items["unread"].sum()),
        "rural": table.filter(pl.col("rural")).height,
        "keyword_only": table.filter(
            (pl.col("n_rural_keyword") > 0) & (pl.col("n_terra_nua") == 0)
        ).height,
        "terra_nua_only": table.filter(
            (pl.col("n_terra_nua") > 0) & (pl.col("n_rural_keyword") == 0)
        ).height,
        "farm_occupation": table.filter(pl.col("farm_occupation")).height,
        "cms_ruralist": table.filter(pl.col("cms_ruralist")).height,
        "occupations": occupations,
        "duplicate_keys": duplicate,
        "asset_rows_year": assets.height,
    }
    out = table.select([pl.col(n).cast(t) for n, t in SCHEMA.items()])
    return out, counts


# --- Checks


def check_year(
    year: int, counts: dict[str, Any], *, max_unread: float, min_declaring: float
) -> None:
    """Stops (counts only) on a duplicate candidacy key, too many unreadable values, too few
    candidacies with assets, or no candidacy with a farming occupation (a recoding of the
    occupation table would otherwise read as no ruralist)."""
    if counts["duplicate_keys"]:
        write_profile(
            "candidacy_keys",
            [
                (str(year), "ok", counts["candidacies"] - counts["duplicate_keys"]),
                (str(year), "duplicate", counts["duplicate_keys"]),
            ],
        )
        raise BuildError(f"{year}: {counts['duplicate_keys']} mayoral candidacy keys repeat")
    items, unread = counts["items"], counts["unread"]
    if items and unread / items > max_unread:
        write_profile(
            "asset_values", [(str(year), "ok", items - unread), (str(year), "unparseable", unread)]
        )
        raise BuildError(
            f"{year}: {unread} of {items} mayoral asset values cannot be read or are below 0, "
            f"above {max_unread:.1%}"
        )
    n, declaring = counts["candidacies"], counts["declaring"]
    if n == 0 or declaring / n < min_declaring:
        write_profile(
            "declaring_candidacies",
            [(str(year), "ok", declaring), (str(year), "not_in_reference", n - declaring)],
        )
        raise BuildError(
            f"{year}: {declaring} of {n} mayoral candidacies have an asset row, "
            f"below {min_declaring:.0%}"
        )
    if counts["farm_occupation"] == 0:
        raise BuildError(f"{year}: no mayoral candidacy has occupation code 234, 601, 602 or 606")


def check_table(table: pl.DataFrame) -> None:
    """The contract's columns, and counts that add up."""
    if table.schema != pl.Schema(SCHEMA):
        raise BuildError("the columns differ from the contract")
    bad = table.filter(
        (pl.col("n_rural") > pl.col("n_items"))
        | (pl.col("n_rural_keyword") > pl.col("n_rural"))
        | (pl.col("n_terra_nua") > pl.col("n_rural"))
        | (pl.col("rural_value") < 0)
        | (pl.col("cms_value") < 0)
    ).height
    if bad:
        raise BuildError(f"{bad} rows have counts that do not add up")


def _notes(year: int, c: dict[str, Any]) -> str:
    occ = ",".join(f"{k}:{n}" for k, n in c["occupations"].items())
    return (
        f"Y{year}: mayoral_candidacies={c['candidacies']}, declaring={c['declaring']}, "
        f"items={c['items']}, value_unread={c['unread']}, rural={c['rural']}, "
        f"rural_keyword_without_terra_nua={c['keyword_only']}, "
        f"rural_terra_nua_without_keyword={c['terra_nua_only']}, "
        f"farm_occupation={c['farm_occupation']}, occupations={occ}, "
        f"cms_ruralist={c['cms_ruralist']}, asset_rows_all_offices={c['asset_rows_year']}"
    )


# --- Build


def build(
    store: Store,
    assets_manifest: dict[str, Any],
    candidates_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    years: tuple[int, ...] = YEARS,
    max_unread: float = MAX_UNREAD_SHARE,
    min_declaring: float = MIN_DECLARING_SHARE,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `rural_assets.parquet`; return the manifest. The caller writes it
    (`terrain.manifest.write_manifest`) when `status` is `created`. Nothing is uploaded unless
    every check has passed."""
    zips = {y: _file(assets_manifest, f"/bem_candidato_{y}.zip") for y in years}
    cand_entry = _file(candidates_manifest, "/candidates.parquet")
    hashed = input_hash([cand_entry, *zips.values()], years)
    prefix = f"{derived_root}{hashed}/"
    if store.exists(prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    attrs = _fetch_frame(store, cand_entry, tmp_dir, CANDIDATE_COLUMNS)
    tables: list[pl.DataFrame] = []
    notes: list[str] = []
    for y in sorted(years):
        path = _fetch(store, zips[y], tmp_dir)
        try:
            assets = read_assets(path, tmp_dir, y)
        finally:
            path.unlink(missing_ok=True)
        table, counts = year_table(mayoral_candidacies(attrs, y), assets, y)
        del assets
        check_year(y, counts, max_unread=max_unread, min_declaring=min_declaring)
        tables.append(table)
        notes.append(_notes(y, counts))
    table = pl.concat(tables).sort(["ano_eleicao", "cd_eleicao", "sg_ue", "sq_candidato"])
    check_table(table)

    local = tmp_dir / OUTPUT
    table.write_parquet(local)
    files = [_upload(store, prefix + OUTPUT, local)]
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=prefix,
        files=files,
        inputs=[m["gcs_prefix"] + MANIFEST_NAME for m in (assets_manifest, candidates_manifest)],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
