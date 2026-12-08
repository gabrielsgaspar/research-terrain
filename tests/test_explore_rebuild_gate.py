"""Tests for explore/0046_rebuild_gate.py, on frames built here (idea 0046, campaign step s1)."""

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.power import mde_from_se

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "rebuild_gate", REPO / "explore" / "0046_rebuild_gate.py"
)
gate = importlib.util.module_from_spec(SPEC)
sys.modules["rebuild_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
OUT = "9999999"  # in no list


# --- Inputs


def rain_rows(town, values):
    """`values` maps (year, month) to mm for one town, 1981-2024."""
    return [
        {"cd_ibge": town, "year": y, "month": m, "precip_mm": values[(y, m)]}
        for y in range(1981, 2025)
        for m in range(1, 13)
    ]


def rain_frame(rows):
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "year": pl.Int32,
            "month": pl.Int32,
            "precip_mm": pl.Float64,
        },
    )


def shock_frame(towns, rng, p=0.3):
    rows = [
        {"cd_ibge": t, "year": y, "ext": int(rng.random() < p), "spi12_min": 0.0}
        for t in towns
        for y in range(2012, 2025)
    ]
    return pl.DataFrame(
        rows, schema={"cd_ibge": pl.Utf8, "year": pl.Int64, "ext": pl.Int8, "spi12_min": pl.Float64}
    )


def fixed_shock(entries):
    """`entries`: {town: {year: ext or None}}, for every year 2012-2024 (default 0)."""
    rows = [
        {"cd_ibge": t, "year": y, "ext": e.get(y, 0), "spi12_min": None}
        for t, e in entries.items()
        for y in range(2012, 2025)
    ]
    return pl.DataFrame(
        rows, schema={"cd_ibge": pl.Utf8, "year": pl.Int64, "ext": pl.Int8, "spi12_min": pl.Float64}
    )


def make_test_rows(rows):
    """Rows of the test reader's shape: (town, year, uf, reported, population, fn_missing)."""
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "year": pl.Int64,
            "reported": pl.Boolean,
            "population": pl.Float64,
            "fn_missing": pl.Boolean,
        },
        orient="row",
    )


def panel_rows(town, uf, years, rng=None, pop=1000.0, fn=None):
    out = []
    for y in years:
        row = {
            "cd_ibge": town,
            "uf": uf,
            "year": y,
            "reported": True,
            "population": pop,
            "total_spending": 5.0,
        }
        for c in gate.FUNCTIONS:
            row[c] = 1.0
        row.update((fn or {}).get(y, {}))
        out.append(row)
    return out


PANEL_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "year": pl.Int64,
    "reported": pl.Boolean,
    "population": pl.Float64,
    "total_spending": pl.Float64,
    **{c: pl.Float64 for c in gate.FUNCTIONS},
}


def placebo_inputs(seed, n_towns=150, effect=0.2):
    """Shocks, placebo rows (2013-2018) and test rows (2019-2024) with a known lead3 effect."""
    rng = np.random.default_rng(seed)
    towns = [f"{1000000 + i}" for i in range(n_towns)]
    ufs = [f"U{i % 6}" for i in range(n_towns)]
    shock = shock_frame(towns, rng)
    ext = {(r["cd_ibge"], r["year"]): r["ext"] for r in shock.iter_rows(named=True)}
    base = {t: 1.0 + rng.random() for t in towns}
    placebo, test = [], []
    for t, uf in zip(towns, ufs, strict=True):
        for y in range(2013, 2019):
            yv = base[t] + effect * ext[(t, y + 3)] + 0.05 * rng.standard_normal()
            row = {
                "cd_ibge": t,
                "uf": uf,
                "year": y,
                "reported": True,
                "population": 1000.0,
                "fn_missing": False,
            }
            row.update({c: 0.0 for c in gate.FUNCTIONS})
            row["fn_06"] = 1000.0 * math.expm1(yv)
            placebo.append(row)
        for y in range(2019, 2025):
            test.append(
                {
                    "cd_ibge": t,
                    "uf": uf,
                    "year": y,
                    "reported": True,
                    "population": 1000.0,
                    "fn_missing": False,
                }
            )
    schema = {
        "cd_ibge": pl.Utf8,
        "uf": pl.Utf8,
        "year": pl.Int64,
        "reported": pl.Boolean,
        "population": pl.Float64,
        "fn_missing": pl.Boolean,
    }
    pschema = {**schema, **{c: pl.Float64 for c in gate.FUNCTIONS}}
    return shock, pl.DataFrame(placebo, schema=pschema), pl.DataFrame(test, schema=schema)


