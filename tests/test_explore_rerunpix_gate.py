import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "rerunpix_gate", REPO / "explore" / "0043_rerunpix_gate.py"
)
eg = importlib.util.module_from_spec(SPEC)
sys.modules["rerunpix_gate"] = eg
SPEC.loader.exec_module(eg)

H = 0.075
POP = 50_000
JUMP = 0.5  # in y_lag, where the party won
RACES = 110
SEEDS = [1, 2, 3, 4, 5]
MONTHS = [y * 100 + m for y in (2023, 2024) for m in range(1, 13) if y * 100 + m <= 202410]


def monthly_rows(deputy, town, pix=None, total=None, year=2023, n_pay=1):
    """One key, all 22 months; `pix` / `total` map a month to reais (others are 0)."""
    pix, total = pix or {}, total or {}
    return [
        {
            "cycle": "B",
            "deputy": deputy,
            "cd_ibge": town,
            "ym": ym,
            "budget_year": year,
            "amend_total": float(total.get(ym, pix.get(ym, 0.0))),
            "amend_pix": float(pix.get(ym, 0.0)),
            "n_pay": n_pay if ym in pix or ym in total else 0,
        }
        for ym in MONTHS
    ]


def make_data(seed: int, jump: float = JUMP, races: int = RACES, nan_post: bool = False):
    rng = np.random.default_rng(seed)
    panel, monthly = [], []
    for i in range(races):
        code = f"15{i:05d}"
        m = float(rng.uniform(0.001, 0.07))
        sign = 1 if rng.uniform() > 0.5 else -1
        for k in range(2):
            margin = sign * m * (1 if k == 0 else -1)
            win = margin > 0
            deputy = f"B-{k}-{int(rng.integers(0, 8))}"
            lag = np.exp(1.0 + rng.normal(0, 0.05) + (jump if win else 0.0)) - 1.0
            post = 0.0 if nan_post else float(rng.uniform(0, 1e5)) * float(rng.uniform() < 0.3)
            panel.append(
                {
                    "cycle": "B",
                    "cd_ibge": code,
                    "deputy": deputy,
                    "margin": margin,
                    "win": win,
                    "population_m": POP,
                    "amend_pre_total": float(POP * lag),
                    "amend_post_pix": 5.0 if nan_post else post,
                    "fin_female": float(rng.integers(0, 2)),
                    "fin_age": float(rng.uniform(30, 70)),
                    "fin_higher_ed": float(rng.integers(0, 2)),
                    "party_held_mayor": bool(rng.integers(0, 2)),
                    "share_t0": float(rng.uniform(0, 1)),
                }
            )
            pix = float(rng.uniform(1e3, 1e5)) if rng.uniform() < 0.35 else 0.0
            monthly += monthly_rows(
                deputy, code, pix={202305: pix} if pix else None, total={202306: 10.0}
            )
    return pl.DataFrame(panel), pl.DataFrame(monthly)


# --- Done when 1: reading, restrict, joining


def test_restrict_drops_towns_outside_the_half():
    panel, _ = make_data(1, races=3)
    half = frozenset({"1500000", "1500001"})

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        assert name == "panel_B"
        assert set(columns) == set(eg.PANEL_COLUMNS)
        return panel.select(columns)

    p = eg.read_panel(read, half)
    assert set(p["cd_ibge"]) == half
    assert p.height == 4
    assert p["deputy"].dtype == pl.Utf8


def test_join_and_grid_raise():
    panel, monthly = make_data(1, races=3)
    assert eg.join_tables(panel, monthly).height == panel.height
    eg.check_grid(monthly)
    with pytest.raises(eg.GateError):
        eg.join_tables(pl.concat([panel, panel.head(1)]), monthly)
    key = monthly.row(0, named=True)
    drop = (pl.col("deputy") == key["deputy"]) & (pl.col("cd_ibge") == key["cd_ibge"])
    other = panel.filter(
        (pl.col("deputy") == key["deputy"]) & (pl.col("cd_ibge") == key["cd_ibge"])
    )
    with pytest.raises(eg.GateError):  # a panel row has no monthly row
        eg.join_tables(panel, monthly.filter(~drop))
    with pytest.raises(eg.GateError):  # a monthly key has no panel row
        eg.join_tables(panel.join(other, on=eg.KEYS, how="anti"), monthly)
    with pytest.raises(eg.GateError):  # a key misses a month
        eg.check_grid(monthly.filter(pl.col("ym") != 202308))
    with pytest.raises(eg.GateError):
        eg.check_grid(monthly.head(monthly.height - 1))


