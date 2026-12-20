"""Tests for explore/0052_audit_main.py, on synthetic frames built here (idea 0052, main run).

The three derived tables are made up in the layout of their contracts. The script is given a
store that records every path it asks for: none may start with `data/raw/`.
"""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("audit_main", REPO / "explore" / "0052_audit_main.py")
main = importlib.util.module_from_spec(SPEC)
sys.modules["audit_main"] = main
SPEC.loader.exec_module(main)

SEEDS = [1, 2, 3, 4, 5]
PATHS = {
    "towns": "data/derived/audit_lottery_towns/h/towns.parquet",
    "town_individual_amendments": "data/derived/town_individual_amendments/h/town_year.parquet",
    "population": "data/derived/function_spending_panel/h/town_year.parquet",
}
TOP_KEYS = {
    "design",
    "counts",
    "checks",
    "contrast",
    "power",
    "bar",
    "reading",
    "reported",
    "estimates",
}
REPORTED_KEYS = {
    "ln_population",
    "ln_population_all_eligible",
    "has_share",
    "pre_pix_reais_pc",
    "share_all_recipients",
    "pix_reais_pc",
    "other_reais_pc",
    "dose",
    "timing",
    "by_year",
    "no_other_edition",
    "randomisation",
}
TOWN_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "n_draws": pl.Int64,
    "first_draw": pl.Int64,
    "last_draw": pl.Int64,
    "drawn": pl.Boolean,
    "in_other_edition": pl.Boolean,
    "is_capital": pl.Boolean,
}


# --- Inputs


def code(i):
    return f"{31 if i % 2 else 15}{i:05d}"


def uf_of(cd):
    return "MG" if cd.startswith("31") else "PA"


def town(cd, draws=(), other=False, capital=False, uf=None):
    draws = sorted(draws)
    return (
        cd,
        uf or uf_of(cd),
        len(draws),
        draws[0] if draws else None,
        draws[-1] if draws else None,
        bool(draws),
        other,
        capital,
    )


def money(cd, year, gov_pix, gov_other, extra_pix=0.0, extra_other=0.0):
    return {
        "cd_ibge": cd,
        "year": year,
        "gov_pix": gov_pix,
        "gov_other": gov_other,
        "all_pix": gov_pix + extra_pix,
        "all_other": gov_other + extra_other,
        "n_gov_pix": int(gov_pix != 0),
        "n_gov_other": int(gov_other != 0),
        "n_all_pix": int(gov_pix != 0) + int(extra_pix != 0),
        "n_all_other": int(gov_other != 0) + int(extra_other != 0),
    }


def frames(towns, rows, population):
    panel = pl.DataFrame(rows, schema_overrides={"year": pl.Int64})
    floats = [c for c in panel.columns if c.startswith(("gov_", "all_"))]
    pop = pl.DataFrame(
        {
            "cd_ibge": [c for c in population for _ in range(2)],
            "year": [y for _ in population for y in (2013, main.POP_YEAR)],
            "total_spending": [9e9 for _ in population for _ in range(2)],
            "population": [p for v in population.values() for p in (1, v)],
        },
        schema_overrides={"population": pl.Int64},
    )
    return (
        pl.DataFrame(towns, schema=TOWN_SCHEMA, orient="row"),
        panel.with_columns(pl.col(floats).cast(pl.Float64)),
        pop,
    )


def pop_of(population):
    """The population file as `read_population` hands it on: one row per town, `POP_YEAR`."""
    return population.filter(pl.col("year") == main.POP_YEAR).select("cd_ibge", "population")


def built(towns, panel, population):
    return main.build_results(towns, pop_of(population), panel)


def table_of(towns, panel, population):
    return main.town_table(towns, pop_of(population), panel)


