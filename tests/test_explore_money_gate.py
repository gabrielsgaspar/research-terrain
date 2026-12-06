"""Tests for explore/0031_money_gate.py, on synthetic frames built here (idea 0031, s1)."""

import importlib.util
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.poisson import PoissonFit
from terrain.poisson import fepois as real_fepois

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("money_gate", REPO / "explore" / "0031_money_gate.py")
mg = importlib.util.module_from_spec(SPEC)
sys.modules["money_gate"] = mg
SPEC.loader.exec_module(mg)

SEEDS = [1, 2, 3, 4, 5]
DRAWS = 3
YEARS = range(2005, 2025)


# --- Synthetic inputs and a fake store


def make_read(panel: pl.DataFrame, spend: pl.DataFrame, log: list | None = None):
    """A `read` that serves the in-test frames, only the columns asked for."""

    def read(manifest: str, pattern: str, columns: list[str]) -> pl.DataFrame:
        if log is not None:
            log.append((manifest, list(columns)))
        if manifest == "mayor_incumbency_panel":
            e = int(re.search(r"panel_(\d{4})", pattern).group(1))
            return panel.filter(pl.col("election") == e).select(columns)
        assert manifest == "culture_spending_panel"
        return spend.select(columns)

    return read


def spend_frame(rows):
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "year": pl.Int64,
            "reported": pl.Boolean,
            "total_spending": pl.Float64,
        },
        orient="row",
    )


def race_pair(election, town, uf, margin, money=None, pix=None, pop=10_000.0):
    base = {
        "election": election,
        "cd_ibge": town,
        "uf": uf,
        "amend_after_total": money,
        "amend_after_pix": pix,
        "population_e": pop,
    }
    return [
        {**base, "party": "a", "margin": margin, "win": margin > 0},
        {**base, "party": "b", "margin": -margin, "win": margin < 0},
    ]


def panel_frame(rows):
    return pl.DataFrame(
        rows,
        schema={
            "election": pl.Int64,
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "party": pl.Utf8,
            "margin": pl.Float64,
            "win": pl.Boolean,
            "amend_after_total": pl.Float64,
            "amend_after_pix": pl.Float64,
            "population_e": pl.Float64,
        },
    )


A, B, C, X = "1100015", "1100023", "1100031", "9999999"  # X is outside the exploration half
HALF = frozenset({A, B, C})


def hand_spend():
    rows = []
    for y, total in zip((2005, 2006, 2007), (100.0, 200.0, 400.0), strict=True):
        rows.append((A, y, True, total))  # three declared years
    rows += [(B, 2005, False, 900.0), (B, 2006, True, 50.0), (B, 2007, True, 0.0)]  # one year
    rows += [(C, 2005, False, 10.0), (C, 2006, True, 0.0), (C, 2007, None, 5.0)]  # none
    rows += [(X, 2005, True, 77.0)]
    rows += [(t, 2010, True, 1.0) for t in (A, B, C)]
    return spend_frame(rows)


def hand_panel():
    rows = []
    for e in mg.ELECTIONS:
        for town in (A, B, C, X):
            rows += race_pair(e, town, "11", 0.05)
    return panel_frame(rows)


# --- 1. E and E_z by hand


def test_exposure_by_hand_for_three_towns():
    spend = mg.load_spending(make_read(hand_panel(), hand_spend()), HALF)
    table, info = mg.exposure(spend)
    by = {r["cd_ibge"]: r for r in table.iter_rows(named=True)}
    e_a, e_b = -math.log(700 / 3), -math.log(50.0)
    assert by[A]["E"] == pytest.approx(e_a)
    assert by[B]["E"] == pytest.approx(e_b)
    assert by[C]["E"] is None and by[C]["E_z"] is None
    assert (by[A]["years_used"], by[B]["years_used"]) == (3, 1)
    assert by[C]["years_used"] is None
    mean = (e_a + e_b) / 2
    sd = math.sqrt(((e_a - mean) ** 2 + (e_b - mean) ** 2) / (2 - 1))  # sample SD, ddof = 1
    assert by[A]["E_z"] == pytest.approx((e_a - mean) / sd)
    assert by[B]["E_z"] == pytest.approx((e_b - mean) / sd)
    assert info == {
        "mean_e": pytest.approx(mean),
        "sd_e": pytest.approx(sd),
        "n_towns": 2,
    }
    assert X not in table.get_column("cd_ibge").to_list()