# --- Done when 2: months


def test_reader_returns_only_the_read_months(tmp_path):
    rows = []
    for ym in [
        y * 100 + m for y in range(2019, 2025) for m in range(1, 13) if y * 100 + m <= 202410
    ]:
        rows.append(
            {
                "cycle": "B",
                "deputy": "d1",
                "cd_ibge": "1500000" if ym % 2 else "9999999",
                "ym": ym,
                "budget_year": 2023,
                "amend_total": 1.0,
                "amend_pix": 1.0,
                "n_pay": 1,
                "extra": 7,
            }
        )
    path = tmp_path / "monthly_B.parquet"
    pl.DataFrame(rows).write_parquet(path)
    out = eg.read_monthly(path, frozenset({"1500000"}))
    assert out["ym"].min() >= 202301 and out["ym"].max() <= 202410
    assert set(out["cd_ibge"]) == {"1500000"}
    assert "extra" not in out.columns
    everything = eg.read_monthly(path, frozenset({"1500000", "9999999"}))
    assert sorted(everything["ym"].to_list()) == MONTHS


def test_a_month_outside_the_range_raises():
    eg.check_months(pl.DataFrame({"ym": [202301, 202410]}))
    for bad in (202212, 202411):
        with pytest.raises(eg.GateError):
            eg.check_months(pl.DataFrame({"ym": [202301, bad]}))


# --- Done when 3: sums, outcomes, coverage by hand


def hand_tables():
    base = monthly_rows("d1", "1", pix={202302: 20.0, 202401: 30.0, 202410: 500.0})
    # the same key paid in a second budget year (2022) in the same month
    second_year = [
        r | {"budget_year": 2022, "amend_pix": 7.0, "amend_total": 9.0, "n_pay": 2}
        for r in base
        if r["ym"] == 202302
    ]
    monthly = pl.DataFrame(
        base
        + second_year
        # d1 key 2: budget year 2024 paid on this key only
        + monthly_rows("d1", "2", pix={202405: 40.0}, year=2024)
        # d2: no population
        + monthly_rows("d2", "1", pix={202303: 60.0})
        # d3: no late money, only an unknown-year payment in the late window
        + [
            r | {"budget_year": None, "amend_pix": 3.0, "amend_total": 3.0, "n_pay": 1}
            if r["ym"] == 202309
            else r
            for r in monthly_rows("d3", "3")
        ]
        # d4: outside h
        + monthly_rows("d4", "4", pix={202303: 1e6})
    )
    margins = [0.01, 0.02, -0.01, 0.03, 0.2]
    panel = pl.DataFrame(
        {
            "cycle": ["B"] * 5,
            "deputy": ["d1", "d1", "d2", "d3", "d4"],
            "cd_ibge": ["1", "2", "1", "3", "4"],
            "margin": margins,
            "win": [m > 0 for m in margins],
            "population_m": [100.0, 100.0, None, 100.0, 100.0],
            "amend_pre_total": [150.0, 0.0, 5.0, 0.0, 1.0],
            "amend_post_pix": [30.0, 0.0, 0.0, 10.0, 0.0],
        }
    )
    return panel, monthly


