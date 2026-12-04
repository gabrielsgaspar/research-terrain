"""Idea 0018's registered analysis, `0018_flood_blame` (plan: confirm/pap/0018-flood-blame.md).

Did voters at polling places flooded in May 2024 change their vote for the 2020 mayor's
party differently from voters at dry places of the same town?

- H1, the only confirmatory estimate (`h1_flooded`): OLS of the change 2020 -> 2024 in the
  vote share of the 2020 winner's party at the place (followed through mergers and 2024
  federations) on `flooded`, with town fixed effects; two-sided randomisation inference
  re-assigning `flooded` within town (2,000 draws, seed 20261204); CR1 errors by town.
- Placebo (`placebo_flooded`): the same for the 2016 winner's party, 2016 -> 2020.
- Secondary, never confirmatory: turnout (S1), the 100 m buffer (S2), the ADA layer (S3),
  PT's presidential share (S4) and the governor's party share (S5), 2022 -> 2026, and H1
  and the placebo on the exploration half and on both halves (`x_...`).

Treatment. The flood layers are public, so the blind is the shuffle: one row per 2024
polling place of the Guaíba basin (both halves of Rio Grande do Sul) goes through
`RunContext.assign` before any vote is read, with three pairs of sides (`flooded`, `dry`),
(`flooded_100m`, `dry_100m`), (`flooded_ada`, `dry_ada`). In `confirm-run` the runner swaps
each place's pairs on one coin flip, so the shuffled treatment is independent of the real
one and of every vote; in `unblind` they come back as they are. Which towns and places
enter each estimate is fixed before the assignment from the real flags and the polling-place
panels (no vote is read), so both runs use the same sample. Nothing is read from sealed/:
the vote tables are treatment-side tables (decision 0003), read only after `assign`.

Determinism: input files checked against their manifests' SHA-256, fixed seeds, numbers
rounded by the runner.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import tempfile
import zipfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain import confirm
from terrain.registered.r0018 import design as D

REPO = Path(__file__).resolve().parents[4]
MANIFESTS = REPO / "data" / "manifests"
ANALYSIS = "0018_flood_blame"
SEED = 20261204
ALPHA = 0.05
MIN_DRAWS = 100
YEARS = (2016, 2020, 2024)
GENERAL_YEARS = (2022, 2026)
# S4: PT's presidential number in both years. S5: the governor's party, Eduardo Leite's
# PSDB (45) in 2022; in 2026 his party (PSD since 2025) ran no RS governor candidate and is in
# the coalition of MDB's candidate (15), per the 2026 candidate file read on 2026-12-04.
S4_NUMBERS = {2022: "13", 2026: "13"}
S5_NUMBERS = {2022: "45", 2026: "15"}
PLACE = D.PLACE
SIDES = (("flooded", "dry"), ("flooded_100m", "dry_100m"), ("flooded_ada", "dry_ada"))
SPEC_FIELDS: dict[tuple[str, ...], Any] = {
    ("predicted_sign",): "two_sided",
    ("outcome", "dataset"): "section_votes",
    ("outcome", "variable"): "mayor_party_share_change",
    ("outcome", "window"): "term_years",
    ("treatment", "design"): "close_pair_swap",
    ("exposure",): "flooded",
    ("fixed_effects",): ["municipality"],
    ("inference", "method"): "randomisation",
    ("inference", "cluster"): "municipality",
    ("params",): {"ri_seed": SEED, "alpha": ALPHA},
}
VOTE_COLUMNS = [
    "cd_eleicao",
    "nr_turno",
    "cd_cargo",
    "cd_ibge",
    "nr_zona",
    "nr_local_votacao",
    "nr_votavel",
    "qt_votos",
    "vote_type",
    "annulled_in_results",
]
RESULT_COLUMNS = [
    "cd_ibge",
    "cd_eleicao",
    "nr_turno",
    "cd_cargo",
    "sq_candidato",
    "nr_partido",
    "qt_votos_nominais_validos",
    "qt_votos_nominais",
    "nr_federacao",
]


@dataclass(frozen=True)
class Settings:
    draws: int


def check_spec(spec: dict[str, Any]) -> Settings:
    """The specification's fields must describe what this analysis does."""
    for path, wanted in SPEC_FIELDS.items():
        value: Any = spec
        for key in path:
            value = value.get(key) if isinstance(value, dict) else None
        if value != wanted:
            raise confirm.ConfirmError(
                f"{'.'.join(path)} must be {wanted!r} for {ANALYSIS}, not {value!r}"
            )
    draws = spec["inference"].get("draws")
    if not isinstance(draws, int) or isinstance(draws, bool) or draws < MIN_DRAWS:
        raise confirm.ConfirmError(
            f"inference.draws must be a whole number of at least {MIN_DRAWS}"
        )
    return Settings(draws=draws)


