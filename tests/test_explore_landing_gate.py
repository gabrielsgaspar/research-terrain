"""Tests for explore/0049_landing_gate.py, on frames built here (idea 0049, campaign step s5)."""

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
    "landing_gate", REPO / "explore" / "0049_landing_gate.py"
)
gate = importlib.util.module_from_spec(SPEC)
sys.modules["landing_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
IN_A, IN_B = "1500107", "3550308"  # one in each exploration list
OUT = "1100015"  # in neither list
KEYS = [
    "thresholds",
    "coverage",
    "power",
    "labels",
    "labels_rest",
    "labels_by_class",
    "timing",
    "plans",
    "omega",
    "estimates",
]
POWER_KEYS = {
    "n",
    "towns",
    "states",
    "rows_pix",
    "towns_pix",
    "rows_by_year",
    "n_fit",
    "se",
    "mde",
    "mde_nominal",
    "margin",
    "mde_diff",
    "mde_leads",
}
LATE_VALUES = [
    "w",
    "c",
    "o",
    "v_all",
    "n_all",
    "n_w",
    "n_c",
    "n_o",
    "w_pc",
    "c_pc",
    "o_pc",
    "all_pc",
]


# --- Inputs


def months(first=201501, last=202606):
    out = []
    y, m = divmod(first, 100)
    while y * 100 + m <= last:
        out.append(y * 100 + m)
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return out


def payments_frame(rows):
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "ym": pl.Int64,
            "pix": pl.Float64,
            "pix_pc": pl.Float64,
            "tied_pc": pl.Float64,
        },
    )


def commitments_frame(rows):
    schema = {"cd_ibge": pl.Utf8, "uf": pl.Utf8, "ym": pl.Int64}
    schema |= {c: pl.Float64 for c in LATE_VALUES}
    return pl.DataFrame(rows, schema=schema)


def commit_row(town, ym, uf="MG", w_pc=1.0, c_pc=2.0):
    row = {"cd_ibge": town, "uf": uf, "ym": ym}
    row |= {c: 1.0 for c in LATE_VALUES}
    row |= {"w_pc": w_pc, "c_pc": c_pc}
    return row


def towns_frame(rows):
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "omega": pl.Float64,
            "omega_from": pl.Utf8,
            "w_1519": pl.Float64,
            "c_1519": pl.Float64,
        },
    )


def town(cd, uf="MG", omega=0.5, source="town"):
    return {
        "cd_ibge": cd,
        "uf": uf,
        "omega": omega,
        "omega_from": source,
        "w_1519": 1.0,
        "c_1519": 1.0,
    }


def state_year_frame(rows):
    schema = {"uf": pl.Utf8, "year": pl.Int64, "towns": pl.Int64, "town_months": pl.Int64}
    schema |= {c: pl.Float64 for c in ("v_w", "v_c", "v_o")}
    schema |= {c: pl.Int64 for c in ("n_w", "n_c", "n_o")}
    return pl.DataFrame(rows, schema=schema)


def sy_row(uf, year, v_w=20.0, v_c=70.0, v_o=10.0):
    return {
        "uf": uf,
        "year": year,
        "towns": 5,
        "town_months": 50,
        "v_w": v_w,
        "v_c": v_c,
        "v_o": v_o,
        "n_w": 2,
        "n_c": 7,
        "n_o": 1,
    }


def labels_frame(rows):
    return pl.DataFrame(
        rows,
        schema={
            "uf": pl.Utf8,
            "label": pl.Utf8,
            "mode_class": pl.Utf8,
            "both_words": pl.Boolean,
            "n_empenhos": pl.Int64,
            "town_months": pl.Int64,
            "first_year": pl.Int64,
            "last_year": pl.Int64,
        },
    )


def label_row(uf, label, cls, n, both=False):
    return {
        "uf": uf,
        "label": label,
        "mode_class": cls,
        "both_words": both,
        "n_empenhos": n,
        "town_months": 1,
        "first_year": 2015,
        "last_year": 2025,
    }


def plans_frame(rows):
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "plan_year": pl.Int64,
            "plan_status": pl.Utf8,
            "recipient": pl.Utf8,
            "value": pl.Float64,
            "value_current": pl.Float64,
            "category": pl.Utf8,
        },
    )


def plan(cd, value, current, year=2022, status="CIENTE", recipient="municipality", cat="a"):
    return {
        "cd_ibge": cd,
        "plan_year": year,
        "plan_status": status,
        "recipient": recipient,
        "value": value,
        "value_current": current,
        "category": cat,
    }