# --- Item 1: the shock


@pytest.mark.parametrize("seed", SEEDS)
def test_shock_p99_threshold_and_nulls(seed):
    rng = np.random.default_rng(seed)
    inside, with_null = "1500107", "3550308"
    half = frozenset({inside, with_null})

    def series(null_month=None):
        vals = {}
        for y in range(1981, 2025):
            for m in range(1, 13):
                vals[(y, m)] = float(rng.uniform(0, 100)) if y <= 2010 else 1.0
        normal = np.array([vals[(y, m)] for y in range(1981, 2011) for m in range(1, 13)])
        p99 = float(np.percentile(normal, 99, method="linear"))
        for key in vals:
            if key[0] > 2010:
                vals[key] = 0.5 * p99
        if null_month:
            vals[null_month] = None
        return vals, p99

    v1, p99 = series()
    v1[(2015, 3)] = p99  # equal: no shock
    v1[(2016, 5)] = p99 + 1.0  # above: shock
    v1[(2017, 1)] = p99 + 1e-6  # just above: shock (the percentile is the linear one)
    v1[(2018, 1)] = p99 - 1e-6  # just below: no shock
    v2, _ = series(null_month=(1990, 4))
    v3, _ = series()
    rain = rain_frame(rain_rows(inside, v1) + rain_rows(with_null, v2) + rain_rows(OUT, v3))

    out = gate.shocks(rain, half)
    assert set(out["cd_ibge"]) == half  # the outside town is dropped by restrict
    assert out["year"].min() == 2012 and out["year"].max() == 2024
    assert out.schema["ext"] == pl.Int8
    ok = out.filter(pl.col("cd_ibge") == inside)
    ext = dict(zip(ok["year"], ok["ext"], strict=True))
    assert ext[2015] == 0 and ext[2016] == 1 and ext[2017] == 1 and ext[2018] == 0
    assert ext[2012] == 0
    bad = out.filter(pl.col("cd_ibge") == with_null)
    assert bad["ext"].null_count() == bad.height
    assert bad["spi12_min"].null_count() == bad.height
    assert ok["spi12_min"].is_nan().sum() == 0


def test_shock_town_missing_months_is_null():
    town = "1500107"
    vals = {(y, m): 10.0 for y in range(1981, 2025) for m in range(1, 13)}
    rows = [r for r in rain_rows(town, vals) if not (r["year"] == 2000 and r["month"] == 1)]
    out = gate.shocks(rain_frame(rows), frozenset({town}))
    assert out["ext"].null_count() == out.height


# --- Item 2: the readers


def write_panel(path, rows):
    pl.DataFrame(rows, schema=PANEL_SCHEMA).write_parquet(path)


def test_test_reader_has_no_amounts_and_the_right_flag(tmp_path):
    half = frozenset({"1500107", "3550308"})
    rows = panel_rows("1500107", "PA", range(2013, 2025))
    rows += panel_rows("3550308", "SP", range(2013, 2025), fn={2020: {"fn_17": None}})
    rows += panel_rows(OUT, "XX", range(2013, 2025))
    path = tmp_path / "town_year.parquet"
    write_panel(path, rows)

    got = gate.read_test_rows(path, half)
    assert set(got.columns) == {"cd_ibge", "uf", "year", "reported", "population", "fn_missing"}
    assert not any(c.startswith("fn_") and c != "fn_missing" for c in got.columns)
    assert "total_spending" not in got.columns
    assert set(got["cd_ibge"]) == half
    assert got["year"].min() == 2019 and got["year"].max() == 2024
    flagged = got.filter(pl.col("fn_missing"))
    assert flagged.rows() == [("3550308", "SP", 2020, True, 1000.0, True)]

    placebo = gate.read_placebo_rows(path, half)
    assert placebo["year"].min() == 2013 and placebo["year"].max() == 2018
    assert all(c in placebo.columns for c in gate.FUNCTIONS)


