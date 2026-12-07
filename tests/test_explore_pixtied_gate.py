import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "pixtied_gate", REPO / "explore" / "0038_pixtied_gate.py"
)
eg = importlib.util.module_from_spec(SPEC)
sys.modules["pixtied_gate"] = eg
SPEC.loader.exec_module(eg)

H = 0.075
POP = 50_000
JUMP = 0.5  # in d_post, where the party won
RACES = 110  # per cycle
SEEDS = [1, 2, 3, 4, 5]


def make_data(seed: int, jump: float = JUMP, zero_post: bool = False, races: int = RACES):
    """Panel and objects for cycles B and C: `races` races per cycle, two deputies per race.

    ln(1 + Pix reais per inhabitant) - ln(1 + tied reais per inhabitant) is noise plus `jump` where
    the party won in the post window, and noise only in the pre window. Covariates are random.
    """
    rng = np.random.default_rng(seed)
    panel, objects = [], []
    for cycle in eg.CYCLES:
        for i in range(races):
            code = f"15{i:05d}"
            m = float(rng.uniform(0.001, 0.07))
            sign = 1 if rng.uniform() > 0.5 else -1
            for k in range(2):
                margin = sign * m * (1 if k == 0 else -1)
                win = margin > 0
                deputy = f"{cycle}-{k}-{int(rng.integers(0, 8))}"
                tied_level = float(POP * (math.e - 1.0))
                pre_pix = float(POP * (np.exp(1.0 + rng.normal(0, 0.05)) - 1.0))
                pre_tied = tied_level
                post_pix = float(
                    POP * (np.exp(1.0 + rng.normal(0, 0.05) + (jump if win else 0.0)) - 1.0)
                )
                post_tied = tied_level
                if zero_post:
                    post_pix = post_tied = 0.0
                health_pre, health_post = 1000.0, 2000.0
                panel.append(
                    {
                        "cycle": cycle,
                        "cd_ibge": code,
                        "deputy": deputy,
                        "margin": margin,
                        "win": win,
                        "population_m": POP,
                        "amend_pre_total": pre_pix + pre_tied + health_pre,
                        "amend_post_total": post_pix + post_tied + health_post,
                        "fin_female": float(rng.integers(0, 2)),
                        "fin_age": float(rng.uniform(30, 70)),
                        "fin_higher_ed": float(rng.integers(0, 2)),
                        "party_held_mayor": bool(rng.integers(0, 2)),
                        "share_t0": float(rng.uniform(0, 1)),
                    }
                )
                objects.append(
                    {
                        "cycle": cycle,
                        "deputy": deputy,
                        "cd_ibge": code,
                        "obj_pre_pix": pre_pix,
                        "obj_pre_health": health_pre,
                        "obj_pre_tied": pre_tied,
                        "obj_post_pix": post_pix,
                        "obj_post_health": health_post,
                        "obj_post_tied": post_tied,
                    }
                )
    return pl.DataFrame(panel), pl.DataFrame(objects)


def small_joined(rows: list[dict]) -> pl.DataFrame:
    """A joined table from rows with `cycle`, `cd_ibge`, `margin`, `pop` and the four moneys."""
    out = []
    for i, r in enumerate(rows):
        out.append(
            {
                "cycle": r.get("cycle", "B"),
                "cd_ibge": r["cd_ibge"],
                "deputy": f"d{i}",
                "margin": r["margin"],
                "win": r["margin"] > 0,
                "population_m": r["pop"],
                "obj_pre_pix": r.get("pre_pix", 0.0),
                "obj_pre_tied": r.get("pre_tied", 0.0),
                "obj_post_pix": r.get("post_pix", 0.0),
                "obj_post_tied": r.get("post_tied", 0.0),
            }
        )
    return pl.DataFrame(out)


# --- Done when 1: reading and joining


def test_restrict_drops_towns_outside_the_half():
    panel, objects = make_data(1, races=3)
    half = frozenset({"1500000", "1500001"})

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        source = panel if name.startswith("panel") else objects
        cycle = name[-1]
        return source.filter(pl.col("cycle") == cycle).select(columns)

    p = eg.load_panels(read, half)
    o = eg.load_objects(read, half)
    assert set(p["cd_ibge"]) == half
    assert set(o["cd_ibge"]) == half
    assert set(p["cycle"]) == {"B", "C"}
    assert p.height == 2 * 2 * 2  # two towns, two deputies, two cycles
    assert p["deputy"].dtype == pl.Utf8


