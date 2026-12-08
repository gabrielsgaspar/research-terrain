import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "brokertime_gate", REPO / "explore" / "0044_brokertime_gate.py"
)
eg = importlib.util.module_from_spec(SPEC)
sys.modules["brokertime_gate"] = eg
SPEC.loader.exec_module(eg)

H = 0.075
POP = 50_000
JUMP = 0.5  # in d_placebo, where the party won
RACES = 110  # per cycle
SEEDS = [1, 2, 3, 4, 5]


def make_data(seed: int, jump: float = JUMP, zero_pix: bool = False, races: int = RACES):
    """Panel and monthly frames for cycles B and C: `races` races per cycle, two deputies each.

    In cycle B, ln(1 + all money per inhabitant) in Jan-Sep 2020 minus 2019 is noise plus `jump`
    where the party won. Pix is on about a third of the rows. Covariates are random.
    """
    rng = np.random.default_rng(seed)
    panel, monthly = [], []
    for cycle in eg.CYCLES:
        t1 = eg.T1[cycle]
        for i in range(races):
            code = f"15{i:05d}"
            m = float(rng.uniform(0.001, 0.07))
            sign = 1 if rng.uniform() > 0.5 else -1
            for k in range(2):
                margin = sign * m * (1 if k == 0 else -1)
                win = margin > 0
                deputy = f"{cycle}-{k}-{int(rng.integers(0, 8))}"
                panel.append(
                    {
                        "cycle": cycle,
                        "cd_ibge": code,
                        "deputy": deputy,
                        "margin": margin,
                        "win": win,
                        "population_m": POP,
                        "fin_female": float(rng.integers(0, 2)),
                        "fin_age": float(rng.uniform(30, 70)),
                        "fin_higher_ed": float(rng.integers(0, 2)),
                        "party_held_mayor": bool(rng.integers(0, 2)),
                        "share_t0": float(rng.uniform(0, 1)),
                    }
                )
                pix = 0.0 if zero_pix or rng.uniform() > 0.35 else float(rng.uniform(1e3, 1e5))
                base = {"cycle": cycle, "deputy": deputy, "cd_ibge": code}
                if cycle == "B":
                    a19 = float(POP * (math.e - 1.0))
                    a20 = float(
                        POP * (np.exp(1.0 + rng.normal(0, 0.05) + (jump if win else 0.0)) - 1.0)
                    )
                    monthly.append({**base, "ym": 201903, "amend_total": a19, "amend_pix": 0.0})
                    monthly.append({**base, "ym": 202004, "amend_total": a20, "amend_pix": 0.0})
                monthly.append({**base, "ym": t1 * 100 + 3, "amend_total": pix, "amend_pix": pix})
                monthly.append(
                    {**base, "ym": (t1 - 1) * 100 + 5, "amend_total": pix, "amend_pix": pix / 2}
                )
    return pl.DataFrame(panel), pl.DataFrame(monthly)


def results_for(seed: int, **kwargs):
    panel, monthly = make_data(seed, **kwargs)
    panel = panel.with_columns(pl.lit(None, dtype=pl.Float64).alias("amend_pre_total"))
    return eg.build_results(panel, monthly, H), panel, monthly


# --- Done when 1: reading and joining


def test_restrict_drops_towns_outside_the_half():
    panel, _ = make_data(1, races=3)
    half = frozenset({"1500000", "1500001"})

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        assert not any(c.startswith("amend_") for c in columns)
        return panel.filter(pl.col("cycle") == name[-1]).select(columns)

    p = eg.load_panels(read, half)
    assert set(p["cd_ibge"]) == half
    assert set(p["cycle"]) == {"B", "C"}
    assert p.height == 2 * 2 * 2  # two towns, two deputies, two cycles
    assert p["deputy"].dtype == pl.Utf8
    assert p["amend_pre_total"].null_count() == p.height