def synth(seed, n_towns=30):
    """A random panel of towns in the lists (plus one outside), two states, 2015-01 to 2026-06."""
    rng = np.random.default_rng(seed)
    codes = [f"15{i:05d}" for i in range(n_towns)]
    full = [*codes, OUT]
    pay, com, towns = [], [], []
    for i, cd in enumerate(full):
        uf = "MG" if i % 2 == 0 else "SP"
        towns.append(town(cd, uf, omega=float(rng.uniform(0.1, 0.9))))
        for ym in months():
            pix = float(rng.exponential(50.0)) if rng.random() < 0.3 and ym >= 202001 else 0.0
            pay.append(
                {
                    "cd_ibge": cd,
                    "uf": uf,
                    "ym": ym,
                    "pix": pix,
                    "pix_pc": pix / 100.0,
                    "tied_pc": float(rng.exponential(0.2)),
                }
            )
            if ym <= 202512 and rng.random() < 0.95:
                com.append(
                    commit_row(cd, ym, uf, float(rng.uniform(0, 3)), float(rng.uniform(0, 3)))
                )
    sy = [sy_row(uf, y) for uf in ("MG", "SP") for y in range(2015, 2026)]
    labels = [label_row(uf, f"L{j}", "WCO"[j % 3], 10 + j) for uf in ("MG", "SP") for j in range(5)]
    plans = [plan(cd, 100.0, 30.0) for cd in codes[:10]]
    return {
        "payments": payments_frame(pay),
        "commitments": commitments_frame(com),
        "towns": towns_frame(towns),
        "labels": labels_frame(labels),
        "state_year": state_year_frame(sy),
        "plans": plans_frame(plans),
    }


def store_with(tables, tmp_path, monkeypatch):
    tmp_path.mkdir(parents=True, exist_ok=True)
    store = MemoryStore()
    extra = [f"15{i:05d}" for i in range(60)]
    amazon = "code_ibge\n" + "".join(f"{c}\n" for c in [IN_A, *extra[::2]])
    rest = "code_ibge\n" + "".join(f"{c}\n" for c in [IN_B, *extra[1::2]])
    store.create(EXPLORE_LIST, amazon.encode("utf-8"))
    store.create(EXPLORE_LIST_NON_AMAZON, rest.encode("utf-8"))
    manifests = tmp_path / "manifests"
    manifests.mkdir()
    remote = {}
    for name, frame in tables.items():
        local = tmp_path / f"{name}_src.parquet"
        frame.write_parquet(local)
        remote[name] = f"data/derived/{name}/h/{name}.parquet"
        store.create(remote[name], local)
    panel = {"files": [{"path": remote[n]} for n in tables if n != "plans"]}
    plans = {"files": [{"path": remote["plans"]}, {"path": "sealed/x/plans.parquet"}]}
    (manifests / "pix_landing_panel.json").write_text(json.dumps(panel), encoding="utf-8")
    (manifests / "transferegov_pix_plans.json").write_text(json.dumps(plans), encoding="utf-8")
    monkeypatch.setattr(gate, "MANIFESTS", manifests)
    return store


def run(tables, tmp_path, monkeypatch):
    return gate.run(store_with(tables, tmp_path, monkeypatch))


def design_g(data):
    """The pieces of the gate computed from a `synth` dict already restricted to its towns."""
    kept, _, _ = gate.kept_states(data["state_year"], data["towns"])
    design = gate.design_towns(data["towns"], kept)
    pay = data["payments"]
    early = data["commitments"].filter(pl.col("ym") <= 201912)
    late = data["commitments"].filter(pl.col("ym") >= 202001)
    terms = gate.payment_terms(pay.join(design.select("cd_ibge"), on="cd_ibge", how="semi"))
    return design, terms, early, late, gate.placebo_rows(terms, design, early, late)


# --- Tests


def test_rows_of_a_town_outside_the_lists_are_dropped(tmp_path, monkeypatch):
    data = synth(1, n_towns=6)
    _, results = run(data, tmp_path, monkeypatch)
    assert results["coverage"]["design_towns"] == 6  # OUT is not counted
    assert results["plans"]["n"] == 6  # the six plans of in-list towns
    half = frozenset(f"15{i:05d}" for i in range(6))
    assert OUT not in set(gate.restrict(data["payments"], half)["cd_ibge"])
    assert set(gate.restrict(data["payments"], half)["cd_ibge"]) == set(half)