def test_a_repeated_key_raises(tmp_path):
    half = frozenset({"1500107"})
    rows = panel_rows("1500107", "PA", range(2013, 2025))
    rows += panel_rows("1500107", "PA", [2020])
    path = tmp_path / "town_year.parquet"
    write_panel(path, rows)
    with pytest.raises(gate.GateError):
        gate.read_test_rows(path, half)
    with pytest.raises(gate.GateError):
        write_panel(
            path,
            panel_rows("1500107", "PA", range(2013, 2025)) + panel_rows("1500107", "PA", [2015]),
        )
        gate.read_placebo_rows(path, half)


# --- Item 3: the row rule and the counts


def test_row_rule_and_counts():
    shock = fixed_shock(
        {
            "A": {2020: 1},
            "B": {2020: 1},
            "C": {2020: 1},
            "D": {2020: 0},
            "F": {2020: 0},
            "E": {y: None for y in range(2012, 2025)},
        }
    )
    test = make_test_rows(
        [
            ("A", "PA", 2020, True, 100.0, False),  # fit, shocked
            ("B", "PA", 2020, False, 100.0, False),  # not declared
            ("C", "PA", 2020, True, 0.0, False),  # no population (shocked, counted)
            ("D", "PA", 2020, True, 100.0, True),  # a function null
            ("E", "PA", 2020, True, 100.0, False),  # no shock
            ("F", "PA", 2020, True, 100.0, False),  # fit
        ]
    )
    flagged = gate.flag_rows(
        gate.add_terms(test, shock, {"ext_t": 0, "ext_lag": -1}), ["ext_t", "ext_lag"]
    )
    cov = gate.coverage_block(flagged)
    assert cov["rows"] == 4  # A, C, D, F: declared, both terms known
    assert cov["shocked_rows"] == 2  # A and C
    assert cov["fit_rows"] == 2  # A and F
    assert cov["left_out"] == {
        "not_declared": 1,
        "no_population": 1,
        "function_null": 1,
        "no_shock": 1,
    }
    assert cov["by_year"]["2020"] == {"rows": 4, "shocked": 2}
    assert cov["cells"] == 1 and cov["cells_no_variation"] == 0


def test_cells_without_variation():
    shock = fixed_shock({"A": {2020: 1}, "B": {2020: 1}, "C": {2020: 0}, "D": {2020: 0}})
    test = make_test_rows(
        [
            ("A", "PA", 2020, True, 100.0, False),
            ("B", "PA", 2020, True, 100.0, False),
            ("C", "SP", 2020, True, 100.0, False),
            ("D", "SP", 2020, True, 100.0, False),
        ]
    )
    flagged = gate.flag_rows(
        gate.add_terms(test, shock, {"ext_t": 0, "ext_lag": -1}), ["ext_t", "ext_lag"]
    )
    cov = gate.coverage_block(flagged)
    assert cov["cells"] == 2 and cov["cells_no_variation"] == 2
    assert cov["rows_in_those_cells"] == 4


def test_placebo_outcome_sets_negative_sums_to_zero():
    row = {c: 0.0 for c in gate.FUNCTIONS}
    rows = pl.DataFrame(
        [
            {**row, "population": 100.0, "fn_06": 100.0, "fn_15": 100.0},
            {**row, "population": 100.0, "fn_06": -300.0, "fn_15": 100.0},
        ]
    )
    out = gate.placebo_outcome(rows)
    assert out["negative"].to_list() == [False, True]
    assert out["y"][0] == pytest.approx(math.log(3.0))
    assert out["y"][1] == 0.0


# --- Item 4: placebo and power


@pytest.mark.parametrize("seed", SEEDS)
def test_placebo_recovers_the_effect_and_power_uses_the_larger_se(seed):
    shock, placebo_rows, test = placebo_inputs(seed)
    results = gate.build_results(shock, test, placebo_rows)
    pb, pw = results["placebo"], results["power"]
    assert abs(pb["b"] - 0.2) < 4 * pb["se_town"]
    assert pb["negative_sums"] == 0
    assert pb["n_rows"] == 150 * 6
    assert pw["se"] == max(pb["se_town"], pb["se_state"])
    assert pw["se_town"] == pb["se_town"] and pw["se_state"] == pb["se_state"]
    assert pw["mde"] == pytest.approx(2.8016 * pw["se"], abs=1e-3)
    assert pw["mde"] == pytest.approx(mde_from_se(pw["se"]))
    assert pw["margin"] == pytest.approx(pw["mde"] / 0.0953)
    assert pw["powered"] == int(pw["mde"] <= 0.0762)
    assert results["estimates"]["finite"] is True