def test_sums_outcomes_and_coverage_by_hand():
    panel, monthly = hand_tables()
    joined = eg.join_tables(panel, monthly)
    row = {(r["deputy"], r["cd_ibge"]): r for r in joined.iter_rows(named=True)}
    d1 = row[("d1", "1")]
    # 202302: 2022 row 7 + 2023 row 20; 202401: 30 (2023); 202410 is out of the late window
    assert d1["pix_late"] == 57.0 and d1["pix_2023"] == 27.0 and d1["pix_2024"] == 30.0
    assert d1["pix_new"] == 50.0  # the 2022 row (7) is old money
    assert d1["pix_unknown_year"] == 0.0
    assert d1["all_late"] == 59.0
    assert row[("d3", "3")]["pix_late"] == 3.0 and row[("d3", "3")]["pix_new"] == 0.0
    assert row[("d3", "3")]["pix_unknown_year"] == 3.0
    assert row[("d3", "3")]["all_late"] == 3.0
    # no late money at all
    quiet = joined.filter(pl.col("deputy") == "d4").row(0, named=True)
    assert quiet["pix_late"] == 1e6  # d4 is paid; the "no money" key is checked below
    zero = eg.key_sums(pl.DataFrame(monthly_rows("z", "9")))
    assert all(zero[c][0] == 0.0 for c in eg.SUM_COLUMNS)
    # in office: a budget-year 2024 payment on only one of d1's keys marks both of her rows
    assert row[("d1", "1")]["in_office"] and row[("d1", "2")]["in_office"]
    assert not row[("d2", "1")]["in_office"] and not row[("d3", "3")]["in_office"]

    table, no_pop = eg.add_outcomes(joined, H)
    assert no_pop == 1  # d2
    assert table.height == 4
    first = table.filter((pl.col("deputy") == "d1") & (pl.col("cd_ibge") == "1")).row(0, named=True)
    assert first["y_lag"] == pytest.approx(math.log(1 + 150 / 100))
    assert first["y_post_pix"] == pytest.approx(math.log(1 + 30 / 100))

    cov = eg.coverage(table, monthly, no_pop, H)
    assert cov["rows_late_pix"] == 3  # d1 key 1, d1 key 2, d3 (unknown-year Pix is Pix)
    assert cov["floor"] == 150 and cov["no_population"] == 1
    assert cov["last_month"] == 202410


def test_counts_by_hand():
    panel, monthly = hand_tables()
    table, _ = eg.add_outcomes(eg.join_tables(panel, monthly), H)
    n = eg.counts(table, H)
    assert n["h"]["rows"] == 3 and n["h"]["towns"] == 3 and n["h"]["deputies"] == 2
    assert n["h"]["rows_win"] == 3 and n["h"]["rows_lose"] == 0
    assert n["h"]["rows_pix_late"] == 3  # d3's unknown-year Pix counts as Pix
    assert n["h"]["rows_pix_unknown_year"] == 1 and n["h"]["rows_pix_new"] == 2
    assert n["h"]["rows_amend_post_pix"] == 2 and n["h"]["rows_amend_pre_total"] == 1
    assert n["h"]["rows_pix_late_and_amend_post_pix"] == 2
    assert n["in_office"] == {"rows": 2, "deputies": 1, "races": 2, "rows_pix_late": 2}
    assert n["not_in_office"]["rows"] == 1
    assert set(n["bandwidths"]) == {"5", "10"}
    assert n["bandwidths"]["5"]["rows"] == 3


# --- Done when 4: power


@pytest.mark.parametrize("seed", SEEDS)
def test_power_is_the_se_of_the_fits(seed):
    panel, monthly = make_data(seed)
    results = eg.build_results(panel, monthly, H)
    table, _ = eg.add_outcomes(eg.join_tables(panel, monthly), H)
    prepared = eg.prepare(table)
    draws = eg.sign_draws(eg.n_races(prepared))
    lag = eg.full_fit(prepared, draws, H, "y_lag")
    post = eg.full_fit(prepared, draws, H, "y_post_pix")
    pw = results["power"]
    assert pw["se"] == pytest.approx(lag["se"])
    assert pw["mde"] == pytest.approx(2.8016 * pw["se"], abs=1e-3)
    assert pw["se_post_pix"] == pytest.approx(post["se"])
    assert pw["mde_post_pix"] == pytest.approx(2.8016 * post["se"], abs=1e-3)
    assert pw["limit"] == 0.178 and pw["smallest_effect"] == 0.223
    assert pw["margin"] == pytest.approx(pw["mde"] / 0.223)
    assert pw["powered"] == int(pw["mde"] <= 0.178 and pw["mde_post_pix"] <= 0.178)
    assert results["lagged"]["pre"]["b"] == pytest.approx(JUMP, abs=0.1)


