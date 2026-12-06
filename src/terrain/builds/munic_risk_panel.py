"""MUNIC disaster-risk instruments by edition, and their changes against rain shocks (idea 0036).

Contract of the output: data/contracts/munic_risk_panel.md. The rules below were fixed on
2026-12-06, before any answer was read by shock (decided by the planner's worker under
Gabriel's delegation of 2026-12-03, extended 2026-12-05). Not split by half: explore
scripts restrict to the exploration half.

- Editions: the four MUNIC editions with a disaster-risk module, 2013, 2017, 2020, 2025.
- Instruments: the 24 asked in all four (`ITEMS`), in four groups: planning (8), flood
  management (7), landslide management (7), civil-defence structures (2).
- Answers: "Sim" is held, "Não" is not held; a refusal or "does not know" is null.
- Skips: 2013 and 2017 ask a group's items only after a filter question. A skipped item
  is not held when the filter says the town has none of the group (2013: "Nenhum
  instrumento", or "Não sabe informar" where that is the only answer besides "Sim"; 2017:
  the "Nenhum" box), and null when the filter says the town does not know (`FILTERS`). A
  skip no filter explains is null and counted; more than `MAX_BAD_SHARE` of an edition's
  towns stops the build.
- Changes: for each pair of consecutive editions, an instrument is new if it is held at
  the later edition and not at the earlier one, both answers known.
- Shock: the town's monthly precipitation (`rain_monthly.parquet` of `rain_exposure`)
  in the months between two editions, from January of the year after the earlier edition
  to December of the year before the later one (`WINDOWS`), so no month of a survey year
  is in a window. A month is extreme when strictly above the town's own 99th percentile
  (linear interpolation) of its 360 monthly totals of 1981-2010, as in `rain_exposure`.
"""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash, sha256_file
from terrain.ods import read_sheet
from terrain.profile import write_profile
from terrain.storage import ObjectExistsError, Store

DATASET = "munic_risk_panel"
ITEMS_FILE = "munic_risk_items.parquet"
CHANGES_FILE = "munic_risk_changes.parquet"
MUNICIPALITIES_FILE = "municipalities.parquet"
RAIN_FILE = "rain_monthly.parquet"

NORMAL = (1981, 2010)  # as terrain.builds.rain_exposure (a test checks)
P99 = 99.0
MAX_BAD_SHARE = 0.01  # unexplained skips or unknown answers, per edition and item
MAX_REPEAT = 10_000  # empty rows or cells in a sheet kept by the ODS reader


class BuildError(ValueError):
    """Raised when an input or a check breaks the contract."""


@dataclass(frozen=True)
class Source:
    file: str  # the acquire file's name
    member: str | None  # the ODS inside the zip, or None for a bare ODS
    sheet: str
    code: str  # the municipality code column


SOURCES = {
    2013: Source("base_MUNIC_ods_2013.zip", "base.ods", "Gestão de riscos", "A1"),
    2017: Source("Base_MUNIC_2017_ods.zip", "Base_MUNIC_2017.ods", "Gestão_de_risco", "CODMUN"),
    2020: Source("Base_MUNIC_2020.ods", None, "Gestão_de_riscos", "CODMUN"),
    2025: Source("Base_MUNIC_2025.ods", None, "Gestão_de_riscos_e_desastres", "COD_MUNICIPIO"),
}
EDITIONS = tuple(sorted(SOURCES))

