"""Which exploration-half towns CGU drew in its audit lotteries, draws 1 to 40 (idea 0052).

Contract of the output: data/contracts/audit_lottery_towns.md. Decisions 0001 and 0011
(national: both exploration lists apply).

CGU's audit file (`cgu_audits`) has one row per audit report, with the town as a NAME, the
state, and the edition of the lottery programme. This build splits the cells that name
several towns, matches every (state, name) pair to a municipality by the rule
`amendments_panel` uses for CGU recipients (state and normalised name, `ap.with_norm`), and
writes one row per exploration-half town, drawn or not, and one row per draw and drawn
exploration town.

Being drawn is a treatment assigned by lottery, not an outcome. The halves are handled all
the same exactly as `town_individual_amendments` handles them: only exploration-half towns
are written, and the build creates no sealed folder. The manifest notes hold national counts
per draw of a public list (rows, pairs, matched, unmatched): the match is checked before
the halves are told apart. Nothing here estimates anything, and no eligibility rule is
applied: `is_capital` is a fact, written so that a later step can apply one.

Only `uf`, `municipio` and `edicao_sorteio_fef` are read from the file. The file holds no
person; no report title or unit name is stored in it (`data/contracts/cgu_audits.md`).
"""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path
from typing import Any

import polars as pl

from terrain.builds import amendments_panel as ap
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build", "draws_table", "edition_kind", "pairs_of", "towns_table"]

DATASET = "audit_lottery_towns"
TOWNS_FILE = "towns.parquet"
DRAWS_FILE = "draws.parquet"
AUDITS_FILE = "/cgu_audits.jsonl.gz"
MUNICIPALITIES_FILE = "/municipalities.parquet"
MUNICIPALITY_COLUMNS = ("cd_ibge", "uf", "name_ibge")
AUDIT_COLUMNS = ("uf", "municipio", "edicao_sorteio_fef")

FIRST_DRAW, LAST_DRAW = 1, 40  # the random lotteries, 2003 to February 2015
DRAW_PATTERN = re.compile(r"\d{3}")
SEPARATOR = ";"  # between the towns, and between the states, of one cell
MAX_UNMATCHED = 0.05  # share of the (draw, state, name) pairs of draws 1-40
TOP_UNMATCHED = 20  # unmatched (state, normalised name) pairs listed in the notes
DRAW, OTHER, NONE = "draw", "other", "none"

# The 27 capitals (26 states and the Federal District) by IBGE code, with the normalised name
# the build checks against `municipalities`. A fact about the town, not an eligibility rule.
CAPITALS = {
    "1100205": "PORTO VELHO",
    "1200401": "RIO BRANCO",
    "1302603": "MANAUS",
    "1400100": "BOA VISTA",
    "1501402": "BELEM",
    "1600303": "MACAPA",
    "1721000": "PALMAS",
    "2111300": "SAO LUIS",
    "2211001": "TERESINA",
    "2304400": "FORTALEZA",
    "2408102": "NATAL",
    "2507507": "JOAO PESSOA",
    "2611606": "RECIFE",
    "2704302": "MACEIO",
    "2800308": "ARACAJU",
    "2927408": "SALVADOR",
    "3106200": "BELO HORIZONTE",
    "3205309": "VITORIA",
    "3304557": "RIO DE JANEIRO",
    "3550308": "SAO PAULO",
    "4106902": "CURITIBA",
    "4205407": "FLORIANOPOLIS",
    "4314902": "PORTO ALEGRE",
    "5002704": "CAMPO GRANDE",
    "5103403": "CUIABA",
    "5208707": "GOIANIA",
    "5300108": "BRASILIA",
}

TOWNS_SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "n_draws": pl.Int64,
    "first_draw": pl.Int64,
    "last_draw": pl.Int64,
    "drawn": pl.Boolean,
    "in_other_edition": pl.Boolean,
    "is_capital": pl.Boolean,
}
DRAWS_SCHEMA: dict[str, Any] = {
    "edition": pl.Int64,
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "n_reports": pl.Int64,
}
PAIR_SCHEMA: dict[str, Any] = {
    "kind": pl.Utf8,
    "edition": pl.Int64,
    "uf": pl.Utf8,
    "muni": pl.Utf8,
    "paired": pl.Boolean,
}