def test_powered_is_zero_when_either_mde_is_high(monkeypatch):
    panel, monthly = make_data(1, races=40)
    table, _ = eg.add_outcomes(eg.join_tables(panel, monthly), H)
    prepared = eg.prepare(table)
    draws = eg.sign_draws(eg.n_races(prepared))
    for lag_se, post_se, expected in ((0.01, 0.01, 1), (0.1, 0.01, 0), (0.01, 0.1, 0)):

        def fake(_p, _d, _h, column, lag_se=lag_se, post_se=post_se):
            return {
                "se": lag_se if column == "y_lag" else post_se,
                "b": 0.0,
                "ri_p": 0.5,
                "mean": 0.0,
                "n_units": 1,
                "n_races": 1,
            }

        monkeypatch.setattr(eg, "full_fit", fake)
        _, pw = eg.lagged_and_power(prepared, draws, H)
        assert pw["powered"] == expected


# --- Done when 5: pre_fail


@pytest.mark.parametrize(
    ("b", "ri_p", "expected"),
    [(0.2, 0.01, 1), (-0.2, 0.2, 0), (0.05, 0.01, 0), (0.05, 0.5, 0)],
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
    "lagged",
    "power",
    "estimates",
}


def all_keys(node, path=()):
    found = []
    if isinstance(node, dict):
        for k, v in node.items():
            found.append((path, str(k)))
            found += all_keys(v, (*path, str(k)))
    return found


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key(seed):
    panel, monthly = make_data(seed)
    r = eg.build_results(panel, monthly, H)
    assert set(r) == TOP_KEYS
    assert r["window"]["h_pct"] == pytest.approx(7.5)
    assert r["months"] == {"read": [202301, 202410], "late": [202301, 202409]}
    assert set(r["coverage"]) == {"rows_late_pix", "floor", "no_population", "last_month"}
    assert r["coverage"]["rows_late_pix"] > 0 and r["coverage"]["floor"] == 150
    assert r["coverage"]["last_month"] == 202410 or r["coverage"]["last_month"] == 202306
    assert 0 < r["validity"]["omnibus_p"] <= 1
    assert r["lagged"]["pre_fail"] in (0, 1) and r["lagged"]["size_limit"] == 0.1115
    assert set(r["lagged"]["pre"]) == set(eg.FIT_KEYS)
    assert set(r["lagged"]["bandwidths"]) == {"5", "10"}
    assert {"se", "mde", "se_post_pix", "mde_post_pix", "powered", "margin_post_pix"} <= set(
        r["power"]
    )
    assert r["estimates"] == {"finite": True}
    assert set(r["counts"]) == {"h", "in_office", "not_in_office", "bandwidths"}
    banned = {"b", "ri_p", "ci_low", "ci_high"}
    keys = all_keys(r)
    assert not [k for _, k in keys if "." in k]
    for path, k in keys:
        if k in banned:
            assert path and path[0] in {"validity", "decision_0008", "lagged"}, (path, k)
    text = eg.summarize(r, "123")
    assert text.splitlines()[0] == "# 0043_rerunpix_gate, run 123"
    assert "post hoc" in text and "information only, decision 0017" in text
    assert "mostly zeros" in text and "fits no late-window outcome" in text
    assert "both sides together" in text


def test_estimates_finite_is_false_when_the_post_pix_se_is_not_finite(monkeypatch):
    panel, monthly = make_data(1, races=40)
    real = eg.full_fit

    def fit(prepared, draws, h, column):
        out = real(prepared, draws, h, column)
        return {**out, "se": float("nan")} if column == "y_post_pix" else out

    monkeypatch.setattr(eg, "full_fit", fit)
    r = eg.build_results(panel, monthly, H)
    assert r["power"]["se_post_pix"] is None
    assert r["power"]["mde_post_pix"] is None
    assert r["power"]["powered"] == 0
    assert r["estimates"]["finite"] is False
    eg.summarize(r)


def test_a_month_outside_the_range_stops_the_build():
    panel, monthly = make_data(1, races=3)
    early = monthly.head(1).with_columns(pl.lit(202212, dtype=pl.Int64).alias("ym"))
    with pytest.raises(eg.GateError):
        eg.build_results(panel, pl.concat([monthly, early]), H)