# name: (group, column in 2013, 2017, 2020, 2025). Columns compared in upper case.
ITEMS: dict[str, tuple[str, str, str, str, str]] = {
    "pd_flood": ("planning", "A183", "MGRD171", "MGRD171", "MGRD171"),
    "luos_flood": ("planning", "A184", "MGRD172", "MGRD172", "MGRD172"),
    "law_flood": ("planning", "A185", "MGRD173", "MGRD173", "MGRD173"),
    "pd_slide": ("planning", "A186", "MGRD174", "MGRD174", "MGRD174"),
    "luos_slide": ("planning", "A187", "MGRD175", "MGRD175", "MGRD175"),
    "law_slide": ("planning", "A188", "MGRD176", "MGRD176", "MGRD176"),
    "pmrr": ("planning", "A189", "MGRD177", "MGRD177", "MGRD177"),
    "geotech_chart": ("planning", "A190", "MGRD178", "MGRD178", "MGRD178"),
    "flood_map": ("flood", "A196", "MGRD181", "MGRD181", "MGRD181"),
    "flood_relocation": ("flood", "A197", "MGRD182", "MGRD182", "MGRD182"),
    "flood_control": ("flood", "A198", "MGRD183", "MGRD183", "MGRD183"),
    "flood_contingency": ("flood", "A199", "MGRD184", "MGRD184", "MGRD184"),
    "flood_engineering": ("flood", "A200", "MGRD185", "MGRD185", "MGRD185"),
    "flood_warning": ("flood", "A201", "MGRD186", "MGRD186", "MGRD186"),
    "flood_register": ("flood", "A202", "MGRD187", "MGRD187", "MGRD187"),
    "slide_map": ("slide", "A206", "MGRD191", "MGRD201", "MGRD201"),
    "slide_relocation": ("slide", "A207", "MGRD192", "MGRD202", "MGRD202"),
    "slide_control": ("slide", "A208", "MGRD193", "MGRD203", "MGRD203"),
    "slide_contingency": ("slide", "A209", "MGRD194", "MGRD204", "MGRD204"),
    "slide_engineering": ("slide", "A210", "MGRD195", "MGRD205", "MGRD205"),
    "slide_warning": ("slide", "A211", "MGRD196", "MGRD206", "MGRD206"),
    "slide_register": ("slide", "A212", "MGRD197", "MGRD207", "MGRD207"),
    "compdec": ("structures", "A221", "MGRD202", "MGRD212", "MGRD212"),
    "nudec": ("structures", "A225", "MGRD203", "MGRD213", "MGRD213"),
}
GROUPS = ("planning", "flood", "slide", "structures")

# Filters that explain a skipped item: edition -> group -> [(column, answer, held)].
# `held` is False (the town has none of the group) or None (it does not know).
FILTERS: dict[int, dict[str, list[tuple[str, str, bool | None]]]] = {
    2013: {
        "planning": [("A182", "Nenhum instrumento", False)],
        # "Sim" and "Não sabe informar" are the only answers besides a refusal.
        "flood": [("A195", "Não sabe informar", False)],
        "slide": [("A205", "Não sabe informar", False)],
        "structures": [("A219", "Não", False)],
    },
    2017: {
        "planning": [("MGRD179", "Sim", False)],
        "flood": [("MGRD188", "Sim", False)],
        "slide": [("MGRD198", "Sim", False)],
        "structures": [("MGRD204", "Sim", False), ("MGRD205", "Sim", None)],
    },
    2020: {},
    2025: {"structures": [("MGRD215", "Sim", False), ("MGRD216", "Sim", None)]},
}

HELD = {"sim": True, "não": False}
UNKNOWN = frozenset({"recusa", "não informou", "não sabe", "não sabe informar"})
SKIPS = frozenset({"", "-", "não aplicável"})

# Between two editions: from January of the year after the earlier one to December of the
# year before the later one. Keyed by the later edition.
WINDOWS = {
    2017: ((2014, 1), (2016, 12)),
    2020: ((2018, 1), (2019, 12)),
    2025: ((2021, 1), (2024, 12)),
}

ITEMS_SCHEMA = pl.Schema(
    {
        "cd_ibge": pl.Utf8,
        "edition": pl.Int32,
        "item": pl.Utf8,
        "group": pl.Utf8,
        "answer_raw": pl.Utf8,
        "held": pl.Boolean,
        "how": pl.Utf8,
    }
)
CHANGES_SCHEMA = pl.Schema(
    {
        "cd_ibge": pl.Utf8,
        "edition": pl.Int32,
        "prev_edition": pl.Int32,
        "items_valid": pl.Int32,
        "held_prev": pl.Int32,
        "held_now": pl.Int32,
        "n_new": pl.Int32,
        "n_lost": pl.Int32,
        "any_new": pl.Boolean,
        "window_start": pl.Utf8,
        "window_end": pl.Utf8,
        "window_months": pl.Int32,
        "p99_mm": pl.Float64,
        "max_mm": pl.Float64,
        "max_ratio": pl.Float64,
        "months_above_p99": pl.Int32,
        "exposed": pl.Boolean,
    }
)

# Every module whose code decides what this build writes; its source is part of the
# output path.
CODE_MODULES = (Path(__file__), Path(read_sheet.__code__.co_filename))


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(files: list[dict[str, Any]], code: list[str] | None = None) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    return content_hash(shas, *(code_sources() if code is None else code))


# --- Reading an edition


def _norm(text: str) -> str:
    return " ".join(text.split()).lower()


def column_of(edition: int, item: str) -> str:
    return ITEMS[item][1 + EDITIONS.index(edition)]


