"""Tests for explore/0042_mayor_main.py, on synthetic frames built here (idea 0042, s3)."""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON, write_results
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("mayor_main", REPO / "explore" / "0042_mayor_main.py")
mm = importlib.util.module_from_spec(SPEC)
sys.modules["mayor_main"] = mm
SPEC.loader.exec_module(mm)

SEEDS = [1, 2, 3, 4, 5]
TOWNS = [f"15{i:05d}" for i in range(1, 13)]  # exploration towns
OUT = "9900001"  # not in either list
PY_SCHEMA = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "author_linked": pl.Boolean,
    "paid_now_any": pl.Boolean,
    "paid_now": pl.Float64,
    "pix_next": pl.Float64,
}
MAYOR_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "election": pl.Int64,
    "win": pl.Boolean,
    "finalist_eligible": pl.Boolean,
    "population_e": pl.Float64,
}


def t0_of(year):
    return 2014 if year <= 2018 else 2018 if year <= 2022 else 2022


def prow(dep, town, year, paid, paid_now=None, pix_next=None, linked=True, t0=None):
    return {
        "t0": t0 if t0 is not None else t0_of(year),
        "deputy_id": dep,
        "cd_ibge": town,
        "year": year,
        "author_linked": linked,
        "paid_now_any": paid,
        "paid_now": (100.0 if paid else 0.0) if paid_now is None else paid_now,
        "pix_next": 0.0 if pix_next is None else pix_next,
    }


def mrow(town, election, elig, win=True, pop=1000.0):
    return {
        "cd_ibge": town,
        "election": election,
        "win": win,
        "finalist_eligible": elig,
        "population_e": pop,
    }


def py_frame(rows):
    return pl.DataFrame(rows, schema=PY_SCHEMA)


def mayor_frame(rows):
    return pl.DataFrame(rows, schema=MAYOR_SCHEMA)


def write_inputs(tmp_path, py, m16, m20, extra_mayor=None):
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{TOWNS[0]}\n{TOWNS[1]}\n{TOWNS[2]}\n".encode())
    rest = "\n".join(TOWNS[3:])
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{rest}\n".encode())
    paths = {}
    for name, frame in (("pair_years", py), ("panel_2016", m16), ("panel_2020", m20)):
        if name != "pair_years" and extra_mayor:
            frame = frame.with_columns(**extra_mayor)
        local = tmp_path / f"{name}_src.parquet"
        frame.write_parquet(local)
        remote = f"data/derived/x/h/{name}.parquet"
        store.create(remote, local)
        paths[name] = remote
    return store, paths


def run_main(tmp_path, py, m16, m20, **extra):
    store, paths = write_inputs(tmp_path, py, m16, m20, **extra)
    return mm.run(store, paths)