def test_the_kept_state_rule_by_hand():
    rows = []
    for uf in ("AA", "BB", "CC", "DD", "EE", "FF", "GG"):
        rows += [sy_row(uf, y) for y in range(2019, 2026)]
    rows = [r for r in rows if r["uf"] != "EE"]  # EE: no row in 2019-2025 below
    rows += [sy_row("EE", 2018)]
    for r in rows:
        if r["uf"] == "BB" and r["year"] == 2021:
            r.update(v_w=0.5, v_c=89.5, v_o=10.0)  # w_share 0.005
        if r["uf"] == "CC" and r["year"] == 2022:
            r.update(v_w=5.0, v_c=4.0, v_o=91.0)  # wc_share 0.09
        if r["uf"] == "FF" and r["year"] == 2020:
            r.update(v_w=0.0, v_c=0.0, v_o=0.0)  # total not above 0: null shares fail
        if r["uf"] == "GG" and r["year"] == 2016:
            pass
    rows += [sy_row("GG", 2016, v_w=0.0, v_c=0.0, v_o=100.0)]  # before 2019: changes nothing
    towns = towns_frame(
        [
            town("1", "AA"),
            town("2", "BB"),
            town("3", "CC"),
            town("4", "DD", omega=None, source="none"),
            town("5", "EE"),
            town("6", "FF"),
            town("7", "GG"),
        ]
    )
    kept, detail, table = gate.kept_states(state_year_frame(rows), towns)
    assert kept == ["AA", "GG"]
    assert detail["BB"]["kept"] is False and detail["BB"]["min_w_share"] == pytest.approx(0.005)
    assert detail["CC"]["kept"] is False and detail["CC"]["min_wc_share"] == pytest.approx(0.09)
    assert detail["DD"]["kept"] is False and detail["DD"]["towns_with_omega"] == 0
    assert detail["EE"]["kept"] is False and detail["EE"]["years"] == 0
    assert detail["FF"]["kept"] is False and detail["FF"]["min_wc_share"] is None
    assert detail["AA"] == {
        "kept": True,
        "years": 7,
        "min_wc_share": pytest.approx(0.9),
        "min_w_share": pytest.approx(0.2),
        "towns_with_omega": 1,
    }
    assert all(set(r) >= {"uf", "year", "wc_share", "w_share"} for r in table)
    assert len(table) == len(rows)


