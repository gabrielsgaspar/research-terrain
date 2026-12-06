"""The money-weight gate: exposure, coverage, first stage and power (idea 0031, s1).

Idea 0031 (`research/ideas/0031-money-weight-reversal.md`), campaign
`research/campaigns/0032-money-weight-post-hoc/`, step s1 (its run is step s2). Decisions 0001,
0011 and 0017 (national exploration half only: every input is restricted to it right after it is
read; the bandwidth is fixed in advance).

Exposure E = -ln(B), B = mean municipal spending of the reported years 2005-2007. The first stage
asks whether E predicts the weight of amendment money in the term's budget. Power uses a pure-noise
stand-in outcome. The script reads no re-election outcome column. The idea is post hoc and nothing
here is a finding. Only counts and estimates are written, never a name.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import sys
import tempfile
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pyfixest as pf

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.poisson import fepois
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


# The close-race pieces are loaded, never copied: kernel_weights, H, KERNEL and wls_cr1.
ig = _load("money_gate_0012", "0012_incumbency_gate.py")
lk = _load("money_gate_0014", "0014_link_main.py")

# The only columns read: no re-election outcome columns.
READ_COLUMNS_MAYOR = [
    "election",
    "cd_ibge",
    "uf",
    "party",
    "margin",
    "win",
    "amend_after_total",
    "amend_after_pix",
    "population_e",
]
READ_COLUMNS_SPEND = ["cd_ibge", "year", "reported", "total_spending"]

ELECTIONS = (2008, 2012, 2016, 2020)
POST = (2016, 2020)
H = ig.H
KERNEL = ig.KERNEL
EXPOSURE_YEARS = (2005, 2006, 2007)
MIN_YEAR = 2005
MAX_YEAR = 2024  # D of the 2020 term needs 2021-2024
SWING = 0.216
BAR = SWING / 3  # a third of the swing of run 45252259366, the paper-wide bar
WINDOW_SCALE = 3.75  # January e+1 to September e+4, in years of twelve months over four
MDE_K = 2.80  # z 0.975 + z 0.80
DRAWS = 200
SEED = 20261205
RULE_FIELDS = (
    "coverage.e_row_share",
    "first_stage.f_cluster",
    "power.shortfall_national",
    "estimates.finite",
)

Read = Callable[[str, str, list[str]], pl.DataFrame]


class GateError(Exception):
    """The inputs cannot support the gate, or a kill-rule field could not be computed."""


# --- Reading: every file is restricted to the exploration half right after it is read


def _text(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8))


def load_mayor(read: Read, half: frozenset[str]) -> pl.DataFrame:
    """The four mayor panels (2008-2020), restricted, with the types the gate needs."""
    parts = []
    for e in ELECTIONS:
        frame = restrict(
            read("mayor_incumbency_panel", rf"panel_{e}\.parquet$", list(READ_COLUMNS_MAYOR)),
            half,
        )
        parts.append(
            _text(frame).select(
                pl.col("election").cast(pl.Int64),
                "cd_ibge",
                pl.col("uf").cast(pl.Utf8),
                pl.col("party").cast(pl.Utf8),
                pl.col("margin").cast(pl.Float64),
                pl.col("win").cast(pl.Boolean),
                pl.col("amend_after_total").cast(pl.Float64),
                pl.col("amend_after_pix").cast(pl.Float64),
                pl.col("population_e").cast(pl.Float64),
            )
        )
    return pl.concat(parts, how="vertical_relaxed")


def load_spending(read: Read, half: frozenset[str]) -> pl.DataFrame:
    """`town_year` restricted, then only the years 2005-2024 (spending is not an outcome)."""
    frame = restrict(
        read("culture_spending_panel", r"town_year\.parquet$", list(READ_COLUMNS_SPEND)), half
    )
    return (
        _text(frame)
        .select(
            "cd_ibge",
            pl.col("year").cast(pl.Int64),
            pl.col("reported").cast(pl.Boolean),
            pl.col("total_spending").cast(pl.Float64),
        )
        .filter(pl.col("year").is_between(MIN_YEAR, MAX_YEAR))
    )


# --- Races and exposure


def race_rows(panel: pl.DataFrame) -> pl.DataFrame:
    """One row per race: the row with `win` true. A tie has none and is left out."""
    return (
        panel.filter(pl.col("win").fill_null(False))
        .unique(subset=["election", "cd_ibge"], keep="first", maintain_order=True)
        .sort("election", "cd_ibge")
    )


def _valid(spend: pl.DataFrame) -> pl.DataFrame:
    """Town-years with `reported` true and `total_spending` above 0."""
    return spend.filter(pl.col("reported").fill_null(False) & (pl.col("total_spending") > 0))


def exposure(spend: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    """Per town: B (mean spending of the valid years 2005-2007), E = -ln B, `years_used`, `E_z`.

    Every town of the spending panel is listed; E is null when no year is valid. `E_z` is
    (E - mean) / SD over the towns with E, one value per town, with the sample SD (ddof = 1).
    """
    towns = spend.select("cd_ibge").unique()
    valid = _valid(spend).filter(pl.col("year").is_in(list(EXPOSURE_YEARS)))
    per_town = valid.group_by("cd_ibge").agg(
        pl.col("total_spending").mean().alias("B"),
        pl.len().alias("years_used"),
    )
    table = towns.join(per_town, on="cd_ibge", how="left").with_columns(
        (-pl.col("B").log()).alias("E")
    )
    e = table.get_column("E").drop_nulls().to_numpy()
    mean_e = float(e.mean()) if e.size else float("nan")
    sd_e = float(np.std(e, ddof=1)) if e.size > 1 else float("nan")
    table = table.with_columns(((pl.col("E") - mean_e) / sd_e).alias("E_z")).sort("cd_ibge")
    return table, {"mean_e": mean_e, "sd_e": sd_e, "n_towns": int(e.size)}


def with_exposure(rows: pl.DataFrame, table: pl.DataFrame) -> pl.DataFrame:
    return rows.join(table.select("cd_ibge", "E", "E_z"), on="cd_ibge", how="left")


def coverage(rows: pl.DataFrame, table: pl.DataFrame) -> dict[str, Any]:
    """Share of race rows (2008-2020) with E, overall and by election."""
    has = rows.get_column("E").is_not_null()

    def share(mask: pl.Series, n: int) -> float:
        return float(mask.sum()) / n if n else float("nan")

    by_election = {
        str(e): share(
            has.filter(rows.get_column("election") == e),
            int((rows.get_column("election") == e).sum()),
        )
        for e in ELECTIONS
    }
    used = table.get_column("years_used")
    return {
        "e_row_share": share(has, rows.height),
        "by_election": by_election,
        "towns_with_e": int(table.get_column("E").is_not_null().sum()),
        "towns": int(table.height),
        "years_used": {str(k): int((used == k).sum()) for k in (1, 2, 3)},
    }


# --- First stage


def term_spending(spend: pl.DataFrame) -> pl.DataFrame:
    """D per town and election of 2016, 2020: 3.75 x mean spending of the valid years e+1..e+4."""
    valid = _valid(spend)
    frames = []
    for e in POST:
        window = valid.filter(pl.col("year").is_between(e + 1, e + 4))
        frames.append(
            window.group_by("cd_ibge")
            .agg((pl.col("total_spending").mean() * WINDOW_SCALE).alias("D"))
            .with_columns(pl.lit(e).cast(pl.Int64).alias("election"))
        )
    return pl.concat(frames)


def _fit(frame: pl.DataFrame, y: str, offset: str) -> dict[str, float]:
    fit = fepois(
        frame, y=y, x=["E_z"], fe="uf_election", coef="E_z", offset=offset, cluster="cd_ibge"
    )
    return {"b": float(fit.b), "se": float(fit.se), "path": fit.path}


def _bse(fit: dict[str, float]) -> dict[str, float]:
    return {"b": fit["b"], "se": fit["se"]}


def first_stage(rows: pl.DataFrame, spend: pl.DataFrame) -> tuple[dict[str, Any], dict[str, int]]:
    """Poisson of `amend_after_total` on `E_z`, offset ln D, state x election effects, by town."""
    base = (
        rows.filter(pl.col("election").is_in(list(POST)))
        .join(term_spending(spend), on=["cd_ibge", "election"], how="left")
        .with_columns(
            (pl.col("uf") + "_" + pl.col("election").cast(pl.Utf8)).alias("uf_election"),
            pl.col("D").log().alias("ln_D"),
        )
    )
    usable = base.filter(
        pl.col("D").is_not_null()
        & pl.col("E_z").is_not_null()
        & pl.col("amend_after_total").is_not_null()
    )
    dropped = base.height - usable.height
    main = _fit(usable, "amend_after_total", "ln_D")
    b, se = main["b"], main["se"]
    by_election = {
        str(e): _bse(_fit(usable.filter(pl.col("election") == e), "amend_after_total", "ln_D"))
        for e in POST
    }
    pix = _bse(_fit(usable.filter(pl.col("election") == 2020), "amend_after_pix", "ln_D"))
    heads = usable.filter(pl.col("population_e") > 0).with_columns(
        pl.col("population_e").log().alias("ln_pop_e")
    )
    per_head = _bse(_fit(heads, "amend_after_total", "ln_pop_e"))
    out = {
        "b_fs": b,
        "se": se,
        "f_cluster": (b / se) ** 2 if se else float("nan"),
        "n_rows": int(usable.height),
        "n_dropped_null": int(dropped),
        "path": main["path"],
        "by_election": by_election,
        "pix_2020": pix,
        "per_head": per_head,
    }
    rows_by = {str(e): int(usable.filter(pl.col("election") == e).height) for e in POST}
    return out, rows_by


# --- Power with a noise stand-in outcome


def _noise(rng: np.random.Generator, n: int) -> np.ndarray:
    return rng.integers(0, 2, size=n).astype(np.float64)  # Bernoulli(0.5)


def _codes(values: pl.Series) -> np.ndarray:
    return np.unique(values.to_numpy(), return_inverse=True)[1].astype(np.int64)


def national_se(rows: pl.DataFrame, n_draws: int = DRAWS, seed: int = SEED) -> float:
    """Mean clustered SE of `E_z x post` over noise draws; town and state x election effects."""
    data = rows.filter(pl.col("E_z").is_not_null() & pl.col("uf").is_not_null())
    frame = pl.DataFrame(
        {
            "E_z_post": (
                data.get_column("E_z")
                * data.get_column("election").is_in(list(POST)).cast(pl.Float64)
            ).to_numpy(),
            "town": _codes(data.get_column("cd_ibge")),
            "uf_election": _codes(
                data.get_column("uf") + "_" + data.get_column("election").cast(pl.Utf8)
            ),
        }
    )
    rng = np.random.default_rng(seed)
    ses = []
    for _ in range(n_draws):
        draw = frame.with_columns(pl.Series("y", _noise(rng, frame.height)))
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = pf.feols(
                    "y ~ E_z_post | town + uf_election", data=draw, vcov={"CRV1": "town"}
                )
            ses.append(float(model.se()["E_z_post"]))
        except Exception:  # noqa: BLE001  pyfixest raises many types; a failed fit is NaN
            ses.append(float("nan"))
    return float(np.mean(ses)) if ses else float("nan")


def close_rows(
    panel: pl.DataFrame, table: pl.DataFrame, elections: tuple[int, ...]
) -> pl.DataFrame:
    """Both rows of every race inside H, with E and a valid margin and `win`."""
    rows = with_exposure(panel.filter(pl.col("election").is_in(list(elections))), table)
    rows = rows.filter(
        pl.col("E_z").is_not_null() & pl.col("margin").is_not_null() & pl.col("win").is_not_null()
    )
    weight = ig.kernel_weights(rows.get_column("margin").to_numpy(), H, KERNEL)
    return rows.filter(pl.Series(weight > 0))


def close_design(rows: pl.DataFrame, elections: tuple[int, ...], triple: bool) -> np.ndarray:
    """Per election: 1, margin, win, win x margin; pooled E_z, E_z x margin, win x E_z, win x E_z
    x margin; for the triple also win x E_z x post and win x E_z x margin x post.

    The estimate is the column `win x E_z` (close; index 4n + 2 for n elections) or
    `win x E_z x post` (triple; index 4n + 4), as `close_se` reads it.
    """
    election = rows.get_column("election").to_numpy()
    m = rows.get_column("margin").to_numpy().astype(float)
    win = rows.get_column("win").cast(pl.Float64).to_numpy()
    z = rows.get_column("E_z").to_numpy().astype(float)
    cols = []
    for e in elections:
        mask = (election == e).astype(float)
        cols += [mask, mask * m, mask * win, mask * win * m]
    cols += [z, z * m, win * z, win * z * m]
    if triple:
        post = np.isin(election, POST).astype(float)
        cols += [win * z * post, win * z * m * post]
    return np.column_stack(cols)


def close_se(
    panel: pl.DataFrame,
    table: pl.DataFrame,
    elections: tuple[int, ...],
    triple: bool,
    n_draws: int = DRAWS,
    seed: int = SEED,
) -> float:
    """Mean clustered SE of `win x E_z` (or `win x E_z x post`) over noise draws, WLS by town."""
    rows = close_rows(panel, table, elections)
    if rows.height == 0:
        return float("nan")
    x = close_design(rows, elections, triple)
    w = ig.kernel_weights(rows.get_column("margin").to_numpy(), H, KERNEL)
    cluster = rows.get_column("cd_ibge").to_numpy()
    j = 4 * len(elections) + 2 if not triple else 4 * len(elections) + 4
    rng = np.random.default_rng(seed)
    ses = []
    for _ in range(n_draws):
        _, cov = lk.wls_cr1(x, _noise(rng, rows.height), w, cluster)
        var = cov[j, j]
        ses.append(math.sqrt(var) if math.isfinite(var) and var >= 0 else float("nan"))
    return float(np.mean(ses)) if ses else float("nan")


def power(
    rows: pl.DataFrame,
    panel: pl.DataFrame,
    table: pl.DataFrame,
    b_fs: float,
    n_draws: int = DRAWS,
    seed: int = SEED,
) -> dict[str, Any]:
    worth = BAR * max(b_fs, 0.0)
    se_nat = national_se(rows, n_draws, seed)
    se_close = close_se(panel, table, POST, False, n_draws, seed)
    se_triple = close_se(panel, table, ELECTIONS, True, n_draws, seed)
    return {
        "swing": SWING,
        "bar": BAR,
        "effect_worth_knowing": worth,
        "se_national": se_nat,
        "mde_national": MDE_K * se_nat,
        "shortfall_national": MDE_K * se_nat - worth,
        "se_close": se_close,
        "mde_close": MDE_K * se_close,
        "shortfall_close": MDE_K * se_close - worth,
        "se_triple": se_triple,
        "mde_triple": MDE_K * se_triple,
        "shortfall_triple": MDE_K * se_triple - worth,
        "noise_draws": n_draws,
        "noise_seed": seed,
    }


# --- Counts, finiteness, results


def counts(
    rows: pl.DataFrame, panel: pl.DataFrame, table: pl.DataFrame, fs_rows: dict[str, int]
) -> dict[str, Any]:
    all_races = panel.select("election", "cd_ibge").unique()
    race_counts = {}
    for e in ELECTIONS:
        sub = rows.filter(pl.col("election") == e)
        n_all = int(sub.height)
        race_counts[str(e)] = {
            "all": n_all,
            "with_e": int(sub.get_column("E").is_not_null().sum()),
            "ties": int(all_races.filter(pl.col("election") == e).height) - n_all,
        }
    close = {}
    inside = close_rows(panel, table, ELECTIONS)
    for e in ELECTIONS:
        sub = inside.filter(pl.col("election") == e)
        close[str(e)] = {
            "races": int(sub.select("cd_ibge").unique().height),
            "rows": int(sub.height),
        }
    return {"race_rows": race_counts, "close": close, "first_stage_rows": fs_rows}


def _finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(_finite(v) for v in value.values())
    if value is None:
        return False
    if isinstance(value, (float, np.floating)):
        return bool(np.isfinite(value))
    return True


def _clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def _get(results: dict[str, Any], dotted: str) -> Any:
    node: Any = results
    for part in dotted.split("."):
        node = node[part]
    return node


def compute(
    panel: pl.DataFrame, spend: pl.DataFrame, n_draws: int = DRAWS, seed: int = SEED
) -> dict[str, Any]:
    """Everything the gate reports. Raises `GateError` if a rule field is not a number."""
    table, expo = exposure(spend)
    rows = with_exposure(race_rows(panel), table)
    fs, fs_rows = first_stage(rows, spend)
    pw = power(rows, panel, table, fs["b_fs"], n_draws, seed)
    fs_numbers = {k: v for k, v in fs.items() if k != "path"}
    results: dict[str, Any] = {
        "coverage": coverage(rows, table),
        "exposure": expo,
        "first_stage": fs,
        "power": pw,
        "counts": counts(rows, panel, table, fs_rows),
        "estimates": {"finite": _finite(fs_numbers) and _finite(pw)},
    }
    results = _clean(results)
    for field in RULE_FIELDS:
        if _get(results, field) is None:
            raise GateError(f"kill-rule field {field} is not a finite number")
    return results


def build(
    read: Read, half: frozenset[str], n_draws: int = DRAWS, seed: int = SEED
) -> dict[str, Any]:
    """Read every input (restricted as it is read), then compute."""
    spend = load_spending(read, half)
    panel = load_mayor(read, half)
    return compute(panel, spend, n_draws, seed)


# --- Summary


def _fmt(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    cov, expo, fs, pw = (
        results["coverage"],
        results["exposure"],
        results["first_stage"],
        results["power"],
    )
    lines = [
        "Gate of campaign 0032, step s1 (idea 0031). Exploration half only; counts and "
        "estimates, no names. The script reads no re-election outcome. The idea is post hoc "
        "and nothing here is a finding.",
        "",
        "## Coverage",
        "",
        f"Race rows 2008-2020 with E: {_fmt(cov['e_row_share'])} "
        f"(towns with E {cov['towns_with_e']} of {cov['towns']}; "
        f"years used 1/2/3: {cov['years_used']['1']}/{cov['years_used']['2']}/"
        f"{cov['years_used']['3']}).",
        "",
        "| Election | share of race rows with E |",
        "| --- | --- |",
    ]
    lines += [f"| {e} | {_fmt(v)} |" for e, v in cov["by_election"].items()]
    lines += [
        "",
        "## Exposure",
        "",
        f"E = -ln(mean spending 2005-2007): mean {_fmt(expo['mean_e'])}, SD {_fmt(expo['sd_e'])} "
        f"over {expo['n_towns']} towns (sample SD).",
        "",
        "## First stage",
        "",
        f"Poisson of `amend_after_total` on `E_z`, offset ln D, state x election effects, errors "
        f"by town (fit path {fs['path']}): b {_fmt(fs['b_fs'])}, SE {_fmt(fs['se'])}, "
        f"F {_fmt(fs['f_cluster'])}, rows {fs['n_rows']} ({fs['n_dropped_null']} left out "
        "for a null D, E or money).",
        "",
        "| Fit | b | SE |",
        "| --- | --- | --- |",
    ]
    for e, v in fs["by_election"].items():
        lines.append(f"| {e} | {_fmt(v['b'])} | {_fmt(v['se'])} |")
    lines.append(f"| Pix 2020 | {_fmt(fs['pix_2020']['b'])} | {_fmt(fs['pix_2020']['se'])} |")
    lines.append(f"| per head | {_fmt(fs['per_head']['b'])} | {_fmt(fs['per_head']['se'])} |")
    lines += [
        "",
        "## Power (noise stand-in outcome)",
        "",
        f"Effect worth knowing = {_fmt(pw['bar'])} x max(b, 0) = "
        f"{_fmt(pw['effect_worth_knowing'])}. {pw['noise_draws']} Bernoulli(0.5) draws, seed "
        f"{pw['noise_seed']}; MDE = 2.80 x mean SE; shortfall = MDE - effect worth knowing.",
        "",
        "| Design | SE | MDE | shortfall |",
        "| --- | --- | --- | --- |",
    ]
    for name, key in (("national", "national"), ("close race", "close"), ("triple", "triple")):
        lines.append(
            f"| {name} | {_fmt(pw[f'se_{key}'])} | {_fmt(pw[f'mde_{key}'])} | "
            f"{_fmt(pw[f'shortfall_{key}'])} |"
        )
    lines += [
        "",
        f"All estimates finite: {results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- The idea is post hoc (R-POSTHOC); nothing on the exploration half is a finding.",
        "- The script reads no re-election outcome.",
    ]
    return "\n".join(lines)


# --- Entry point


def _paths(manifest: str, pattern: str) -> list[str]:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"]) and not f["path"].startswith("sealed/")
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(manifest: str, pattern: str, columns: list[str]) -> pl.DataFrame:
            remote = _paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        results = build(read, half)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
