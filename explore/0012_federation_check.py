"""Federation check for the reversal: H1 with the 2024 federation rows handled otherwise (0012).

Idea 0012 (`research/ideas/0012-incumbency-curse.md`); dossier
`research/papers/budget-power-incumbency.md`, section 5 item 7. The main run
(`0012_incumbency_main.py`, record `research/explore-runs/0012/45252259366.md`) found the H1
difference b_post - b_pre = 0.216. In the build (`terrain.builds.mayor_incumbency_panel`,
`next_columns`) a 2020 party that joined a 2024 federation is followed into the federation:
`party_next` starts with "F" and `party_wins_next` is true if any party of the federation won the
town in 2024. This script re-estimates H1 four ways:

- `baseline`: H1 exactly as the main run (its `h1_difference`, loaded, not copied);
- `own_party`: for 2020 rows whose `party_next` starts with "F", Y is true only if the 2024
  winner's party number is the row's own party followed through mergers only
  (`with_successor`, as the build does), not through the federation;
- `drop_races`: both rows of every 2020 race with a federation row are dropped;
- `drop_rows`: only the 2020 federation rows are dropped.

Same design: triangular kernel, h = 0.135, standard errors clustered by municipality, one sign
matrix of 2,000 race re-flips (seed 20261122) for every variant. National exploration half only:
every file is restricted to it right after it is read. Reads `mayor_incumbency_panel`, and
`candidate_votes_2024` (`tse_results`) and `candidates.parquet` (`tse_candidates`, party columns
only) to find each town's 2024 winner as the build does; never `sealed/`. Descriptive and post hoc
(R-POSTHOC): formed after seeing the main run on this half. It changes nothing in the
registration (PR #836). Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.builds import amendments_panel as ap
from terrain.builds import mayor_incumbency_panel as mip
from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

_REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, _REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


main = _load("incumbency_main_federation_check", "0012_incumbency_main.py")
gate = main.gate

H = gate.H
KERNEL = gate.KERNEL
SEED = gate.SEED
DRAWS = gate.DRAWS
PRE = gate.PRE
POST = gate.POST
Y = "party_wins_next"
Y_OWN = "party_wins_next_own"
NEXT_YEAR = 2024
FED_ELECTION = 2020
RECORD = _REPO / "research" / "explore-runs" / "0012" / "45252259366.json"
REPRODUCE_TOL = 1e-6
VARIANTS = ("baseline", "own_party", "drop_races", "drop_rows")
HOLDS = "reversal holds"
NOT_SEPARATED = "reversal not separated from 0"
# The 2024 results: the build's own vote columns; the candidate file's party columns only (no
# identifier, no name is ever read).
VOTE_COLUMNS = list(mip.VOTES_COLUMNS)
CANDIDATE_COLUMNS = ["ano_eleicao", "cd_eleicao", "sg_ue", "sq_candidato", "nr_partido"]
DIFF_KEYS = ("b", "se", "ci_low", "ci_high", "p_cluster", "ri_p")


# --- Reading


def load_panel(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> pl.DataFrame:
    """The five panels with the main run's columns, each restricted to the exploration half."""
    return main.load(read, half)