# Every module whose code decides what this build writes: this file and `amendments_panel`
# (the name normalisation and the parquet reader) with every module it lists: `explore`,
# `parties`, `place_outcomes` (`read_lists`), `cell_outcomes` (the upload) and
# `polling_place_tenure` (`_file` picks the inputs, `_fetch` checks their SHA-256).
CODE_MODULES = (Path(__file__), *ap.CODE_MODULES)


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    spec = (
        f"draws={FIRST_DRAW}-{LAST_DRAW};sep={SEPARATOR};max_unmatched={MAX_UNMATCHED};"
        f"capitals={sorted(CAPITALS.items())}"
    )
    sources = code_sources() if code is None else code
    return content_hash(shas, ",".join(split_shas), spec, *sources)


# --- Reading the audit rows


def edition_kind(text: str | None) -> tuple[str, int | None]:
    """`("draw", n)` for '001' to '040'; `("other", None)` for any other non-empty value
    ('000', 'V01', 'E02', 'GM1', a later number); `("none", None)` for an empty cell."""
    value = (text or "").strip()
    if not value:
        return NONE, None
    if DRAW_PATTERN.fullmatch(value) and FIRST_DRAW <= int(value) <= LAST_DRAW:
        return DRAW, int(value)
    return OTHER, None


def read_audits(path: Path) -> list[dict[str, str]]:
    """The three columns the build needs of every row, as text ("" for null)."""
    rows: list[dict[str, str]] = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            record = json.loads(line)
            if any(c not in record for c in AUDIT_COLUMNS):
                raise BuildError(f"{path.name} lacks a column the build needs")
            rows.append({c: str(record[c] or "").strip() for c in AUDIT_COLUMNS})
    return rows


def _parts(cell: str) -> list[str]:
    return [p.strip() for p in cell.split(SEPARATOR) if p.strip()]


def pairs_of(uf_cell: str, muni_cell: str) -> list[tuple[str, str, bool]]:
    """The (state, town name, paired) of one row: one per town named in the cell.

    Cells are split on `;`. With as many states as towns they pair by position; with one
    state it goes with every town; otherwise (no state, or another number) the town has no
    state: `paired` is False, the state is "" and it counts as unmatched. An empty town cell
    gives nothing.
    """
    towns, states = _parts(muni_cell), _parts(uf_cell)
    if len(states) == len(towns):
        return [(s.upper(), t, True) for s, t in zip(states, towns, strict=True)]
    if len(states) == 1:
        return [(states[0].upper(), t, True) for t in towns]
    return [("", t, False) for t in towns]


def explode(rows: list[dict[str, str]]) -> tuple[pl.DataFrame, dict[str, Any]]:
    """One row per audit row and town it names, for the rows with an edition (`PAIR_SCHEMA`);
    and counts: rows per draw, rows with no town per draw, rows per other edition value."""
    out: list[tuple[str, int | None, str, str, bool]] = []
    rows_per_draw: dict[int, int] = {}
    no_town: dict[int, int] = {}
    multi: dict[int, int] = {}
    other_values: dict[str, int] = {}
    no_edition = 0
    for row in rows:
        kind, edition = edition_kind(row["edicao_sorteio_fef"])
        if kind == NONE:
            no_edition += 1
            continue
        pairs = pairs_of(row["uf"], row["municipio"])
        if edition is None:
            value = row["edicao_sorteio_fef"][:12]
            other_values[value] = other_values.get(value, 0) + 1
        else:
            rows_per_draw[edition] = rows_per_draw.get(edition, 0) + 1
            if not pairs:
                no_town[edition] = no_town.get(edition, 0) + 1
            if len(pairs) > 1:
                multi[edition] = multi.get(edition, 0) + 1
        out.extend((kind, edition, uf, muni, paired) for uf, muni, paired in pairs)
    frame = pl.DataFrame(out, schema=PAIR_SCHEMA, orient="row")
    return frame, {
        "rows": rows_per_draw,
        "no_town": no_town,
        "multi": multi,
        "other_values": other_values,
        "no_edition": no_edition,
    }


# --- The match


def match_towns(pairs: pl.DataFrame, munis: pl.DataFrame) -> pl.DataFrame:
    """Add `name_key` and `cd_ibge` (null where nothing matches) to the pairs.

    The key is the one `ap.match_recipients` builds for CGU recipients: the state letters,
    upper case, and `ap.with_norm` of the name (upper case, no accents, letters and spaces
    only). Two municipalities with the same key stop the build.
    """
    key = (
        munis.select("cd_ibge", pl.col("uf").str.to_uppercase().alias("uf_key"), "name_ibge")
        .pipe(ap.with_norm, "name_ibge", "name_key")
        .select("cd_ibge", "uf_key", "name_key")
    )
    if key.select(pl.struct("uf_key", "name_key").is_duplicated().any()).item():
        raise BuildError("municipalities: two municipalities share a state and a normalised name")
    rows = pairs.pipe(ap.with_norm, "muni", "name_key").with_columns(pl.col("uf").alias("uf_key"))
    return rows.join(key, on=["uf_key", "name_key"], how="left").drop("uf_key")