# --- Reading


Read = Callable[[str], bytes]


def manifest_file(stage: str, dataset: str, suffix: str, manifests: Path | None = None) -> dict:
    """The one file of a manifest whose path ends with `suffix`; None-safe only for the
    optional general-election acquire (see `general_entries`)."""
    folder = MANIFESTS if manifests is None else manifests
    data = json.loads((folder / stage / f"{dataset}.json").read_text(encoding="utf-8"))
    hits = [f for f in data.get("files", []) if f["path"].endswith(suffix)]
    if len(hits) != 1:
        raise confirm.ConfirmError(f"{dataset}: {len(hits)} files end with {suffix}")
    return hits[0]


def general_entries(manifests: Path | None = None) -> dict[int, dict] | None:
    """The general-election section zips, if their acquire has run (else None)."""
    folder = MANIFESTS if manifests is None else manifests
    if not (folder / "acquire" / "tse_general_sections_rs.json").is_file():
        return None
    return {
        y: manifest_file("acquire", "tse_general_sections_rs", f"_{y}_RS.zip", manifests)
        for y in GENERAL_YEARS
    }


def checked(read: Read, entry: dict) -> bytes:
    data = read(entry["path"])
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise confirm.ConfirmError(f"{entry['path']} does not match its manifest's SHA-256")
    return data


def read_parquet(read: Read, entry: dict, columns: list[str]) -> pl.DataFrame:
    data = checked(read, entry)
    have = pl.read_parquet_schema(io.BytesIO(data))
    frame = pl.read_parquet(io.BytesIO(data), columns=[c for c in columns if c in have])
    return frame.with_columns(
        pl.lit(None, dtype=pl.Utf8).alias(c) for c in columns if c not in have
    )


def read_general_zip(path: Path, year: int) -> pl.DataFrame:
    """Round-1 votes for president and governor by section, from one RS section zip:
    `sg_ue`, `nr_zona`, `nr_secao`, `cd_cargo`, `number`, `votes`. Streams the CSV."""
    keep = {str(D.PRESIDENT), str(D.GOVERNOR)}
    rows: list[tuple[str, int, int, int, str, int]] = []
    with zipfile.ZipFile(path) as zf:
        members = [n for n in zf.namelist() if n.lower().endswith(f"_{year}_rs.csv")]
        if len(members) != 1:
            raise confirm.ConfirmError(f"{path.name}: {len(members)} RS CSV members")
        with zf.open(members[0]) as raw:
            reader = csv.reader(
                io.TextIOWrapper(raw, encoding="latin-1", newline=""), delimiter=";"
            )
            header = [h.strip().upper() for h in next(reader)]
            at = {
                name: header.index(name)
                for name in (
                    "NR_TURNO",
                    "CD_MUNICIPIO",
                    "NR_ZONA",
                    "NR_SECAO",
                    "CD_CARGO",
                    "NR_VOTAVEL",
                    "QT_VOTOS",
                )
            }
            for r in reader:
                if r[at["CD_CARGO"]].strip() not in keep or r[at["NR_TURNO"]].strip() != "1":
                    continue
                rows.append(
                    (
                        r[at["CD_MUNICIPIO"]].strip().zfill(5),
                        int(r[at["NR_ZONA"]]),
                        int(r[at["NR_SECAO"]]),
                        int(r[at["CD_CARGO"]]),
                        str(int(r[at["NR_VOTAVEL"]])),
                        int(r[at["QT_VOTOS"]]),
                    )
                )
    return pl.DataFrame(
        rows,
        schema={
            "sg_ue": pl.Utf8,
            "nr_zona": pl.Int32,
            "nr_secao": pl.Int32,
            "cd_cargo": pl.Int64,
            "number": pl.Utf8,
            "votes": pl.Int64,
        },
        orient="row",
    )


# --- The units and the treatment


