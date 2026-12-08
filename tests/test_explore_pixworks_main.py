"""Tests for explore/0041_pixworks_main.py, on frames built here (idea 0041, campaign step s3)."""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.power import z_multiplier
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "pixworks_main", REPO / "explore" / "0041_pixworks_main.py"
)
main = importlib.util.module_from_spec(SPEC)
sys.modules["pixworks_main"] = main
SPEC.loader.exec_module(main)

SEEDS = [1, 2, 3, 4, 5]
IN_A, IN_B = "1500107", "3550308"
OUT = "1100015"
PLAN_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "plan_year": pl.Int64,
    "plan_status": pl.Utf8,
    "recipient": pl.Utf8,
    "value": pl.Float64,
    "functions": pl.List(pl.Utf8),
}
PANEL_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "reported": pl.Boolean,
    "population": pl.Float64,
    "total_spending": pl.Float64,
    **{c: pl.Float64 for c in main.FUNCTION_COLUMNS},
}
KEYS = [
    "main",
    "power",
    "lead",
    "same_year",
    "by_class",
    "services",
    "flypaper",
    "by_period",
    "first_term",
    "by_year",
    "estimates",
]
CLASS_FN = {"obras": "15", "eventos": "13", "maquinas": "20", "saude": "10", "educ_social": "08"}


# --- Inputs


def plan(town, year, value, functions, status="CIENTE", recipient="municipality"):
    return {
        "cd_ibge": town,
        "plan_year": year,
        "plan_status": status,
        "recipient": recipient,
        "value": value,
        "functions": functions,
    }


def plans_frame(rows):
    return pl.DataFrame(rows, schema=PLAN_SCHEMA)


def panel_row(town, year, pop=100.0, reported=True, total=1000.0, fn=None):
    fn = fn or {}
    row = {
        "cd_ibge": town,
        "year": year,
        "reported": reported,
        "population": pop,
        "total_spending": total,
    }
    for c in main.FUNCTION_COLUMNS:
        row[c] = fn.get(c, 0.0)
    return row


def panel_frame(rows):
    return pl.DataFrame(rows, schema=PANEL_SCHEMA)


def incumbency_frame(towns, seed=0, extra=False):
    """One winner and one loser row per town; `finalist_eligible` alternates at random."""
    rng = np.random.default_rng(seed + 1000)
    rows = []
    for t in towns:
        eligible = bool(rng.random() > 0.5)
        for win in (True, False):
            rows.append(
                {
                    "cd_ibge": t,
                    "win": win,
                    "finalist_eligible": eligible if win else not eligible,
                    "margin": float(rng.normal()),
                    "amend_after_2": float(rng.uniform(0, 100)),
                    "party_next": float(rng.integers(0, 50)),
                }
            )
    if extra:
        rows.append({**rows[0], "win": True})  # a second winner row for the first town
    return pl.DataFrame(rows)


