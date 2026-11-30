import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "campaign_fund_0017", REPO / "explore" / "0012_campaign_fund.py"
)
cf = importlib.util.module_from_spec(SPEC)
sys.modules["campaign_fund_0017"] = cf
SPEC.loader.exec_module(cf)

gate = cf.gate
SEEDS = [1, 2, 3, 4, 5]
TAU = {2016: 0.05, 2020: 0.25}  # planted jump in y_fefc_party; the difference is 0.20


def non_finite(value, path=""):
    """Dotted paths of the numbers that are null (for a clear failure message)."""
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in non_finite(v, f"{path}.{k}")]
    return [path] if value is None else []


def reject_nan(token: str):
    raise ValueError(f"not standard JSON: {token}")


def money(y: np.ndarray, pop: np.ndarray) -> np.ndarray:
    """Reais that give ln(1 + money / pop) = y."""
    return pop * np.expm1(y)


def make_world(seed: int = 1, races: int = 400, noise: float = 0.01):
    """(incumbency frames, finance frames) by cohort, two rows per race, joined on the keys.

    y_fefc_party = 0.2 + 0.3 margin + tau x win; the finalist's own FEFC money is the same
    plus 0.1. Every fifth race has one ineligible finalist whose money is poisoned (1e9).
    """
    rng = np.random.default_rng(seed)
    inc, fin = {}, {}
    for e in cf.COHORTS:
        m = np.repeat(rng.uniform(0.0005, 0.2, races), 2)
        margin = np.tile([1, -1], races) * m
        win = margin > 0
        n = 2 * races
        index = np.repeat(np.arange(races), 2)
        pop = rng.integers(5_000, 50_000, n)
        pop = np.repeat(pop[::2], 2)
        eligible = np.ones(n, dtype=bool)
        eligible[np.arange(0, n, 10)] = False
        y = 0.2 + 0.3 * margin + TAU[e] * win + rng.normal(0, noise, n)
        yf = y + 0.1
        fefc_fin = np.where(eligible, money(yf, pop), 1e9)
        inc[e] = pl.DataFrame(
            {
                "election": np.full(n, e),
                "cd_ibge": [f"15{i:05d}" for i in index],
                "uf": ["PA" if i % 2 else "MA" for i in index],
                "party": [f"P{s}" for s in np.tile([1, -1], races)],
                "margin": margin,
                "win": win,
                "fin_female": rng.random(n) < 0.3,
                "fin_age": np.round(rng.normal(50, 8, n)),
                "fin_higher_ed": rng.random(n) < 0.5,
                "party_held_mayor_lag": rng.random(n) < 0.5,
                # row-level noise: a ln_pop equal on both rows of a race gives b = 0 and a
                # variance of 0 up to rounding (so a NaN se), which is not what this test is for
                "ln_pop": np.log(pop.astype(float)) + rng.normal(0, 0.3, n),
                "n_mayor_cands": np.full(n, 2),
                "bench_fed": np.zeros(n, dtype=int),
                "finalist_eligible": eligible,
                "population_e": pop,
            }
        )
        fin[e] = pl.DataFrame(
            {
                "election": np.full(n, e),
                "cd_ibge": inc[e]["cd_ibge"],
                "party": inc[e]["party"],
                "party_total_next": money(y, pop) + 100.0,
                "party_fefc_next": money(y, pop),
                "party_has_accounts_next": np.ones(n, dtype=bool),
                "fin_total_next": fefc_fin + 100.0,
                "fin_fefc_next": fefc_fin,
                "fin_has_accounts_next": np.ones(n, dtype=bool),
            }
        )
    return inc, fin


def fake_read(inc, fin):
    def read(manifest: str, name: str, columns: list[str]) -> pl.DataFrame:
        source = inc if manifest == "mayor_incumbency_panel" else fin
        return source[int(name.split("_")[1])].select(columns)

    return read


def everyone(inc) -> frozenset[str]:
    return frozenset(c for frame in inc.values() for c in frame["cd_ibge"].to_list())


def coverage_frame(s2020=0.99, s2024=0.98) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "year": [2020, 2024],
            "candidacies": [1000, 1000],
            "with_accounts": [int(s2020 * 1000), int(s2024 * 1000)],
            "share": [s2020, s2024],
        }
    )


def joined_world(seed=1, races=400):
    inc, fin = make_world(seed, races)
    table, unjoined = cf.load(fake_read(inc, fin), everyone(inc))
    return table, unjoined


def small_draws(table: pl.DataFrame, n: int = 4) -> np.ndarray:
    return gate.sign_draws(gate.n_races(table), draws=n)