def simulate(seed, b_d=0.04, b_p=0.0, b_g=0.0, towns=TOWNS, n_dep=8, noise=0.05, p_base=0.3):
    """A linear-probability panel with known effects; every pair is a base in two legislatures.

    Payment is drawn as a Bernoulli of a probability that adds the effects to the base rate.
    Effects are large in sample (many rows) so a 3-SE check is meaningful. Towns have a random
    eligibility in each mayor term; pm intercepts correlate with it and deputy-year effects
    are added, so the fixed effects have work to do.
    """
    rng = np.random.default_rng(seed)
    elig = {(t, term): bool(rng.random() < 0.5) for t in towns for term in (2016, 2020)}
    dyear_fx = {
        (dep, y): float(rng.normal(0, noise))
        for dep in range(1, n_dep + 1)
        for y in range(2017, 2025)
    }
    pm_fx = {}
    rows = []
    for dep in range(1, n_dep + 1):
        for t in towns:
            for year in range(2017, 2025):
                term = 2016 if year <= 2020 else 2020
                e = elig[(t, term)]
                # A pair-term intercept correlated with eligibility, constant inside the pm cell.
                cell = (dep, t, term, (year - 2017) // 2)
                if cell not in pm_fx:
                    pm_fx[cell] = 0.08 * e + float(rng.normal(0, noise))
                prob = p_base + 0.05 * (year % 3) + pm_fx[cell] + dyear_fx[(dep, year)]
                prob += b_d * (e and year in (2020, 2024))
                prob += b_p * (e and year in (2017, 2021))
                prob += b_g * (e and year in (2018, 2022))
                paid = bool(rng.random() < min(max(prob, 0.0), 1.0))
                rows.append(prow(dep, t, year, paid))
    m16 = mayor_frame([mrow(t, 2016, elig[(t, 2016)]) for t in towns])
    m20 = mayor_frame([mrow(t, 2020, elig[(t, 2020)]) for t in towns])
    return py_frame(rows), m16, m20


def small_inputs():
    """One deputy and two towns: TOWNS[0] eligible in both terms, TOWNS[1] not."""
    rows = []
    for t in TOWNS[:2]:
        for year in range(2017, 2025):
            rows.append(prow(1, t, year, year % 2 == 0))
    m16 = mayor_frame([mrow(TOWNS[0], 2016, True), mrow(TOWNS[1], 2016, False)])
    m20 = mayor_frame([mrow(TOWNS[0], 2020, True), mrow(TOWNS[1], 2020, False)])
    return py_frame(rows), m16, m20


# --- Item 1: restrict


def test_towns_outside_the_lists_are_dropped(tmp_path):
    py, m16, m20 = small_inputs()
    extra = py_frame([prow(1, OUT, y, True) for y in range(2017, 2025)])
    m16 = pl.concat([m16, mayor_frame([mrow(OUT, 2016, True), mrow(OUT, 2016, True)])])
    m20 = pl.concat([m20, mayor_frame([mrow(OUT, 2020, True)])])
    _, results = run_main(tmp_path, pl.concat([py, extra]), m16, m20)
    assert results["main"]["n_rows_f"] == py.height  # the OUT rows are gone
    assert results["main"]["n_towns"] == 2
    assert sum(v["rows"] for v in results["by_year"].values()) == py.height


# --- Item 2: recovery and formulas


@pytest.mark.parametrize("seed", SEEDS)
def test_recovers_the_effect_and_formulas_follow(tmp_path, seed):
    py, m16, m20 = simulate(seed, b_d=0.04, n_dep=40)
    _, r = run_main(tmp_path, py, m16, m20)
    main, power, placebo = r["main"], r["power"], r["placebo"]
    assert abs(main["b_d"] - 0.04) < 3 * main["b_d_se_used"]
    assert main["n"] == py.height and main["n_fit"] <= main["n"]
    base = main["base"]
    assert base == pytest.approx(py["paid_now_any"].cast(pl.Float64).mean())
    se = main["b_d_se_used"]
    assert power["mde_share"] == pytest.approx(mm.Z * se / base)
    assert main["ci_high_share"] == pytest.approx((main["b_d"] + 1.959964 * se) / base)
    assert main["ci_low_share"] == pytest.approx((main["b_d"] - 1.959964 * se) / base)
    assert main["effect_share"] == pytest.approx(main["b_d"] / base)
    assert placebo["share"] == pytest.approx(main["b_p"] / base)
    assert placebo["p"] == pytest.approx(math.erfc(abs(main["b_p"] / main["b_p_se_used"]) / 2**0.5))
    expected = int(placebo["share"] >= 0.25 and placebo["p"] < 0.05)
    assert placebo["fail"] == expected
    for k in ("n_cells", "n_deputies", "n_towns", "n_d", "n_p"):
        assert main[k] > 0
    assert main["n_clusters_deputy"] == 40 and main["n_clusters_town"] == len(TOWNS)


# --- Item 3: F and treatment as in the gate


def test_fit_rows_and_treatment_as_in_the_gate():
    py = py_frame(
        [
            prow(1, TOWNS[0], 2016, True),  # year out
            prow(1, TOWNS[0], 2017, True),  # P (2016 winner eligible)
            prow(1, TOWNS[0], 2018, None),  # null payment: out
            prow(1, TOWNS[0], 2020, False),  # D
            prow(1, TOWNS[0], 2020, True, linked=False, t0=2014),  # unlinked: out
            prow(1, TOWNS[0], 2021, False),  # 2020 winner not eligible
            prow(1, TOWNS[1], 2021, True),  # 2020 winner eligible: P
            prow(1, TOWNS[1], 2024, False),  # D
            prow(1, TOWNS[2], 2019, True),  # no winner row: out
        ]
    )
    m16 = mayor_frame([mrow(TOWNS[0], 2016, True), mrow(TOWNS[1], 2016, False)])
    m20 = mayor_frame([mrow(TOWNS[0], 2020, False), mrow(TOWNS[1], 2020, True)])
    rows, counters = mm.fit_rows(py, {2016: m16, 2020: m20})
    got = {(r["cd_ibge"], r["year"]): r for r in rows.iter_rows(named=True)}
    assert len(got) == 5
    assert got[(TOWNS[0], 2017)]["P"] == 1.0 and got[(TOWNS[0], 2017)]["mterm"] == 2016
    assert got[(TOWNS[0], 2020)]["D"] == 1.0
    assert got[(TOWNS[0], 2021)]["D"] == 0.0 and got[(TOWNS[0], 2021)]["mterm"] == 2020
    assert got[(TOWNS[1], 2021)]["P"] == 1.0
    assert got[(TOWNS[1], 2024)]["D"] == 1.0
    assert counters["rows_no_winner"] == 1 and counters["rows_null_payment"] == 1


def test_two_winners_in_one_file_raise(tmp_path):
    py, m16, m20 = small_inputs()
    m16 = pl.concat([m16, mayor_frame([mrow(TOWNS[0], 2016, False)])])
    with pytest.raises(ValueError, match="more than one winner"):
        run_main(tmp_path, py, m16, m20)


# --- Item 4: se_used and the placebo rule


@pytest.mark.parametrize("seed", SEEDS)
def test_se_used_is_the_larger_of_the_two(tmp_path, seed):
    _, r = run_main(tmp_path, *simulate(seed, n_dep=10))
    main = r["main"]
    for name in ("d", "p"):
        both = (main[f"b_{name}_se_deputy"], main[f"b_{name}_se_town"])
        assert main[f"b_{name}_se_used"] == pytest.approx(max(both))
        assert main[f"b_{name}_se_deputy"] > 0 and main[f"b_{name}_se_town"] > 0


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize(
    ("b_p", "fail"), [(0.3, 1), (0.0, 0), (-0.3, 0)], ids=["positive", "none", "negative"]
)
def test_placebo_fail_is_one_sided(tmp_path, seed, b_p, fail):
    _, r = run_main(tmp_path, *simulate(seed, b_d=0.0, b_p=b_p, n_dep=30))
    assert r["placebo"]["fail"] == fail
    if b_p < 0:
        assert r["placebo"]["share"] < 0
    assert isinstance(r["placebo"]["fail"], int)


# --- Item 5: pix_tied


def pix_inputs():
    """One deputy, one eligible town and one not; Pix known by year."""
    rows = []
    for t in TOWNS[:2]:
        for year in range(2017, 2025):
            # 2019 carries Pix 50 of a payment 120 (this year's `pix_next` is next year's Pix now)
            pix_next = 50.0 if year == 2019 else 0.0
            rows.append(prow(1, t, year, True, paid_now=120.0 if year >= 2020 else 70.0))
            rows[-1]["pix_next"] = pix_next
    # a row with a missing previous row: deputy 2 only has 2022
    rows.append(prow(2, TOWNS[0], 2022, True, paid_now=10.0))
    m16 = mayor_frame([mrow(TOWNS[0], 2016, True), mrow(TOWNS[1], 2016, False)])
    m20 = mayor_frame([mrow(TOWNS[0], 2020, True), mrow(TOWNS[1], 2020, False)])
    return py_frame(rows), m16, m20


def test_pix_rows_rules():
    py, m16, m20 = pix_inputs()
    rows, _ = mm.fit_rows(py, {2016: m16, 2020: m20})
    sub, total, dropped = mm.pix_rows(rows)
    assert sub["year"].min() == 2017 and sub["year"].max() == 2022  # no 2023 or 2024 row
    early = sub.filter(pl.col("year") < 2020)
    assert early["pix_now"].to_list() == [0.0] * early.height
    got = {
        (r["deputy_id"], r["cd_ibge"], r["year"]): r["pix_now"] for r in sub.iter_rows(named=True)
    }
    assert got[(1, TOWNS[0], 2020)] == 50.0  # the 2019 row's pix_next
    assert got[(1, TOWNS[0], 2021)] == 0.0  # the 2020 row's pix_next
    assert (2, TOWNS[0], 2022) not in got  # no 2021 row: dropped
    assert dropped == 1 and total == sub.height + 1
    tied = sub.filter((pl.col("year") == 2020) & (pl.col("deputy_id") == 1))
    assert set(tied["tied_now"].to_list()) == {70.0}  # 120 - 50
    assert set(tied["pix_any"].to_list()) == {1.0}


@pytest.mark.parametrize("seed", SEEDS)
def test_difference_fit_is_pix_minus_tied(tmp_path, seed):
    rng = np.random.default_rng(seed)
    rows = []
    for dep in range(1, 13):
        for t in TOWNS:
            for year in range(2017, 2025):
                pix_next = float(rng.integers(0, 2)) * 30.0
                pay = float(rng.integers(0, 3)) * 30.0
                if year == 2021 and dep == 1:
                    continue  # no 2021 row: the 2022 row of deputy 1 has no earlier row
                rows.append(prow(dep, t, year, pay > 0, paid_now=pay, pix_next=pix_next))
    elig = {(t, term): bool(rng.random() < 0.5) for t in TOWNS for term in (2016, 2020)}
    m16 = mayor_frame([mrow(t, 2016, elig[(t, 2016)]) for t in TOWNS])
    m20 = mayor_frame([mrow(t, 2020, elig[(t, 2020)]) for t in TOWNS])
    _, r = run_main(tmp_path, py_frame(rows), m16, m20)
    block = r["pix_tied"]
    assert block["rows_dropped"] > 0
    for name in ("d", "p"):
        want = block["pix"][f"b_{name}"] - block["tied"][f"b_{name}"]
        assert block["diff"][f"b_{name}"] == pytest.approx(want, abs=1e-9)
    assert block["diff"]["b_d_se_used"] > 0


# --- Item 6: G and forbidden columns


@pytest.mark.parametrize("seed", SEEDS)
def test_general_election_identifies_g(tmp_path, seed):
    py, m16, m20 = simulate(seed, b_d=0.0, b_p=0.0, b_g=0.15, n_dep=40)
    _, r = run_main(tmp_path, py, m16, m20)
    g = r["general_election"]
    assert g["rows_four_year_cells"] > 0
    assert math.isfinite(g["b_g"]) and g["b_g_se_used"] > 0
    assert abs(g["b_g"] - 0.15) < 3 * g["b_g_se_used"]


@pytest.mark.parametrize("seed", SEEDS)
def test_rows_four_year_cells_counts_rows_exactly(tmp_path, seed):
    n_dep = 6
    py, m16, m20 = simulate(seed, n_dep=n_dep)
    # Deputy 1 in town 0: drop the 2019-2020 rows (t0 2018). Its 2016-term cell keeps two rows
    # under one t0, so it is a two-year cell and its two rows must not be counted.
    drop = (
        (pl.col("deputy_id") == 1)
        & (pl.col("cd_ibge") == TOWNS[0])
        & pl.col("year").is_in([2019, 2020])
    )
    py = py.filter(~drop)
    _, r = run_main(tmp_path, py, m16, m20)
    total = n_dep * len(TOWNS) * 8 - 2
    assert r["main"]["n_rows_f"] == total
    assert r["general_election"]["rows_four_year_cells"] == total - 2


@pytest.mark.parametrize("seed", SEEDS)
def test_mayor_outcome_columns_change_nothing(tmp_path, seed):
    inputs = simulate(seed, n_dep=6)
    _, base = run_main(tmp_path, *inputs)
    other = tmp_path / "extra"
    other.mkdir()
    extra = {
        "amend_after_total": pl.lit(1.0),
        "amend_after_pix": pl.lit(2.0),
        "paid_next": pl.lit(3.0),
        "party_wins_next": pl.lit(True),
        "margin_next": pl.lit(0.5),
    }
    _, changed = run_main(other, *inputs, extra_mayor=extra)
    assert changed == base


# --- Item 7: keys and finiteness


KEYS = {
    "main",
    "power",
    "placebo",
    "by_election",
    "pix_tied",
    "per_capita",
    "general_election",
    "by_year",
    "estimates",
}


@pytest.mark.parametrize("seed", SEEDS)
def test_keys_and_finite_flag(tmp_path, seed):
    summary, r = run_main(tmp_path, *simulate(seed, n_dep=6))
    assert set(r) == KEYS
    assert math.isfinite(r["power"]["mde_share"])
    assert math.isfinite(r["main"]["ci_high_share"])
    assert r["placebo"]["fail"] in (0, 1)
    assert r["estimates"]["finite"] is True
    assert summary.index("Election-year") < summary.index("Placebo") < summary.index("Reported")
    assert "not a finding" in summary and "equilibrium flow" in summary
    out = tmp_path / "out"
    write_results(out, summary, r)
    written = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert written["power"]["mde_share"] == r["power"]["mde_share"]
    assert all("." not in k for k in written)


@pytest.mark.parametrize("seed", SEEDS)
def test_finite_is_false_when_the_base_is_zero(tmp_path, seed):
    py, m16, m20 = simulate(seed, n_dep=6)
    py = py.with_columns(paid_now_any=pl.lit(False), paid_now=pl.lit(0.0))
    _, r = run_main(tmp_path, py, m16, m20)
    assert r["main"]["base"] == 0.0
    assert r["power"]["mde_share"] is None
    assert r["main"]["ci_high_share"] is None
    assert r["placebo"]["fail"] is None
    assert r["estimates"]["finite"] is False
