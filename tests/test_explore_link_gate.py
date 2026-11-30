import importlib.util
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "link_gate_under_test", REPO / "explore" / "0014_link_gate.py"
)
lg = importlib.util.module_from_spec(SPEC)
sys.modules["link_gate_under_test"] = lg
SPEC.loader.exec_module(lg)

gate = lg.gate12
H = lg.H


def reject_nan(token: str):
    raise ValueError(f"not standard JSON: {token}")


def make_panels(
    races: int = 120,
    seed: int = 1,
    female_jump: float = 0.0,
    lag_jump: float = 0.0,
    money_jump: float = 0.0,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Mayor rows (two per race, 2016 and 2020) and the amendment rows that join to them.

    S is drawn at random, unrelated to the covariates. The planted jumps apply to rows that
    are joined, high (S >= 0.1) and winners.
    """
    rng = np.random.default_rng(seed)
    mayor, amend = [], []
    for e in lg.ELECTIONS:
        n = 2 * races
        margin = np.repeat(rng.uniform(0.0005, 0.25, races), 2) * np.tile([1, -1], races)
        win = margin > 0
        number = np.where(win, 13, 45)
        s = rng.uniform(0.0, 0.2, n)
        joined = rng.random(n) < 0.8
        eff = win & joined & (s >= 0.1)
        town = np.repeat(np.arange(races), 2)
        pop = np.repeat(rng.integers(5000, 50000, races), 2)
        mayor.append(
            pl.DataFrame(
                {
                    "election": np.full(n, e),
                    "cd_ibge": [f"15{i:05d}" for i in town],
                    "uf": ["PA" if i % 2 else "MA" for i in town],
                    "party": [str(x) for x in number],
                    "margin": margin,
                    "win": win,
                    "fin_female": rng.random(n) < 0.3 + female_jump * eff,
                    "fin_age": np.round(rng.normal(50, 8, n)),
                    "fin_higher_ed": rng.random(n) < 0.5,
                    "party_held_mayor_lag": rng.random(n) < 0.4 + lag_jump * eff,
                    "ln_pop": np.repeat(rng.normal(9, 1, races), 2),
                    "bench_fed": rng.integers(0, 3, n),
                    "finalist_eligible": rng.random(n) < 0.8,
                }
            )
        )
        value = 0.5 + money_jump * eff + rng.normal(0, 0.3, n)
        for r in np.flatnonzero(joined):
            k = 1 + int(r % 2)
            p_share = rng.uniform(0.1, 0.5)
            for d in range(k):
                amend.append(
                    {
                        "cycle": lg.CYCLE_OF[e],
                        "m": e,
                        "cd_ibge": f"15{town[r]:05d}",
                        "deputy": f"{e}_{r}_{d}",
                        "deputy_party": ("0" if r % 3 == 0 else "") + str(number[r]),
                        "deputy_elected": True,
                        "population_m": int(pop[r]),
                        "margin": float(margin[r]),
                        "share_t0": float(s[r] / k),
                        "party_share_t0": float(p_share),
                        "amend_pre_total": float(pop[r] * (math.exp(value[r]) - 1) / k),
                    }
                )
    return pl.concat(mayor), pl.DataFrame(amend)


def small_draws(mayor: pl.DataFrame, amend: pl.DataFrame, n: int = 200) -> np.ndarray:
    table, _ = lg.join(mayor, lg.party_cells(amend))
    return gate.sign_draws(gate.n_races(table), draws=n)


def run(mayor, amend, n: int = 200):
    return lg.build_results(mayor, amend, small_draws(mayor, amend, n))


@pytest.fixture(scope="module")
def full():
    mayor, amend = make_panels()
    table, results = run(mayor, amend)
    return mayor, amend, table, results


def amend_row(**kw):
    base = {
        "cycle": "A",
        "m": 2016,
        "cd_ibge": "1500001",
        "deputy": "d1",
        "deputy_party": "13",
        "deputy_elected": True,
        "population_m": 1000,
        "margin": 0.05,
        "share_t0": 0.1,
        "party_share_t0": 0.4,
        "amend_pre_total": 10.0,
    }
    return {**base, **kw}


def mayor_row(**kw):
    base = {"election": 2016, "cd_ibge": "1500001", "party": "13", "margin": 0.05}
    return {**base, **kw}


# --- Done when 1: the join


def test_join_sums_shares_and_leaves_unmatched_rows_without_a_seat_holder():
    amend = pl.DataFrame(
        [
            amend_row(deputy="d1", deputy_party="013", share_t0=0.1, deputy_elected=True),
            amend_row(deputy="d2", deputy_party="013", share_t0=0.2, deputy_elected=False),
            amend_row(cd_ibge="1500009", deputy="d3", deputy_party="13", margin=0.1),
            amend_row(
                cycle="B", m=2020, cd_ibge="1500003", deputy="d4", deputy_party="x", margin=0.2
            ),
        ]
    )
    mayor = pl.DataFrame(
        [
            mayor_row(party="13", margin=0.05),
            mayor_row(party="45", margin=-0.05),
            mayor_row(election=2020, cd_ibge="1500003", party="x", margin=0.2),
        ]
    )
    table, counts = lg.join(mayor, lg.party_cells(amend))
    one = table.filter((pl.col("election") == 2016) & (pl.col("party") == "13"))
    assert one["joined"].to_list() == [True]
    assert one["S"][0] == pytest.approx(0.3)
    assert one["P"][0] == pytest.approx(0.4)
    assert one["n_deputies"][0] == 2
    assert one["n_substitutes"][0] == 1
    other = table.filter(pl.col("party") == "45")
    assert other["joined"].to_list() == [False]
    assert other["S"][0] == 0
    assert other["P"][0] is None
    # a cell with no mayor row (1500009) and one that does not parse lower the rate
    assert counts["join_cells"] == 3
    assert counts["join_found"] == 1
    assert counts["join_rate"] == pytest.approx(1 / 3)
    assert counts["join_by_cycle"]["A"] == {"cells": 2, "found": 1, "rate": 0.5}
    assert counts["join_by_cycle"]["B"]["found"] == 0
    assert counts["party_unparsed"] == 2  # "x" in the mayor row and in the cell
    assert counts["margin_mismatch"] == 0


def test_join_counts_a_margin_mismatch_and_a_varying_p():
    amend = pl.DataFrame(
        [
            amend_row(deputy="d1", margin=0.07, party_share_t0=0.4),
            amend_row(deputy="d2", margin=0.07, party_share_t0=0.5),
        ]
    )
    table, counts = lg.join(pl.DataFrame([mayor_row()]), lg.party_cells(amend))
    assert counts["margin_mismatch"] == 1
    assert counts["p_varies"] == 1
    assert table["P"][0] == pytest.approx(0.4)  # the first row after sorting by deputy


def test_join_raises_without_cells():
    empty = pl.DataFrame([amend_row()]).head(0)
    with pytest.raises(gate.GateError):
        lg.join(pl.DataFrame([mayor_row()]), lg.party_cells(empty))


# --- Done when 2: the median, the terciles and `high`


def test_median_uses_joined_rows_inside_h_with_both_elections_pooled():
    rows = [
        # inside h and joined: S = 0.1, 0.2 (2016), 0.3, 0.5 (2020)
        (2016, 0.05, True, 0.1),
        (2016, -0.05, True, 0.2),
        (2020, 0.10, True, 0.3),
        (2020, -0.10, True, 0.5),
        # not used: outside h, exactly at h, and not joined
        (2016, 0.30, True, 0.9),
        (2016, H, True, 0.9),
        (2020, 0.01, False, 0.0),
    ]
    table = pl.DataFrame(
        {
            "election": [r[0] for r in rows],
            "margin": [r[1] for r in rows],
            "joined": [r[2] for r in rows],
            "S": [r[3] for r in rows],
        }
    )
    median, cuts = lg.measure_cuts(table)
    assert median == pytest.approx(0.25)
    s = np.array([0.1, 0.2, 0.3, 0.5])
    assert cuts == pytest.approx(list(np.quantile(s, [1 / 3, 2 / 3])))
    marked = lg.add_cells(table, 0.2)
    high = dict(zip(table["S"].to_list(), marked["high"].to_list(), strict=True))
    assert high[0.1] == 0
    assert high[0.2] == 1  # S equal to the median is high
    assert high[0.5] == 1
    assert marked["high"].to_list()[-1] is None
    assert marked["cell"].to_list()[:4] == ["2016_0", "2016_1", "2020_1", "2020_1"]
    assert marked["cell"].to_list()[-1] is None


def test_tercile_cut_points():
    cuts = [0.1, 0.2]
    assert [lg.tercile(v, cuts) for v in (0.0, 0.0999, 0.1, 0.1999, 0.2, 0.9)] == [0, 0, 1, 1, 2, 2]
    assert lg.tercile(np.array([0.05, 0.15, 0.25]), cuts).tolist() == [0, 1, 2]


# --- Done when 3: the L1 contrast matches pyfixest


@pytest.mark.parametrize("y", ["fin_age", "fin_female"])
def test_l1_contrast_matches_pyfixest(full, y):
    import pyfixest as pf

    _, _, table, _ = full
    mine = lg.main12.estimate(table, y, lg.L1_GROUPS, lg.L1_WEIGHTS, cell="cell")
    rows = lg.joined_inside(table).filter(pl.col("cell").is_not_null())
    margin = rows["margin"].to_numpy()
    win = (margin > 0).astype(float)
    data = {"y": rows[y].cast(pl.Float64).to_numpy()}
    data["w"] = gate.kernel_weights(margin, H, "triangular")
    terms, groups = [], []
    for cell in ("2016_0", "2016_1", "2020_0", "2020_1"):
        mask = (rows["cell"].to_numpy() == cell).astype(float)
        data[f"c{cell}"], data[f"m{cell}"] = mask, mask * margin
        data[f"wm{cell}"], data[f"g{cell}"] = mask * win * margin, mask * win
        terms += [f"c{cell}", f"m{cell}", f"wm{cell}", f"g{cell}"]
        groups.append(f"g{cell}")
    frame = pl.DataFrame({**data, "cd_ibge": rows["cd_ibge"].to_list()})
    model = pf.feols(
        "y ~ " + " + ".join(terms) + " - 1", data=frame, weights="w", vcov={"CRV1": "cd_ibge"}
    )
    names = list(model.coef().index)
    vec = np.zeros(len(names))
    for g, w in zip(groups, lg.L1_WEIGHTS, strict=True):
        vec[names.index(g)] = w
    b = float(vec @ model.coef().to_numpy())
    se = float(np.sqrt(vec @ np.asarray(model._vcov) @ vec))
    assert mine["b"] == pytest.approx(b, rel=1e-6)
    assert mine["se"] == pytest.approx(se, rel=1e-6)


# --- Done when 4: balance


@pytest.mark.parametrize("seed", [1, 2, 3, 5, 6, 7, 8])
def test_balance_omnibus_with_no_jump_is_not_rejected(seed):
    mayor, amend = make_panels(seed=seed)
    _, results = run(mayor, amend)
    assert results["balance"]["omnibus_p"] >= 0.05


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_balance_omnibus_finds_a_planted_jump(seed):
    mayor, amend = make_panels(races=400, seed=seed, female_jump=0.7)
    _, results = run(mayor, amend)
    assert results["balance"]["omnibus_p"] < 0.05
    assert results["balance"]["min_p_covariate"] == "fin_female"
    assert set(results["balance"]["covariates"]) == set(lg.BALANCE)


# --- Done when 5: the placebos


@pytest.mark.parametrize(
    ("b", "p", "expected"),
    [(0.5, 0.01, 1), (0.5, 0.2, 0), (0.1, 0.01, 0), (0.1, 0.2, 0)],
)
def test_placebo_fail_needs_both_a_large_jump_and_a_small_p(b, p, expected):
    assert lg.placebo_fail(b, p, sd=1.0) == expected  # bound 0.25


def test_placebo_fail_edges():
    assert lg.placebo_fail(0.25, 0.01, 1.0) == 0  # |b| must exceed the bound
    assert lg.placebo_fail(-0.3, 0.049, 1.0) == 1
    assert lg.placebo_fail(-0.3, 0.05, 1.0) == 0
    with pytest.raises(gate.GateError):
        lg.placebo_fail(float("nan"), 0.01, 1.0)


def test_placebo_fail_is_one_when_either_variable_fails():
    mayor, amend = make_panels(races=400, seed=2, lag_jump=0.6)
    _, results = run(mayor, amend)
    plc = results["placebo"]
    assert plc["party_held_mayor_lag"]["fail_one"] == 1
    assert plc["fail"] == 1
    mayor, amend = make_panels(races=400, seed=2, money_jump=2.0)
    _, results = run(mayor, amend)
    plc = results["placebo"]
    assert plc["party_held_mayor_lag"]["fail_one"] == 0
    assert plc["pre_money_pc"]["fail_one"] == 1
    assert plc["fail"] == 1
    for name in lg.PLACEBOS:
        assert plc[name]["bound"] == pytest.approx(0.25 * plc[name]["sd"])


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_no_planted_jump_does_not_fail_the_placebos(seed):
    mayor, amend = make_panels(seed=seed)
    _, results = run(mayor, amend)
    assert results["placebo"]["fail"] == 0


def test_pre_money_pc_is_null_where_the_population_is_null_or_zero(full):
    table = pl.DataFrame(
        {
            "pre_money": [100.0, 100.0, 100.0, None],
            "population_m": [None, 0.0, 99.0, 99.0],
        }
    )
    out = lg.with_pre_money_pc(table)["pre_money_pc"].to_list()
    assert out[:2] == [None, None]
    assert out[2] == pytest.approx(math.log(1 + 100 / 99))
    assert out[3] is None


# --- Done when 6: power


def test_mde_is_2_80_sd_times_the_scale(full):
    _, _, _, results = full
    pw = results["power"]
    assert pw["scale"] == pytest.approx(math.sqrt(0.25 / pw["var_stand_in"]))
    assert pw["var_stand_in"] == pytest.approx(pw["mean_stand_in"] * (1 - pw["mean_stand_in"]))
    assert pw["mde_link"] == pytest.approx(
        2.80 * pw["sd_link"] * math.sqrt(0.25 / pw["var_stand_in"])
    )
    assert pw["sd_link"] > 0


# --- Done when 7: the smallest cell


def test_min_cell_races_is_the_smallest_of_the_four_with_2020_high_smallest():
    cells = (
        ["2016_0"] * 5 + ["2016_1"] * 4 + ["2020_0"] * 6 + ["2020_1"] * 2 + ["2020_1"]
    )  # the last two 2020_1 rows share a race
    race = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 16]
    table = pl.DataFrame(
        {
            "race": race,
            "cell": cells,
            "joined": [True] * len(cells),
            "margin": [0.01] * len(cells),
        }
    )
    counts = lg.cell_counts(table)
    assert counts["cell_races"] == {
        "e2016_low": 5,
        "e2016_high": 4,
        "e2020_low": 6,
        "e2020_high": 2,
    }
    assert counts["cell_rows"]["e2020_high"] == 3
    assert counts["min_cell_races"] == 2
    assert isinstance(counts["min_cell_races"], int)


# --- Done when 8: the columns read


def test_the_columns_read_hold_no_outcome():
    never = {
        "party_next",
        "n_pay_post",
        "ran_t1",
        "d_share",
        "amend_pre_share",
        "amend_post_share",
        "amend_pre_log_pc",
        "amend_post_log_pc",
    }
    patterns = [r"_next$", r"^amend_after_", r"^amend_post_", r"_t1$"]
    for column in lg.MAYOR_COLUMNS + lg.AMEND_COLUMNS:
        assert column not in never
        assert not any(re.search(p, column) for p in patterns), column
    assert lg.MAYOR_COLUMNS == [
        "election",
        "cd_ibge",
        "uf",
        "party",
        "margin",
        "win",
        "fin_female",
        "fin_age",
        "fin_higher_ed",
        "party_held_mayor_lag",
        "ln_pop",
        "bench_fed",
        "finalist_eligible",
    ]
    assert lg.AMEND_COLUMNS == [
        "cycle",
        "m",
        "cd_ibge",
        "deputy",
        "deputy_party",
        "deputy_elected",
        "population_m",
        "margin",
        "share_t0",
        "party_share_t0",
        "amend_pre_total",
    ]


def test_the_script_loads_the_0012_estimator_and_does_not_copy_it():
    source = (REPO / "explore" / "0014_link_gate.py").read_text(encoding="utf-8")
    assert '"0012_incumbency_main.py"' in source
    for name in (
        "def fit(",
        "def ri_draws(",
        "def sign_draws(",
        "def kernel_weights(",
        "def estimate(",
    ):
        assert name not in source
    assert lg.main12.gate is lg.gate12
    assert (lg.H, lg.KERNEL, lg.DRAWS, lg.SEED) == (0.135, "triangular", 2000, 20261122)


# --- Done when 9: rows outside the exploration half are dropped on reading


def test_rows_outside_the_half_are_dropped_on_reading_for_both_datasets():
    mayor, amend = make_panels(races=60)
    half = frozenset(f"15{i:05d}" for i in range(0, 40))
    asked = []

    def read_mayor(name, columns):
        asked.append((name, list(columns)))
        return mayor.filter(pl.col("election") == int(name.split("_")[1])).select(columns)

    def read_amend(name, columns):
        asked.append((name, list(columns)))
        return amend.filter(pl.col("cycle") == name.split("_")[1]).select(columns)

    loaded_m = lg.load_mayor(read_mayor, half)
    loaded_a = lg.load_amendments(read_amend, half)
    assert set(loaded_m["cd_ibge"].unique().to_list()) <= half
    assert set(loaded_a["cd_ibge"].unique().to_list()) <= half
    assert loaded_m.height == 2 * 2 * 40
    assert loaded_a.height == amend.filter(pl.col("cd_ibge").is_in(sorted(half))).height
    assert [n for n, _ in asked] == ["panel_2016", "panel_2020", "panel_A", "panel_B"]
    assert asked[0][1] == lg.MAYOR_COLUMNS
    assert asked[2][1] == lg.AMEND_COLUMNS


def test_extra_columns_are_added_to_the_read():
    mayor, _ = make_panels(races=10)
    asked = []

    def read(name, columns):
        asked.append(list(columns))
        return mayor.select([c for c in columns if c in mayor.columns])

    lg.load_mayor(read, frozenset(mayor["cd_ibge"].to_list()), columns=("extra", "margin"))
    assert asked[0] == [*lg.MAYOR_COLUMNS, "extra"]


# --- Done when 10: results.json


def test_results_carry_the_kill_rule_fields_and_parse_as_standard_json(full, tmp_path):
    from terrain.explore import write_results

    _, _, _, results = full
    write_results(tmp_path, lg.summarize(results), results)
    parsed = json.loads(
        (tmp_path / "results.json").read_text(encoding="utf-8"), parse_constant=reject_nan
    )
    for field in lg.REQUIRED:
        assert gate._get(parsed, field) is not None
    assert parsed["estimates"]["finite"] is True
    assert isinstance(parsed["counts"]["min_cell_races"], int)
    assert len(parsed["measure"]["tercile_cuts"]) == 2
    assert parsed["design"] == {
        "h": 0.135,
        "kernel": "triangular",
        "seed": 20261122,
        "draws": 200,
        "estimator": "explore/0012_incumbency_main.py",
    }
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "stand-in" in summary
    assert "S is not randomised" in summary


def test_the_results_have_the_keys_of_the_issue(full):
    _, _, _, r = full
    assert set(r["counts"]["join_by_cycle"]) == {"A", "B"}
    for key in (
        "joined_rows_h",
        "no_seat_rows_h",
        "both_joined_races_h",
        "substitute_rows_h",
        "joined_bench0",
    ):
        assert set(r["counts"][key]) == {"e2016", "e2020"}
    assert set(r["counts"]["cell_races"]) == set(lg.CELL_NAMES.values())
    m = r["measure"]
    assert len(m["bin_edges"]) == 11
    for key in ("s_bins", "p_bins"):
        assert all(len(v) == 10 for v in m[key].values())
    assert r["counts"]["margin_mismatch"] == 0
    assert r["counts"]["party_unparsed"] == 0
    # the joined rows inside h are exactly those binned (S <= 1 here)
    for e in lg.ELECTIONS:
        assert sum(m["s_bins"][f"e{e}"]) == r["counts"]["joined_rows_h"][f"e{e}"]


def test_a_missing_kill_rule_field_raises():
    mayor, amend = make_panels(races=40, seed=4)
    with pytest.raises(gate.GateError):
        lg.build_results(mayor.head(0), amend.head(0), np.zeros((2, 0), dtype=np.int8))
