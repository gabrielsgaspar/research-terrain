import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "rebuild_main", REPO / "explore" / "0046_rebuild_main.py"
)
em = importlib.util.module_from_spec(SPEC)
sys.modules["rebuild_main"] = em
SPEC.loader.exec_module(em)

SEEDS = [1, 2, 3, 4, 5]
FN = em.FUNCTIONS


def shock_frame(rows):
    """rows: (cd_ibge, year, ext, spi12_min)."""
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "year": pl.Int64,
            "ext": pl.Int8,
            "spi12_min": pl.Float64,
        },
        orient="row",
    )


def panel_frame(rows):
    """rows: (cd_ibge, uf, year, population, total, [five function amounts])."""
    return pl.DataFrame(
        [
            {
                "cd_ibge": c,
                "uf": uf,
                "year": y,
                "reported": True,
                "population": pop,
                "total_spending": total,
                **dict(zip(FN, fns, strict=True)),
            }
            for c, uf, y, pop, total, fns in rows
        ],
        schema={
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "year": pl.Int64,
            "reported": pl.Boolean,
            "population": pl.Float64,
            "total_spending": pl.Float64,
            **{f: pl.Float64 for f in FN},
        },
    )


def make_data(seed: int, effect: float = 0.2, towns: int = 240, no_total: bool = False):
    rng = np.random.default_rng(seed)
    shock_rows, panel_rows = [], []
    for i in range(towns):
        code, uf = f"{i:07d}", f"U{i % 8}"
        pop = float(rng.integers(5_000, 50_000))
        base = float(rng.normal(0.0, 0.3))
        ext = {y: int(rng.uniform() < 0.3) for y in range(2012, 2025)}
        for y in range(2012, 2025):
            shock_rows.append((code, y, ext[y], float(rng.normal(-0.5, 1.5))))
        for y in range(2019, 2025):
            level = 1.0 + base + effect * ext[y] + float(rng.normal(0.0, 0.1))
            amount = pop * (math.exp(level) - 1.0)
            panel_rows.append(
                (
                    code,
                    uf,
                    y,
                    pop,
                    None if no_total else amount * 3.0,
                    [amount / 5.0 * w for w in (0.8, 0.9, 1.0, 1.1, 1.2)],
                )
            )
    return panel_frame(panel_rows), shock_frame(shock_rows)


# --- Done when 1: outcomes by hand


def test_outcomes_by_hand_on_three_rows():
    panel = panel_frame(
        [
            ("1", "AA", 2020, 100.0, 1000.0, [-50.0, 10.0, 10.0, 10.0, 10.0]),  # sum -10
            ("2", "AA", 2021, 100.0, None, [10.0, 20.0, 30.0, 40.0, 60.0]),  # total unknown
            ("3", "BB", 2024, 200.0, 400.0, [100.0, 0.0, 0.0, 0.0, 100.0]),
        ]
    )
    shock = shock_frame(
        [
            ("1", 2019, 0, -1.0),
            ("1", 2020, 1, -2.5),
            ("2", 2020, 1, -1.0),
            ("2", 2021, 0, -1.0),
            ("3", 2023, 0, 0.5),
            ("3", 2024, 1, None),
        ]
    )
    rows = em.prepare(panel, shock).sort("cd_ibge")
    assert rows.height == 3
    a, b, c = rows.to_dicts()

    assert a["negative"] and not b["negative"] and not c["negative"]
    assert rows["negative"].sum() == 1
    assert a["y"] == 0.0
    assert a["y_06"] == 0.0  # lpc(-50) = 0
    assert a["y_15"] == pytest.approx(math.log(1.1))
    assert a["share"] == pytest.approx(-0.01)
    assert a["ln_total"] == pytest.approx(math.log(11.0))
    assert a["dry_t"] == 1.0 and a["elec"] == 1.0 and a["ext_x_elec"] == 1.0

    assert b["y"] == pytest.approx(math.log(2.6))
    assert b["y_06"] == pytest.approx(math.log(1.1))
    assert b["share"] is None and b["ln_total"] is None  # total null: out of these two only
    assert b["dry_t"] == 0.0 and b["elec"] == 0.0 and b["ext_x_elec"] == 0.0

    assert c["y"] == pytest.approx(math.log(2.0))
    assert c["y_06"] == pytest.approx(math.log(1.5))
    assert c["share"] == pytest.approx(0.5)
    assert c["ln_total"] == pytest.approx(math.log(3.0))
    assert c["dry_t"] is None and c["ext_x_elec"] == 1.0
    assert c["uf_year"] == "BB_2024"


def test_rows_outside_the_half_are_dropped_on_read(tmp_path):
    panel = panel_frame(
        [
            ("1", "AA", 2019, 100.0, 10.0, [1.0] * 5),
            ("9", "AA", 2019, 100.0, 10.0, [1.0] * 5),
            ("1", "AA", 2018, 100.0, 10.0, [1.0] * 5),
        ]
    )
    path = tmp_path / "town_year.parquet"
    panel.write_parquet(path)
    out = em.read_rows(path, frozenset({"1"}))
    assert out["cd_ibge"].to_list() == ["1"]
    assert out["year"].to_list() == [2019]


# --- Done when 2: a known effect