def read_edition(ods: bytes, edition: int) -> list[dict[str, str]]:
    """Rows of the edition's risk sheet as {upper-case column: text}, codes as given."""
    source = SOURCES[edition]
    rows = read_sheet(ods, source.sheet, max_repeat=MAX_REPEAT)
    if not rows:
        raise BuildError(f"MUNIC {edition}: the sheet {source.sheet!r} is empty")
    header = [h.strip().upper() for h in rows[0]]
    wanted = {source.code.upper()}
    wanted |= {column_of(edition, i) for i in ITEMS}
    wanted |= {c for filters in FILTERS[edition].values() for c, _, _ in filters}
    missing = sorted(wanted - set(header))
    if missing:
        raise BuildError(f"MUNIC {edition}: columns missing from {source.sheet!r}: {missing}")
    at = {c: header.index(c) for c in wanted}
    out = []
    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue
        out.append({c: (row[j].strip() if j < len(row) else "") for c, j in at.items()})
    return out


def map_codes(
    rows: list[dict[str, str]], edition: int, municipalities: list[str]
) -> list[tuple[str, dict[str, str]]]:
    """(7-digit IBGE code, row) pairs; 6-digit codes (2013) are matched on their first six
    digits. A code that is not a municipality, or repeats, stops the build."""
    source = SOURCES[edition]
    known = set(municipalities)
    by_six: dict[str, list[str]] = {}
    for code in municipalities:
        by_six.setdefault(code[:6], []).append(code)
    counts = {"ok": 0, "not_in_reference": 0, "ambiguous": 0, "duplicate": 0}
    out: list[tuple[str, dict[str, str]]] = []
    seen: set[str] = set()
    for row in rows:
        raw = row[source.code.upper()]
        if raw.isdigit() and len(raw) == 7 and raw in known:
            code = raw
        elif raw.isdigit() and len(raw) == 6 and len(by_six.get(raw, [])) == 1:
            code = by_six[raw][0]
        else:
            many = raw.isdigit() and len(raw) == 6 and len(by_six.get(raw, [])) > 1
            counts["ambiguous" if many else "not_in_reference"] += 1
            continue
        if code in seen:
            counts["duplicate"] += 1
            continue
        seen.add(code)
        counts["ok"] += 1
        out.append((code, row))
    bad = counts["not_in_reference"] + counts["ambiguous"] + counts["duplicate"]
    if bad:
        write_profile("munic_code", [(str(edition), k, v) for k, v in counts.items()])
        raise BuildError(
            f"MUNIC {edition}: {bad} of {len(rows)} rows have a code that is not one "
            f"municipality ({counts['not_in_reference']} unknown, {counts['ambiguous']} "
            f"ambiguous, {counts['duplicate']} repeated)"
        )
    return out


def code_answer(
    answer: str, row: dict[str, str], edition: int, group: str
) -> tuple[bool | None, str]:
    """(held, how) of one answer. `how` is "answer", "filter_none", "filter_unknown",
    "unknown", "unexplained_skip" or "unparseable"."""
    text = _norm(answer)
    if text in HELD:
        return HELD[text], "answer"
    if text in UNKNOWN:
        return None, "unknown"
    if text in SKIPS:
        for column, value, held in FILTERS[edition].get(group, []):
            if _norm(row[column]) == _norm(value):
                return held, "filter_none" if held is False else "filter_unknown"
        return None, "unexplained_skip"
    return None, "unparseable"


def item_rows(coded: list[tuple[str, dict[str, str]]], edition: int) -> pl.DataFrame:
    """One row per town and instrument; stops when an instrument has more than
    `MAX_BAD_SHARE` of the edition's towns with an unexplained skip or an unknown label."""
    data: dict[str, list[Any]] = {c: [] for c in ITEMS_SCHEMA}
    for item, spec in ITEMS.items():
        group, column = spec[0], column_of(edition, item)
        bad = {"inconsistent": 0, "unparseable": 0}
        for code, row in coded:
            held, how = code_answer(row[column], row, edition, group)
            if how == "unexplained_skip":
                bad["inconsistent"] += 1
            elif how == "unparseable":
                bad["unparseable"] += 1
            data["cd_ibge"].append(code)
            data["edition"].append(edition)
            data["item"].append(item)
            data["group"].append(group)
            data["answer_raw"].append(row[column])
            data["held"].append(held)
            data["how"].append(how)
        total = len(coded)
        for category, n in bad.items():
            if total and n / total > MAX_BAD_SHARE:
                write_profile(
                    "munic_answer",
                    [(str(edition), "ok", total - sum(bad.values())), (str(edition), category, n)],
                )
                what = "a skip no filter explains" if category == "inconsistent" else "an answer"
                raise BuildError(
                    f"MUNIC {edition} {item} ({column}): {n} of {total} towns have {what} "
                    f"outside the rules (more than {MAX_BAD_SHARE:.0%})"
                )
    return pl.DataFrame(data, schema=ITEMS_SCHEMA)


