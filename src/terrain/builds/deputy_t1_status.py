"""Whether each federal deputy ran and won again at the next general election, national.

Contract of the output: data/contracts/deputy_t1_status.md. Owner build for idea 0047
(campaign 0046): `deputy_base_panel` has the t1 status only on exploration-half base pairs,
so "lost at t1" read from its next term's `elected_t0` misses winners with no
exploration-half base at t1. This build writes the status for every deputy, every state.

One row per Câmara deputy id of legislature L and t0 (2014: 55, 2018: 56, 2022: 57). The
deputy is linked to a t0 federal-deputy candidacy by `deputy_base_panel.link_deputies` (the
same rule and inputs as the panel, so the ids and links are the panel's), and that
candidacy to a t1 = t0 + 4 federal-deputy candidacy in the same state by CPF
(`amendments_panel.link_to_t1`, as the panel). No town is written, so there is no split.

Names and CPFs are used in memory only; no output, note, profile or error message holds one.
Nothing is uploaded unless every check has passed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from terrain.builds import amendments_panel as ap
from terrain.builds import cell_outcomes, municipalities, polling_place_tenure
from terrain.builds import deputy_base_panel as dbp
from terrain.builds.cell_outcomes import _upload
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "deputy_t1_status"
OUTPUT = "deputy_t1_status.parquet"
TERMS = dbp.TERMS  # t0 = 2014, 2018, 2022
LEGISLATURE = dbp.LEGISLATURE  # t0 -> the Câmara legislature elected at t0
SPEECH_DATASETS = tuple(f"camara_speeches_{LEGISLATURE[t0]}" for t0 in TERMS)

# Every module whose code decides what this build writes. Its source is part of the output
# path: this file, `deputy_base_panel` (`link_deputies`, `read_parquet_typed`,
# `read_deputados`, `tse_entries`, the terms), `amendments_panel` (`read_candidacies`,
# `read_tse_csv`, `read_votes`, `link_to_t1`, `author_keys`), `municipalities`
# (`normalise_name`, used by the link), `polling_place_tenure` (`_file`, `_fetch`) and
# `cell_outcomes` (`_upload`).
CODE_MODULES = (
    Path(__file__),
    Path(dbp.__file__),
    Path(ap.__file__),
    Path(municipalities.__file__),
    Path(polling_place_tenure.__file__),
    Path(cell_outcomes.__file__),
)

SCHEMA: dict[str, Any] = {
    "deputy_id": pl.Int64,
    "t0": pl.Int64,
    "legislature": pl.Int64,
    "uf": pl.Utf8,
    "linked_t0": pl.Boolean,
    "elected_t0": pl.Boolean,
    "t1_unlinked": pl.Boolean,
    "ran_t1": pl.Boolean,
    "won_t1": pl.Boolean,
    "ran_t1_other_office": pl.Boolean,
}
STATUS_COLUMNS = ("ran_t1", "won_t1", "ran_t1_other_office")

# --- Hashing


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def spec() -> str:
    """The constants of the design, as part of the output hash."""
    return (
        f"terms={TERMS};legislatures={LEGISLATURE};deputy={ap.DEPUTY};"
        f"won={ap.ELECTED_CODES};cpf={ap.CPF_PATTERN};ran=statewide votes>0;"
        f"other_office=any state, any CD_CARGO but {ap.DEPUTY}"
    )


def input_hash(files: list[dict[str, Any]], code: list[str] | None = None) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    return content_hash(shas, spec(), *sources)


# --- Reading


def read_offices(zip_path: Path, tmp_dir: Path) -> pl.DataFrame:
    """`cargo` and `cpf` (in memory only) of every candidacy of a `consulta_cand` zip."""
    raw = ap.read_tse_csv(zip_path, tmp_dir, ("CD_CARGO", "NR_CPF_CANDIDATO"))
    return raw.select(
        pl.col("CD_CARGO").cast(pl.Int64, strict=False).alias("cargo"),
        pl.col("NR_CPF_CANDIDATO").alias("cpf"),
    )


def _cpf() -> pl.Expr:
    return pl.col("cpf").str.strip_chars()


# --- One term


def term_status(
    t0: int,
    deputies: pl.DataFrame,
    names: pl.DataFrame,
    cand0: pl.DataFrame,
    cand1: pl.DataFrame,
    offices1: pl.DataFrame,
    votes1: pl.DataFrame,
) -> tuple[pl.DataFrame, dict[str, int]]:
    """The status rows of one term and their counts.

    `deputies`: `deputy_id`, `speeches` of legislature L. `names`: `deputy_id`, `nome`,
    `civil`. `cand0`, `cand1`: `read_candidacies` (with `cpf`) of t0 and t1. `offices1`:
    `read_offices` of t1. `votes1`: `read_votes` of t1 (`uf`, `sq`, `cd_ibge`, `votes`).

    - `linked_t0`, `uf`, `elected_t0`: the deputy's t0 federal-deputy candidacy by
      `link_deputies`; `uf` and `elected_t0` are null where it is not linked.
    - `t1_unlinked`: the t1 status cannot be read, because the deputy has no t0 candidacy or
      its CPF is empty or not 11 digits. The three status columns are null on these rows.
    - `ran_t1`: a t1 federal-deputy candidacy with the same CPF in the same state and
      statewide votes above 0 (`link_to_t1`, as `deputy_base_panel`).
    - `won_t1`: `ran_t1` and that candidacy's `CD_SIT_TOT_TURNO` is 1, 2 or 3 (a suplente,
      5, has not won).
    - `ran_t1_other_office`: a t1 candidacy with the same CPF for any other office
      (`CD_CARGO` other than 6), in any state; registered, its votes not checked.
    """
    dep0 = cand0.filter(pl.col("cargo") == ap.DEPUTY)
    twice = int(dep0["sq"].is_duplicated().sum())
    if twice:
        write_profile(
            "deputy_t1_cand",
            {(str(t0), "duplicate"): twice, (str(t0), "ok"): dep0.height - twice},
        )
        raise BuildError(f"{t0}: {twice} rows of the t0 candidates repeat a candidacy")
    link = dbp.link_deputies(deputies, names, dep0)
    linked = link.link.select("deputy_id", "sq").join(
        dep0.select("sq", "uf", "elected", "cpf"), on="sq", how="inner"
    )
    dep1 = cand1.filter(pl.col("cargo") == ap.DEPUTY)
    t1_link, bad_cpf = ap.link_to_t1(
        linked.select("sq", "uf", "cpf"), dep1.select("sq", "uf", "cpf"), votes1
    )
    won = dep1.select(pl.col("sq").alias("sq1"), pl.col("elected").alias("_won")).unique(
        subset=["sq1"], keep="first"
    )
    other = (
        offices1.filter((pl.col("cargo") != ap.DEPUTY) & ap.linkable())
        .select(_cpf().alias("_cpf"), pl.lit(True).alias("_other"))
        .unique()
    )
    rows = (
        deputies.select("deputy_id")
        .unique()
        .join(linked, on="deputy_id", how="left")
        .join(t1_link, on="sq", how="left")
        .join(won, on="sq1", how="left")
        .with_columns(_cpf().alias("_cpf"))
        .join(other, on="_cpf", how="left")
    )
    readable = pl.col("sq").is_not_null() & ap.linkable()
    rows = rows.with_columns(
        pl.lit(t0).alias("t0"),
        pl.lit(LEGISLATURE[t0]).alias("legislature"),
        pl.col("sq").is_not_null().alias("linked_t0"),
        pl.col("elected").alias("elected_t0"),
        (~readable).alias("t1_unlinked"),
        pl.when(readable).then(pl.col("ran_t1").fill_null(False)).alias("ran_t1"),
    ).with_columns(
        pl.when(readable).then(pl.col("ran_t1") & pl.col("_won").fill_null(False)).alias("won_t1"),
        pl.when(readable).then(pl.col("_other").fill_null(False)).alias("ran_t1_other_office"),
    )
    out = rows.select([pl.col(c).cast(t) for c, t in SCHEMA.items()]).sort("t0", "deputy_id")

    def n(expr: pl.Expr) -> int:
        return int(out.select(expr.fill_null(False).sum()).item())

    counts = {
        "deputies": out.height,
        "linked_t0": n(pl.col("linked_t0")),
        "double_links": link.counts["double_links"],
        "elected_t0": n(pl.col("elected_t0")),
        "t1_unlinked": n(pl.col("t1_unlinked")),
        "t1_unlinked_cpf": bad_cpf,
        "ran_t1": n(pl.col("ran_t1")),
        "won_t1": n(pl.col("won_t1")),
        "lost_t1": n(pl.col("ran_t1") & ~pl.col("won_t1")),
        "ran_t1_other_office": n(pl.col("ran_t1_other_office")),
        "other_office_not_ran_t1": n(pl.col("ran_t1_other_office") & ~pl.col("ran_t1")),
    }
    return out, counts


# --- Checks


def check_output(frame: pl.DataFrame) -> None:
    """Columns as in the contract; no (t0, deputy id) twice; the status columns agree.

    Inconsistent: a status set on a `t1_unlinked` row or missing on another one, `won_t1`
    without `ran_t1`, `uf` or `elected_t0` set without `linked_t0`.
    """
    if frame.columns != list(SCHEMA):
        raise BuildError(f"{OUTPUT}: columns differ from the contract")
    found: dict[tuple[str, str], int] = {}
    unlinked = pl.col("t1_unlinked")
    status_null = pl.any_horizontal(pl.col(c).is_null() for c in STATUS_COLUMNS)
    status_set = pl.any_horizontal(pl.col(c).is_not_null() for c in STATUS_COLUMNS)
    bad = (
        (unlinked & status_set)
        | (~unlinked & status_null)
        | (pl.col("won_t1") & ~pl.col("ran_t1")).fill_null(False)
        | (~pl.col("linked_t0") & (pl.col("uf").is_not_null() | pl.col("elected_t0").is_not_null()))
    )
    for t0 in sorted(frame["t0"].unique().to_list()):
        part = frame.filter(pl.col("t0") == t0)
        dup = int(part["deputy_id"].is_duplicated().sum())
        wrong = part.filter(bad).height
        if dup:
            found[(str(t0), "duplicate")] = dup
        if wrong:
            found[(str(t0), "inconsistent")] = wrong
    if found:
        found[("all", "ok")] = frame.height
        write_profile("deputy_t1_output", found)
        raise BuildError(
            "output checks failed: "
            + ", ".join(f"{p} {c}={k}" for (p, c), k in sorted(found.items()) if c != "ok")
        )


# --- Build


def _speech_entries(speech_manifests: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    by_name = {str(m.get("dataset")): m for m in speech_manifests}
    if sorted(by_name) != sorted(SPEECH_DATASETS) or len(speech_manifests) != len(TERMS):
        raise BuildError(f"expected the acquires {list(SPEECH_DATASETS)}, got {sorted(by_name)}")
    return {
        t0: _file(by_name[f"camara_speeches_{LEGISLATURE[t0]}"], "/deputies.parquet")
        for t0 in TERMS
    }


def _candidacies(store: Store, entry: dict[str, Any], tmp_dir: Path, *, offices: bool):
    """`read_candidacies` (with `cpf`) of a zip and, if asked, its `read_offices`."""
    path = _fetch(store, entry, tmp_dir)
    try:
        cand = ap.read_candidacies(path, tmp_dir, with_cpf=True)
        return cand, (read_offices(path, tmp_dir) if offices else None)
    finally:
        path.unlink(missing_ok=True)


def _note(t0: int, c: dict[str, int]) -> str:
    return f"{t0}: " + ", ".join(f"{k}={v}" for k, v in c.items())


def build(
    store: Store,
    general_manifest: dict[str, Any],
    chamber_manifest: dict[str, Any],
    speech_manifests: list[dict[str, Any]],
    municipalities_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `deputy_t1_status.parquet` into `<derived_root><hash>/`; return the manifest.

    The caller writes the manifest when `status` is `created`. Everything is built and
    checked locally; nothing is uploaded unless every check has passed.
    """
    general = dbp.tse_entries(general_manifest)
    cand_entries = {y: general[("consulta_cand", y)] for t0 in TERMS for y in (t0, t0 + 4)}
    vote_entries = {t0 + 4: general[("votacao_candidato_munzona", t0 + 4)] for t0 in TERMS}
    deputy_entries = _speech_entries(speech_manifests)
    chamber_entry = _file(chamber_manifest, "/deputados.csv")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    entries = [
        *cand_entries.values(),
        *vote_entries.values(),
        *deputy_entries.values(),
        chamber_entry,
        muni_entry,
    ]
    hashed = input_hash(entries)
    derived_prefix = f"{derived_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    munis = dbp.read_parquet_typed(store, muni_entry, tmp_dir, dbp.MUNICIPALITY_COLUMNS)
    tse_munis = munis.filter(pl.col("cd_tse").is_not_null())
    twice = int(tse_munis["cd_tse"].is_duplicated().sum())
    if twice:
        write_profile(
            "deputy_t1_muni",
            {("all", "duplicate"): twice, ("all", "ok"): tse_munis.height - twice},
        )
        raise BuildError(f"municipalities: {twice} rows share a cd_tse")
    chamber_path = _fetch(store, chamber_entry, tmp_dir)
    try:
        chamber = dbp.read_deputados(chamber_path)
    finally:
        chamber_path.unlink(missing_ok=True)

    candidacies: dict[int, pl.DataFrame] = {}
    offices: dict[int, pl.DataFrame] = {}
    for year, entry in sorted(cand_entries.items()):
        is_t1 = any(year == t0 + 4 for t0 in TERMS)
        cand, office = _candidacies(store, entry, tmp_dir, offices=is_t1)
        candidacies[year] = cand
        if office is not None:
            offices[year] = office

    tables: list[pl.DataFrame] = []
    notes: list[str] = []
    for t0 in TERMS:
        deputies = (
            dbp.read_parquet_typed(store, deputy_entries[t0], tmp_dir, dbp.DEPUTY_COLUMNS)
            .group_by("deputy_id")
            .agg(pl.col("speeches").sum())
        )
        path = _fetch(store, vote_entries[t0 + 4], tmp_dir)
        try:
            votes1, _ = ap.read_votes(path, tmp_dir, tse_munis)
        finally:
            path.unlink(missing_ok=True)
        frame, counts = term_status(
            t0,
            deputies,
            chamber,
            candidacies[t0],
            candidacies[t0 + 4],
            offices[t0 + 4],
            votes1,
        )
        tables.append(frame)
        notes.append(_note(t0, counts))

    table = pl.concat(tables).sort("t0", "deputy_id")
    check_output(table)

    out_dir = tmp_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    dest = out_dir / OUTPUT
    table.write_parquet(dest)

    # Every check has passed. The manifest is the caller's last step.
    files = [_upload(store, derived_prefix + OUTPUT, dest)]
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (
                general_manifest,
                chamber_manifest,
                *speech_manifests,
                municipalities_manifest,
            )
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