def build(table, unjoined=0, coverage=None):
    coverage = coverage if coverage is not None else coverage_frame()
    return cf.build_results(table, coverage, unjoined, small_draws(table))


# --- Done when 1: a planted F1 difference is recovered


@pytest.mark.parametrize("seed", SEEDS)
def test_planted_f1_difference_is_recovered(seed):
    table, unjoined = joined_world(seed)
    assert gate.n_races(table.filter(pl.col("election") == 2016)) >= 400
    assert gate.n_races(table.filter(pl.col("election") == 2020)) >= 400
    _, results = build(table, unjoined)
    assert results["f1"]["b"] == pytest.approx(0.20, rel=0.10)
    assert results["f1"]["b_2016"] == pytest.approx(0.05, rel=0.10)
    assert results["f1"]["b_2020"] == pytest.approx(0.25, rel=0.10)
    assert results["declared"]["f1"]["b"] == results["f1"]["b"]
    assert results["reading"]["clearly_more"] in (True, False)
    assert results["estimates"]["finite"] is True, non_finite(results)


# --- Done when 2: outcomes


def outcome_rows(**columns) -> pl.DataFrame:
    base = {
        "population_e": [1000, 1000, 1000, 0, None],
        "party_fefc_next": [None, 0.0, 1000.0, 500.0, 500.0],
        "party_total_next": [None, 0.0, 1000.0, 500.0, 500.0],
        "fin_fefc_next": [None, 0.0, 1000.0, 500.0, 500.0],
        "fin_total_next": [None, 0.0, 1000.0, 500.0, 500.0],
        "party_held_mayor_lag": [True, False, True, None, True],
    }
    return pl.DataFrame({**base, **columns})


def test_null_money_is_zero_in_main_outcome_and_leaves_the_selected_fit():
    out = cf.add_outcomes(outcome_rows())
    assert out["y_fefc_party"][0] == 0.0
    assert out["sel_fefc_party"][0] is None
    assert out["y_fefc_party"][1] == 0.0
    assert out["sel_fefc_party"][1] == 0.0
    assert out["y_fefc_party"][2] == pytest.approx(np.log1p(1.0))
    assert out["sel_fefc_fin"][2] == pytest.approx(np.log1p(1.0))
    assert out["y_total_fin"][0] == 0.0 and out["y_total_party"][0] == 0.0


def test_null_or_zero_population_gives_null_y_that_is_counted():
    out = cf.add_outcomes(outcome_rows())
    for y in (*cf.OUTCOMES, *cf.SELECTED):
        assert out[y][3] is None and out[y][4] is None
    table, _ = joined_world(1, 400)
    table = table.with_columns(
        pl.when(pl.col("cd_ibge").is_in(["1500000", "1500001"]))
        .then(None)
        .otherwise(pl.col("population_e"))
        .alias("population_e")
    )
    _, results = build(table)
    assert results["counts"]["null_population"] == 8  # two municipalities x two rows x two cohorts
    assert results["f1"]["n_null_y"] > 0


# --- Done when 3: finalist estimates use eligible rows only


def test_f2_and_finalist_f3_use_only_eligible_rows():
    table, _ = joined_world(2)
    _, results = build(table)
    # ineligible finalists carry 1e9 reais: any leak would blow the estimate up
    assert results["f2"]["b"] == pytest.approx(0.20, rel=0.10)
    assert results["f3"]["finalist"]["n_units"] == results["f2"]["n_units"]
    assert results["f2"]["n_units"] < results["f1"]["n_units"]
    assert abs(results["f3"]["finalist"]["b"]) < 1.0


# --- Done when 4: coverage


def test_coverage_is_the_smaller_share():
    got = cf.coverage_fields(coverage_frame(0.9978, 0.9986))
    assert got == {"coverage": 0.9978, "coverage_2020": 0.9978, "coverage_2024": 0.9986}
    assert cf.coverage_fields(coverage_frame(0.99, 0.95))["coverage"] == 0.95
    table, _ = joined_world(1, 400)
    _, results = build(table, coverage=coverage_frame(0.99, 0.95))
    assert results["finance"]["coverage"] == 0.95


# --- Done when 5: Holm


def test_holm_of_two_p_values():
    assert cf.holm([0.01, 0.04]) == pytest.approx([0.02, 0.04])
    assert cf.holm([0.04, 0.01]) == pytest.approx([0.04, 0.02])
    assert cf.holm([0.03, 0.04]) == pytest.approx([0.06, 0.06])
    assert cf.holm([0.7, 0.9]) == pytest.approx([1.0, 1.0])
    assert all(np.isnan(cf.holm([0.01, float("nan")])))


# --- Done when 6: the half and the join