# --- Changes


def change_rows(items: pl.DataFrame) -> pl.DataFrame:
    """Per town and pair of consecutive editions, counts over the instruments known at both."""
    frames = []
    for prev, now in zip(EDITIONS, EDITIONS[1:], strict=False):
        a = items.filter(pl.col("edition") == prev).select("cd_ibge", "item", h0="held")
        b = items.filter(pl.col("edition") == now).select("cd_ibge", "item", h1="held")
        both = a.join(b, on=["cd_ibge", "item"], how="inner")
        valid = pl.col("h0").is_not_null() & pl.col("h1").is_not_null()
        frame = both.group_by("cd_ibge").agg(
            items_valid=valid.sum(),
            held_prev=(valid & pl.col("h0")).sum(),
            held_now=(valid & pl.col("h1")).sum(),
            n_new=(valid & ~pl.col("h0") & pl.col("h1")).sum(),
            n_lost=(valid & pl.col("h0") & ~pl.col("h1")).sum(),
        )
        frame = frame.with_columns(
            edition=pl.lit(now),
            prev_edition=pl.lit(prev),
            any_new=pl.when(pl.col("items_valid") > 0).then(pl.col("n_new") > 0),
        )
        frames.append(frame)
    return pl.concat(frames, how="diagonal")


def _label(ym: tuple[int, int]) -> str:
    return f"{ym[0]:04d}-{ym[1]:02d}"


def rain_matrix(rain: pl.DataFrame, codes: list[str]) -> tuple[np.ndarray, int]:
    """(towns x months precipitation in mm, NaN where missing; first year)."""
    years = sorted(set(rain["year"].to_list()))
    first, last = int(years[0]), int(years[-1])
    months = (last - first + 1) * 12
    index = {c: i for i, c in enumerate(codes)}
    out = np.full((len(codes), months), np.nan)
    sub = rain.filter(pl.col("cd_ibge").is_in(codes) & pl.col("precip_mm").is_not_null())
    rows = np.array([index[c] for c in sub["cd_ibge"].to_list()], dtype=np.int64)
    cols = (sub["year"].to_numpy() - first) * 12 + sub["month"].to_numpy() - 1
    out[rows, cols] = sub["precip_mm"].to_numpy()
    return out, first