def unit_table(places: pl.DataFrame) -> pl.DataFrame:
    """One row per 2024 basin place with a coordinate: PLACE, `unit`, `panel_id`, the three
    flags and their `dry` sides, and `in16`/`in20` (its panel_id is among that year's places
    of the same town)."""
    p24 = places.filter((pl.col("ano") == 2024) & pl.col("in_basin").fill_null(False))
    if p24.drop_nulls("panel_id").select("cd_ibge", "panel_id").is_duplicated().any():
        raise confirm.ConfirmError("a 2024 panel_id is on two places of a town")
    pairs = {
        y: places.filter((pl.col("ano") == y) & pl.col("panel_id").is_not_null())
        .select("cd_ibge", "panel_id")
        .unique()
        .with_columns(pl.lit(True).alias(f"in{y % 100}"))
        for y in (2016, 2020)
    }
    out = p24.select(
        *PLACE,
        pl.concat_str(PLACE, separator="|").alias("unit"),
        "panel_id",
        *(pl.col(f).cast(pl.Boolean) for f, _ in SIDES),
    )
    for y in (2016, 2020):
        out = out.join(pairs[y], on=["cd_ibge", "panel_id"], how="left")
    return out.with_columns(
        pl.col("in16").fill_null(False),
        pl.col("in20").fill_null(False),
        *(pl.col(f).not_().alias(dry) for f, dry in SIDES),
    ).sort(PLACE)


ELIGIBILITY = {
    # name: (panel condition, flag)
    "elig_h1": (pl.col("in20"), "flooded"),
    "elig_100m": (pl.col("in20"), "flooded_100m"),
    "elig_ada": (pl.col("in20"), "flooded_ada"),
    "elig_placebo": (pl.col("in16") & pl.col("in20"), "flooded"),
    "elig_general": (pl.lit(True), "flooded"),
}


def eligibility(units: pl.DataFrame) -> pl.DataFrame:
    """Before the assignment, from the real flags: a unit is in a sample if it meets the
    sample's panel condition and its town has at least one flooded and one dry such unit."""
    out = units
    for name, (cond, flag) in ELIGIBILITY.items():
        towns = D.towns_with_both(units.filter(cond), flag).select("cd_ibge").unique()
        out = out.with_columns(
            (cond & pl.col("cd_ibge").is_in(towns["cd_ibge"].implode())).alias(name)
        )
    return out


def links(places: pl.DataFrame, units: pl.DataFrame, year: int) -> pl.DataFrame:
    """The year's places (PLACE) and the 2024 unit whose panel_id they share, same town."""
    return (
        places.filter((pl.col("ano") == year) & pl.col("panel_id").is_not_null())
        .select(*PLACE, "panel_id")
        .join(units.select("cd_ibge", "panel_id", "unit"), on=["cd_ibge", "panel_id"])
        .select(*PLACE, "unit")
    )


# --- Outcomes


def _targets(winners: pl.DataFrame, a: int, b: int, groups: dict[str, str]) -> pl.DataFrame:
    rows = [
        (code, party)
        for code, p in winners.iter_rows()
        if p is not None
        for party in D.target_parties(p, a, b, groups)
    ]
    return pl.DataFrame(rows, schema={"cd_ibge": pl.Utf8, "party": pl.Utf8}, orient="row")


def party_change(
    units: pl.DataFrame,
    link_a: pl.DataFrame,
    link_b: pl.DataFrame,
    votes_a: tuple[pl.DataFrame, pl.DataFrame],
    votes_b: tuple[pl.DataFrame, pl.DataFrame],
    winners_a: pl.DataFrame,
    candidacies_b: pl.DataFrame,
    a: int,
    b: int,
    groups_b: dict[str, str],
) -> tuple[pl.DataFrame, int]:
    """(`unit`, `y`): share at b of the parties standing for a's winner's party, minus the
    winner's party share at a; only towns where one of those parties ran at b, units with
    valid votes in both. Returns the frame and the number of towns where none ran."""
    targets_b = _targets(winners_a, a, b, groups_b)
    ran = targets_b.join(candidacies_b, on=["cd_ibge", "party"], how="semi")
    towns_ran = ran.select("cd_ibge").unique()
    s_a = D.unit_shares(units, link_a, *votes_a, winners_a)
    s_b = D.unit_shares(units, link_b, *votes_b, targets_b)
    frame = (
        units.select("unit", "cd_ibge")
        .join(towns_ran, on="cd_ibge", how="semi")
        .join(
            s_a.select(
                "unit",
                (pl.col("target") / pl.col("valid")).alias("sa"),
                pl.col("valid").alias("va"),
            ),
            on="unit",
        )
        .join(
            s_b.select(
                "unit",
                (pl.col("target") / pl.col("valid")).alias("sb"),
                pl.col("valid").alias("vb"),
            ),
            on="unit",
        )
        .filter((pl.col("va") > 0) & (pl.col("vb") > 0))
        .select("unit", (pl.col("sb") - pl.col("sa")).alias("y"))
    )
    no_run = winners_a.select("cd_ibge").unique().join(towns_ran, on="cd_ibge", how="anti").height
    return frame, no_run