def synth(seed, effect=0.0, n_in=900, n_out=60, leak=False):
    """Random towns: `n_in` of the exploration half and `n_out` of the confirmation half.

    A town's share is 0.55 + a state x class shift + `effect` if drawn + noise, the same in
    every year. A confirmation town has share 1 if drawn and 0 if not, so one that entered
    would move every number. Returns (towns, panel, population) frames and the inside codes.
    """
    rng = np.random.default_rng(seed)
    inside = [code(i) for i in range(n_in)]
    outside = [code(100_000 + i) for i in range(n_out)] if leak else []
    sizes = (3_000, 8_000, 15_000, 30_000)
    shift = {(u, s): rng.normal(0.0, 0.08) for u in ("MG", "PA") for s in sizes}
    towns, rows, population = [], [], {}
    for cd in [*inside, *outside]:
        size = int(rng.choice(sizes))
        population[cd] = size
        n = int(rng.choice([0, 0, 0, 1, 1, 2]))
        draws = [int(e) for e in rng.choice(np.arange(1, 41), size=n, replace=False)]
        towns.append(town(cd, draws, other=bool(rng.random() < 0.1)))
        share = 0.55 + shift[(uf_of(cd), size)] + effect * bool(draws) + rng.normal(0.0, 0.15)
        share = float(np.clip(share, 0.02, 0.98))
        if cd in outside:
            share = 1.0 if draws else 0.0
        paid = cd in outside or rng.random() > 0.05  # some towns have no money in 2020-2024
        for year in range(2015, 2025):
            total = float(rng.uniform(50_000, 900_000))
            if year < 2020:
                rows.append(money(cd, year, 0.0, total))
            elif not paid:
                rows.append(money(cd, year, 0.0, 0.0))
            else:
                extra = float(rng.uniform(0, 50_000))
                rows.append(money(cd, year, share * total, (1 - share) * total, 0.0, extra))
    return (*frames(towns, rows, population), inside)


class Recording:
    """A store that passes every call on and keeps the paths it was asked for."""

    def __init__(self, inner):
        self.inner, self.asked = inner, []

    def __getattr__(self, name):
        method = getattr(self.inner, name)

        def call(path, *args, **kwargs):
            self.asked.append(str(path))
            return method(path, *args, **kwargs)

        return call


def make_store(tmp_path, towns, panel, population, inside):
    tmp_path.mkdir(parents=True, exist_ok=True)
    store = MemoryStore()
    amazon = [c for c in inside if c.startswith("15")] or ["1599999"]
    rest = [c for c in inside if not c.startswith("15")] or ["3199999"]
    store.create(EXPLORE_LIST, ("code_ibge\n" + "\n".join(amazon) + "\n").encode("utf-8"))
    store.create(EXPLORE_LIST_NON_AMAZON, ("code_ibge\n" + "\n".join(rest) + "\n").encode("utf-8"))
    for name, frame in (
        ("towns", towns),
        ("town_individual_amendments", panel),
        ("population", population),
    ):
        local = tmp_path / f"{name}.parquet"
        frame.write_parquet(local)
        store.create(PATHS[name], local)
    return Recording(store)


def run_main(tmp_path, towns, panel, population, inside):
    store = make_store(tmp_path, towns, panel, population, inside)
    out = main.run(store, PATHS, run_id="t")
    assert store.asked and not [p for p in store.asked if not p.startswith("data/derived/")]
    return out