# --- 2. Coverage by hand, and restrict


def test_coverage_by_hand_and_restrict_drops_outside_rows():
    read = make_read(hand_panel(), hand_spend())
    panel = mg.load_mayor(read, HALF)
    spend = mg.load_spending(read, HALF)
    assert X not in panel.get_column("cd_ibge").to_list()
    assert X not in spend.get_column("cd_ibge").to_list()
    table, _ = mg.exposure(spend)
    rows = mg.with_exposure(mg.race_rows(panel), table)
    cov = mg.coverage(rows, table)
    assert rows.height == 12  # three towns, four elections, one winner each
    assert cov["e_row_share"] == pytest.approx(8 / 12)
    assert cov["by_election"] == {str(e): pytest.approx(2 / 3) for e in mg.ELECTIONS}
    assert (cov["towns_with_e"], cov["towns"]) == (2, 3)
    assert cov["years_used"] == {"1": 1, "2": 0, "3": 1}


def test_ties_are_left_out_and_counted():
    panel = panel_frame(race_pair(2016, A, "11", 0.0) + race_pair(2016, B, "11", 0.1))
    assert mg.race_rows(panel).get_column("cd_ibge").to_list() == [B]
    spend = hand_spend().filter(pl.col("cd_ibge") != X)
    table, _ = mg.exposure(spend)
    rows = mg.with_exposure(mg.race_rows(panel), table)
    assert mg.counts(rows, panel, table, {})["race_rows"]["2016"] == {
        "all": 1,
        "with_e": 1,
        "ties": 1,
    }


# --- Larger synthetic data for the fits


def make_data(seed, towns=120, with_money=True, b=0.5):
    """Towns in three states; spending every year 2005-2024; money = c x D x exp(b x E_z)."""
    rng = np.random.default_rng(seed)
    codes = [f"{1100000 + 8 * i:07d}" for i in range(towns)]
    spend_rows = []
    for town in codes:
        level = math.exp(rng.uniform(4, 8))
        for y in YEARS:
            spend_rows.append((town, y, True, level * math.exp(rng.normal(0, 0.2))))
    spend = spend_frame(spend_rows)
    table, _ = mg.exposure(spend)
    z = dict(zip(table["cd_ibge"], table["E_z"], strict=True))
    d = {
        (r["cd_ibge"], r["election"]): r["D"] for r in mg.term_spending(spend).iter_rows(named=True)
    }
    c = float(rng.uniform(0.01, 0.2))
    rows = []
    for e in mg.ELECTIONS:
        for i, town in enumerate(codes):
            m = float(rng.uniform(-0.3, 0.3)) or 0.01
            money = pix = None
            if e in mg.POST and with_money:
                money = c * d[(town, e)] * math.exp(b * z[town])
                pix = 0.3 * money if e == 2020 else None
            rows += race_pair(e, town, f"U{i % 3}", m, money, pix, 5_000.0 + 100 * i)
    return panel_frame(rows), spend, frozenset(codes)


# --- 3. The first stage recovers the planted coefficient


@pytest.mark.parametrize("seed", SEEDS)
def test_first_stage_recovers_planted_coefficient(seed):
    panel, spend, half = make_data(seed)
    read = make_read(panel, spend)
    table, _ = mg.exposure(mg.load_spending(read, half))
    rows = mg.with_exposure(mg.race_rows(mg.load_mayor(read, half)), table)
    fs, fs_rows = mg.first_stage(rows, mg.load_spending(read, half))
    assert fs["b_fs"] == pytest.approx(0.5, abs=1e-3)
    assert fs["f_cluster"] == pytest.approx((fs["b_fs"] / fs["se"]) ** 2)
    assert fs["n_dropped_null"] == 0 and fs["n_rows"] == 2 * 120
    assert fs_rows == {"2016": 120, "2020": 120}
    assert fs["path"] in ("pyfixest", "pyfixest_retry", "closed_form_fe")
    for e in ("2016", "2020"):
        assert fs["by_election"][e]["b"] == pytest.approx(0.5, abs=1e-3)
    assert fs["pix_2020"]["b"] == pytest.approx(0.5, abs=1e-3)
    assert math.isfinite(fs["per_head"]["b"])