def voters(sections: pl.DataFrame, year: int) -> pl.DataFrame:
    """Registered voters by place (PLACE, `eleitor`) of one year."""
    return (
        sections.filter((pl.col("ano") == year) & pl.col("cd_ibge").is_not_null())
        .group_by(PLACE)
        .agg(pl.col("qt_eleitor").sum().alias("eleitor"))
    )


def turnout_change(
    units: pl.DataFrame,
    link_a: pl.DataFrame,
    link_b: pl.DataFrame,
    totals_a: pl.DataFrame,
    totals_b: pl.DataFrame,
    voters_a: pl.DataFrame,
    voters_b: pl.DataFrame,
) -> pl.DataFrame:
    """(`unit`, `y`): turnout at b minus turnout at a; turnout = every mayoral round-1 vote
    cast at the unit over its registered voters. Units with voters in both."""

    def turnout(link: pl.DataFrame, totals: pl.DataFrame, vot: pl.DataFrame) -> pl.DataFrame:
        cast = link.join(totals, on=PLACE).group_by("unit").agg(pl.col("cast").sum())
        reg = link.join(vot, on=PLACE).group_by("unit").agg(pl.col("eleitor").sum())
        return (
            cast.join(reg, on="unit")
            .filter(pl.col("eleitor") > 0)
            .select("unit", (pl.col("cast") / pl.col("eleitor")).alias("t"))
        )

    ta, tb = turnout(link_a, totals_a, voters_a), turnout(link_b, totals_b, voters_b)
    return (
        units.select("unit")
        .join(ta, on="unit")
        .join(tb.rename({"t": "tb"}), on="unit")
        .select("unit", (pl.col("tb") - pl.col("t")).alias("y"))
    )


def general_change(
    units: pl.DataFrame,
    sections24: pl.DataFrame,
    general: dict[int, pl.DataFrame],
    office: int,
    numbers: dict[int, str],
) -> tuple[pl.DataFrame, int]:
    """(`unit`, `y`): share of `numbers[2026]` in 2026 minus share of `numbers[2022]` in
    2022, round 1 of `office`, valid = every number but 95-98. Sections are linked to the
    2024 place of the same (TSE code, zone, section). Returns the frame and the 2022 and
    2026 sections with no 2024 section."""
    link = sections24.select("sg_ue", "nr_secao", *PLACE).join(
        units.select(*PLACE, "unit"), on=PLACE
    )
    keys = sections24.select("sg_ue", "nr_zona", "nr_secao")
    shares, unlinked = [], 0
    for year in GENERAL_YEARS:
        g = general[year].filter(pl.col("cd_cargo") == office)
        unlinked += (
            g.select("sg_ue", "nr_zona", "nr_secao")
            .unique()
            .join(keys, on=["sg_ue", "nr_zona", "nr_secao"], how="anti")
            .height
        )
        valid = ~pl.col("number").cast(pl.Int64).is_in(list(D.NON_VALID))
        per = (
            g.join(link, on=["sg_ue", "nr_zona", "nr_secao"])
            .group_by("unit")
            .agg(
                pl.col("votes").filter(valid).sum().alias("valid"),
                pl.col("votes").filter(pl.col("number") == numbers[year]).sum().alias("hit"),
            )
            .filter(pl.col("valid") > 0)
            .select("unit", (pl.col("hit") / pl.col("valid")).alias(f"s{year}"))
        )
        shares.append(per)
    frame = (
        units.select("unit")
        .join(shares[0], on="unit")
        .join(shares[1], on="unit")
        .select("unit", (pl.col("s2026") - pl.col("s2022")).alias("y"))
    )
    return frame, unlinked


# --- Estimates


