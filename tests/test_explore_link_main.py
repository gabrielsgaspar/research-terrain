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
    "link_main_under_test", REPO / "explore" / "0014_link_main.py"
)
lm = importlib.util.module_from_spec(SPEC)
sys.modules["link_main_under_test"] = lm
SPEC.loader.exec_module(lm)

gate = lm.gate12
RECORD = {"run_id": 7, "median_s": 0.1, "tercile_cuts": [0.0667, 0.1333]}


def reject_nan(token: str):
    raise ValueError(f"not standard JSON: {token}")


# --- Synthetic data


def synthetic(
    races: int, seed: int, delta: float = 0.0, slope: float = 0.0, noise: float = 0.03
) -> pl.DataFrame:
    """A prepared table of joined rows (2016 and 2020) with `cell` made at the median 0.1.

    Y = 0.3 + 0.1 win + delta win high + slope win S + noise; S is uniform on [0, 0.2].
    """
    rng = np.random.default_rng(seed)
    frames = []
    for e in lm.ELECTIONS:
        n = 2 * races
        margin = np.repeat(rng.uniform(0.0005, 0.25, races), 2) * np.tile([1, -1], races)
        s = rng.uniform(0.0, 0.2, n)
        win = (margin > 0).astype(float)
        y = 0.3 + 0.1 * win + delta * win * (s >= 0.1) + slope * win * s + rng.normal(0, noise, n)
        frames.append(
            pl.DataFrame(
                {
                    "election": np.full(n, e),
                    "cd_ibge": [f"15{i:05d}" for i in np.repeat(np.arange(races), 2)],
                    "margin": margin,
                    "joined": np.full(n, True),
                    "S": s,
                    "P": rng.uniform(0.1, 0.5, n),
                    "party_wins_next": y,
                }
            )
        )
    table = gate.prepare(pl.concat(frames))
    return lm.gate.add_cells(table, 0.1)