def test_join_raises_on_repeated_or_unmatched_rows():
    panel, objects = make_data(1, races=3)
    joined = eg.join_tables(panel, objects)
    assert joined.height == panel.height
    with pytest.raises(eg.GateError):
        eg.join_tables(pl.concat([panel, panel.head(1)]), objects)
    with pytest.raises(eg.GateError):
        eg.join_tables(panel, pl.concat([objects, objects.head(1)]))
    with pytest.raises(eg.GateError):
        eg.join_tables(panel, objects.tail(-1))  # a panel row has no objects row
    with pytest.raises(eg.GateError):
        eg.join_tables(panel.tail(-1), objects)  # an objects row has no panel row


def test_sum_gap_raises_above_one_real_in_either_window():
    panel, objects = make_data(1, races=3)
    joined = eg.join_tables(panel, objects)
    assert eg.sum_gap(joined) == 0
    off_post = joined.with_columns(
        pl.when(pl.int_range(pl.len()) == 0)
        .then(pl.col("amend_post_total") + 1.5)
        .otherwise(pl.col("amend_post_total"))
        .alias("amend_post_total")
    )
    with pytest.raises(eg.GateError):
        eg.sum_gap(off_post)
    off_pre = joined.with_columns(
        pl.when(pl.int_range(pl.len()) == 0)
        .then(pl.col("amend_pre_total") - 1.5)
        .otherwise(pl.col("amend_pre_total"))
        .alias("amend_pre_total")
    )
    with pytest.raises(eg.GateError):
        eg.sum_gap(off_pre)
    within = joined.with_columns((pl.col("amend_post_total") + 0.5).alias("amend_post_total"))
    assert eg.sum_gap(within) == 0


# --- Done when 2: outcomes and coverage by hand


def hand_frame() -> pl.DataFrame:
    return small_joined(
        [
            {"cd_ibge": "1", "margin": 0.01, "pop": 100.0, "pre_pix": 99.0, "post_pix": 99.0},
            {"cd_ibge": "1", "margin": -0.01, "pop": 100.0, "post_tied": 300.0, "pre_tied": 9.0},
            {"cd_ibge": "2", "margin": 0.02, "pop": None, "post_pix": 600.0},
            {"cd_ibge": "2", "margin": -0.02, "pop": 100.0},
            {"cd_ibge": "3", "margin": 0.2, "pop": 100.0, "post_pix": 1e6},  # outside h
        ]
    ).with_columns(pl.col("population_m").cast(pl.Float64))


def test_outcomes_and_coverage_by_hand():
    joined = hand_frame()
    table, no_pop = eg.add_outcomes(joined, H)
    assert no_pop == 1  # the row without a population, inside h
    assert table.height == 4
    first = table.row(0, named=True)
    assert first["d_pre"] == pytest.approx(math.log(1 + 99 / 100) - 0.0)
    assert first["d_post"] == pytest.approx(math.log(1.99))
    second = table.row(1, named=True)
    assert second["d_pre"] == pytest.approx(-math.log(1 + 9 / 100))
    assert second["d_post"] == pytest.approx(-math.log(1 + 300 / 100))

    cov = eg.coverage(joined, H)
    # inside h: Pix + tied post = 99 + 300 + 600 + 0 = 999; on rows with a population: 399
    assert cov["reais_share"] == pytest.approx(399 / 999)
    assert cov["rows_share"] == pytest.approx(3 / 4)
    assert cov["no_population"] == 1


def test_coverage_is_nan_with_a_zero_denominator():
    joined = small_joined([{"cd_ibge": "1", "margin": 0.01, "pop": 100.0}])
    cov = eg.coverage(joined, H)
    assert math.isnan(cov["reais_share"])
    empty = eg.coverage(joined.head(0), H)
    assert math.isnan(empty["rows_share"])


def test_counts_by_hand():
    joined = hand_frame()
    table, _ = eg.add_outcomes(joined, H)
    n = eg.counts(table, H)
    assert n["B"]["rows"] == 3
    assert n["B"]["towns"] == 2
    assert n["B"]["rows_win"] == 1 and n["B"]["rows_lose"] == 2
    assert n["B"]["rows_post_pix_above_0"] == 1
    assert n["B"]["rows_post_tied_above_0"] == 1
    assert n["pooled"] == {"rows": 3, "races": 2}
    assert n["C"]["rows"] == 0


# --- Done when 3: power keys