def draw_counts(matched: pl.DataFrame) -> dict[int, dict[str, int]]:
    """Per draw, over the distinct (state, normalised name) pairs: `pairs`, `matched` (to a
    municipality, either half), `unmatched`, of which `unpaired` (the cell gave no state)."""
    distinct = (
        matched.filter(pl.col("kind") == DRAW)
        .group_by("edition", "uf", "name_key")
        .agg(pl.col("cd_ibge").first(), pl.col("paired").all())
    )
    counts = (
        distinct.group_by("edition")
        .agg(
            pl.len().alias("pairs"),
            pl.col("cd_ibge").is_not_null().sum().alias("matched"),
            pl.col("cd_ibge").is_null().sum().alias("unmatched"),
            (~pl.col("paired")).sum().alias("unpaired"),
            pl.col("cd_ibge").drop_nulls().n_unique().alias("towns"),
        )
        .sort("edition")
    )
    return {int(r["edition"]): {k: int(v) for k, v in r.items()} for r in counts.to_dicts()}


def check_match(counts: dict[int, dict[str, int]], *, max_unmatched: float) -> float:
    """The unmatched share of the pairs of draws 1-40; above `max_unmatched` the build stops
    (profile `lottery_town_match`: pairs over all draws, by category)."""
    pairs = sum(c["pairs"] for c in counts.values())
    if not pairs:
        raise BuildError("no row of draws 001-040 names a town")
    unmatched = sum(c["unmatched"] for c in counts.values())
    unpaired = sum(c["unpaired"] for c in counts.values())
    if unmatched > max_unmatched * pairs:
        write_profile(
            "lottery_town_match",
            {
                ("all", "ok"): pairs - unmatched,
                ("all", "not_in_reference"): unmatched - unpaired,
                ("all", "inconsistent"): unpaired,
            },
        )
        raise BuildError(
            f"{unmatched} of {pairs} (draw, state, town name) pairs of draws 001-040 match "
            f"no municipality"
        )
    return unmatched / pairs


# --- The tables


def draws_table(matched: pl.DataFrame, town_list: pl.DataFrame) -> pl.DataFrame:
    """One row per draw 1-40 and town of `town_list` named in it, with the audit rows that
    name it (`n_reports`). Towns outside `town_list` are dropped here."""
    table = (
        matched.filter((pl.col("kind") == DRAW) & pl.col("cd_ibge").is_not_null())
        .group_by("edition", "cd_ibge")
        .agg(pl.len().alias("n_reports"))
        .join(town_list.select("cd_ibge", "uf"), on="cd_ibge", how="inner")
    )
    return table.select([pl.col(n).cast(t) for n, t in DRAWS_SCHEMA.items()]).sort(
        "edition", "cd_ibge"
    )


def towns_table(
    draws: pl.DataFrame, matched: pl.DataFrame, town_list: pl.DataFrame
) -> pl.DataFrame:
    """Every town of `town_list`, drawn or not: the number of distinct draws 1-40 that name
    it, the first and the last (null if none), `drawn`, `in_other_edition` and `is_capital`."""
    per_town = draws.group_by("cd_ibge").agg(
        pl.col("edition").n_unique().alias("n_draws"),
        pl.col("edition").min().alias("first_draw"),
        pl.col("edition").max().alias("last_draw"),
    )
    other = (
        matched.filter((pl.col("kind") == OTHER) & pl.col("cd_ibge").is_not_null())
        .select("cd_ibge")
        .unique()
        .with_columns(pl.lit(True).alias("in_other_edition"))
    )
    table = (
        town_list.select("cd_ibge", "uf")
        .join(per_town, on="cd_ibge", how="left")
        .join(other, on="cd_ibge", how="left")
        .with_columns(
            pl.col("n_draws").fill_null(0),
            pl.col("in_other_edition").fill_null(False),
            pl.col("cd_ibge").is_in(sorted(CAPITALS)).alias("is_capital"),
        )
        .with_columns((pl.col("n_draws") > 0).alias("drawn"))
    )
    return table.select([pl.col(n).cast(t) for n, t in TOWNS_SCHEMA.items()]).sort("cd_ibge")


# --- Checks