def make_panels(races: int = 120, seed: int = 1) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Mayor rows (two per race, 2016 and 2020) and the amendment rows that join to them."""
    rng = np.random.default_rng(seed)
    mayor, amend = [], []
    for e in lm.ELECTIONS:
        n = 2 * races
        margin = np.repeat(rng.uniform(0.0005, 0.25, races), 2) * np.tile([1, -1], races)
        win = margin > 0
        number = np.where(win, 13, 45)
        s = rng.uniform(0.0, 0.2, n)
        joined = rng.random(n) < 0.8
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
                    "fin_female": rng.random(n) < 0.3,
                    "fin_age": np.round(rng.normal(50, 8, n)),
                    "fin_higher_ed": rng.random(n) < 0.5,
                    "party_held_mayor_lag": rng.random(n) < 0.4,
                    "ln_pop": np.repeat(rng.normal(9, 1, races), 2),
                    "bench_fed": rng.integers(0, 3, n),
                    "finalist_eligible": rng.random(n) < 0.8,
                    "party_wins_next": (rng.random(n) < 0.4 + 0.1 * win).astype(float),
                    "finalist_wins_next": (rng.random(n) < 0.3 + 0.1 * win).astype(float),
                }
            )
        )
        for r in np.flatnonzero(joined):
            k = 1 + int(r % 2)
            p_share = rng.uniform(0.1, 0.5)
            for d in range(k):
                amend.append(
                    {
                        "cycle": lm.gate.CYCLE_OF[e],
                        "m": e,
                        "cd_ibge": f"15{town[r]:05d}",
                        "deputy": f"{e}_{r}_{d}",
                        "deputy_party": ("0" if r % 3 == 0 else "") + str(number[r]),
                        "deputy_elected": True,
                        "population_m": int(pop[r]),
                        "margin": float(margin[r]),
                        "share_t0": float(s[r] / k),
                        "party_share_t0": float(p_share),
                        "amend_pre_total": float(pop[r] * rng.uniform(0, 2) / k),
                        "amend_post_total": float(pop[r] * rng.uniform(0, 2) / k),
                    }
                )
    return pl.concat(mayor), pl.DataFrame(amend)


def draws_for(mayor, amend, n: int = 99) -> np.ndarray:
    table, _ = lm.build_table(mayor, amend, RECORD["median_s"], RECORD["tercile_cuts"])
    return gate.sign_draws(gate.n_races(table), draws=n)


@pytest.fixture(scope="module")
def full(tmp_path_factory):
    mayor, amend = make_panels()
    out = tmp_path_factory.mktemp("link_main")
    summary, results = lm.run(mayor, amend, RECORD, draws_for(mayor, amend), out)
    table, _ = lm.build_table(mayor, amend, RECORD["median_s"], RECORD["tercile_cuts"])
    return mayor, amend, table, summary, results, out


# --- Done when 1: planted effects are recovered


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_l1_recovers_a_planted_high_minus_low_interaction(seed):
    table = synthetic(1500, seed, delta=0.3)
    est = lm.one(table, "party_wins_next", lm.L1_GROUPS, lm.L1_WEIGHTS)
    assert est["b"] == pytest.approx(0.3, rel=0.1)


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_l2_recovers_a_planted_win_by_s_slope(seed):
    table = synthetic(1500, seed, slope=4.0)
    est = lm.l2_estimate(table)
    # win x S = win x (mean + sd x S_z): the coefficient on win x S_z is slope x sd(S)
    assert est["b"] == pytest.approx(4.0 * est["standardise"]["s_sd"], rel=0.1)
    assert est["se"] > 0
    assert est["win_p_z"]["b"] == pytest.approx(0, abs=0.05)


# --- Done when 2: the randomisation p is uniform without an interaction


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_l1_randomisation_p_is_close_to_uniform_without_an_interaction(seed):
    ps = []
    for k in range(50):
        table = synthetic(60, 1000 * seed + k, noise=0.3)
        draws = gate.sign_draws(gate.n_races(table), draws=99, seed=1000 * seed + k)
        est = lm.one(table, "party_wins_next", lm.L1_GROUPS, lm.L1_WEIGHTS, draws=draws)
        ps.append(est["ri_p"])
    ps = np.array(ps)
    assert np.isfinite(ps).all()
    assert np.mean(ps <= 0.05) <= 0.12
    assert 0.35 <= ps.mean() <= 0.65


# --- Done when 3: the fits match pyfixest


def _pyfixest(sample: dict, formula_names: list[str]):
    import pyfixest as pf

    data = {name: sample["x"][:, i] for i, name in enumerate(sample["names"])}
    data.update(y=sample["y"], w=sample["w"], cd_ibge=sample["cluster"].tolist())
    frame = pl.DataFrame(data)
    model = pf.feols(
        "y ~ " + " + ".join(formula_names) + " - 1",
        data=frame,
        weights="w",
        vcov={"CRV1": "cd_ibge"},
    )
    return model, list(model.coef().index)


def test_l2_matches_pyfixest(full):
    _, _, table, _, results, _ = full
    sample = lm.l2_sample(table)
    model, names = _pyfixest(sample, sample["names"])
    i = names.index("win_sz")
    assert results["l2"]["b"] == pytest.approx(float(model.coef().iloc[i]), rel=1e-6)
    vcov = np.asarray(model._vcov)
    assert results["l2"]["se"] == pytest.approx(math.sqrt(vcov[i, i]), rel=1e-6)
    j = names.index("win_pz")
    assert results["l2"]["win_p_z"]["b"] == pytest.approx(float(model.coef().iloc[j]), rel=1e-6)
    assert sample["names"] == lm.L2_NAMES and len(lm.L2_NAMES) == 16


def test_controls_fit_matches_pyfixest(full):
    _, _, table, _, results, _ = full
    sample = lm.controls_sample(table)
    model, names = _pyfixest(sample, sample["names"])
    vec = np.zeros(len(names))
    for g, w in zip(lm.L1_GROUPS, lm.L1_WEIGHTS, strict=True):
        vec[names.index(f"g{g[0]}")] = w
    b = float(vec @ model.coef().to_numpy())
    se = float(np.sqrt(vec @ np.asarray(model._vcov) @ vec))
    assert results["robustness"]["controls"]["b"] == pytest.approx(b, rel=1e-6)
    assert results["robustness"]["controls"]["se"] == pytest.approx(se, rel=1e-6)


def test_controls_fit_counts_rows_with_a_null_control():
    table = synthetic(300, 3).with_columns(
        pl.Series("fin_female", np.random.default_rng(0).random(1200) < 0.3),
        pl.lit(30.0).alias("fin_age"),
        pl.lit(True).alias("fin_higher_ed"),
        pl.Series("ln_pop", [None if i % 10 == 0 else 9.0 + (i % 7) for i in range(1200)]),
    )
    sample = lm.controls_sample(table)
    inside = lm.gate.joined_inside(table)
    assert sample["n_null_controls"] == int(inside["ln_pop"].is_null().sum())
    assert sample["y"].size + sample["n_null_controls"] == inside.height


# --- Done when 4: the gate's record


def write_record(folder: Path, run: int, head: str, median, cuts=(0.1, 0.2), json_too=True):
    (folder / f"{run}.md").write_text(f"{head}{run}\n\nbody\n", encoding="utf-8")
    if json_too:
        measure = {"median_s": median, "tercile_cuts": list(cuts)}
        (folder / f"{run}.json").write_text(json.dumps({"measure": measure}), encoding="utf-8")


def test_gate_record_picks_the_largest_gate_run_and_skips_forks(tmp_path):
    write_record(tmp_path, 5, lm.RECORD_HEAD, 0.05)
    write_record(tmp_path, 9, lm.RECORD_HEAD, 0.09, cuts=(0.3, 0.6))
    write_record(tmp_path, 12, "# 0014_link_gate_uniform10_f1, run ", 0.12)
    write_record(tmp_path, 15, lm.RECORD_HEAD, 0.15, json_too=False)
    rec = lm.gate_record(tmp_path)
    assert rec == {"run_id": 9, "median_s": 0.09, "tercile_cuts": [0.3, 0.6]}


def test_gate_record_raises_without_a_record_or_with_a_bad_value(tmp_path):
    with pytest.raises(gate.GateError):
        lm.gate_record(tmp_path)
    write_record(tmp_path, 3, "# 0014_link_gate_x_f1, run ", 0.3)
    with pytest.raises(gate.GateError):
        lm.gate_record(tmp_path)
    write_record(tmp_path, 4, lm.RECORD_HEAD, None)
    with pytest.raises(gate.GateError):
        lm.gate_record(tmp_path)
    write_record(tmp_path, 6, lm.RECORD_HEAD, 0.2, cuts=(0.1, "x"))
    with pytest.raises(gate.GateError):
        lm.gate_record(tmp_path)


def test_the_real_record_is_found():
    rec = lm.gate_record(lm.RECORDS)
    assert rec["run_id"] >= 46432676397
    assert 0 < rec["median_s"] < 1


def test_high_uses_the_records_median_not_the_datas(full):
    mayor, amend, _, _, _, _ = full
    other = {"median_s": 0.15, "tercile_cuts": [0.05, 0.1]}
    table, _ = lm.build_table(mayor, amend, other["median_s"], other["tercile_cuts"])
    joined = table.filter(pl.col("joined"))
    assert (joined["high"] == (joined["S"] >= 0.15).cast(pl.Int64)).all()
    own = float(np.median(joined["S"].to_numpy()))
    assert abs(own - 0.15) > 0.01
    assert (joined["high"] != (joined["S"] >= own).cast(pl.Int64)).any()
    t = joined["cell_t"].str.slice(-1).cast(pl.Int64).to_numpy()
    assert (t == lm.gate.tercile(joined["S"].to_numpy(), other["tercile_cuts"])).all()
    _, results = lm.build_results(mayor, amend, {"run_id": 1, **other}, draws_for(mayor, amend, 9))
    assert results["design"]["median_s"] == 0.15
    assert results["design"]["tercile_cuts"] == [0.05, 0.1]
    assert results["design"]["gate_run"] == 1


def test_the_script_never_computes_a_median_or_a_quantile():
    source = (REPO / "explore" / "0014_link_main.py").read_text(encoding="utf-8")
    assert not re.search(r"\bmedian\(|quantile|percentile", source)
    assert '"0014_link_gate.py"' in source
    for name in ("def fit(", "def ri_draws(", "def sign_draws(", "def estimate("):
        assert name not in source


# --- Done when 5: Holm


def test_holm_matches_a_hand_computed_case():
    # sorted 0.01, 0.03, 0.04 -> 3 x 0.01, 2 x 0.03, 1 x 0.04 = 0.03, 0.06, 0.04 -> monotone
    assert lm.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert lm.holm([0.4, 0.6, 0.5]) == [1.0, 1.0, 1.0]  # capped at 1
    assert lm.holm([0.001, 0.5, 0.2]) == pytest.approx([0.003, 0.5, 0.4])
    assert math.isnan(lm.holm([0.01, float("nan"), 0.02])[1])


def test_declared_marks_positive_only_when_b_is_positive_and_holm_p_is_small():
    est = {
        "l1": {"b": 0.2, "ri_p": 0.01},
        "l2": {"b": -0.2, "ri_p": 0.001},
        "l3": {"b": 0.3, "ri_p": 0.03},
    }
    out = lm.declared(est["l1"], est["l2"], est["l3"])
    # 0.001 -> 0.003, 0.01 -> 0.02, 0.03 -> 0.03
    assert [out[k]["holm_p"] for k in ("l1", "l2", "l3")] == pytest.approx([0.02, 0.003, 0.03])
    assert out["l2"]["holm_p"] == pytest.approx(0.003)
    assert [out[k]["positive"] for k in ("l1", "l2", "l3")] == [1, 0, 1]


# --- Done when 6: the three verdicts


def _read(l1_high, l2_high, l1_pos, l2_pos, l5_b, l5_p):
    decl = {"l1": {"positive": l1_pos}, "l2": {"positive": l2_pos}}
    return lm.readings({"ci_high": l1_high}, {"ci_high": l2_high}, {"b": l5_b, "ri_p": l5_p}, decl)


def test_readings_give_each_verdict():
    supports = _read(0.5, 0.5, 1, 0, 0.1, 0.01)
    assert supports["verdict"] == "supports" and supports["l5_flat"] == 0
    against = _read(0.1, 0.2, 0, 0, 0.1, 0.01)
    assert against["verdict"] == "against" and against["near_zero"] == 1
    wide = _read(0.4, 0.1, 0, 0, 0.1, 0.01)
    assert wide["verdict"] == "undecided" and wide["near_zero"] == 0
    flat = _read(0.5, 0.5, 1, 1, 0.1, 0.2)
    assert flat["verdict"] == "undecided" and flat["l5_flat"] == 1
    assert flat["l5_flat_line"] == lm.LOW_LINE
    negative = _read(0.1, 0.1, 0, 0, -0.1, 0.01)
    assert negative["verdict"] == "undecided" and negative["l5_positive"] == 0
    nan = _read(float("nan"), 0.1, 0, 0, 0.1, 0.01)
    assert nan["near_zero"] == 0 and nan["verdict"] == "undecided"


# --- Done when 7: the figures


def test_four_figures_are_written_each_under_400_kb(full):
    *_, summary, results, out = full
    assert results["figures"]["count"] == 4
    for name in lm.FIGURES:
        path = out / "figures" / name
        assert path.exists()
        assert 0 < path.stat().st_size < 400 * 1024
    for name in lm.FIGURES:
        assert name in summary
    assert "exploration half, not a finding" in lm.NOTE


# --- Done when 8: the columns read


def test_no_column_that_must_not_be_read_is_asked_for(full):
    mayor, amend, *_ = full
    asked = []

    def read(name, columns):
        asked.append(list(columns))
        key = name.split("_")[1]
        if key.isdigit():
            return mayor.filter(pl.col("election") == int(key)).select(columns)
        return amend.filter(pl.col("cycle") == key).select(columns)

    lm.load(read, read, frozenset(mayor["cd_ibge"].to_list()))
    assert lm.MAYOR_OUTCOMES == ["party_wins_next", "finalist_wins_next"]
    assert lm.AMEND_OUTCOMES == ["amend_post_total"]
    banned = {"party_runs_next", "finalist_runs_next", "party_next", "amend_post_pix", "d_share"}
    assert len(asked) == 4
    for columns in asked:
        for column in columns:
            assert column not in banned
            assert not column.startswith("amend_after_")
            assert not column.endswith("_t1")


def test_the_mayor_read_asks_for_the_gate_columns_plus_two_outcomes(full):
    mayor, amend, *_ = full
    asked = []

    def read(name, columns):
        asked.append(list(columns))
        e = int(name.split("_")[1]) if name.split("_")[1].isdigit() else None
        if e is None:
            return amend.filter(pl.col("cycle") == name.split("_")[1]).select(columns)
        return mayor.filter(pl.col("election") == e).select(columns)

    lm.load(read, read, frozenset(mayor["cd_ibge"].to_list()))
    assert asked[0] == lm.gate.MAYOR_COLUMNS + lm.MAYOR_OUTCOMES
    assert asked[2] == lm.gate.AMEND_COLUMNS + lm.AMEND_OUTCOMES


# --- Done when 9: the exploration half


def test_rows_outside_the_half_are_dropped_before_anything_is_computed(full):
    mayor, amend, *_ = full
    half = frozenset(f"15{i:05d}" for i in range(0, 50))

    def read(name, columns):
        key = name.split("_")[1]
        if key.isdigit():
            return mayor.filter(pl.col("election") == int(key)).select(columns)
        return amend.filter(pl.col("cycle") == key).select(columns)

    loaded_m, loaded_a = lm.load(read, read, half)
    assert set(loaded_m["cd_ibge"].to_list()) <= half
    assert set(loaded_a["cd_ibge"].to_list()) <= half
    assert loaded_m.height == 2 * 2 * 50
    table, _ = lm.build_table(loaded_m, loaded_a, 0.1, [0.07, 0.13])
    assert set(table["cd_ibge"].to_list()) <= half


# --- Done when 10: results.json


def test_results_parse_as_standard_json_and_carry_the_keys(full, tmp_path):
    from terrain.explore import write_results

    *_, summary, results, _ = full
    write_results(tmp_path, summary, results)
    parsed = json.loads(
        (tmp_path / "results.json").read_text(encoding="utf-8"), parse_constant=reject_nan
    )
    assert parsed["estimates"]["finite"] is True
    assert parsed["design"] == {
        "h": 0.135,
        "kernel": "triangular",
        "seed": 20261122,
        "draws": 99,
        "gate_run": 7,
        "median_s": 0.1,
        "tercile_cuts": [0.0667, 0.1333],
    }
    assert set(parsed["l1"]["bs"]) == {"e2016_low", "e2016_high", "e2020_low", "e2020_high"}
    for key in ("b", "se", "ci_low", "ci_high", "p_cluster", "n_units", "n_races", "n_null_y"):
        assert key in parsed["l1"] and key in parsed["l3"]
    assert parsed["l1"]["ci_high"] == pytest.approx(parsed["l1"]["b"] + 1.96 * parsed["l1"]["se"])
    for key in ("standardise", "win_p_z", "ri_p"):
        assert key in parsed["l2"]
    assert set(parsed["declared"]) == {"l1", "l2", "l3"}
    assert all({"holm_p", "positive"} <= set(v) for v in parsed["declared"].values())
    assert set(parsed["l4"]) == {"e2016", "e2020", "diff"}
    assert {"pooled", "e2016", "e2020", "n_null"} <= set(parsed["l5"])
    assert {
        "none",
        "low",
        "high",
        "high_minus_none",
        "low_minus_none",
        "high_minus_low",
    } <= set(parsed["l6"])
    assert all("ri_p" in parsed["l6"][k] for k in ("none", "high_minus_low"))
    assert set(parsed["robustness"]) == {"terciles", "uniform_10pct", "controls"}
    assert set(parsed["robustness"]["terciles"]) == {"t0", "t1", "t2", "t2_minus_t0"}
    assert parsed["readings"]["verdict"] in {"supports", "against", "undecided"}
    assert set(parsed["counts"]) == {"joined_rows_h", "no_seat_rows_h"}
    assert parsed["figures"]["count"] == 4
    text = (tmp_path / "summary.md").read_text(encoding="utf-8")
    for caveat in (
        "S is not randomised",
        "after amendments became mandatory (2015)",
        "September of e+2",
        "local party organisation",
        "Nothing on the exploration half is a finding",
    ):
        assert caveat in text


def test_a_non_finite_number_is_null_and_makes_finite_false(tmp_path):
    from terrain.explore import write_results

    mayor, amend = make_panels(races=60, seed=2)
    amend = amend.with_columns(pl.lit(None, dtype=pl.Float64).alias("amend_post_total"))
    _, results = lm.build_results(mayor, amend, RECORD, draws_for(mayor, amend, 9))
    assert results["estimates"]["finite"] is False
    assert results["l5"]["pooled"]["b"] is None
    assert results["readings"]["l5_flat"] == 1
    write_results(tmp_path, "x", results)
    json.loads((tmp_path / "results.json").read_text(encoding="utf-8"), parse_constant=reject_nan)


# --- The money, the cells and the estimates


def test_money_sums_by_party_cell_and_is_null_where_population_is_null_or_zero():
    mayor = pl.DataFrame(
        {
            "election": [2016, 2016, 2016],
            "cd_ibge": ["1", "1", "2"],
            "party": ["13", "45", "13"],
            "population_m": [100.0, None, 0.0],
            "joined": [True, False, True],
            "high": [1, None, 0],
        }
    )
    amend = pl.DataFrame(
        {
            "m": [2016, 2016, 2016, 2016],
            "cd_ibge": ["1", "1", "2", "2"],
            "deputy_party": ["013", "013", "13", "45"],
            "amend_post_total": [10.0, 30.0, 50.0, None],
        }
    )
    out = lm.with_money(mayor, amend)
    assert out["post_money"].to_list() == [40.0, None, 50.0]
    assert out["money_pc"][0] == pytest.approx(math.log(1 + 40 / 100))
    assert out["money_pc"][1] is None
    assert out["money_pc"][2] is None  # population 0
    assert lm.add_cell6(out)["cell6"].to_list() == ["2016_high", "2016_none", "2016_low"]


def test_l6_cells_and_pooled_effects_are_finite_and_consistent(full):
    *_, results, _ = full
    l6 = results["l6"]
    assert set(l6["cells"]) == set(lm.L6_NAMES)
    assert l6["high_minus_low"]["b"] == pytest.approx(l6["high"]["b"] - l6["low"]["b"])
    assert l6["high"]["b"] == pytest.approx(
        0.5 * (l6["cells"]["e2016_high"]["b"] + l6["cells"]["e2020_high"]["b"])
    )
    t = results["robustness"]["terciles"]
    assert t["t2_minus_t0"]["b"] == pytest.approx(t["t2"]["b"] - t["t0"]["b"])


def test_l1_equals_the_two_election_difference_in_l4(full):
    *_, results, _ = full
    diff_b = results["l4"]["diff"]["b"]
    parts = results["l4"]["e2020"]["b"] - results["l4"]["e2016"]["b"]
    assert diff_b == pytest.approx(parts)
    assert results["l1"]["b"] == pytest.approx(
        0.5 * (results["l4"]["e2016"]["b"] + results["l4"]["e2020"]["b"])
    )