def forbidden_keys(node, found=None):
    found = [] if found is None else found
    if isinstance(node, dict):
        for k, v in node.items():
            if k in {"b", "ci_low", "ci_high", "ri_p", "mean", "f_cluster"}:
                found.append(k)
            forbidden_keys(v, found)
    return found


@pytest.mark.parametrize("seed", SEEDS)
def test_power_is_se_and_mde_only(seed):
    panel, objects = make_data(seed)
    joined = eg.join_tables(panel, objects)
    table, _ = eg.add_outcomes(joined, H)
    prepared = eg.prepare(table)
    draws = eg.sign_draws(eg.n_races(prepared))
    pw = eg.power(prepared, draws, H)
    fit = eg.full_fit(prepared, draws, H, "d_post")
    assert pw["se"] == pytest.approx(fit["se"])
    assert pw["mde"] == pytest.approx(2.8016 * pw["se"], abs=1e-3)
    assert forbidden_keys(pw) == []
    assert pw["smallest_effect"] == 0.223
    assert pw["bounds"] == {"independent": 0.133, "worst": 0.183}
    assert pw["powered"] == int(pw["mde"] <= 0.223)
    assert set(pw["by_cycle"]) == {"B", "C"}
    # the known jump is in the data: the fit sees it, the gate does not write it
    assert fit["b"] == pytest.approx(JUMP, abs=0.1)


# --- Done when 4: omnibus p by hand


def test_omnibus_p_by_hand():
    b_obs = np.array([0.5, 0.1])
    col0 = np.array([0.6, -0.1, 0.2, -0.3, 0.5, 0.05, -0.4, 0.7, 0.0])
    col1 = np.array([0.1, -0.2, 0.3, 0.05, -0.15, 0.25, 0.12, 0.0, -0.4])
    draws = np.column_stack([col0, col1])
    p_obs, p_draw, omnibus = eg.omnibus_p(b_obs, draws)
    # |b_draw| >= 0.5 in column 0: 0.6, 0.5, 0.7; >= 0.1 in column 1: seven draws
    assert p_obs == pytest.approx([4 / 10, 8 / 10])
    assert p_draw[:, 0] == pytest.approx([0.2, 0.7, 0.6, 0.5, 0.3, 0.8, 0.4, 0.1, 0.9])
    assert p_draw[:, 1] == pytest.approx([0.7, 0.4, 0.2, 0.8, 0.5, 0.3, 0.6, 0.9, 0.1])
    # smallest p per draw: .2 .4 .2 .5 .3 .3 .4 .1 .1; eight are <= 0.4
    assert omnibus == pytest.approx(9 / 10)
    assert 0 < omnibus <= 1


def test_omnibus_p_treats_a_nonfinite_draw_as_p_infinity():
    b_obs = np.array([0.5])
    draws = np.array([[0.6], [np.nan], [0.1]])
    p_obs, p_draw, omnibus = eg.omnibus_p(b_obs, draws)
    assert p_obs[0] == pytest.approx(2 / 4)
    assert math.isinf(p_draw[1, 0])
    assert 0 < omnibus <= 1
    _, _, none = eg.omnibus_p(np.array([np.nan]), draws)
    assert math.isnan(none)


@pytest.mark.parametrize("seed", SEEDS)
def test_validity_has_no_jump_in_the_covariates(seed):
    panel, objects = make_data(seed)
    table, _ = eg.add_outcomes(eg.join_tables(panel, objects), H)
    prepared = eg.prepare(table)
    draws = eg.sign_draws(eg.n_races(prepared))
    v = eg.validity(prepared, draws, H)
    assert 0 < v["omnibus_p"] <= 1
    assert set(v["covariates"]) == set(eg.COVARIATES)
    assert v["min_p_covariate"] in eg.COVARIATES
    for cv in v["covariates"].values():
        assert set(cv) == {"b", "se", "ri_p", "n_units"}


# --- Done when 5: pre_fail


@pytest.mark.parametrize(
    ("b", "ri_p", "expected"),
    [
        (0.2, 0.01, 1),  # large and significant
        (-0.2, 0.2, 0),  # large, not significant
        (0.05, 0.01, 0),  # small, significant
        (0.05, 0.5, 0),  # small, not significant
        (float("nan"), 0.01, 0),
    ],
)
def test_pre_fail(b, ri_p, expected):
    assert eg.pre_fail(b, ri_p) == expected


# --- Done when 6: results keys