def assert_same(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for key in a:
            assert_same(a[key], b[key])
    elif isinstance(a, float):
        assert a == pytest.approx(b, rel=1e-9, abs=1e-12)
    else:
        assert a == b


# --- Module surface


def test_gates_are_reused_not_copied():
    assert main.with_eligibility is main.lottery.with_eligibility
    assert main.split_counts is main.lottery.split_counts
    assert main.ELIGIBLE is main.lottery.ELIGIBLE
    assert main.ELIGIBLE_POP_MAX == main.lottery.ELIGIBLE_POP_MAX == 500_000
    assert main.ELIGIBLE_EXCLUDES_CAPITALS is True
    assert main.town_sums is main.pixshare.town_sums
    assert main.pop_class is main.pixshare.pop_class
    assert main.YEARS is main.pixshare.YEARS and list(main.YEARS) == [2020, 2021, 2022, 2023, 2024]
    assert main.BAR == main.lottery.BAR == main.pixshare.BAR == 0.04
    assert (main.RI_PERMUTATIONS, main.RI_SEED, main.EARLY_MAX) == (2000, 52, 20)
    source = (REPO / "explore" / "0052_audit_main.py").read_text(encoding="utf-8")
    assert "500_000" not in source and "is_capital" not in source


def test_no_path_outside_derived_is_accepted():
    with pytest.raises(SystemExit):
        main.run(MemoryStore(), PATHS | {"towns": "data/raw/cgu/audits/d/towns.parquet"})
    with pytest.raises(SystemExit):
        main.run(MemoryStore(), PATHS | {"population": "sealed/x/town_year.parquet"})


# --- The declared estimate


@pytest.mark.parametrize("seed", SEEDS)
def test_planted_effect_is_recovered(tmp_path, seed):
    towns, panel, population, inside = synth(seed, effect=-0.08)
    _, res = run_main(tmp_path, towns, panel, population, inside)
    c, pw = res["contrast"], res["power"]
    assert abs(c["b"] - (-0.08)) < 4 * c["se"]
    assert c["b"] < -0.03
    assert c["ci_low"] == pytest.approx(c["b"] - 1.959964 * c["se"])
    assert c["ci_high"] == pytest.approx(c["b"] + 1.959964 * c["se"])
    assert c["p"] == pytest.approx(math.erfc(abs(c["b"] / c["se"]) / math.sqrt(2)))
    assert pw["se"] == c["se"]
    assert pw["mde"] == pytest.approx(2.8016 * c["se"], rel=1e-4)
    assert pw["margin"] == pytest.approx(pw["mde"] / 0.04) and pw["bar"] == 0.04
    assert c["n_fit"] == c["n_drawn"] + c["n_never"] == res["counts"]["fit"]
    assert c["n_cells"] == 8 and c["dropped_single_kind"] == 0
    assert c["effect_share"] == pytest.approx(c["b"] / c["mean_never"])
    assert res["reading"] == main.reading(c["ci_low"], c["ci_high"])
    assert res["estimates"]["finite"] is True
    assert res["checks"] == {
        "rows_gap": 0,
        "rows_consistent": 1,
        "gate_count": res["counts"]["with_share"],
    }


@pytest.mark.parametrize("seed", SEEDS)
def test_b_and_hc1_se_match_a_hand_computation(tmp_path, seed):
    towns, panel, population, inside = synth(seed, effect=0.03, n_in=300)
    _, res = run_main(tmp_path, towns, panel, population, inside)
    table = table_of(towns, panel, population).filter(pl.col("share").is_not_null())
    cells = table[main.CELL].to_list()
    y, d = table["share"].to_numpy(), table["d"].to_numpy()
    y_w, d_w = y.copy(), d.copy()
    for cell in set(cells):
        at = np.array([c == cell for c in cells])
        y_w[at] -= y[at].mean()
        d_w[at] -= d[at].mean()
    b = float(d_w @ y_w / (d_w @ d_w))
    resid = y_w - b * d_w
    n, k = y.size, 1 + len(set(cells))  # the fixed effects count as parameters
    se = math.sqrt(n / (n - k) * float((d_w**2 * resid**2).sum()) / float(d_w @ d_w) ** 2)
    assert res["contrast"]["b"] == pytest.approx(b, rel=1e-8)
    assert res["contrast"]["se"] == pytest.approx(se, rel=1e-6)
    assert res["reported"]["randomisation"]["b"] == pytest.approx(b, rel=1e-8)


@pytest.mark.parametrize(
    ("low", "high", "expected"),
    [
        (0.05, 0.09, "supports"),
        (-0.09, -0.05, "supports"),
        (-0.03, 0.03, "against"),
        (-0.039, 0.039, "against"),
        (0.01, 0.06, "undecided"),
        (-0.06, -0.01, "undecided"),
        (-0.05, 0.05, "undecided"),
        (0.04, 0.08, "undecided"),  # touching the bar is not outside it
        (-0.04, 0.03, "undecided"),  # touching the bar is not inside it
        (float("nan"), 0.03, "undecided"),
    ],
)
def test_reading_at_the_three_cases(low, high, expected):
    assert main.reading(low, high) == expected


def test_reading_follows_the_interval_in_results(monkeypatch):
    towns, panel, population, _ = synth(1, n_in=200)
    real = main.fit_block

    def fake(b, se):
        def fit(table, dep, terms=("d",), cell=main.CELL, *, strict=False):
            out = real(table, dep, terms, cell, strict=strict)
            return out | {"b": b, "se": se} if strict else out

        return fit

    for b, se, expected, side in (
        (-0.10, 0.01, "supports", "negative"),
        (0.10, 0.01, "supports", "positive"),
        (0.0, 0.01, "against", "spans_zero"),
        (-0.03, 0.03, "undecided", "spans_zero"),
        (-0.02, 0.005, "against", "negative"),
    ):
        monkeypatch.setattr(main, "fit_block", fake(b, se))
        res = built(towns, panel, population)
        assert res["reading"] == expected and res["contrast"]["side"] == side
        assert res["power"]["mde"] == pytest.approx(2.8016 * se, rel=1e-4)


# --- The sample


@pytest.mark.parametrize("seed", SEEDS)
def test_confirmation_towns_never_enter(tmp_path, seed):
    towns, panel, population, inside = synth(seed, effect=-0.05, n_in=300, leak=True)
    assert towns.height == 360 and panel["cd_ibge"].n_unique() == 360
    store = make_store(tmp_path / "a", towns, panel, population, inside)
    half = main.exploration_municipalities(store, national=True)
    for name, reader in (
        ("towns", main.read_towns),
        ("town_individual_amendments", main.read_panel),
        ("population", main.read_population),
    ):
        frame = reader(tmp_path / "a" / f"{name}.parquet", half)
        assert set(frame["cd_ibge"].to_list()) == set(inside), name
    _, with_them = run_main(tmp_path / "b", towns, panel, population, inside)
    keep = pl.col("cd_ibge").is_in(inside)
    _, without = run_main(
        tmp_path / "c", towns.filter(keep), panel.filter(keep), population.filter(keep), inside
    )
    assert_same(with_them, without)
    assert with_them["counts"]["towns"] == 300


def test_eligibility_and_money_define_the_sample():
    base = [town(code(i), [3] if i % 3 == 0 else []) for i in range(40)]
    population = {code(i): 10_000 for i in range(40)}
    rows = [money(code(i), 2021, 100.0 + i, 300.0) for i in range(40)]
    extra = [
        town("3190001", [5], capital=True),  # a capital
        town("3190002", [5]),  # above the cap
        town("3190003", [5]),  # no population on file
        town("3190004", [5]),  # eligible, money only before 2020 and after 2024
        town("3190005", []),  # eligible, refunds only: the sum is floored at 0
    ]
    population |= {"3190001": 9_000, "3190002": 500_001, "3190004": 10_000, "3190005": 10_000}
    rows += [money(cd, 2022, 50.0, 50.0) for cd in ("3190001", "3190002", "3190003")]
    rows += [money("3190004", 2019, 0.0, 80.0), money("3190004", 2025, 80.0, 0.0)]
    rows += [money("3190005", 2022, -10.0, -5.0)]
    res = built(*frames(base + extra, rows, population))
    n = res["counts"]
    assert (n["towns"], n["eligible"], n["with_share"]) == (45, 42, 40)
    assert (n["no_share_drawn"], n["no_share_never"]) == (1, 1)
    assert n["fit"] == 40 and res["contrast"]["n_drawn"] == 14
    assert res["reported"]["has_share"]["n_known"] == 42
    assert res["checks"]["rows_gap"] == 0 and res["checks"]["rows_consistent"] == 1


def test_share_is_the_gates_share_and_cells_are_state_by_class():
    towns, panel, population, _ = synth(2, n_in=80)
    table = table_of(towns, panel, population)
    gate_table = main.pixshare.town_sums(panel, table.select("cd_ibge"), "gov")
    assert table["share"].to_list() == gate_table["share"].to_list()
    assert 0 < table["share"].null_count() < 20
    table = table.filter(pl.col("share").is_not_null())
    row = table.row(0, named=True)
    assert row["cell"] == f"{row['uf']}|{main.pixshare.pop_class(row['population'])}"
    for year in main.YEARS:  # the same share in every year, by construction
        assert table[f"share_{year}"].to_numpy() == pytest.approx(table["share"].to_numpy())
    pre = panel.filter((pl.col("cd_ibge") == row["cd_ibge"]) & (pl.col("year") < 2020))
    assert row["ln_pre_pc"] == pytest.approx(math.log1p(pre["gov_other"].sum() / row["population"]))
    assert row["ln_pix_pc"] == pytest.approx(math.log1p(row["pix"] / row["population"]))


def test_single_kind_cells_are_dropped_and_counted():
    towns, rows, population = [], [], {}
    for i in range(60):  # two cells with both kinds
        cd = f"31{i:05d}"
        towns.append(town(cd, [2] if i % 3 == 0 else []))
        population[cd] = 4_000 if i % 2 else 30_000
        rows.append(money(cd, 2022, 10.0 + i, 90.0))
    for i in range(7):  # a state where every town was drawn
        cd = f"15{i:05d}"
        towns.append(town(cd, [9, 30]))
        population[cd] = 4_000
        rows.append(money(cd, 2022, 99.0, 1.0))
    for i in range(5):  # a population class where no town was drawn
        cd = f"31{900 + i:05d}"
        towns.append(town(cd, []))
        population[cd] = 80_000
        rows.append(money(cd, 2022, 0.0, 100.0))
    res = built(*frames(towns, rows, population))
    c = res["contrast"]
    assert c["dropped_single_kind"] == res["counts"]["dropped_single_kind"] == 12
    assert c["cells_dropped"] == 2 and c["n_cells"] == 2
    assert c["n_known"] == 72 and c["n_fit"] == 60 and c["n_drawn"] == 20
    assert res["checks"]["rows_gap"] == 0 and res["checks"]["gate_count"] == 72
    kept = pl.col("cd_ibge").str.starts_with("31") & (pl.col("cd_ibge") < "3100900")
    towns_f, panel_f, pop_f = frames(towns, rows, population)
    only = built(towns_f.filter(kept), panel_f.filter(kept), pop_f.filter(kept))
    assert c["b"] == pytest.approx(only["contrast"]["b"], rel=1e-9)
    assert c["se"] == pytest.approx(only["contrast"]["se"], rel=1e-9)
    assert res["reported"]["randomisation"]["n"] == 60
    assert "(counts.dropped_single_kind) 12, in 2 cells" in main.summarize(res, "t")


def test_no_cell_with_both_kinds_stops_the_run():
    towns = [town(f"31{i:05d}", [1]) for i in range(10)]
    rows = [money(f"31{i:05d}", 2022, 10.0, 90.0 + i) for i in range(10)]
    with pytest.raises(main.MainError):
        built(*frames(towns, rows, {f"31{i:05d}": 4_000 for i in range(10)}))


# --- Reported lines


@pytest.mark.parametrize("seed", SEEDS)
def test_reported_blocks(tmp_path, seed):
    towns, panel, population, inside = synth(seed, effect=-0.05)
    summary, res = run_main(tmp_path, towns, panel, population, inside)
    rep, c = res["reported"], res["contrast"]
    assert set(res) == TOP_KEYS and set(rep) == REPORTED_KEYS
    for name in REPORTED_KEYS - {"dose", "timing", "by_year", "randomisation"}:
        block = rep[name]
        assert block.get("error") is None, name
        assert math.isfinite(block["b"]) and block["se"] > 0 and block["n_fit"] > 0, name
    assert rep["ln_population"]["n_cells"] == 2  # state fixed effects
    assert abs(rep["ln_population"]["b"]) < 4 * rep["ln_population"]["se"]
    assert abs(rep["pre_pix_reais_pc"]["b"]) < 4 * rep["pre_pix_reais_pc"]["se"]
    assert rep["pix_reais_pc"]["b"] < 0 < rep["other_reais_pc"]["b"]
    assert set(rep["dose"]["terms"]) == {"once", "twice_plus"}
    assert set(rep["timing"]["terms"]) == {"early", "late"}
    for block in (rep["dose"], rep["timing"]):
        assert sum(t["n"] for t in block["terms"].values()) == c["n_drawn"]
        for term in block["terms"].values():
            assert abs(term["b"] - (-0.05)) < 4 * term["se"] and term["n"] > 0
    assert list(rep["by_year"]) == ["2020", "2021", "2022", "2023", "2024"]
    for block in rep["by_year"].values():  # the same share every year
        assert block["b"] == pytest.approx(c["b"], rel=1e-6)
    other = res["counts"]["drawn_in_other_edition"] + res["counts"]["never_in_other_edition"]
    assert other > 0 and rep["no_other_edition"]["n_known"] == c["n_known"] - other
    ri = rep["randomisation"]
    assert (ri["permutations"], ri["seed"], ri["n"]) == (2000, 52, c["n_fit"])
    assert ri["b"] == pytest.approx(c["b"], rel=1e-8)
    assert ri["p"] == pytest.approx((1 + ri["n_extreme"]) / 2001)
    assert ri["p"] < 0.05
    json.dumps(res)
    assert all("." not in key for key in _keys(res))
    assert summary.startswith("# 0052_audit_main, run t")
    for text in (
        "eligibility rule is an assumption",
        "Draw 036 is incomplete",
        "Senators' individual amendments are mixed in",
        "5 to 21 years older than the money",
        "choose the instrument",
        "Only b is tested",
        "Nothing on the exploration half is a finding",
        "Nothing under data/raw/ was read",
        "(checks.rows_gap): 0",
        "(estimates.finite): True",
    ):
        assert text in summary


def _keys(value):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield key
            yield from _keys(inner)


@pytest.mark.parametrize("seed", SEEDS)
def test_randomisation_p_is_deterministic(seed):
    towns, panel, population, _ = synth(seed, n_in=300)
    table = table_of(towns, panel, population)
    sample = table.filter(pl.col("share").is_not_null())
    first = main.randomisation_p(sample)
    assert main.randomisation_p(sample) == first
    shuffled = sample.sample(fraction=1.0, shuffle=True, seed=seed)
    assert main.randomisation_p(shuffled) == first
    assert 0 < first["p"] <= 1 and first["n_extreme"] == round(first["p"] * 2001 - 1)
    assert main.randomisation_p(sample, permutations=200, seed=7) == main.randomisation_p(
        sample, permutations=200, seed=7
    )
    again = built(towns, panel, population)["reported"]["randomisation"]
    assert again["b"] == pytest.approx(first["b"], rel=1e-9)  # sums can move the last digit
    assert (again["p"], again["n_extreme"], again["n"]) == (
        first["p"],
        first["n_extreme"],
        first["n"],
    )


def test_randomisation_p_is_uniform_enough_under_no_effect():
    small = [main.randomisation_p(_sample(seed), permutations=200)["p"] < 0.1 for seed in range(40)]
    assert sum(small) <= 12  # about 4 expected


def _sample(seed):
    towns, panel, population, _ = synth(seed, n_in=200)
    table = table_of(towns, panel, population)
    return table.filter(pl.col("share").is_not_null())


# --- estimates.finite


def test_finite_false_when_the_declared_se_is_not_finite(monkeypatch):
    towns, panel, population, _ = synth(1, n_in=200)
    real = main.fit_block

    def broken(table, dep, terms=("d",), cell=main.CELL, *, strict=False):
        out = real(table, dep, terms, cell, strict=strict)
        return out | {"se": float("nan")} if strict else out

    monkeypatch.setattr(main, "fit_block", broken)
    res = built(towns, panel, population)
    assert res["estimates"]["finite"] is False
    assert res["power"]["mde"] is None and res["reading"] == "undecided"


def test_finite_stays_true_when_only_a_reported_fit_fails(monkeypatch):
    towns, panel, population, _ = synth(1, n_in=200)
    real = main._feols

    def flaky(rows, formula):
        if "once" in formula:
            raise RuntimeError("boom")
        return real(rows, formula)

    monkeypatch.setattr(main, "_feols", flaky)
    res = built(towns, panel, population)
    dose = res["reported"]["dose"]
    assert dose["error"] == "RuntimeError" and dose["terms"]["once"]["b"] is None
    assert dose["n_fit"] > 0 and res["estimates"]["finite"] is True
    assert "error: RuntimeError" in main.summarize(res, "t")