def test_join_raises_on_repeated_or_unmatched_rows():
    panel, monthly = make_data(1, races=3)
    sums = eg.window_sums(monthly)
    assert eg.join_tables(panel, sums).height == panel.height
    with pytest.raises(eg.GateError):
        eg.join_tables(pl.concat([panel, panel.head(1)]), sums)
    with pytest.raises(eg.GateError):
        eg.join_tables(panel, pl.concat([sums, sums.head(1)]))
    with pytest.raises(eg.GateError):
        eg.join_tables(panel, sums.tail(-1))  # a panel row has no monthly row
    with pytest.raises(eg.GateError):
        eg.join_tables(panel.tail(-1), sums)  # a monthly key has no panel row


# --- Done when 2: months


def test_reader_returns_only_the_gate_months(tmp_path):
    rows = []
    for ym in [
        y * 100 + m for y in range(2023, 2027) for m in range(1, 13) if y * 100 + m <= 202610
    ]:
        rows.append(
            {
                "cycle": "C",
                "deputy": "d1",
                "cd_ibge": "1500000" if ym % 2 else "9999999",
                "ym": ym,
                "amend_total": 1.0,
                "amend_pix": 1.0,
                "n_pay": 1,
            }
        )
    path = tmp_path / "monthly_C.parquet"
    pl.DataFrame(rows).write_parquet(path)
    out = eg.read_monthly(path, "C", frozenset({"1500000"}))
    assert out["ym"].min() >= 202501 and out["ym"].max() <= 202609
    assert set(out["cd_ibge"]) == {"1500000"}
    assert "n_pay" not in out.columns
    everything = eg.read_monthly(path, "C", frozenset({"1500000", "9999999"}))
    assert sorted(everything["ym"].unique().to_list()) == [
        y * 100 + m for y in (2025, 2026) for m in range(1, 13) if 202501 <= y * 100 + m <= 202609
    ]


def test_a_cycle_c_month_before_2025_raises():
    frame = pl.DataFrame({"cycle": ["C", "C"], "ym": [202501, 202412]})
    with pytest.raises(eg.GateError):
        eg.check_months(frame)
    eg.check_months(frame.head(1))
    eg.check_months(pl.DataFrame({"cycle": ["B"], "ym": [201901]}))  # B has no such rule


# --- Done when 3: sums, outcomes and coverage by hand


def hand_tables():
    def key(cycle, deputy, town):
        return {"cycle": cycle, "deputy": deputy, "cd_ibge": town}

    monthly = pl.DataFrame(
        [
            # B, row 1: all four windows
            {**key("B", "d1", "1"), "ym": 201905, "amend_total": 40.0, "amend_pix": 0.0},
            {**key("B", "d1", "1"), "ym": 201912, "amend_total": 10.0, "amend_pix": 0.0},
            {**key("B", "d1", "1"), "ym": 202003, "amend_total": 150.0, "amend_pix": 0.0},
            {**key("B", "d1", "1"), "ym": 202010, "amend_total": 999.0, "amend_pix": 0.0},
            {**key("B", "d1", "1"), "ym": 202107, "amend_total": 60.0, "amend_pix": 30.0},
            {**key("B", "d1", "1"), "ym": 202109, "amend_total": 40.0, "amend_pix": 20.0},
            {**key("B", "d1", "1"), "ym": 202203, "amend_total": 200.0, "amend_pix": 100.0},
            {**key("B", "d1", "1"), "ym": 202210, "amend_total": 500.0, "amend_pix": 500.0},
            # B, row 2: no population
            {**key("B", "d2", "1"), "ym": 202203, "amend_total": 600.0, "amend_pix": 600.0},
            # B, row 3: months only outside every window
            {**key("B", "d3", "2"), "ym": 202112, "amend_total": 0.0, "amend_pix": 0.0},
            # B, row 4: outside h
            {**key("B", "d4", "3"), "ym": 202203, "amend_total": 1e6, "amend_pix": 1e6},
            # C, row 5
            {**key("C", "d5", "4"), "ym": 202503, "amend_total": 80.0, "amend_pix": 80.0},
            {**key("C", "d5", "4"), "ym": 202609, "amend_total": 20.0, "amend_pix": 20.0},
            {**key("C", "d5", "4"), "ym": 202610, "amend_total": 5.0, "amend_pix": 5.0},
        ]
    )
    margins = [0.01, -0.01, 0.02, 0.2, -0.03]
    panel = pl.DataFrame(
        {
            "cycle": ["B", "B", "B", "B", "C"],
            "deputy": ["d1", "d2", "d3", "d4", "d5"],
            "cd_ibge": ["1", "1", "2", "3", "4"],
            "margin": margins,
            "win": [m > 0 for m in margins],
            "population_m": [100.0, None, 100.0, 100.0, 100.0],
        }
    )
    return panel, monthly