def shock_rows(precip: np.ndarray, first_year: int, codes: list[str]) -> pl.DataFrame:
    months = precip.shape[1]
    year = first_year + np.arange(months) // 12
    normal = (year >= NORMAL[0]) & (year <= NORMAL[1])
    if normal.sum() != (NORMAL[1] - NORMAL[0] + 1) * 12:
        raise BuildError(f"the rain months do not cover the {NORMAL[0]}-{NORMAL[1]} normal")
    has_normal = ~np.isnan(precip[:, normal]).any(axis=1)
    p99 = np.full(len(codes), np.nan)
    if has_normal.any():
        p99[has_normal] = np.percentile(precip[has_normal][:, normal], P99, axis=1)
    frames = []
    for edition, (start, end) in WINDOWS.items():
        a = (start[0] - first_year) * 12 + start[1] - 1
        b = (end[0] - first_year) * 12 + end[1]
        if a < 0 or b > months:
            raise BuildError(f"the window before MUNIC {edition} is outside the rain months")
        win = precip[:, a:b]
        ok = has_normal & ~np.isnan(win).any(axis=1)
        safe = np.where(ok[:, None], win, 0.0)
        above = (safe > p99[:, None]).sum(axis=1)
        top = safe.max(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            ratio = np.where(ok & (p99 > 0), top / p99, np.nan)
        frames.append(
            pl.DataFrame(
                {
                    "cd_ibge": codes,
                    "edition": [edition] * len(codes),
                    "window_start": [_label(start)] * len(codes),
                    "window_end": [_label(end)] * len(codes),
                    "window_months": [b - a] * len(codes),
                    "p99_mm": np.where(has_normal, p99, np.nan),
                    "max_mm": np.where(ok, top, np.nan),
                    "max_ratio": ratio,
                    "months_above_p99": pl.Series(above).cast(pl.Int32),
                    "ok": ok,
                }
            )
            .with_columns(
                pl.col("p99_mm", "max_mm", "max_ratio").fill_nan(None),
                pl.when(pl.col("ok")).then(pl.col("months_above_p99")).alias("months_above_p99"),
            )
            .with_columns(exposed=pl.col("months_above_p99") > 0)
            .drop("ok")
        )
    return pl.concat(frames)


# --- Build


def _file(manifest: dict[str, Any], suffix: str) -> dict[str, Any]:
    found = [f for f in manifest["files"] if f["path"].endswith(suffix)]
    if len(found) != 1:
        raise BuildError(f"{manifest.get('dataset')}: expected one file ending {suffix}")
    return found[0]


def _fetch(store: Store, entry: dict[str, Any], tmp_dir: Path) -> Path:
    target = tmp_dir / entry["path"].rsplit("/", 1)[-1]
    store.download(entry["path"], target)
    if sha256_file(target) != entry["sha256"]:
        raise BuildError(f"{target.name} does not match the sha256 in its manifest")
    return target


def _ods_bytes(path: Path, member: str | None) -> bytes:
    if member is None:
        return path.read_bytes()
    with zipfile.ZipFile(path) as zf:
        if member not in zf.namelist():
            raise BuildError(f"{path.name}: no member {member}")
        return zf.read(member)


def _upload(store: Store, prefix: str, name: str, local: Path) -> dict[str, Any]:
    try:
        store.create(prefix + name, local)
    except ObjectExistsError as err:
        raise BuildError(f"{prefix + name} already exists; nothing more was written") from err
    return {"path": prefix + name, "sha256": sha256_file(local), "bytes": local.stat().st_size}


def build(
    store: Store,
    munic_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    rain_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the two Parquet files into `<derived_root><hash>/`; return the manifest.

    When the output path already has a manifest, nothing is read or written and the status
    is `unchanged`. Everything is built and checked locally before any upload.
    """
    edition_entries = {e: _file(munic_manifest, "/" + SOURCES[e].file) for e in EDITIONS}
    municipalities_entry = _file(municipalities_manifest, "/" + MUNICIPALITIES_FILE)
    rain_entry = _file(rain_manifest, "/" + RAIN_FILE)
    entries = [*edition_entries.values(), municipalities_entry, rain_entry]
    prefix = f"{derived_root}{input_hash(entries)}/"
    if store.exists(prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    path = _fetch(store, municipalities_entry, tmp_dir)
    municipalities = sorted(pl.read_parquet(path, columns=["cd_ibge"])["cd_ibge"].to_list())
    path.unlink(missing_ok=True)

    frames, notes = [], []
    for edition in EDITIONS:
        path = _fetch(store, edition_entries[edition], tmp_dir)
        ods = _ods_bytes(path, SOURCES[edition].member)
        path.unlink(missing_ok=True)
        coded = map_codes(read_edition(ods, edition), edition, municipalities)
        del ods
        frame = item_rows(coded, edition)
        frames.append(frame)
        how = dict(frame.group_by("how").len().sort("how").iter_rows())
        notes.append(
            f"{edition}: towns={len(coded)}, answers={frame.height} "
            + ", ".join(f"{k}={v}" for k, v in how.items())
        )
    items = pl.concat(frames).cast(ITEMS_SCHEMA).sort("cd_ibge", "edition", "item")

    path = _fetch(store, rain_entry, tmp_dir)
    rain = pl.read_parquet(path, columns=["cd_ibge", "year", "month", "precip_mm"])
    path.unlink(missing_ok=True)
    precip, first_year = rain_matrix(rain, municipalities)
    del rain
    shocks = shock_rows(precip, first_year, municipalities)

    changes = (
        change_rows(items)
        .join(shocks, on=["cd_ibge", "edition"], how="left")
        .select(list(CHANGES_SCHEMA))
        .cast(CHANGES_SCHEMA)
        .sort("cd_ibge", "edition")
    )
    for edition, (start, end) in WINDOWS.items():
        c = changes.filter(pl.col("edition") == edition)
        notes.append(
            f"{EDITIONS[EDITIONS.index(edition) - 1]} to {edition}: towns in both={c.height}, "
            f"all {len(ITEMS)} known at both={int((c['items_valid'] == len(ITEMS)).sum())}, "
            f"none known={int((c['items_valid'] == 0).sum())}; window {_label(start)} to "
            f"{_label(end)}: exposed={int(c['exposed'].sum())}, "
            f"no rain data={int(c['exposed'].is_null().sum())}"
        )

    out = tmp_dir / "out"
    out.mkdir(exist_ok=True)
    files = []
    for name, frame in ((ITEMS_FILE, items), (CHANGES_FILE, changes)):
        local = out / name
        frame.write_parquet(local, compression="zstd")
        files.append((name, local))
    uploaded = [_upload(store, prefix, name, local) for name, local in files]

    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=prefix,
        files=uploaded,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (munic_manifest, municipalities_manifest, rain_manifest)
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