def store_with(plans, panel, incumbency, towns, tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    store = MemoryStore()
    amazon = "".join(f"{c}\n" for c in [IN_A, *towns[::2]])
    rest = "".join(f"{c}\n" for c in [IN_B, *towns[1::2]])
    store.create(EXPLORE_LIST, f"code_ibge\n{amazon}".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{rest}".encode())
    paths = []
    for name, frame in (("plans", plans), ("town_year", panel), ("panel_2020", incumbency)):
        local = tmp_path / f"{name}_src.parquet"
        frame.write_parquet(local)
        remote = f"data/derived/{name}/h/{name}.parquet"
        store.create(remote, local)
        paths.append(remote)
    return store, paths


def run(plans, panel, incumbency, towns, tmp_path):
    store, (pp, tp, ip) = store_with(plans, panel, incumbency, towns, tmp_path)
    return main.run(store, pp, tp, ip)


def sim(seed, n_towns=150, b0=0.6, b1=0.2, lead=0.0, plan_prob=0.8):
    """Plans and a panel 2019-2024 with a known pass-through for the three visible classes."""
    rng = np.random.default_rng(seed)
    towns = [f"16{i:05d}" for i in range(n_towns)]  # never IN_A (1500107), IN_B or OUT
    tc = {(t, c): float(rng.normal(0, 1)) for t in towns for c in main.CLASSES}
    cy = {(c, y): float(rng.normal(0, 1)) for c in main.CLASSES for y in range(2019, 2025)}
    x = {}
    plan_rows = []
    for t in towns:
        for c in main.VISIBLE:
            for y in range(2019, 2025):
                has = rng.random() < plan_prob
                x[t, c, y] = float(rng.uniform(0.2, 1.0)) if has else 0.0
                if has:
                    plan_rows.append(plan(t, y, 1000.0 * x[t, c, y], [CLASS_FN[c]]))
    panel_rows = []
    for t in towns:
        for y in range(2019, 2025):
            fn = {}
            for c in main.CLASSES:
                if c in main.VISIBLE:
                    own = b0 * x[t, c, y] + b1 * x.get((t, c, y - 1), 0.0)
                    own += lead * x.get((t, c, y + 1), 0.0)
                else:
                    own = 0.0
                fn[f"fn_{CLASS_FN[c]}"] = 1000.0 * (
                    tc[t, c] + cy[c, y] + own + float(rng.normal(0, 0.3)) + 5.0
                )
            panel_rows.append(
                panel_row(t, y, pop=1000.0, total=float(rng.uniform(5e3, 9e3)), fn=fn)
            )
    return plans_frame(plan_rows), panel_frame(panel_rows), towns


def half(towns):
    return frozenset(towns)


# --- Tests


def test_rows_of_a_town_outside_the_lists_are_dropped(tmp_path):
    plans = plans_frame([plan(IN_A, 2021, 100.0, ["15"]), plan(OUT, 2021, 100.0, ["15"])])
    panel = panel_frame([panel_row(t, y) for t in (IN_A, IN_B, OUT) for y in range(2019, 2025)])
    inc = incumbency_frame([IN_A, IN_B, OUT])
    _, results = run(plans, panel, inc, [], tmp_path)
    # two towns x five years of F in each class; OUT is not in it
    assert results["by_year"]["obras"]["2021"] == {"rows": 2, "treated": 1}
    assert results["flypaper"]["towns"] == 2
    read = main.read_plans(plans, half([IN_A, IN_B]))
    assert set(read["cd_ibge"]) == {IN_A}


def test_treatment_and_fit_rows_by_hand():
    plans = plans_frame(
        [
            plan(IN_A, 2021, 300.0, ["15", "26", "10"]),  # two thirds to obras, a third to saude
            plan(IN_A, 2021, 900.0, ["15"], status="IMPEDIDO"),
            plan(IN_A, 2021, 900.0, ["15"], recipient="state"),
            plan(IN_A, 2021, 900.0, []),
            plan(IN_A, 2019, 50.0, ["20"]),  # a 2019 plan: the lag of 2020
            plan(IN_A, 2024, 40.0, ["13", "27", "08"]),
            plan(IN_A, 2025, 999.0, ["15"]),  # not used
        ]
    )
    rows = [panel_row(IN_A, y, pop=100.0 + y - 2019, fn={"fn_15": 10.0}) for y in range(2019, 2025)]
    rows[3]["reported"] = False  # 2022
    rows[4]["population"] = None  # 2023
    t = main.treatment(plans, panel_frame(rows))

    def cell(cls, year, col):
        return t.filter((pl.col("cls") == cls) & (pl.col("year") == year))[col].item()

    assert cell("obras", 2021, "x") == pytest.approx(200.0 / 102.0)
    assert cell("saude", 2021, "x") == pytest.approx(100.0 / 102.0)
    assert cell("eventos", 2021, "x") == 0.0
    assert cell("maquinas", 2020, "x_lag") == pytest.approx(0.5)
    assert cell("eventos", 2024, "x") == pytest.approx((40.0 * 2 / 3) / 105.0)
    assert cell("educ_social", 2024, "x") == pytest.approx((40.0 / 3) / 105.0)
    assert cell("obras", 2022, "x_lag") == pytest.approx(200.0 / 102.0)
    assert cell("obras", 2021, "y") == pytest.approx(10.0 / 102.0)
    assert cell("obras", 2023, "x") is None  # no population
    assert cell("obras", 2024, "x_lag") is None
    f = main.fit_rows(t)
    assert sorted(f["year"].unique().to_list()) == [2020, 2021, 2024]  # 2022 and 2023 are out
    assert f.height == 3 * 5
    assert f.filter(pl.col("year") == 2019).height == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_a_null_function_column_is_counted_and_left_out(seed, tmp_path):
    plans, panel, towns = sim(seed, n_towns=40)
    rng = np.random.default_rng(seed)
    victim = towns[int(rng.integers(0, 40))]
    year = int(rng.integers(2021, 2025))
    panel = panel.with_columns(
        pl.when((pl.col("cd_ibge") == victim) & (pl.col("year") == year))
        .then(None)
        .otherwise(pl.col("fn_26"))
        .alias("fn_26")
    )
    _, results = run(plans, panel, incumbency_frame(towns, seed), towns, tmp_path)
    assert results["main"]["rows_null_y"] == 1
    assert results["main"]["n"] == 40 * 3 * 5 - 1
    assert results["by_class"]["obras"]["rows_null_y"] == 1
    assert results["by_class"]["eventos"]["rows_null_y"] == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_pass_through_and_formulas_follow_pyfixest(seed, tmp_path):
    import pyfixest as pf

    plans, panel, towns = sim(seed)
    summary, results = run(plans, panel, incumbency_frame(towns, seed), towns, tmp_path)
    m = results["main"]
    assert abs(m["sum"] - 0.8) < 3 * m["sum_se"]
    assert m["b0"] == pytest.approx(0.6, abs=4 * m["b0_se"])
    assert m["n_fit"] <= m["n"] == 150 * 3 * 5
    assert m["towns"] == 150

    f = main.fit_rows(main.treatment(plans, panel))
    visible = f.filter(pl.col("cls").is_in(list(main.VISIBLE))).filter(
        pl.col("x_lag").is_not_null() & pl.col("y").is_not_null()
    )
    model = pf.feols("y ~ x + x_lag | tc + cy", data=visible, vcov={"CRV1": "cd_ibge"})
    names = list(model._coefnames)
    v = np.asarray(model._vcov, dtype=float)
    i, j = names.index("x"), names.index("x_lag")
    se = math.sqrt(v[i, i] + v[j, j] + 2 * v[i, j])
    coef = model.coef()
    total = float(coef["x"] + coef["x_lag"])
    assert m["sum"] == pytest.approx(total)
    assert m["sum_se"] == pytest.approx(se)
    assert m["b0_se"] == pytest.approx(math.sqrt(v[i, i]))
    assert m["ci_high"] == pytest.approx(total + 1.959964 * se)
    assert m["ci_low"] == pytest.approx(total - 1.959964 * se)
    assert m["benchmark"] == 0.17
    assert m["above_benchmark"] == pytest.approx(total - 0.17)
    p = results["power"]
    assert p["mde"] == pytest.approx(z_multiplier() * se)
    assert p["margin"] == pytest.approx(p["mde"] / 0.25)
    assert p["idea_mde"] == 0.165
    assert p["ratio_to_idea"] == pytest.approx(p["mde"] / 0.165)
    assert m["sum_p"] == pytest.approx(math.erfc(abs(total / se) / math.sqrt(2)))
    assert m["n_treated"] > 0 and results["same_year"]["n_treated"] == m["n_treated"]
    assert summary.index("Primary result") < summary.index("Power") < summary.index("Lead")
    for phrase in (
        "Exploration half only",
        "not random",
        "Booking across functions biases each class toward zero",
        "Plans are declarations, not payments",
    ):
        assert phrase in summary


@pytest.mark.parametrize("seed", SEEDS)
def test_lead_fail_is_one_only_for_a_large_positive_lead(seed, tmp_path):
    out = {}
    for name, lead in (("pos", 1.0), ("none", 0.0), ("neg", -2.0)):
        plans, panel, towns = sim(seed, lead=lead)
        _, results = run(plans, panel, incumbency_frame(towns, seed), towns, tmp_path / name)
        out[name] = results["lead"]
    assert out["pos"]["fail"] == 1 and isinstance(out["pos"]["fail"], int)
    assert out["pos"]["b"] == pytest.approx(1.0, abs=4 * out["pos"]["se"])
    assert out["none"]["fail"] == 0 and isinstance(out["none"]["fail"], int)
    assert out["neg"]["fail"] == 0
    assert out["neg"]["b"] < -1.0 and out["neg"]["p"] < 0.05  # reported, not a kill
    assert out["pos"]["n"] == 150 * 3 * 4


def test_lead_fail_is_null_when_the_fit_fails():
    plans = plans_frame([])
    panel = panel_frame([panel_row(IN_A, y) for y in range(2019, 2025)])
    t = main.fit_rows(main.treatment(plans, panel))
    block = main.lead_block(t.filter(pl.col("cls").is_in(list(main.VISIBLE))))
    assert block["fail"] is None and block["error"]


@pytest.mark.parametrize("seed", SEEDS)
def test_flypaper_counts_a_plan_with_no_function(seed):
    rng = np.random.default_rng(seed)
    value = float(rng.uniform(100, 900))
    plans = plans_frame(
        [
            plan(IN_A, 2021, value, []),
            plan(IN_A, 2021, 50.0, ["15"]),
            plan(IN_A, 2021, 77.0, ["15"], status="IMPEDIDO"),
            plan(IN_A, 2020, 10.0, ["10"]),
        ]
    )
    panel = panel_frame([panel_row(IN_A, y, pop=100.0, total=2000.0) for y in range(2019, 2025)])
    fly = main.flypaper_table(plans, panel)
    assert fly.filter(pl.col("year") == 2021)["x"].item() == pytest.approx((value + 50.0) / 100)
    assert fly.filter(pl.col("year") == 2022)["x_lag"].item() == pytest.approx((value + 50.0) / 100)
    assert fly.filter(pl.col("year") == 2020)["x_lag"].item() == 0.0
    assert fly["y"].unique().to_list() == [20.0]
    assert sorted(fly["year"]) == [2020, 2021, 2022, 2023, 2024]
    t = main.treatment(plans, panel)
    in_classes = t.filter(pl.col("year") == 2021).group_by("cls").agg(pl.col("x").sum())
    assert in_classes["x"].sum() == pytest.approx(50.0 / 100)  # the no-function plan is in none


def test_flypaper_leaves_out_rows_without_total_spending():
    panel_rows = [panel_row(IN_A, y, total=None if y == 2022 else 5.0) for y in range(2019, 2025)]
    fly = main.flypaper_table(plans_frame([]), panel_frame(panel_rows))
    assert sorted(fly["year"]) == [2020, 2021, 2023, 2024]


def test_two_winner_rows_raise_value_error(tmp_path):
    plans, panel, towns = sim(1, n_towns=20)
    with pytest.raises(ValueError):
        run(plans, panel, incumbency_frame(towns, 1, extra=True), towns, tmp_path)


def test_first_term_towns_by_hand():
    inc = pl.DataFrame(
        {
            "cd_ibge": ["a", "a", "b", "b", "c", "d"],
            "win": [True, False, True, False, True, False],
            "finalist_eligible": [True, False, False, True, None, True],
        }
    )
    yes, no = main.first_term_towns(inc)
    assert yes == {"a"} and no == {"b"}  # c: null; d: no winner row
    as_text = inc.with_columns(pl.col("win", "finalist_eligible").cast(pl.Utf8))
    assert main.first_term_towns(as_text) == (yes, no)


@pytest.mark.parametrize("seed", SEEDS)
def test_forbidden_incumbency_columns_change_nothing(seed, tmp_path):
    plans, panel, towns = sim(seed, n_towns=60)
    inc = incumbency_frame(towns, seed)
    base = run(plans, panel, inc, towns, tmp_path / "a")
    rng = np.random.default_rng(seed + 7)
    changed = inc.with_columns(
        pl.Series("margin", rng.normal(size=inc.height)),
        pl.Series("amend_after_2", rng.uniform(0, 1e6, inc.height)),
        pl.Series("party_next", rng.integers(0, 99, inc.height).astype(float)),
    )
    assert not changed.equals(inc)
    other = run(plans, panel, changed, towns, tmp_path / "b")
    assert json.dumps(other[1], sort_keys=True) == json.dumps(base[1], sort_keys=True)
    ft = base[1]["first_term"]
    assert ft["eligible"]["towns"] + ft["not_eligible"]["towns"] + ft["towns_unknown"] == 60


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key_and_finite_is_true(seed, tmp_path):
    plans, panel, towns = sim(seed, n_towns=60)
    summary, results = run(plans, panel, incumbency_frame(towns, seed), towns, tmp_path)
    assert sorted(results) == sorted(KEYS)
    assert all("." not in k for k in results)
    assert results["estimates"]["finite"] is True
    assert isinstance(results["lead"]["fail"], int)
    for key in ("sum", "sum_se", "sum_p", "ci_high", "b0", "b1"):
        assert math.isfinite(results["main"][key])
    assert math.isfinite(results["power"]["mde"])
    assert set(results["by_class"]) == {"obras", "eventos", "maquinas"}
    assert set(results["services"]) == {"saude", "educ_social"}
    assert set(results["by_period"]) == {"2020_2022", "2023_2024"}
    assert results["main"]["n"] > 0 and results["lead"]["towns"] == 60
    assert "estimates.finite" in summary
    json.dumps(results, allow_nan=False)


@pytest.mark.parametrize("seed", SEEDS)
def test_finite_is_false_when_no_plan_is_accepted(seed, tmp_path):
    plans, panel, towns = sim(seed, n_towns=30)
    plans = plans.with_columns(pl.lit("IMPEDIDO").alias("plan_status"))
    _, results = run(plans, panel, incumbency_frame(towns, seed), towns, tmp_path)
    assert sorted(results) == sorted(KEYS)
    assert results["estimates"]["finite"] is False
    assert results["main"]["sum"] is None and results["main"]["error"]
    assert results["power"]["mde"] is None
    assert results["main"]["n_treated"] == 0
    json.dumps(results, allow_nan=False)


def test_paths_skip_sealed_files(tmp_path, monkeypatch):
    manifest = {
        "files": [
            {"path": "sealed/outcomes/x/h/panel_2020.parquet"},
            {"path": "data/derived/x/h/panel_2020.parquet"},
        ],
        "sealed_files": [{"path": "data/derived/x/h/panel_2020.parquet"}],
    }
    (tmp_path / "x.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(main, "MANIFESTS", tmp_path)
    with pytest.raises(SystemExit):
        main._paths("x", r"panel_2020\.parquet$")
    manifest["sealed_files"] = []
    (tmp_path / "x.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert main._paths("x", r"panel_2020\.parquet$") == "data/derived/x/h/panel_2020.parquet"