def load_winners(
    read_votes: Callable[[list[str]], pl.DataFrame],
    read_candidates: Callable[[list[str]], pl.DataFrame],
    half: frozenset[str],
) -> tuple[pl.DataFrame, dict[str, int]]:
    """(`cd_ibge`, `winner_party`): the top candidacy of each town's 2024 deciding round.

    As the build's `mayor_year`: the main election is the round-1 `cd_eleicao` with most mayoral
    rows, the deciding round is round 2 where the town has one, votes are summed over zones
    (`candidacy_votes`), the winner is the most votes (ties by `sq_candidato`), and its party is
    `nr_partido` of the candidacy (round 1 first). Both files are restricted to the exploration
    half right after they are read; the candidate file gets `cd_ibge` from the restricted vote
    file's (`sg_ue`, `cd_ibge`) pairs first. Also counts (no identifier).
    """
    cv = restrict(read_votes(VOTE_COLUMNS), half)
    towns = cv.select("sg_ue", pl.col("cd_ibge").cast(pl.Utf8)).unique()
    cands = restrict(read_candidates(CANDIDATE_COLUMNS).join(towns, on="sg_ue", how="inner"), half)
    main_code = ap.main_election(cv)
    votes = mip.candidacy_votes(mip.deciding_round(cv, main_code))
    attrs = (
        cands.filter(
            (pl.col("ano_eleicao").cast(pl.Int64, strict=False) == NEXT_YEAR)
            & pl.col("cd_eleicao").cast(pl.Int64, strict=False).is_in([main_code, main_code + 1])
        )
        .sort("cd_eleicao")
        .unique(subset=["sg_ue", "sq_candidato"], keep="first", maintain_order=True)
        .select("sg_ue", "sq_candidato", pl.col("nr_partido").str.strip_chars().alias("party"))
    )
    winners = (
        votes.sort(["sg_ue", "votes", "sq_candidato"], descending=[False, True, False])
        .unique(subset=["sg_ue"], keep="first", maintain_order=True)
        .join(attrs, on=["sg_ue", "sq_candidato"], how="left")
        .select(pl.col("cd_ibge").cast(pl.Utf8), pl.col("party").alias("winner_party"))
        .sort("cd_ibge")
    )
    duplicated = int(winners["cd_ibge"].is_duplicated().sum())
    winners = winners.unique(subset=["cd_ibge"], keep="first", maintain_order=True)
    counts = {
        "towns_with_winner": int(winners.height),
        "winners_without_party": int(winners["winner_party"].null_count()),
        "towns_with_two_winners": duplicated,
    }
    return winners, counts


# --- The variants


def federation_flag(table: pl.DataFrame) -> pl.Series:
    """True for 2020 rows whose `party_next` starts with "F" (a 2024 federation)."""
    fed = pl.col("party_next").cast(pl.Utf8).str.starts_with("F")
    expr = ((pl.col("election") == FED_ELECTION) & fed).fill_null(False)
    return table.select(expr.alias("fed"))["fed"]


def add_own_party(table: pl.DataFrame, winners: pl.DataFrame) -> pl.DataFrame:
    """Add `is_fed`, `own_then` and `party_wins_next_own`.

    `own_then` is the row's party followed through mergers only, 2020 to 2024 (`with_successor`).
    For a federation row with a non-null Y: true only if the town's 2024 winner has that party
    number (false where the town has no winner or its party is unknown). Every other row keeps
    `party_wins_next`.
    """
    out = table.with_columns(federation_flag(table).alias("is_fed"))
    out = mip.with_successor(out, "party", FED_ELECTION, NEXT_YEAR).rename(
        {"party_then": "own_then"}
    )
    out = out.join(winners, on="cd_ibge", how="left")
    own_win = (pl.col("winner_party") == pl.col("own_then")).fill_null(False)
    y = pl.col(Y).cast(pl.Boolean)
    return out.with_columns(
        pl.when(pl.col("is_fed") & y.is_not_null()).then(own_win).otherwise(y).alias(Y_OWN)
    )


def drop_federation_races(table: pl.DataFrame) -> pl.DataFrame:
    """Every row of a race (`race`) that has at least one federation row is dropped."""
    races = table.filter(pl.col("is_fed"))["race"].unique().to_list()
    return table.filter(~pl.col("race").is_in(races))


def drop_federation_rows(table: pl.DataFrame) -> pl.DataFrame:
    """Only the federation rows are dropped; the other finalist of the race stays."""
    return table.filter(~pl.col("is_fed"))


def period_counts(table: pl.DataFrame, y: str, h: float = H) -> dict[str, dict[str, int]]:
    """Rows and races inside the kernel with a non-null `y`, pre (2008-2016) and post (2020)."""
    rows = gate.in_kernel(table, h, KERNEL)
    rows = rows.filter(pl.col(y).cast(pl.Float64).is_finite().fill_null(False))
    out = {}
    for name, elections in (("pre", PRE), ("post", POST)):
        sub = rows.filter(pl.col("election").is_in(list(elections)))
        out[name] = {
            "rows": int(sub.height),
            "races": int(sub["race"].n_unique()) if sub.height else 0,
        }
    return out


def reading(diff: dict[str, Any]) -> str:
    """ "reversal holds" if the 95% interval of the difference lies above 0, else the other."""
    low, b = diff.get("ci_low"), diff.get("b")
    ok = all(isinstance(v, (int, float)) and math.isfinite(v) for v in (low, b))
    return HOLDS if ok and low > 0 and b > 0 else NOT_SEPARATED