def test_payment_terms_by_hand():
    rows = [
        {
            "cd_ibge": IN_A,
            "uf": "MG",
            "ym": ym,
            "pix": 0.0,
            "pix_pc": float((ym // 100) * 12 + ym % 100),
            "tied_pc": float(((ym // 100) * 12 + ym % 100) * 10),
        }
        for ym in months(201501, 202612)
    ]
    terms = gate.payment_terms(payments_frame(rows))

    def value(ym, col):
        return terms.filter(pl.col("ym") == ym)[col].item()

    def mi(ym):
        return float((ym // 100) * 12 + ym % 100)

    assert value(202103, "p_0") == mi(202103)
    assert value(202103, "p_8") == mi(202007)
    assert value(202103, "p_m3") == mi(202106)
    assert value(202101, "p_2") == mi(202011)  # across a year end
    assert value(202103, "t_8") == 10 * mi(202007)
    assert value(202101, "t_m3") == 10 * mi(202104)
    assert value(201501, "p_1") is None  # before the panel
    assert gate.P_TERMS[:4] == ["p_m3", "p_m2", "p_m1", "p_0"] and len(gate.T_TERMS) == 12


def test_towns_pix_by_hand():
    towns = towns_frame([town(IN_A, "MG"), town(IN_B, "MG"), town("1500131", "ZZ")])
    kept = ["MG"]
    design = gate.design_towns(towns, kept)
    assert set(design["cd_ibge"]) == {IN_A, IN_B}

    def pay(cd, ym, pix, uf="MG"):
        return {"cd_ibge": cd, "uf": uf, "ym": ym, "pix": pix, "pix_pc": pix, "tied_pc": 0.0}

    payments = payments_frame(
        [
            pay(IN_A, 202103, 5.0),  # reports: counted
            pay(IN_B, 202104, 5.0),  # does not report in that month
            pay(IN_B, 202105, 0.0),
            pay("1500131", 202103, 5.0, "ZZ"),  # state not kept
            pay(IN_A, 202601, 5.0),  # outside the fit months
        ]
    )
    reporting = pl.DataFrame(
        {
            "cd_ibge": [IN_A, IN_B, "1500131", IN_A],
            "ym": [202103, 202105, 202103, 202601],
        },
        schema={"cd_ibge": pl.Utf8, "ym": pl.Int64},
    )
    got = gate.treatment_coverage(payments, design, reporting)
    assert got["towns_pix"] == 1
    assert got["fit_rows_by_year"]["2021"] == 2
    assert got["towns_by_year"]["2021"] == 2
    assert got["pix_months_by_year"]["2021"] == 1
    assert set(got["pix_months_by_year"]) == {str(y) for y in range(2020, 2026)}


def test_g_and_ystar_by_hand():
    rows = [
        {
            "cd_ibge": IN_A,
            "uf": "MG",
            "ym": ym,
            "pix": 1.0,
            "pix_pc": float(ym % 7),
            "tied_pc": float(ym % 5),
        }
        for ym in months()
    ]
    terms = gate.payment_terms(payments_frame(rows))
    design = pl.DataFrame(
        {"cd_ibge": [IN_A], "uf": ["MG"], "omega": [0.25]},
        schema={"cd_ibge": pl.Utf8, "uf": pl.Utf8, "omega": pl.Float64},
    )
    early = commitments_frame(
        [
            commit_row(IN_A, 201705, w_pc=8.0, c_pc=4.0),
            commit_row(IN_A, 201706, w_pc=None, c_pc=4.0),  # null w_pc: no row
            # 201707 is missing: no row 60 months before 202207
        ]
    ).select(gate.EARLY_COLUMNS)
    reporting = pl.DataFrame(
        {"cd_ibge": [IN_A, IN_A, IN_A, IN_A], "ym": [202205, 202206, 202207, 202301]},
        schema={"cd_ibge": pl.Utf8, "ym": pl.Int64},
    )
    g = gate.placebo_rows(terms, design, early, reporting)
    assert g["ym"].to_list() == [202205]  # 202206 null w_pc, 202207 no row, 202301 no row
    assert g["ystar"].item() == pytest.approx(0.75 * 8.0 - 0.25 * 4.0)  # no factor applied
    assert g["sm"].item() == "MG_202205"
    # 202205 reports but the town does not report in 202204 (not listed): not in G either
    early2 = commitments_frame([commit_row(IN_A, 201704), commit_row(IN_A, 201705)]).select(
        gate.EARLY_COLUMNS
    )
    g2 = gate.placebo_rows(terms, design, early2, reporting)
    assert g2["ym"].to_list() == [202205]


def _own_se(g):
    """SE of the sum of p_0..p_8 from pyfixest's own `vcov` of the same fit."""
    import pyfixest as pf

    model = pf.feols(gate.FORMULA, data=g, vcov={"CRV1": "cd_ibge"})
    names = list(model._coefnames)
    v = np.asarray(model._vcov)
    idx = [names.index(t) for t in gate.P_MAIN]
    return math.sqrt(float(v[np.ix_(idx, idx)].sum()))


@pytest.mark.parametrize("seed", SEEDS)
def test_power_se_is_the_se_of_the_sum_from_pyfixests_vcov(seed):
    data = synth(seed, n_towns=20)
    _, _, _, _, g = design_g(data)
    assert g.height > 0
    block = gate.power_block(g)
    assert "error" not in block
    assert block["se"] == pytest.approx(_own_se(g), rel=1e-6)
    z = z_multiplier()
    assert block["mde"] == pytest.approx(z * 1.33 * block["se"])
    assert block["mde_nominal"] == pytest.approx(z * block["se"])
    assert block["margin"] == pytest.approx(block["mde"] / 0.10)
    assert block["n"] == g.height and 0 < block["n_fit"] <= block["n"]
    assert set(block) == POWER_KEYS  # no key holds a coefficient
    assert block["mde_diff"] is not None and block["mde_leads"] is not None


@pytest.mark.parametrize("seed", SEEDS)
def test_changing_commitment_values_of_2020_or_later_changes_nothing(seed, tmp_path, monkeypatch):
    data = synth(seed, n_towns=12)
    base = run(data, tmp_path / "a", monkeypatch)
    rng = np.random.default_rng(seed + 100)
    com = data["commitments"]
    late = pl.col("ym") >= 202001
    changed = com.with_columns(
        [
            pl.when(late)
            .then(
                pl.Series(rng.uniform(-1e6, 1e6, com.height)).map_elements(
                    lambda v: None if v < -5e5 else v, return_dtype=pl.Float64
                )
            )
            .otherwise(pl.col(c))
            .alias(c)
            for c in LATE_VALUES
        ]
    )
    assert not changed.equals(com)
    other = run({**data, "commitments": changed}, tmp_path / "b", monkeypatch)
    assert json.dumps(other[1], sort_keys=True) == json.dumps(base[1], sort_keys=True)
    assert other[0] == base[0]


def test_late_commitments_are_read_with_two_columns_only(tmp_path):
    data = synth(1, n_towns=3)
    local = tmp_path / "c.parquet"
    data["commitments"].write_parquet(local)
    half = frozenset(f"15{i:05d}" for i in range(3))
    late = gate.read_commitments_late(local, half)
    assert late.columns == ["cd_ibge", "ym"] and late["ym"].min() == 202001
    early = gate.read_commitments_early(local, half)
    assert early.columns == ["cd_ibge", "ym", "w_pc", "c_pc"] and early["ym"].max() == 201912
    assert OUT not in set(early["cd_ibge"])
    source = (REPO / "explore" / "0049_landing_gate.py").read_text(encoding="utf-8")
    assert "exploration_municipalities(store, national=True)" in source
    assert "restrict(" in source and "fepois" not in source and ".coef(" not in source


@pytest.mark.parametrize("seed", SEEDS)
def test_mde_99_without_pix_or_without_rows_and_finite_stays_true(seed, tmp_path, monkeypatch):
    data = synth(seed, n_towns=8)
    no_pix = data["payments"].with_columns(pix=pl.lit(0.0), pix_pc=pl.lit(0.0))
    _, results = run({**data, "payments": no_pix}, tmp_path / "a", monkeypatch)
    assert results["power"]["mde"] == 99.0 and results["power"]["se"] == 99.0
    assert results["power"]["mde_nominal"] == 99.0 and results["power"]["error"]
    assert results["coverage"]["towns_pix"] == 0
    assert results["estimates"]["finite"] is True
    early_only = data["commitments"].filter(pl.col("ym") <= 201912)
    _, results = run({**data, "commitments": early_only}, tmp_path / "b", monkeypatch)
    assert results["power"]["n"] == 0 and results["power"]["mde"] == 99.0
    assert results["power"]["error"] == "G is empty"
    assert results["estimates"]["finite"] is True


def test_finite_is_false_for_a_variance_that_is_not_finite(monkeypatch):
    names = list(gate.P_TERMS)
    v = np.eye(len(names))
    assert gate.se_from_vcov(v, names)["se"] == pytest.approx(3.0)  # sqrt of 9 ones
    v[2, 2] = np.nan
    assert gate.se_from_vcov(v, names) is None
    data = synth(1, n_towns=6)
    _, _, _, _, g = design_g(data)
    monkeypatch.setattr(gate, "fit_vcov", lambda _g: (v, names, 10))
    block = gate.power_block(g)
    assert block["se"] is None and block["mde"] is None
    assert gate.finite({"states_kept": 5, "towns_pix": 700, "se": None, "mde": None}) is False
    assert gate.finite({"states_kept": 5, "towns_pix": 700, "se": 0.1, "mde": 99.0}) is True


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key(seed, tmp_path, monkeypatch):
    data = synth(seed, n_towns=16)
    summary, results = run(data, tmp_path, monkeypatch)
    assert sorted(results) == sorted(KEYS) and all("." not in k for k in results)
    assert results["coverage"]["states_kept"] == 2
    assert results["coverage"]["towns_pix"] > 0
    assert math.isfinite(results["power"]["se"]) and results["power"]["mde"] != 99.0
    assert results["estimates"]["finite"] is True
    assert set(results["power"]) == POWER_KEYS
    assert set(results["timing"]) == {"share_by_calendar_month", "top_month_share_by_year"}
    assert "exploration half only" in summary
    assert "no town's commitment values of 2020 or later were read" in summary.lower()
    assert "coefficients are not written" in summary and "Nothing here is a finding" in summary
    json.dumps(results, allow_nan=False)


def test_labels_timing_plans_and_omega_by_hand():
    rows = [label_row("MG", f"L{i:03d}", "C", 1000 - i) for i in range(65)]
    rows += [label_row("MG", "WAIVER", "W", 5000, both=True), label_row("SP", "X", "O", 3)]
    top, rest, by_class = gate.labels_block(labels_frame(rows))
    assert len(top["MG"]) == 60 and top["MG"][0]["label"] == "WAIVER"
    assert top["MG"][0]["both_words"] is True
    assert rest["MG"]["labels"] == 6
    kept_total = sum(r["n_empenhos"] for r in top["MG"])
    all_total = sum(1000 - i for i in range(65)) + 5000
    assert rest["MG"]["n_empenhos"] == all_total - kept_total
    assert by_class["MG"]["W"] == pytest.approx(5000 / all_total)
    assert by_class["SP"] == {"W": 0.0, "C": 0.0, "O": 1.0}

    design = pl.DataFrame(
        {"cd_ibge": [IN_A], "uf": ["MG"], "omega": [0.2]},
        schema={"cd_ibge": pl.Utf8, "uf": pl.Utf8, "omega": pl.Float64},
    )
    pay = payments_frame(
        [
            {"cd_ibge": IN_A, "uf": "MG", "ym": 202001, "pix": 30.0, "pix_pc": 0.0, "tied_pc": 0},
            {"cd_ibge": IN_A, "uf": "MG", "ym": 202002, "pix": 10.0, "pix_pc": 0.0, "tied_pc": 0},
            {"cd_ibge": IN_A, "uf": "MG", "ym": 202101, "pix": 60.0, "pix_pc": 0.0, "tied_pc": 0},
            {"cd_ibge": IN_B, "uf": "MG", "ym": 202101, "pix": 9e9, "pix_pc": 0.0, "tied_pc": 0},
            {"cd_ibge": IN_A, "uf": "MG", "ym": 202607, "pix": 9e9, "pix_pc": 0.0, "tied_pc": 0},
        ]
    )
    tm = gate.timing_block(pay, design)
    assert tm["share_by_calendar_month"]["1"] == pytest.approx(90 / 100)
    assert tm["share_by_calendar_month"]["2"] == pytest.approx(10 / 100)
    assert tm["share_by_calendar_month"]["3"] == 0.0
    assert tm["top_month_share_by_year"]["2020"] == pytest.approx(30 / 40)
    assert tm["top_month_share_by_year"]["2021"] == pytest.approx(1.0)
    assert tm["top_month_share_by_year"]["2022"] is None

    plans = plans_frame(
        [
            plan(IN_A, 100.0, 30.0, cat="x"),  # ratio 0.30: counts
            plan(IN_A, 100.0, 31.0, cat="y"),  # 0.31: does not
            plan(IN_A, 100.0, 30.0, status="IMPEDIDO"),  # left out
            plan(IN_A, 100.0, 30.0, recipient="state"),  # left out
            plan(IN_A, 100.0, 30.0, year=2019),  # left out
            plan(IN_A, 0.0, 0.0),  # value not above 0
            plan(IN_B, 100.0, 30.0),  # not a design town
        ]
    )
    pb = gate.plans_block(plans, design)
    assert pb["n"] == 2
    assert pb["value_share_by_category"] == {"x": 0.5, "y": 0.5}
    assert pb["value_share_current"] == pytest.approx(61 / 200)
    assert pb["share_current_30"] == pytest.approx(0.5)

    towns = towns_frame(
        [town(f"{i}", omega=i / 10, source="town" if i < 4 else "state") for i in range(1, 6)]
    )
    ob = gate.omega_block(towns, towns.select("cd_ibge", "uf", "omega"))
    assert ob["towns_by_omega_from"] == {"state": 2, "town": 3}
    assert ob["p50"] == pytest.approx(0.3)
    assert ob["p10"] == pytest.approx(0.14) and ob["p90"] == pytest.approx(0.46)


def test_paths_skip_sealed_files(tmp_path, monkeypatch):
    manifest = {
        "files": [{"path": "sealed/x/h/plans.parquet"}, {"path": "data/derived/x/h/plans.parquet"}],
        "sealed_files": [{"path": "data/derived/x/h/plans.parquet"}],
    }
    (tmp_path / "x.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(gate, "MANIFESTS", tmp_path)
    with pytest.raises(SystemExit):
        gate._paths("x", r"plans\.parquet$")
    manifest["sealed_files"] = []
    (tmp_path / "x.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert gate._paths("x", r"plans\.parquet$") == "data/derived/x/h/plans.parquet"