def check_capitals(munis: pl.DataFrame) -> int:
    """Every capital code found in `municipalities` carries the capital's name; returns how
    many of the 27 are there."""
    found = munis.filter(pl.col("cd_ibge").is_in(sorted(CAPITALS))).pipe(
        ap.with_norm, "name_ibge", "name_key"
    )
    wrong = sum(CAPITALS[c] != n for c, n in found.select("cd_ibge", "name_key").iter_rows())
    if wrong:
        raise BuildError(f"{wrong} capital codes carry another name in municipalities")
    return found.height


def check_outputs(towns: pl.DataFrame, draws: pl.DataFrame, town_ids: list[str]) -> None:
    """The contract's checks on the two outputs. Counts only."""
    for name, frame, schema in (
        (TOWNS_FILE, towns, TOWNS_SCHEMA),
        (DRAWS_FILE, draws, DRAWS_SCHEMA),
    ):
        if frame.columns != list(schema) or frame.schema != pl.Schema(schema):
            raise BuildError(f"{name}: the columns differ from the contract")
        if frame.filter(~pl.col("cd_ibge").is_in(town_ids)).height:
            raise BuildError(f"{name}: a town outside the exploration towns")
    if towns["cd_ibge"].to_list() != sorted(town_ids):
        raise BuildError(f"{TOWNS_FILE} has not exactly one row per exploration town")
    if draws.select(pl.struct("edition", "cd_ibge").is_duplicated().any()).item():
        raise BuildError(f"{DRAWS_FILE}: an (edition, cd_ibge) appears twice")
    if draws.filter(~pl.col("edition").is_between(FIRST_DRAW, LAST_DRAW)).height:
        raise BuildError(f"{DRAWS_FILE}: an edition outside {FIRST_DRAW}-{LAST_DRAW}")
    if draws.filter(pl.col("n_reports") < 1).height:
        raise BuildError(f"{DRAWS_FILE}: a row with no audit report")
    if draws.select(pl.any_horizontal(pl.all().is_null()).any()).item():
        raise BuildError(f"{DRAWS_FILE}: a null cell")
    never = towns.filter(~pl.col("drawn"))
    if never.filter(
        (pl.col("n_draws") != 0)
        | pl.col("first_draw").is_not_null()
        | pl.col("last_draw").is_not_null()
    ).height:
        raise BuildError(f"{TOWNS_FILE}: a town never drawn carries a draw")
    drawn = towns.filter(pl.col("drawn"))
    if drawn.filter(
        (pl.col("n_draws") < 1)
        | pl.col("first_draw").is_null()
        | pl.col("last_draw").is_null()
        | (pl.col("first_draw") > pl.col("last_draw"))
        | (pl.col("n_draws") > pl.col("last_draw") - pl.col("first_draw") + 1)
    ).height:
        raise BuildError(f"{TOWNS_FILE}: a drawn town whose draws do not add up")
    if int(towns["n_draws"].sum()) != draws.height:
        raise BuildError(f"{TOWNS_FILE} and {DRAWS_FILE} disagree on the number of draws")
    if towns.select(
        pl.any_horizontal(
            pl.col(c).is_null() for c in TOWNS_SCHEMA if c not in ("first_draw", "last_draw")
        ).any()
    ).item():
        raise BuildError(f"{TOWNS_FILE}: a null cell")


# --- Notes


def _draw_notes(counts: dict[int, dict[str, int]], stats: dict[str, Any]) -> list[str]:
    notes = []
    for edition in range(FIRST_DRAW, LAST_DRAW + 1):
        c = counts.get(
            edition, {"pairs": 0, "matched": 0, "unmatched": 0, "unpaired": 0, "towns": 0}
        )
        notes.append(
            f"draw_{edition:03d}: rows={stats['rows'].get(edition, 0)}, "
            f"rows_no_town={stats['no_town'].get(edition, 0)}, "
            f"rows_several_towns={stats['multi'].get(edition, 0)}, pairs={c['pairs']}, "
            f"matched={c['matched']}, municipalities={c['towns']}, unmatched={c['unmatched']} "
            f"(no state for the town: {c['unpaired']})"
        )
    return notes


def _top_unmatched(matched: pl.DataFrame) -> str:
    """The most frequent unmatched (state, normalised town name) pairs of draws 1-40, by the
    number of draws that name them. Town names of a public list only."""
    top = (
        matched.filter((pl.col("kind") == DRAW) & pl.col("cd_ibge").is_null())
        .group_by("uf", "name_key")
        .agg(pl.col("edition").n_unique().alias("n"))
        .sort(["n", "uf", "name_key"], descending=[True, False, False])
        .head(TOP_UNMATCHED)
    )
    return ", ".join(f"{uf or '?'}/{name}={n}" for uf, name, n in top.iter_rows()) or "none"