def test_first_stage_counts_rows_with_a_null_input():
    panel, spend, half = make_data(1, towns=30)
    spend = spend.filter(~((pl.col("cd_ibge") == sorted(half)[0]) & (pl.col("year") > 2020)))
    read = make_read(panel, spend)
    spend = mg.load_spending(read, half)
    table, _ = mg.exposure(spend)
    rows = mg.with_exposure(mg.race_rows(mg.load_mayor(read, half)), table)
    fs, _ = mg.first_stage(rows, spend)
    assert fs["n_dropped_null"] == 1  # that town has no year in 2021-2024 for the 2020 term
    assert fs["n_rows"] == 2 * 30 - 1


# --- Everything together


def run(seed, panel=None, spend=None, half=None, log=None):
    p, s, h = make_data(seed)
    panel = p if panel is None else panel
    spend = s if spend is None else spend
    half = h if half is None else half
    return mg.build(make_read(panel, spend, log), half, n_draws=DRAWS)


def keys(node, prefix=""):
    out = set()
    for k, v in node.items():
        out.add(prefix + k)
        nested = ("by_election", "years_used", "race_rows", "close", "pix_2020", "per_head")
        if isinstance(v, dict) and k not in nested:
            out |= keys(v, prefix + k + ".")
    return out


# --- 4. No column of the re-election outcome is read


def flat(node, prefix=""):
    """Leaves of a results dict by dotted path, as approx numbers; `f_cluster` is left out."""
    out = {}
    for k, v in node.items():
        if k == "f_cluster":
            continue
        if isinstance(v, dict):
            out.update(flat(v, prefix + k + "."))
        else:
            out[prefix + k] = v
    return out


@pytest.mark.parametrize("seed", SEEDS)
def test_outcome_columns_change_nothing(seed):
    panel, spend, half = make_data(seed)
    log: list = []
    base = run(seed, panel, spend, half, log)
    rng = np.random.default_rng(seed + 100)
    noisy = panel.with_columns(
        pl.Series("party_wins_next", rng.integers(0, 2, panel.height).astype(bool)),
        pl.Series("finalist_x_next", rng.normal(size=panel.height)),
    )
    again = run(seed, noisy, spend, half)
    # the fits are exact here, so the SE and F of the first stage are rounding noise (1e-17, 1e32)
    a, b = flat(base), flat(again)
    assert a.keys() == b.keys()
    for k, v in a.items():
        if isinstance(v, float):
            assert b[k] == pytest.approx(v, abs=1e-9, rel=1e-9), k
        else:
            assert b[k] == v, k
    asked = [c for _, cols in log for c in cols]
    assert asked and not [c for c in asked if c.endswith("_next")]
    source = (REPO / "explore" / "0031_money_gate.py").read_text(encoding="utf-8")
    assert "_next" not in source
    assert "exploration_municipalities(" in source and "restrict(" in source


# --- 5. The shortfall formula


@pytest.mark.parametrize("seed", SEEDS)
def test_shortfall_formula_and_sign(seed):
    res = run(seed)
    pw, b = res["power"], res["first_stage"]["b_fs"]
    assert b == pytest.approx(0.5, abs=1e-3)
    assert pw["bar"] == pytest.approx(0.072) and pw["swing"] == 0.216
    assert pw["effect_worth_knowing"] == pytest.approx(0.072 * b)
    assert pw["shortfall_national"] == pytest.approx(pw["mde_national"] - 0.072 * max(b, 0))
    assert pw["mde_national"] == pytest.approx(2.80 * pw["se_national"])
    assert (pw["noise_draws"], pw["noise_seed"]) == (DRAWS, 20261205)
    for name in ("close", "triple"):
        assert pw[f"shortfall_{name}"] == pytest.approx(
            pw[f"mde_{name}"] - pw["effect_worth_knowing"]
        )