def test_sums_outcomes_and_coverage_by_hand():
    panel, monthly = hand_tables()
    sums = eg.window_sums(monthly)
    joined = eg.join_tables(panel, sums)
    row = {r["deputy"]: r for r in joined.iter_rows(named=True)}
    assert row["d1"]["pix_t1"] == 100.0  # Jan-Sep 2022 only (the October payment is out)
    assert row["d1"]["pix_prev"] == 50.0  # all of 2021
    assert row["d1"]["all_2020"] == 150.0  # Jan-Sep 2020 (the October payment is out)
    assert row["d1"]["all_2019"] == 50.0
    assert row["d3"]["pix_t1"] == 0.0 and row["d3"]["all_2019"] == 0.0  # no month in a window
    assert row["d5"]["pix_t1"] == 20.0 and row["d5"]["pix_prev"] == 80.0  # t1 = 2026
    assert row["d5"]["all_2020"] is None  # cycle B only

    table, no_pop = eg.add_outcomes(joined, H)
    assert no_pop == 1  # d2: no population, inside h
    assert table.height == 4
    first = table.filter(pl.col("deputy") == "d1").row(0, named=True)
    assert first["d_placebo"] == pytest.approx(math.log(1 + 150 / 100) - math.log(1 + 50 / 100))
    assert first["d_time"] == pytest.approx(math.log(1 + 100 / 100) - math.log(1 + 50 / 100))
    assert table.filter(pl.col("deputy") == "d5")["d_placebo"][0] is None

    cov = eg.coverage(joined, H)
    # inside h: d1 100 + 50, d2 600, d3 0, d5 100 = 850; with a population: 250
    assert cov["reais_share"] == pytest.approx(250 / 850)
    assert cov["rows_share"] == pytest.approx(3 / 4)
    assert cov["no_population"] == 1

    n = eg.counts(table, H)
    assert n["B"]["rows"] == 2 and n["B"]["towns"] == 2
    assert n["B"]["rows_pix_t1_above_0"] == 1
    assert n["B"]["rows_pix_prev_above_0"] == 1
    assert n["B"]["rows_pix_either_above_0"] == 1 and n["B"]["rows_pix_both_above_0"] == 1
    assert n["B"]["rows_all_above_0"] == 1
    assert "rows_all_above_0" not in n["C"]
    assert n["C"]["rows_pix_either_above_0"] == 1 and n["C"]["rows_pix_both_above_0"] == 1
    assert n["pooled"] == {"rows": 3, "races": 3}
    assert eg.last_month(monthly) == {"B": 202210, "C": 202610}


def test_coverage_is_nan_with_a_zero_denominator():
    panel, monthly = hand_tables()
    joined = eg.join_tables(
        panel, eg.window_sums(monthly.with_columns(pl.lit(0.0).alias("amend_pix")))
    )
    assert math.isnan(eg.coverage(joined, H)["reais_share"])
    assert math.isnan(eg.coverage(joined.head(0), H)["rows_share"])


# --- Done when 4: the placebo fit, SE and MDE


@pytest.mark.parametrize("seed", SEEDS)
def test_power_is_the_se_of_the_cycle_b_placebo(seed):
    results, panel, monthly = results_for(seed)
    joined = eg.join_tables(panel, eg.window_sums(monthly))
    table, _ = eg.add_outcomes(joined, H)
    prepared = eg.prepare(table)
    draws = eg.sign_draws(eg.n_races(prepared))
    b_rows = prepared.filter(pl.col("cycle") == "B")
    fit = eg.full_fit(b_rows, draws, H, "d_placebo")
    pw = results["power"]
    assert pw["se"] == pytest.approx(fit["se"])
    assert pw["mde"] == pytest.approx(2.8016 * pw["se"], abs=1e-3)
    assert pw["limit"] == 0.178 and pw["smallest_effect"] == 0.223
    assert pw["margin"] == pytest.approx(pw["mde"] / 0.223)
    assert pw["powered"] == int(pw["mde"] <= 0.178)
    # the fit uses cycle B rows only, and sees the known jump
    pre = results["placebo"]["pre"]
    assert pre["n_races"] == eg.n_races(b_rows)
    assert pre["n_units"] == eg.in_window(b_rows, H).height
    assert pre["b"] == pytest.approx(JUMP, abs=0.1)
    pooled = eg.full_fit(prepared, draws, H, "d_placebo")
    assert pooled["n_units"] == pre["n_units"]  # cycle C is null in d_placebo