def estimate(
    name: str,
    frame: pl.DataFrame,
    flag: str,
    draws: int,
    *,
    confirmatory: bool = False,
) -> tuple[dict[str, Any], dict[str, int]]:
    """One ledger row and its counts: `frame` has `y`, `cd_ibge` and `flag`."""
    frame = frame.filter(pl.col("y").is_not_null()).sort("unit")
    y = frame["y"].to_numpy().astype(float)
    d = frame[flag].cast(pl.Float64).to_numpy()
    town = frame["cd_ibge"].to_numpy()
    if frame.height:
        fit = D.fe_ols(y, d, town)
        p = D.ri_p(fit.b, D.within_town_draws(y, d, town, draws, SEED))
    else:
        fit, p = D.fe_ols(np.zeros(0), np.zeros(0), np.zeros(0)), float("nan")
    row = {
        "name": name,
        "estimate": _num(fit.b),
        "p_value": _num(p),
        "confirmatory": confirmatory,
        "clustered_se": _num(fit.se),
        "p1": _num(fit.p_cluster),
        "q025": _num(fit.q025),
        "q975": _num(fit.q975),
        "mean_y": _num(fit.mean_control),
    }
    counts = {f"{name}_units": fit.n, f"{name}_towns": fit.towns, f"{name}_flooded": fit.treated}
    return row, counts


def _num(value: float) -> float | None:
    return float(value) if np.isfinite(value) else None


def _sample(frame: pl.DataFrame, codes: Iterable[str], keep: bool) -> pl.DataFrame:
    inside = pl.col("cd_ibge").is_in(sorted(codes))
    return frame.filter(inside if keep else ~inside)


# --- The run


def analyse_data(
    units: pl.DataFrame,
    places: pl.DataFrame,
    sections: pl.DataFrame,
    votes: dict[int, pl.DataFrame],
    results: dict[int, pl.DataFrame],
    general: dict[int, pl.DataFrame] | None,
    confirmation: frozenset[str],
    draws: int,
) -> dict[str, Any]:
    """Every registered estimate from the assigned `units` and the read tables."""
    place_votes = {y: D.mayor_place_votes(votes[y]) for y in YEARS}
    link = {y: links(places, units, y) for y in YEARS}
    rs = {
        y: results[y].filter(pl.col("cd_ibge").cast(pl.Utf8).str.starts_with("43")) for y in YEARS
    }
    winners = {y: D.mayor_winners(rs[y]) for y in (2016, 2020)}
    cands = {y: D.mayor_candidacies(rs[y]) for y in (2020, 2024)}
    groups24 = D.federation_groups(
        results[2024].select("nr_partido", "nr_federacao").unique().iter_rows()
    )
    h1, no_run_24 = party_change(
        units,
        link[2020],
        link[2024],
        place_votes[2020],
        place_votes[2024],
        winners[2020],
        cands[2024],
        2020,
        2024,
        groups24,
    )
    pl_frame, no_run_20 = party_change(
        units,
        link[2016],
        link[2020],
        place_votes[2016],
        place_votes[2020],
        winners[2016],
        cands[2020],
        2016,
        2020,
        {},
    )
    turn = turnout_change(
        units,
        link[2020],
        link[2024],
        place_votes[2020][0],
        place_votes[2024][0],
        voters(sections, 2020),
        voters(sections, 2024),
    )
    u = units.select("unit", "cd_ibge", *(f for f, _ in SIDES), *ELIGIBILITY)

    def with_units(frame: pl.DataFrame, elig: str) -> pl.DataFrame:
        return frame.join(u.filter(pl.col(elig)), on="unit")

    rows: list[dict[str, Any]] = []
    counts: dict[str, int] = {}

    def add(name: str, frame: pl.DataFrame, flag: str, confirmatory: bool = False) -> None:
        row, c = estimate(name, frame, flag, draws, confirmatory=confirmatory)
        rows.append(row)
        counts.update(c)

    conf = confirmation
    add("h1_flooded", _sample(with_units(h1, "elig_h1"), conf, True), "flooded", True)
    add("placebo_flooded", _sample(with_units(pl_frame, "elig_placebo"), conf, True), "flooded")
    add("s1_turnout", _sample(with_units(turn, "elig_h1"), conf, True), "flooded")
    add("s2_flooded_100m", _sample(with_units(h1, "elig_100m"), conf, True), "flooded_100m")
    add("s3_flooded_ada", _sample(with_units(h1, "elig_ada"), conf, True), "flooded_ada")
    if general is not None:
        s24 = sections.filter((pl.col("ano") == 2024) & pl.col("cd_ibge").is_not_null())
        for name, office, numbers in (
            ("s4_pt_president", D.PRESIDENT, S4_NUMBERS),
            ("s5_governor_party", D.GOVERNOR, S5_NUMBERS),
        ):
            frame, unlinked = general_change(units, s24, general, office, numbers)
            add(name, _sample(with_units(frame, "elig_general"), conf, True), "flooded")
            counts[f"{name}_sections_unlinked"] = unlinked
    else:
        for name in ("s4_pt_president", "s5_governor_party"):
            rows.append({"name": name, "estimate": None, "p_value": None, "confirmatory": False})
    for label, keep in (("explore", False), ("both", None)):
        for name, frame, elig in (("h1", h1, "elig_h1"), ("placebo", pl_frame, "elig_placebo")):
            f = with_units(frame, elig)
            f = f if keep is None else _sample(f, conf, keep)
            add(f"x_{name}_flooded_{label}", f, "flooded")

    in_conf = pl.col("cd_ibge").is_in(sorted(conf))
    counts["towns_without_target_party_2024"] = no_run_24
    counts["towns_without_target_party_2020"] = no_run_20
    counts["general_data"] = int(general is not None)
    counts["units_basin_confirm"] = units.filter(in_conf).height
    return {"estimates": rows, "counts": counts}