@pytest.mark.parametrize("seed", SEEDS)
def test_shortfall_is_positive_when_the_first_stage_is_not(seed):
    panel, spend, half = make_data(seed)
    table, _ = mg.exposure(mg.load_spending(make_read(panel, spend), half))
    rows = mg.with_exposure(mg.race_rows(panel), table)
    for b in (-0.4, 0.0):
        pw = mg.power(rows, panel, table, b, n_draws=DRAWS)
        assert pw["effect_worth_knowing"] == 0.0
        assert pw["shortfall_national"] == pytest.approx(pw["mde_national"])
        assert pw["shortfall_national"] > 0


# --- 6. Every key, and finite


EXPECTED = {
    "coverage",
    "coverage.e_row_share",
    "coverage.by_election",
    "coverage.towns_with_e",
    "coverage.towns",
    "coverage.years_used",
    "exposure",
    "exposure.mean_e",
    "exposure.sd_e",
    "exposure.n_towns",
    "first_stage",
    "first_stage.b_fs",
    "first_stage.se",
    "first_stage.f_cluster",
    "first_stage.n_rows",
    "first_stage.n_dropped_null",
    "first_stage.path",
    "first_stage.by_election",
    "first_stage.pix_2020",
    "first_stage.per_head",
    "power",
    "power.swing",
    "power.bar",
    "power.effect_worth_knowing",
    "power.se_national",
    "power.mde_national",
    "power.shortfall_national",
    "power.se_close",
    "power.mde_close",
    "power.shortfall_close",
    "power.se_triple",
    "power.mde_triple",
    "power.shortfall_triple",
    "power.noise_draws",
    "power.noise_seed",
    "counts",
    "counts.race_rows",
    "counts.close",
    "counts.first_stage_rows",
    "counts.first_stage_rows.2016",
    "counts.first_stage_rows.2020",
    "estimates",
    "estimates.finite",
}


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key_and_are_finite(seed):
    res = run(seed)
    assert keys(res) == EXPECTED
    assert set(res) == {"coverage", "exposure", "first_stage", "power", "counts", "estimates"}
    assert res["coverage"]["e_row_share"] == pytest.approx(1.0)
    assert set(res["first_stage"]["by_election"]) == {"2016", "2020"}
    assert res["estimates"]["finite"] is True
    assert res["counts"]["close"]["2016"]["rows"] == 2 * res["counts"]["close"]["2016"]["races"]
    assert set(res["counts"]) == {"race_rows", "close", "first_stage_rows"}
    json.dumps(res, allow_nan=False)  # no NaN leaks into results.json
    text = mg.summarize(res)
    for phrase in ("post hoc", "nothing here is a finding", "no re-election outcome"):
        assert phrase in text


def test_finite_is_false_when_a_fit_returns_nan(monkeypatch):
    def fake(data, **kw):
        if kw["y"] == "amend_after_pix":
            return PoissonFit(math.nan, math.nan, math.nan, 0, "none", 0)
        return real_fepois(data, **kw)

    monkeypatch.setattr(mg, "fepois", fake)
    res = run(1)
    assert res["estimates"]["finite"] is False
    assert res["first_stage"]["pix_2020"]["b"] is None
    assert res["first_stage"]["f_cluster"] is not None


def test_a_nan_rule_field_stops_the_gate(monkeypatch):
    def fake(data, **kw):
        return PoissonFit(math.nan, math.nan, math.nan, 0, "none", 0)

    monkeypatch.setattr(mg, "fepois", fake)
    with pytest.raises(mg.GateError, match="first_stage.f_cluster"):
        run(1)


def test_summary_is_small_and_main_writes_both_files(tmp_path):
    from terrain.explore import write_results

    res = run(2)
    write_results(tmp_path, mg.summarize(res), res)
    assert (tmp_path / "summary.md").exists() and (tmp_path / "results.json").exists()