# --- Build


def build(
    store: Store,
    audits_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    max_unmatched: float = MAX_UNMATCHED,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `towns.parquet` and `draws.parquet` into `<derived_root><hash>/`; return the
    manifest.

    The caller writes the manifest when `status` is `created`. Everything is built and checked
    locally; nothing is uploaded unless every check has passed, and no sealed folder is
    created or read.
    """
    explore, split_shas = read_lists(store)
    audits_entry = _file(audits_manifest, AUDITS_FILE)
    muni_entry = _file(municipalities_manifest, MUNICIPALITIES_FILE)
    hashed = input_hash([audits_entry, muni_entry], split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    tmp_dir.mkdir(parents=True, exist_ok=True)
    munis = _fetch_frame(store, muni_entry, tmp_dir, MUNICIPALITY_COLUMNS).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("uf").cast(pl.Utf8)
    )
    town_list = (
        munis.filter(pl.col("cd_ibge").is_in(sorted(explore)))
        .select("cd_ibge", "uf")
        .sort("cd_ibge")
    )
    town_ids = town_list["cd_ibge"].to_list()
    if not town_ids:
        raise BuildError("no exploration town in municipalities")
    capitals_found = check_capitals(munis)

    audits_path = _fetch(store, audits_entry, tmp_dir)
    try:
        rows = read_audits(audits_path)
    finally:
        audits_path.unlink(missing_ok=True)
    pairs, stats = explode(rows)
    n_rows = len(rows)
    del rows
    matched = match_towns(pairs, munis)
    counts = draw_counts(matched)
    unmatched_share = check_match(counts, max_unmatched=max_unmatched)

    # From here on only the exploration towns: `draws_table` drops every other code.
    draws = draws_table(matched, town_list)
    towns = towns_table(draws, matched, town_list)
    check_outputs(towns, draws, town_ids)

    n_pairs = sum(c["pairs"] for c in counts.values())
    n_unmatched = sum(c["unmatched"] for c in counts.values())
    drawn = towns.filter(pl.col("drawn"))
    by_draws = drawn.group_by("n_draws").len().sort("n_draws")
    others = sorted(stats["other_values"].items())
    notes = [
        f"draws={FIRST_DRAW:03d}-{LAST_DRAW:03d}, file_rows={n_rows}, "
        f"rows_without_edition={stats['no_edition']}, "
        f"rows_in_draws={sum(stats['rows'].values())}, "
        f"rows_in_other_editions={sum(stats['other_values'].values())}",
        "national counts of a public list, both halves (per draw: audit rows, distinct "
        "state-name pairs, pairs matched to a municipality, pairs unmatched)",
        *_draw_notes(counts, stats),
        "draws_with_no_row="
        + (
            ",".join(
                f"{e:03d}" for e in range(FIRST_DRAW, LAST_DRAW + 1) if not stats["rows"].get(e)
            )
            or "none"
        ),
        f"pairs_total={n_pairs}, unmatched_total={n_unmatched}, "
        f"unmatched_share={unmatched_share:.6f} (the build stops above {max_unmatched})",
        f"top_unmatched (state/normalised name=draws, at most {TOP_UNMATCHED}): "
        f"{_top_unmatched(matched)}",
        "other_edition_rows (not draws, never counted as drawn): "
        + (", ".join(f"{v}={n}" for v, n in others) or "none"),
        f"capitals_in_municipalities={capitals_found} of {len(CAPITALS)}",
        "exploration half only from here: the two files hold exploration-half towns only",
        f"exploration_towns_written={towns.height}, of_those_drawn={drawn.height}, "
        f"never_drawn={towns.height - drawn.height}, "
        f"in_other_edition={int(towns['in_other_edition'].sum())}, "
        f"capitals={int(towns['is_capital'].sum())}, draw_rows={draws.height}",
        "exploration_towns_by_number_of_draws="
        + (",".join(f"{k}:{n}" for k, n in by_draws.iter_rows()) or "none"),
    ]

    out_dir = tmp_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    files = []
    targets = []
    for name, frame in ((TOWNS_FILE, towns), (DRAWS_FILE, draws)):
        target = out_dir / name
        frame.write_parquet(target, compression="zstd", statistics=False)
        targets.append((name, target))

    # Every check has passed. The manifest is the caller's last step.
    for name, target in targets:
        files.append(_upload(store, derived_prefix + name, target))
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME for m in (audits_manifest, municipalities_manifest)
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