@pytest.mark.parametrize("seed", SEEDS)
def test_known_effect_power_and_cumulative(seed):
    panel, shock = make_data(seed)
    results, rows = em.build_results(panel, shock)
    c, pw = results["contrast"], results["power"]
    assert abs(c["b"] - 0.2) < 4 * c["se"]
    assert pw["se"] == max(c["se"], c["se_state"])
    assert pw["mde"] == pytest.approx(2.8016 * pw["se"], abs=1e-3)
    fit = em.fit_terms(rows, em.DECLARED, "cd_ibge", ["ext_t", "ext_lag"])
    cum = results["reported"]["cumulative"]
    assert cum["b"] == pytest.approx(fit["ext_t"]["b"] + fit["ext_lag"]["b"], abs=1e-8)
    assert cum["se"] > 0 and cum["p"] is not None
    assert c["n_rows"] == rows.height == results["counts"]["rows"]


# --- Done when 3: reading


def test_inside_band_and_reading_cases():
    assert em.inside_band(-0.05, 0.05) == 1
    assert em.inside_band(-0.05, 0.0953) == 0  # strict
    assert em.inside_band(-0.2, 0.05) == 0
    assert em.inside_band(math.nan, 0.05) == 0
    assert em.reading(0.2, 0.01, 0) == "consistent"
    assert em.reading(-0.2, 0.01, 0) == "opposite"
    assert em.reading(0.01, 0.5, 1) == "against"
    assert em.reading(0.1, 0.5, 0) == "undecided"
    assert em.reading(math.nan, math.nan, 0) == "undecided"
    # both "consistent" and an interval inside the band hold: "consistent" wins
    low, high = 0.04, 0.08
    inside = em.inside_band(low, high)
    assert inside == 1
    assert em.reading(0.06, 0.001, inside) == "consistent"


# --- Done when 4: gate record finder


def test_find_gate_record(tmp_path):
    def write(stem, header, with_json=True):
        (tmp_path / f"{stem}.md").write_text(f"{header}\n\nbody\n", encoding="utf-8")
        if with_json:
            (tmp_path / f"{stem}.json").write_text(
                json.dumps({"coverage": {"fit_rows": int(stem) % 1000}}), encoding="utf-8"
            )

    assert em.find_gate_record(tmp_path) is None
    assert em.gate_fit_rows(tmp_path) is None
    write("100", "# 0046_rebuild_gate, run 100")
    write("200", "# 0046_rebuild_main, run 200")  # another header
    write("300", "# 0046_rebuild_gate, run 300", with_json=False)  # no json
    assert em.find_gate_record(tmp_path) == tmp_path / "100.md"
    write("150", "# 0046_rebuild_gate, run 150")
    assert em.find_gate_record(tmp_path) == tmp_path / "150.md"
    assert em.gate_fit_rows(tmp_path) == 150


# --- Done when 5: years


def test_year_outside_2019_2024_raises():
    panel = panel_frame(
        [
            ("1", "AA", 2018, 100.0, 10.0, [1.0] * 5),
            ("1", "AA", 2019, 100.0, 10.0, [1.0] * 5),
        ]
    )
    with pytest.raises(em.GateError):
        em.check_years(panel)
    with pytest.raises(em.GateError):
        em.prepare(panel, shock_frame([("1", 2019, 0, 0.0)]))


# --- Done when 6: results keys


@pytest.mark.parametrize("seed", SEEDS)
def test_results_keys_and_finite(seed, tmp_path):
    panel, shock = make_data(seed, towns=160)
    results, _ = em.build_results(panel, shock, gate_rows=100)
    for key in (
        "years",
        "counts",
        "checks",
        "contrast",
        "power",
        "smallest_effect",
        "reading",
        "reported",
        "estimates",
    ):
        assert key in results
    assert results["years"] == [2019, 2024]
    for key in (
        "rows",
        "towns",
        "shocked_rows",
        "ext_lag_rows",
        "negative_sums",
        "share_rows",
        "by_year",
    ):
        assert key in results["counts"]
    for key in ("b", "se", "ci_low", "ci_high", "p", "se_state", "p_state", "inside_band"):
        assert key in results["contrast"]
    for key in ("mean_level", "n_rows", "n_towns", "shocked_rows"):
        assert key in results["contrast"]
    assert results["power"]["mde"] is not None
    assert results["checks"]["gate_rows_gap"] == abs(results["contrast"]["n_rows"] - 100)
    reported = results["reported"]
    assert set(reported["by_function"]) == {"06", "15", "16", "17", "26"}
    for key in ("cumulative", "share", "ln_total", "drought", "election"):
        assert reported[key]["n_rows"] > 0
    assert results["estimates"]["finite"] is True
    assert results["smallest_effect"] == 0.0953

    summary = em.summarize(results, "1")
    assert summary.startswith("# 0046_rebuild_main, run 1")
    assert "Nothing on the exploration half is a finding" in summary
    assert "biased toward zero" in summary
    fig = em.write_figure(results, tmp_path)
    assert fig.name == "coefficients.png"
    assert 0 < fig.stat().st_size < 400_000
    json.dumps(results)


@pytest.mark.parametrize("seed", SEEDS)
def test_gate_rows_gap_is_null_without_a_record(seed):
    panel, shock = make_data(seed, towns=100)
    results, _ = em.build_results(panel, shock)
    assert results["checks"]["gate_rows_gap"] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_finite_is_false_when_a_reported_fit_is_not_finite(seed, tmp_path):
    panel, shock = make_data(seed, towns=100, no_total=True)  # share and ln_total have no rows
    results, _ = em.build_results(panel, shock)
    assert results["reported"]["share"]["b"] is None
    assert results["reported"]["ln_total"]["b"] is None
    assert results["estimates"]["finite"] is False
    assert results["contrast"]["b"] is not None
    # the summary still renders
    assert "n/a" in em.summarize(results, "1")
    assert em.write_figure(results, tmp_path).exists()