def relocation_counts(
    places: pl.DataFrame, sections: pl.DataFrame, conf: frozenset[str]
) -> dict[str, int]:
    """Treatment-side counts on the confirmation half: 2020 basin places flooded by their
    2020 coordinate whose panel_id is not on a 2024 place of the town, and 2024 sections the
    TSE records as moved from another place."""
    in_conf = pl.col("cd_ibge").is_in(sorted(conf))
    p24 = places.filter(pl.col("ano") == 2024).select("cd_ibge", "panel_id").drop_nulls()
    f20 = places.filter(
        (pl.col("ano") == 2020)
        & in_conf
        & pl.col("in_basin").fill_null(False)
        & pl.col("flooded").fill_null(False)
    )
    lost = (
        f20.filter(pl.col("panel_id").is_null()).height
        + f20.drop_nulls("panel_id").join(p24, on=["cd_ibge", "panel_id"], how="anti").height
    )
    moved = sections.filter(
        (pl.col("ano") == 2024) & in_conf & pl.col("nr_local_votacao_original").is_not_null()
    ).height
    return {"flooded_2020_places_not_in_2024_panel": lost, "sections_moved_2024": moved}


@confirm.register(ANALYSIS, national=True)
def analyse(ctx: confirm.RunContext) -> dict[str, Any]:
    """The registered entry point (both confirmation halves, decision 0011)."""
    settings = check_spec(dict(ctx.spec))
    if not ctx.national:
        raise confirm.ConfirmError(f"{ANALYSIS} runs on the national confirmation half")
    places = read_parquet(
        ctx.read,
        manifest_file("build", "flood_places", "flood_places.parquet"),
        ["ano", *PLACE, "panel_id", "in_basin", "flooded", "flooded_100m", "flooded_ada"],
    )
    sections = read_parquet(
        ctx.read,
        manifest_file("build", "flood_places", "flood_sections.parquet"),
        [
            "ano",
            "cd_ibge",
            "sg_ue",
            "nr_zona",
            "nr_secao",
            "nr_local_votacao",
            "qt_eleitor",
            "nr_local_votacao_original",
        ],
    )
    units = eligibility(unit_table(places))
    units = ctx.assign(units, key=PLACE, side_columns=SIDES, negate=())
    votes = {
        y: read_parquet(
            ctx.read,
            manifest_file("build", "section_votes", f"section_votes_{y}_RS.parquet"),
            VOTE_COLUMNS,
        )
        for y in YEARS
    }
    results = {
        y: read_parquet(
            ctx.read,
            manifest_file("build", "tse_results", f"candidate_votes_{y}.parquet"),
            RESULT_COLUMNS,
        )
        for y in YEARS
    }
    general: dict[int, pl.DataFrame] | None = None
    entries = general_entries()
    if entries is not None:
        general = {}
        with tempfile.TemporaryDirectory() as tmp:
            for y, entry in entries.items():
                local = Path(tmp) / Path(entry["path"]).name
                ctx.download(entry["path"], local)
                if hashlib.sha256(local.read_bytes()).hexdigest() != entry["sha256"]:
                    raise confirm.ConfirmError(f"{entry['path']} does not match its manifest")
                general[y] = read_general_zip(local, y)
                local.unlink()
    out = analyse_data(
        units, places, sections, votes, results, general, ctx.municipalities, settings.draws
    )
    out["counts"].update(relocation_counts(places, sections, ctx.municipalities))
    out["counts"]["draws"] = settings.draws
    out["values"] = {"alpha": ALPHA, "ri_seed": float(SEED)}
    return out