def test_rows_outside_the_half_are_dropped_before_estimation():
    inc, fin = make_world(1, 400)
    half = frozenset(f"15{i:05d}" for i in range(0, 400, 2))
    table, unjoined = cf.load(fake_read(inc, fin), half)
    assert set(table["cd_ibge"].to_list()) <= half
    assert table.height == 2 * len(half) * 2
    assert unjoined == 0
    _, results = build(table)
    assert results["counts"]["e2016"]["rows_h"] <= 2 * len(half)


def test_rows_that_do_not_join_are_counted_and_leave_every_fit():
    inc, fin = make_world(1, 400)
    # drop 3 finance rows of 2016 and add 2 finance rows of 2020 with no incumbency partner
    fin[2016] = fin[2016].slice(3)
    stray = fin[2020].head(2).with_columns(pl.col("cd_ibge").str.replace("15", "99"))
    fin[2020] = pl.concat([fin[2020], stray])
    half = everyone(inc) | frozenset(stray["cd_ibge"].to_list())
    table, unjoined = cf.load(fake_read(inc, fin), half)
    assert unjoined == 3 + 2
    assert table.height == 4 * 400 - 3
    _, results = build(table, unjoined)
    assert results["counts"]["rows_unjoined"] == 5
    assert results["f1"]["n_units"] <= table.height


# --- Done when 7: figures


def test_exactly_two_small_pngs_and_figures_count(tmp_path):
    table, unjoined = joined_world(1, 400)
    summary, results = cf.run(table, coverage_frame(), unjoined, small_draws(table), tmp_path)
    pngs = sorted((tmp_path / "figures").glob("*"))
    assert [p.name for p in pngs] == sorted(cf.FIGURES)
    assert all(p.suffix == ".png" and p.stat().st_size < 400 * 1024 for p in pngs)
    assert results["figures"]["count"] == 2
    assert "exploration half, not a finding" in summary
    assert "Gabriel's brief" in summary and cf.BRIEF in summary


def test_binned_means_use_bins_h_over_10_wide():
    table, _ = joined_world(1, 400)
    prepared = cf.add_outcomes(gate.prepare(table))
    x, m = cf.binned_means(prepared, 2020)
    assert x.size == m.size and 0 < x.size <= 20
    assert np.all(np.abs(x) < cf.H)
    assert np.allclose(np.diff(x), cf.H / 10)  # every bin is h/10 wide and none is empty


# --- Done when 8: results.json


def test_results_json_is_standard_json_with_the_kill_rule_fields(tmp_path):
    table, unjoined = joined_world(3, 400)
    summary, results = cf.run(table, coverage_frame(), unjoined, small_draws(table), tmp_path)
    cf.write_results(tmp_path, summary, results)
    parsed = json.loads(
        (tmp_path / "results.json").read_text(encoding="utf-8"), parse_constant=reject_nan
    )
    assert parsed["finance"]["coverage"] == pytest.approx(0.98)
    assert parsed["estimates"]["finite"] is True
    for key in ("f1", "f2", "selected", "placebo", "declared", "reading", "counts", "design"):
        assert key in parsed
    assert parsed["design"] == {"h": 0.135, "kernel": "triangular", "seed": 20261122, "draws": 4}
    assert set(parsed["counts"]["e2016"]) == {
        "rows_h",
        "party_ran",
        "finalist_ran",
        "party_accounts",
        "finalist_accounts",
    }
    assert set(parsed["placebo"]) == {"ln_pop", "party_held_mayor_lag"}


def test_a_non_finite_number_becomes_null_and_finite_is_false(tmp_path):
    table, unjoined = joined_world(1, 400)
    # no finalist ever ran: the selected F2 has no rows, so its numbers are NaN
    table = table.with_columns(pl.lit(None, dtype=pl.Float64).alias("fin_fefc_next"))
    summary, results = cf.run(table, coverage_frame(), unjoined, small_draws(table), tmp_path)
    assert results["selected"]["f2"]["b"] is None
    assert results["estimates"]["finite"] is False
    cf.write_results(tmp_path, summary, results)
    json.loads((tmp_path / "results.json").read_text(encoding="utf-8"), parse_constant=reject_nan)


def test_reading_needs_a_positive_b_and_a_small_holm_p():
    table, unjoined = joined_world(1, 400)
    _, results = cf.build_results(
        table, coverage_frame(), unjoined, gate.sign_draws(gate.n_races(table), draws=60)
    )
    holm_p = results["declared"]["f1"]["holm_p"]
    assert results["reading"]["clearly_more"] is bool(results["f1"]["b"] > 0 and holm_p < 0.05)
