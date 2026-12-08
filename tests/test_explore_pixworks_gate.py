"""Tests for explore/0041_pixworks_gate.py, on frames built here (idea 0041, campaign step s1)."""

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
    "pixworks_gate", REPO / "explore" / "0041_pixworks_gate.py"
)
gate = importlib.util.module_from_spec(SPEC)
sys.modules["pixworks_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
IN_A, IN_B = "1500107", "3550308"  # one in each exploration list
OUT = "1100015"  # in neither list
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
    **{c: pl.Float64 for c in gate.FUNCTION_COLUMNS},
}
KEYS = [
    "thresholds",
    "coverage",
    "power",
    "power_same_year",
    "power_lead",
    "power_alt",
    "benchmark",
    "idea",
    "estimates",
]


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
    for c in gate.FUNCTION_COLUMNS:
        row[c] = fn.get(c, 0.0)
    return row


def panel_frame(rows):
    return pl.DataFrame(rows, schema=PANEL_SCHEMA)


def store_with(plans, panel, tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    store = MemoryStore()
    extra = [f"15{i:05d}" for i in range(40)]  # the synthetic towns, split over both lists
    amazon = "".join(f"{c}\n" for c in [IN_A, *extra[::2]])
    rest = "".join(f"{c}\n" for c in [IN_B, *extra[1::2]])
    store.create(EXPLORE_LIST, f"code_ibge\n{amazon}".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{rest}".encode())
    paths = []
    for name, frame in (("plans", plans), ("town_year", panel)):
        local = tmp_path / f"{name}_src.parquet"
        frame.write_parquet(local)
        remote = f"data/derived/{name}/h/{name}.parquet"
        store.create(remote, local)
        paths.append(remote)
    return store, paths


def run(plans, panel, tmp_path):
    store, (pp, tp) = store_with(plans, panel, tmp_path)
    return gate.run(store, pp, tp)


def synth(seed, n_towns=30):
    """Random plans and a random panel 2013-2024 of towns in the lists (and some outside)."""
    rng = np.random.default_rng(seed)
    towns = [f"15{i:05d}" for i in range(n_towns)]
    full = [*towns, OUT]
    panel_rows = []
    for t in full:
        base = float(rng.uniform(500, 5000))
        for y in range(2013, 2025):
            fn = {c: float(rng.uniform(0, 400)) for c in gate.FUNCTION_COLUMNS}
            panel_rows.append(
                panel_row(
                    t,
                    y,
                    pop=base * (1 + 0.01 * (y - 2013)),
                    reported=bool(rng.random() > 0.05),
                    total=float(rng.uniform(5000, 9000)),
                    fn=fn,
                )
            )
    plan_rows = []
    for t in full:
        for y in range(2019, 2026):
            for _ in range(int(rng.integers(0, 3))):
                k = int(rng.integers(1, 4))
                fns = [str(f) for f in rng.choice(["13", "15", "20", "26", "27", "10"], k, False)]
                plan_rows.append(plan(t, y, float(rng.uniform(1e3, 1e5)), fns))
    return plans_frame(plan_rows), panel_frame(panel_rows), towns


def half_of(towns):
    return frozenset(towns)


def with_stand_in(plans, panel, towns):
    half = half_of(towns)
    recent = gate.restrict(panel.filter(pl.col("year") >= 2019).select(gate.RECENT_COLUMNS), half)
    hist = gate.restrict(panel.filter(pl.col("year") <= 2019), half)
    table = gate.treatment(gate.restrict(plans, half), recent)
    f = gate.fit_rows(table)
    return table, f, gate.stand_in_rows(f, hist), hist


# --- Tests


def test_rows_of_a_town_outside_the_lists_are_dropped(tmp_path):
    plans = plans_frame(
        [
            plan(IN_A, 2021, 100.0, ["15"]),
            plan(OUT, 2021, 100.0, ["15"]),
            plan(OUT, 2021, 100.0, ["15"], status="IMPEDIDO"),
        ]
    )
    panel = panel_frame([panel_row(t, y) for t in (IN_A, IN_B, OUT) for y in range(2013, 2025)])
    _, results = run(plans, panel, tmp_path)
    assert results["coverage"]["panel_towns"] == 2
    assert results["coverage"]["plans"] == {"CIENTE": 1}
    assert results["coverage"]["towns_f"] == 2


def test_treatment_by_hand():
    plans = plans_frame(
        [
            plan(IN_A, 2021, 300.0, ["15", "26", "10"]),  # two thirds to obras
            plan(IN_A, 2021, 900.0, ["15"], status="IMPEDIDO"),
            plan(IN_A, 2021, 900.0, ["15"], recipient="state"),
            plan(IN_A, 2021, 900.0, []),
            plan(IN_A, 2019, 50.0, ["20"]),  # a 2019 plan: the lag of 2020
            plan(IN_A, 2024, 40.0, ["13", "27"]),  # the lead of 2023
            plan(IN_A, 2025, 999.0, ["15"]),  # not used
        ]
    )
    panel = panel_frame([panel_row(IN_A, y, pop=100.0 + y - 2019) for y in range(2019, 2025)])
    t = gate.treatment(plans, panel.select(gate.RECENT_COLUMNS))

    def cell(cls, year, col):
        return t.filter((pl.col("cls") == cls) & (pl.col("year") == year))[col].item()

    assert cell("obras", 2021, "x") == pytest.approx(200.0 / 102.0)
    assert cell("eventos", 2021, "x") == 0.0
    assert cell("maquinas", 2021, "x") == 0.0
    assert cell("obras", 2022, "x_lag") == pytest.approx(200.0 / 102.0)
    assert cell("maquinas", 2019, "x") == pytest.approx(50.0 / 100.0)
    assert cell("maquinas", 2020, "x_lag") == pytest.approx(0.5)  # reads 2019
    assert cell("obras", 2020, "x_lag") == 0.0  # no 2019 plan
    assert cell("eventos", 2024, "x") == pytest.approx(40.0 / 105.0)
    assert cell("eventos", 2023, "x_lead") == pytest.approx(40.0 / 105.0)  # reads 2024
    assert cell("obras", 2021, "x_lead") == 0.0
    assert cell("obras", 2024, "x_lead") is None  # no 2025 row
    assert t.filter(pl.col("cls") == "obras")["x"].sum() == pytest.approx(200.0 / 102.0)


def test_a_missing_population_makes_x_and_its_neighbours_null():
    plans = plans_frame([plan(IN_A, 2021, 10.0, ["15"])])
    rows = [panel_row(IN_A, y) for y in range(2019, 2025)]
    rows[2]["population"] = None  # 2021
    t = gate.treatment(plans, panel_frame(rows).select(gate.RECENT_COLUMNS))
    obras = t.filter(pl.col("cls") == "obras")
    assert obras.filter(pl.col("year") == 2021)["x"].item() is None
    assert obras.filter(pl.col("year") == 2022)["x_lag"].item() is None
    assert obras.filter(pl.col("year") == 2020)["x_lead"].item() is None


def test_fit_rows_and_coverage_by_hand(tmp_path):
    a, b, c = IN_A, IN_B, "1500131"
    panel = []
    for y in range(2013, 2025):
        panel.append(panel_row(a, y))
        panel.append(panel_row(b, y, reported=(y != 2022)))
        panel.append(panel_row(c, y, reported=False))  # never reports
    panel = [r for r in panel if not (r["cd_ibge"] == a and r["year"] == 2023)]  # a: no row 2023
    for r in panel:
        if r["cd_ibge"] == b and r["year"] == 2024:
            r["population"] = None
    plans = plans_frame(
        [
            plan(a, 2021, 10.0, ["15"]),
            plan(b, 2024, 10.0, ["15"]),  # b has no population in 2024: not in F
            plan(c, 2021, 10.0, ["15"]),  # c never reports: not in F
            plan(a, 2022, 10.0, ["10"]),  # a function outside the classes
        ]
    )
    half = frozenset({a, b, c})
    recent = gate.restrict(
        panel_frame(panel).filter(pl.col("year") >= 2019).select(gate.RECENT_COLUMNS), half
    )
    table = gate.treatment(gate.restrict(plans, half), recent)
    f = gate.fit_rows(table)
    # a: 4 years x 3 classes; b: 3 years (2022 not reported, 2024 no population) x 3 classes.
    assert f.height == 4 * 3 + 3 * 3
    assert set(f["cd_ibge"]) == {a, b}
    cov = gate.coverage_block(gate.restrict(plans, half), recent, table, f)
    assert cov["visible_towns"] == 1  # only a's plan of 2021
    assert cov["panel_towns"] == 3
    assert cov["reported_towns"] == 2
    assert cov["reported_share"] == pytest.approx(2 / 3)
    assert cov["rows_f"] == f.height
    assert cov["towns_f"] == 2
    assert cov["rows_dropped_population"] == 3  # b 2024, three classes
    assert cov["visible_towns_by_year"] == {"2020": 0, "2021": 1, "2022": 0, "2023": 0, "2024": 0}
    assert cov["reported_by_year"]["2022"] == 1
    assert cov["plans"] == {"CIENTE": 4}
    assert cov["share_treated"]["obras"] == pytest.approx(1 / 7)
    assert cov["mean_x"]["obras"] == pytest.approx((10.0 / 100.0) / 7)


def test_stand_in_by_hand():
    a = IN_A
    rows = []
    for y in range(2013, 2025):
        fn = {"fn_15": 10.0 * (y - 2012), "fn_26": 1.0, "fn_13": 2.0}
        rows.append(panel_row(a, y, pop=50.0 + y - 2013, reported=(y != 2018), fn=fn))
    plans = plans_frame([plan(a, 2022, 10.0, ["15"])])
    _, _, g, _ = with_stand_in(plans, panel_frame(rows), [a])
    obras22 = g.filter((pl.col("cls") == "obras") & (pl.col("year") == 2022))
    spending_2017 = 10.0 * 5 + 1.0
    pop_2022 = 50.0 + 9
    assert obras22["ystar"].item() == pytest.approx(spending_2017 * 1.33 / pop_2022)
    assert obras22["ystar_alt"].item() == pytest.approx(spending_2017 * 1.33 / (50.0 + 4))
    # 2023 would read 2018, which the town did not report: that year is not in G
    assert g.filter(pl.col("year") == 2023).height == 0
    assert set(g["year"]) == {2020, 2021, 2022, 2024}


def test_a_null_function_column_makes_the_class_spending_null():
    rows = [panel_row(IN_A, y) for y in range(2013, 2025)]
    for r in rows:
        if r["year"] == 2017:
            r["fn_26"] = None
    _, _, g, _ = with_stand_in(plans_frame([]), panel_frame(rows), [IN_A])
    got = g.filter(pl.col("year") == 2022)["cls"].to_list()
    assert sorted(got) == ["eventos", "maquinas"]  # obras needs fn_26 of 2017


def _independent_se(g):
    """SE of beta_0 + beta_1 from pyfixest's own fit of a reparametrised model: no code of ours."""
    import pyfixest as pf

    rows = g.filter(pl.col("x_lag").is_not_null()).with_columns(
        (pl.col("x_lag") - pl.col("x")).alias("w")
    )
    model = pf.feols("ystar ~ x + w | tc + cy", data=rows, vcov={"CRV1": "cd_ibge"})
    return float(model.se()["x"])


@pytest.mark.parametrize("seed", SEEDS)
def test_power_se_equals_the_se_of_the_sum_from_pyfixest(seed):
    plans, panel, towns = synth(seed)
    _, _, g, _ = with_stand_in(plans, panel, towns)
    block = gate.power_block(g)
    assert "error" not in block
    assert block["se"] == pytest.approx(_independent_se(g), rel=1e-6)
    assert block["mde"] == pytest.approx(z_multiplier() * block["se"])
    assert block["margin"] == pytest.approx(block["mde"] / 0.25)
    assert block["n"] == g.height
    assert block["rows_null_lag"] == 0
    assert 0 < block["n_fit"] <= block["n"]
    assert not any(k in block for k in ("b", "coef", "beta"))


@pytest.mark.parametrize("seed", SEEDS)
def test_changing_2020_2024_spending_changes_no_result(tmp_path, seed):
    plans, panel, _ = synth(seed)
    base = run(plans, panel, tmp_path / "a")
    rng = np.random.default_rng(seed + 100)
    columns = ["total_spending", *gate.FUNCTION_COLUMNS]
    late = pl.col("year") >= 2020
    changed = panel.with_columns(
        [
            pl.when(late)
            .then(
                pl.Series(rng.uniform(0, 1e6, panel.height)).map_elements(
                    lambda v: None if v < 2e5 else v, return_dtype=pl.Float64
                )
            )
            .otherwise(pl.col(c))
            .alias(c)
            for c in columns
        ]
    )
    assert not changed.equals(panel)
    other = run(plans, changed, tmp_path / "b")
    assert json.dumps(other[1], sort_keys=True) == json.dumps(base[1], sort_keys=True)
    assert other[0] == base[0]


def test_recent_years_read_only_four_columns(tmp_path):
    plans, panel, towns = synth(1, n_towns=3)
    local = tmp_path / "town_year.parquet"
    panel.write_parquet(local)
    recent = gate.read_panel(local, gate.RECENT_YEARS, gate.RECENT_COLUMNS, frozenset(towns))
    assert recent.columns == ["cd_ibge", "year", "reported", "population"]
    assert recent["year"].min() == 2019
    assert recent["year"].max() == 2024
    hist = gate.read_panel(local, gate.HIST_YEARS, gate.HIST_COLUMNS, frozenset(towns))
    assert hist["year"].max() == 2019
    assert set(towns) == set(hist["cd_ibge"])  # restricted, the town outside the half is gone
    source = (REPO / "explore" / "0041_pixworks_gate.py").read_text(encoding="utf-8")
    assert "coef()" in source and source.count(".coef(") == 1  # the benchmark only


@pytest.mark.parametrize("seed", SEEDS)
def test_no_accepted_plan_gives_mde_99_and_finite_true(tmp_path, seed):
    _, panel, _ = synth(seed, n_towns=10)
    plans = plans_frame(
        [plan(f"15{i:05d}", 2021, 100.0, ["15"], status="IMPEDIDO") for i in range(10)]
    )
    _, results = run(plans, panel, tmp_path)
    assert results["power"]["mde"] == 99
    assert results["power"]["error"]
    assert results["coverage"]["visible_towns"] == 0
    assert results["estimates"]["finite"] is True


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key(tmp_path, seed):
    plans, panel, _ = synth(seed)
    summary, results = run(plans, panel, tmp_path)
    assert sorted(results) == sorted(KEYS)
    assert all("." not in k for k in results)
    assert results["coverage"]["visible_towns"] > 0
    assert 0 < results["coverage"]["reported_share"] <= 1
    assert math.isfinite(results["power"]["mde"]) and results["power"]["mde"] != 99
    assert results["estimates"]["finite"] is True
    assert set(results["benchmark"]) == {"obras", "eventos", "maquinas", "n", "weighted"}
    assert "No town spending of 2020-2024 was read" in summary
    assert "not computed or used" in summary
    assert "Nothing here is a finding" in summary
    json.dumps(results, allow_nan=False)


def test_finite_is_false_when_no_town_has_a_2020_2024_row(tmp_path):
    _, panel, _ = synth(1, n_towns=10)
    early = panel.filter(pl.col("year") <= 2019)
    plans = plans_frame([plan("1500000", 2021, 100.0, ["15"])])
    _, results = run(plans, early, tmp_path)
    assert sorted(results) == sorted(KEYS)
    assert results["coverage"]["reported_share"] is None
    assert results["coverage"]["visible_towns"] == 0
    assert results["power"]["mde"] == 99
    assert results["estimates"]["finite"] is False


def test_paths_skip_sealed_files(tmp_path, monkeypatch):
    manifest = {
        "files": [
            {"path": "sealed/outcomes/x/h/plans.parquet"},
            {"path": "data/derived/x/h/plans.parquet"},
        ],
        "sealed_files": [{"path": "data/derived/x/h/plans.parquet"}],
    }
    (tmp_path / "x.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(gate, "MANIFESTS", tmp_path)
    with pytest.raises(SystemExit):
        gate._paths("x", r"plans\.parquet$")
    manifest["sealed_files"] = []
    (tmp_path / "x.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert gate._paths("x", r"plans\.parquet$") == "data/derived/x/h/plans.parquet"