TOP_KEYS = {
    "window",
    "counts",
    "checks",
    "coverage",
    "validity",
    "decision_0008",
    "placebo",
    "power",
    "estimates",
}


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key(seed):
    panel, objects = make_data(seed)
    joined = eg.join_tables(panel, objects)
    results = eg.build_results(joined, H, eg.sum_gap(joined))
    assert TOP_KEYS <= set(results)
    assert results["window"]["h_pct"] == pytest.approx(7.5)
    assert results["window"]["check_pcts"] == [5.0, 10.0]
    assert results["checks"] == {"sum_gap": 0}
    assert 0 < results["coverage"]["reais_share"] <= 1
    assert results["coverage"]["rows_share"] == 1.0
    assert 0 < results["validity"]["omnibus_p"] <= 1
    assert results["placebo"]["pre_fail"] in (0, 1)
    assert results["placebo"]["size_limit"] == 0.1115
    assert results["power"]["mde"] > 0
    assert results["estimates"]["finite"] is True
    assert set(results["decision_0008"]) == {k for k, w in eg.GRID.items() if w <= 0.10}
    assert forbidden_keys(results["power"]) == []
    for key in ("pre", "by_cycle"):
        assert key in results["placebo"]
    text = eg.summarize(results)
    assert "post hoc" in text and "information only, decision 0017" in text
    assert "mostly zeros" in text
    assert "d_post" not in text


PLACEBO_FIT_KEYS = {"b", "se", "ri_p", "mean", "n_units", "n_races"}
COUNT_KEYS = {
    "rows",
    "races",
    "towns",
    "deputies",
    "rows_win",
    "rows_lose",
    "rows_post_pix_above_0",
    "rows_post_tied_above_0",
    "rows_pre_pix_above_0",
    "rows_pre_tied_above_0",
}


@pytest.mark.parametrize("seed", SEEDS)
def test_every_section_has_exactly_its_keys(seed):
    panel, objects = make_data(seed)
    joined = eg.join_tables(panel, objects)
    r = eg.build_results(joined, H, eg.sum_gap(joined))
    assert set(r) == TOP_KEYS
    assert set(r["window"]) == {"h_pct", "check_pcts", "source"}
    assert isinstance(r["window"]["source"], str) and r["window"]["source"]
    assert set(r["counts"]) == {"B", "C", "pooled"}
    for c in ("B", "C"):
        assert set(r["counts"][c]) == COUNT_KEYS
    assert set(r["counts"]["pooled"]) == {"rows", "races"}
    assert set(r["checks"]) == {"sum_gap"}
    assert set(r["coverage"]) == {"reais_share", "rows_share", "no_population"}
    assert set(r["validity"]) == {"covariates", "min_p", "min_p_covariate", "omnibus_p"}
    assert set(r["validity"]["covariates"]) == set(eg.COVARIATES)
    assert 0 < r["validity"]["min_p"] <= 1
    for cv in r["validity"]["covariates"].values():
        assert set(cv) == {"b", "se", "ri_p", "n_units"}
    for row in r["decision_0008"].values():
        assert set(row) == {"races", "units", "omnibus_p", "min_p", "min_p_covariate"}
    assert set(r["placebo"]) == {"pre", "by_cycle", "size_limit", "pre_fail"}
    assert set(r["placebo"]["pre"]) == PLACEBO_FIT_KEYS
    assert set(r["placebo"]["by_cycle"]) == {"B", "C"}
    for fit in r["placebo"]["by_cycle"].values():
        assert set(fit) == PLACEBO_FIT_KEYS
    assert set(r["power"]) == {
        "se",
        "mde",
        "smallest_effect",
        "powered",
        "bounds",
        "se_5pct",
        "mde_5pct",
        "se_10pct",
        "mde_10pct",
        "by_cycle",
    }
    assert set(r["power"]["bounds"]) == {"independent", "worst"}
    for cyc in r["power"]["by_cycle"].values():
        assert set(cyc) == {"se", "mde"}
    assert set(r["estimates"]) == {"finite"}


def test_estimates_finite_is_false_when_the_coverage_denominator_is_zero():
    panel, objects = make_data(1, zero_post=True, races=40)
    joined = eg.join_tables(panel, objects)
    results = eg.build_results(joined, H, eg.sum_gap(joined))
    assert results["coverage"]["reais_share"] is None  # NaN, cleaned
    assert results["estimates"]["finite"] is False
    assert results["power"]["mde"] is None
    eg.summarize(results)