def variant(table: pl.DataFrame, y: str, draws: np.ndarray) -> dict[str, Any]:
    """H1 on `table` with Y = `y`: b_pre, b_post, the difference, counts and the reading."""
    est = main.h1_difference(table, y, draws)
    diff = {k: float(est[k]) for k in DIFF_KEYS}
    return {
        "b_pre": float(est["b_pre"]),
        "b_post": float(est["b_post"]),
        "diff": diff,
        "n_units": int(est["n_units"]),
        "n_races": int(est["n_races"]),
        "n_null_y": int(est["n_null_y"]),
        "by_period": period_counts(table, y),
        "reading": reading(diff),
    }


def federation_counts(table: pl.DataFrame, h: float = H) -> dict[str, Any]:
    """Among 2020 federation rows inside the kernel: Y true under baseline and under own party."""
    rows = gate.in_kernel(table, h, KERNEL).filter(pl.col("is_fed"))
    base, own = pl.col(Y).cast(pl.Boolean), pl.col(Y_OWN).cast(pl.Boolean)
    known = rows.filter(base.is_not_null())

    def n(expr: pl.Expr) -> int:
        return int(known.filter(expr).height)

    flipped = n(base != own)
    return {
        "federation_rows_2020_h": int(rows.height),
        "federation_races_2020_h": int(rows["race"].n_unique()) if rows.height else 0,
        "null_y": int(rows.height - known.height),
        "true_baseline": n(base),
        "true_own_party": n(own),
        "true_both": n(base & own),
        "true_baseline_false_own": n(base & ~own),
        "false_baseline_true_own": n(~base & own),
        "false_both": n(~base & ~own),
        "flipped": flipped,
        "share_flipped": flipped / known.height if known.height else float("nan"),
        "no_winner_or_party_2024": n(pl.col("winner_party").is_null()),
    }


# --- Results


def read_record(record_path: Path) -> dict[str, float]:
    """`h1` of the main run's record: b_pre, b_post and the difference."""
    record = json.loads(Path(record_path).read_text(encoding="utf-8"))["h1"]
    return {
        "b_pre": float(record["b_pre"]),
        "b_post": float(record["b_post"]),
        "b": float(record["diff"]["b"]),
    }


def _finite(results: dict[str, Any]) -> bool:
    values = []
    for name in VARIANTS:
        v = results[name]
        values += [v["b_pre"], v["b_post"], *v["diff"].values()]
    return all(math.isfinite(x) for x in values)


def build_results(
    panel: pl.DataFrame,
    winners: pl.DataFrame,
    winner_counts: dict[str, int],
    draws: np.ndarray,
    record_path: Path = RECORD,
) -> dict[str, Any]:
    """The four variants, the counts and the reading of each. Draws index all races of `panel`."""
    table = gate.prepare(panel)
    gate._check_draws(table, draws)
    table = add_own_party(table, winners)
    results: dict[str, Any] = {
        "design": {"h": H, "kernel": KERNEL, "seed": SEED, "draws": int(draws.shape[0])},
        "baseline": variant(table, Y, draws),
        "own_party": variant(table, Y_OWN, draws),
        "drop_races": variant(drop_federation_races(table), Y, draws),
        "drop_rows": variant(drop_federation_rows(table), Y, draws),
    }
    counts = federation_counts(table)
    results["own_party"]["share_flipped"] = counts["share_flipped"]
    record = read_record(record_path)
    gap = abs(results["baseline"]["diff"]["b"] - record["b"])
    results["record"] = {**record, "abs_diff": gap, "reproduced": bool(gap <= REPRODUCE_TOL)}
    results["counts"] = {**counts, **winner_counts}
    results["estimates"] = {"finite": _finite(results)}
    return gate._clean(results)


# --- Summary


def _f(value: Any, digits: int = 3) -> str:
    return main._f(value, digits)


LABELS = {
    "baseline": "Baseline (as the main run)",
    "own_party": "Own party (federation rows recoded)",
    "drop_races": "Drop races with a federation row",
    "drop_rows": "Drop federation rows only",
}