# --- Done when 5: pre_fail


@pytest.mark.parametrize(
    ("b", "ri_p", "expected"),
    [
        (0.2, 0.01, 1),  # large and significant
        (-0.2, 0.2, 0),  # large, not significant
        (0.05, 0.01, 0),  # small, significant
        (0.05, 0.5, 0),  # small, not significant
    ],
)
def test_pre_fail(b, ri_p, expected):
    assert eg.pre_fail(b, ri_p) == expected
    assert eg.SIZE_LIMIT == 0.1115 and eg.PRE_P == 0.05


# --- Done when 6: results keys


TOP_KEYS = {
    "window",
    "months",
    "counts",
    "coverage",
    "validity",
    "decision_0008",
    "placebo",
    "power",
    "estimates",
}


def all_keys(node, found=None):
    found = [] if found is None else found
    if isinstance(node, dict):
        for k, v in node.items():
            found.append(str(k))
            all_keys(v, found)
    return found


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key(seed):
    r, _, _ = results_for(seed)
    assert set(r) == TOP_KEYS
    assert r["window"]["h_pct"] == pytest.approx(7.5)
    assert r["window"]["check_pcts"] == [5.0, 10.0]
    assert r["months"] == {"B": [201901, 202209], "C": [202501, 202609]}
    assert set(r["coverage"]) == {"reais_share", "rows_share", "no_population", "last_month"}
    assert 0 < r["coverage"]["reais_share"] <= 1
    assert r["coverage"]["rows_share"] == 1.0
    assert r["coverage"]["last_month"] == {"B": 202203, "C": 202603}
    assert 0 < r["validity"]["omnibus_p"] <= 1
    assert r["placebo"]["pre_fail"] in (0, 1)
    assert r["placebo"]["size_limit"] == 0.1115
    assert set(r["placebo"]["pre"]) == set(eg.FIT_KEYS)
    assert set(r["placebo"]["bandwidths"]) == {"5", "10"}
    assert set(r["power"]) == {
        "se",
        "mde",
        "limit",
        "smallest_effect",
        "margin",
        "powered",
        "se_5pct",
        "mde_5pct",
        "se_10pct",
        "mde_10pct",
    }
    assert r["power"]["mde"] > 0
    assert r["estimates"] == {"finite": True}
    assert set(r["decision_0008"]) == {k for k, w in eg.gate0038.GRID.items() if w <= 0.10}
    assert not [k for k in all_keys(r) if "d_time" in k or "." in k]
    text = eg.summarize(r)
    assert "post hoc" in text and "information only, decision 0017" in text
    assert "mostly zeros" in text
    assert "no cycle c month before 2025-01 was read" in text.lower()
    assert "fits no election-year outcome" in text


def test_estimates_finite_is_false_when_the_coverage_denominator_is_zero():
    r, _, _ = results_for(1, zero_pix=True, races=40)
    assert r["coverage"]["reais_share"] is None  # NaN, cleaned
    assert r["estimates"]["finite"] is False
    assert not [k for k in all_keys(r) if "d_time" in k]
    eg.summarize(r)


def test_a_cycle_c_month_before_2025_stops_the_build():
    panel, monthly = make_data(1, races=3)
    panel = panel.with_columns(pl.lit(None, dtype=pl.Float64).alias("amend_pre_total"))
    early = (
        monthly.filter(pl.col("cycle") == "C")
        .head(1)
        .with_columns(pl.lit(202412, dtype=pl.Int64).alias("ym"))
    )
    with pytest.raises(eg.GateError):
        eg.build_results(panel, pl.concat([monthly, early]), H)