# --- Item 5: the validity rule


@pytest.mark.parametrize(
    ("b", "p", "expected"),
    [
        (0.06, 0.01, 1),  # big and significant
        (0.03, 0.01, 0),  # small, significant
        (0.06, 0.20, 0),  # big, not significant
        (-0.03, 0.20, 0),  # small, not significant
    ],
)
def test_validity_rule(b, p, expected):
    assert gate.validity_rule(b, p) == expected


def test_validity_rule_at_the_edges():
    assert gate.validity_rule(0.0477, 0.049) == 1
    assert gate.validity_rule(-0.0477, 0.049) == 1
    assert gate.validity_rule(0.0477, 0.05) == 0


# --- Item 6: results.json keys


KEYS = {
    "years": ["test", "placebo"],
    "shock": ["rule", "towns", "towns_no_shock", "share_by_year"],
    "coverage": [
        "rows",
        "shocked_rows",
        "fit_rows",
        "towns",
        "left_out",
        "by_year",
        "ext_lag_rows",
        "cells",
        "cells_no_variation",
        "rows_in_those_cells",
    ],
    "reporting": ["shocked", "not_shocked"],
    "placebo": [
        "b",
        "se_town",
        "p_town",
        "se_state",
        "p_state",
        "b_lead2",
        "se_lead2_town",
        "n_rows",
        "n_towns",
        "shocked_rows",
        "negative_sums",
        "validity_fail",
    ],
    "power": ["se_town", "se_state", "se", "mde", "limit", "smallest_effect", "margin", "powered"],
    "estimates": ["finite"],
}


def no_dots(value):
    if isinstance(value, dict):
        return all("." not in k and no_dots(v) for k, v in value.items())
    return True


@pytest.mark.parametrize("seed", SEEDS)
def test_results_keys_and_finite_flag(monkeypatch, seed):
    shock, placebo_rows, test = placebo_inputs(seed, n_towns=60)
    results = gate.build_results(shock, test, placebo_rows)
    for top, keys in KEYS.items():
        assert top in results
        for key in keys:
            assert key in results[top], f"{top}.{key}"
    assert no_dots(results)
    assert set(results["shock"]["share_by_year"]) == {str(y) for y in range(2012, 2025)}
    assert set(results["coverage"]["by_year"]) == {str(y) for y in range(2019, 2025)}
    assert results["coverage"]["rows"] == 60 * 6
    assert results["estimates"]["finite"] is True

    real = gate._fit_one

    def state_se_nan(rows, cluster):
        out = real(rows, cluster)
        return {**out, "se": math.nan, "p": math.nan} if cluster == "uf" else out

    monkeypatch.setattr(gate, "_fit_one", state_se_nan)
    bad = gate.build_results(shock, test, placebo_rows)
    assert bad["estimates"]["finite"] is False
    assert bad["power"]["mde"] is None
    assert bad["power"]["powered"] == 0


def test_a_fit_without_rows_or_variation_raises():
    empty = pl.DataFrame(
        schema={
            "y": pl.Float64,
            "lead3": pl.Float64,
            "lead2": pl.Float64,
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "uf_year": pl.Utf8,
        }
    )
    with pytest.raises(gate.GateError):
        gate._fit_one(empty, "cd_ibge")
    flat = pl.DataFrame(
        {
            "y": [1.0, 2.0, 3.0],
            "lead3": [1.0, 1.0, 1.0],
            "lead2": [0.0, 1.0, 0.0],
            "cd_ibge": ["a", "b", "c"],
            "uf": ["x", "x", "x"],
            "uf_year": ["x1", "x1", "x1"],
        }
    )
    with pytest.raises(gate.GateError, match="no variation"):
        gate._fit_one(flat, "cd_ibge")


@pytest.mark.parametrize("seed", SEEDS)
def test_summary_has_the_header_and_statements(seed):
    shock, placebo_rows, test = placebo_inputs(seed, n_towns=60)
    results = gate.build_results(shock, test, placebo_rows)
    text = gate.summary_md(results, "123")
    assert text.startswith("# 0046_rebuild_gate, run 123")
    assert "reads no 2019-2024 amount" in text
    assert "future rain" in text
    assert "not a finding" in text or "Nothing on the exploration half is a finding" in text