def summarize(results: dict[str, Any]) -> str:
    d, c, r = results["design"], results["counts"], results["record"]
    lines = [
        "Federation check for the reversal (idea 0012). **Descriptive and post hoc (R-POSTHOC): "
        "formed after seeing the main run on this exploration half. Exploration half only. "
        "Nothing here is a finding. The registration (PR #836) is not changed.**",
        "",
        f"Design as the main run: h = {d['h']}, {d['kernel']} kernel, Y = party_wins_next, pre = "
        f"2008, 2012, 2016, post = 2020, SEs clustered by municipality, {d['draws']} re-flips "
        f"(seed {d['seed']}) from one sign matrix for every variant. All numbers finite: "
        f"{results['estimates']['finite']}.",
        "",
        "What was done. In the panel a 2020 party that joined a 2024 federation counts as winning "
        "if any party of the federation won the town in 2024. Own party: those rows are true only "
        "if the 2024 winner is the row's own party (followed through mergers, not through the "
        "federation). Drop races: both rows of a 2020 race with a federation row are left out. "
        "Drop rows: only the federation rows are left out. Every other row is unchanged.",
        "",
        "| Variant | b_pre | b_post | difference | SE | 95% interval | clustered p | RI p "
        "| rows pre | races pre | rows post | races post | reading |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name in VARIANTS:
        v = results[name]
        x, p = v["diff"], v["by_period"]
        lines.append(
            f"| {LABELS[name]} | {_f(v['b_pre'])} | {_f(v['b_post'])} | {_f(x['b'])} "
            f"| {_f(x['se'])} | [{_f(x['ci_low'])}, {_f(x['ci_high'])}] | {_f(x['p_cluster'])} "
            f"| {_f(x['ri_p'])} | {p['pre']['rows']} | {p['pre']['races']} | {p['post']['rows']} "
            f"| {p['post']['races']} | {v['reading']} |"
        )
    lines += [
        "",
        'Reading: "reversal holds" if the 95% interval of the difference lies above 0; '
        'otherwise "reversal not separated from 0".',
        "",
        f"Baseline against the main run's record (run 45252259366): difference {_f(r['b'], 6)} "
        f"there, {_f(results['baseline']['diff']['b'], 6)} here; reproduced: {r['reproduced']}.",
        "",
        "## 2020 federation rows inside h",
        "",
        f"{c['federation_rows_2020_h']} rows in {c['federation_races_2020_h']} races; "
        f"{c['null_y']} with no 2024 election.",
        "",
        "| | true under own party | false under own party |",
        "| --- | --- | --- |",
        f"| true under baseline | {c['true_both']} | {c['true_baseline_false_own']} |",
        f"| false under baseline | {c['false_baseline_true_own']} | {c['false_both']} |",
        "",
        f"True under baseline: {c['true_baseline']}; true under own party: {c['true_own_party']}. "
        f"Outcome flips under own party: {c['flipped']} rows (share {_f(c['share_flipped'])}). "
        f"Rows whose town has no 2024 winner or a winner with no party: "
        f"{c['no_winner_or_party_2024']}.",
        "",
        f"2024 winners found: {c['towns_with_winner']} towns; {c['winners_without_party']} with "
        f"no party; {c['towns_with_two_winners']} towns with two.",
        "",
        "## Caveats",
        "",
        "- Post hoc and descriptive: it goes to the confirmation list, never into evidence.",
        "- Own party is narrower than the build's outcome: a federation ally's win counts as a "
        "loss. Dropping rows changes the sample, so it is not the same population.",
        "- Nothing on the exploration half is a finding.",
    ]
    return "\n".join(lines)


def run(
    panel: pl.DataFrame,
    winners: pl.DataFrame,
    winner_counts: dict[str, int],
    draws: np.ndarray,
    record_path: Path = RECORD,
) -> tuple[str, dict[str, Any]]:
    results = build_results(panel, winners, winner_counts, draws, record_path)
    return summarize(results), results


# --- Entry point


def entry() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def fetch(manifest: str, pattern: str, columns: list[str]) -> pl.DataFrame:
            remote = gate._paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            return restrict(fetch("mayor_incumbency_panel", rf"{name}\.parquet$", columns), half)

        def read_votes(columns: list[str]) -> pl.DataFrame:
            return fetch("tse_results", rf"candidate_votes_{NEXT_YEAR}\.parquet$", columns)

        def read_candidates(columns: list[str]) -> pl.DataFrame:
            return fetch("tse_candidates", r"candidates\.parquet$", columns)

        panel = load_panel(read, half)
        winners, winner_counts = load_winners(read_votes, read_candidates, half)
    draws = gate.sign_draws(gate.n_races(panel))
    summary, results = run(panel, winners, winner_counts, draws)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    entry()
