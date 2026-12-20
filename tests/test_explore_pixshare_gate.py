"""Tests for explore/0052_pixshare_gate.py (idea 0052, gate part 2).

A CGU file is made here and the real build `town_individual_amendments` turns it into the
derived table the script reads. The script itself is given a store that records every path it
asks for: none may start with `data/raw/`.
"""

import importlib.util
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.builds import town_individual_amendments as tia
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import sha256_file
from terrain.power import z_multiplier
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "pixshare_gate", REPO / "explore" / "0052_pixshare_gate.py"
)
gate = importlib.util.module_from_spec(SPEC)
sys.modules["pixshare_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
PIX = "Emenda Individual - Transferências Especiais"
TIED = "Emenda Individual - Transferências com Finalidade Definida"
BENCH = "Emenda de Bancada"
TOWN_HALL = "Município"
FUND = "Fundo Público da Administração Direta Municipal"
CHARITY = "Associação Privada"
STATE = "Estado ou Distrito Federal"
HEADER = [
    "Tipo de Emenda",
    "Ano/Mês",
    "Natureza Jurídica",
    "UF Favorecido",
    "Município Favorecido",
    "Valor Recebido",
    "Favorecido",
    "Nome do Autor da Emenda",
]
KEYS = [
    "thresholds",
    "design",
    "coverage",
    "share",
    "share_all_recipients",
    "by_population_class",
    "by_year",
    "power",
    "population_error",
    "estimates",
]
POWER_KEYS = {
    "sd_share",
    "mean_share",
    "n_drawn_assumed",
    "n_never_assumed",
    "se_at_design",
    "mde_at_design",
    "bar",
    "margin",
    "bar_restated",
    "margin_restated",
    "sd_within_state",
    "sd_within_state_class",
}
SHARE_KEYS = {
    "n",
    "mean",
    "sd",
    "p10",
    "p25",
    "p50",
    "p75",
    "p90",
    "share_zero",
    "share_one",
    "pooled_share",
}
COVERAGE_KEYS = {
    "towns",
    "towns_with_money",
    "towns_no_money",
    "towns_pix_any",
    "towns_other_any",
    "payment_rows",
    "payment_rows_not_gov",
    "pix_floored",
    "other_floored",
}


# --- Inputs


def code(i):
    return f"{31 if i % 2 else 15}{i:05d}"


def uf_of(cd):
    return "MG" if cd.startswith("31") else "PA"


def name_of(cd):
    return "Cidade " + "".join("abcdefghij"[int(d)] for d in cd)


def brl(value):
    """1234.5 -> '1.234,50' (the CGU file's decimals)."""
    text = f"{abs(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("-" if value < 0 else "") + text


def row(cd, ym, value, kind=PIX, natureza=TOWN_HALL):
    month = f"{ym // 100}/{ym % 100:02d}"
    return [kind, month, natureza, uf_of(cd), name_of(cd), brl(value), "SECRET PAYEE", "SECRET MP"]


def edges(cd):
    """Rows the payment checks need (a month by 2015-01, one from 2026-09), outside the window."""
    return [row(cd, 201501, 7.0, TIED), row(cd, 202609, 7.0, PIX)]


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


def _entry(store, path, local, dataset):
    store.create(path, local)
    return {
        "dataset": dataset,
        "gcs_prefix": path.rsplit("/", 1)[0] + "/",
        "files": [{"path": path, "sha256": sha256_file(local), "bytes": local.stat().st_size}],
    }


def population_file(tmp_path, population):
    """`function_spending_panel`'s town_year.parquet: two years a town, and a spending column
    the script must not read."""
    frame = pl.DataFrame(
        {
            "cd_ibge": [c for c in population for _ in range(2)],
            "uf": [uf_of(c) for c in population for _ in range(2)],
            "year": [y for _ in population for y in (2013, gate.POP_YEAR)],
            "total_spending": [9e9 for _ in population for _ in range(2)],
            "population": [p for v in population.values() for p in (1, v)],
        }
    )
    local = tmp_path / "pop.parquet"
    frame.write_parquet(local)
    return local


def make_store(tmp_path, rows, inside, outside, population=None):
    """A store with both lists, municipalities, the built table and (optionally) population.

    `inside` are exploration-half codes (split over the two lists), `outside` are towns of the
    confirmation half: in `municipalities`, in neither list. The CGU zip is under `data/raw/`
    and only the build reads it. Returns a recording store and the script's paths.
    """
    tmp_path.mkdir(parents=True, exist_ok=True)
    store = MemoryStore()
    amazon = [c for c in inside if c.startswith("15")] or ["1599999"]
    rest = [c for c in inside if not c.startswith("15")] or ["3199999"]
    store.create(EXPLORE_LIST, ("code_ibge\n" + "\n".join(amazon) + "\n").encode("utf-8"))
    store.create(EXPLORE_LIST_NON_AMAZON, ("code_ibge\n" + "\n".join(rest) + "\n").encode("utf-8"))
    text = ";".join(HEADER) + "\n" + "".join(";".join(r) + "\n" for r in rows)
    zip_local = tmp_path / "cgu.zip"
    with zipfile.ZipFile(zip_local, "w") as zf:
        info = zipfile.ZipInfo("EmendasParlamentares_PorFavorecido.csv", (2026, 1, 1, 0, 0, 0))
        zf.writestr(info, text.encode("utf-8"))
    cgu = _entry(
        store, "data/raw/cgu/amendments/d/EmendasParlamentares.zip", zip_local, "cgu_amendments"
    )
    towns = [*inside, *outside]
    munis = pl.DataFrame(
        {
            "cd_ibge": towns,
            "cd_tse": [f"{i:05d}" for i in range(len(towns))],
            "uf": [uf_of(c) for c in towns],
            "name_ibge": [name_of(c) for c in towns],
        }
    )
    local = tmp_path / "munis.parquet"
    munis.write_parquet(local)
    muni = _entry(
        store, "data/derived/municipalities/h/municipalities.parquet", local, "municipalities"
    )
    built = tia.build(
        store,
        cgu,
        muni,
        derived_root="data/derived/town_individual_amendments/",
        tmp_dir=tmp_path / "work",
        code_commit="x",
        created_at="2026-12-19T00:00:00+00:00",
    )
    paths = {
        "town_individual_amendments": built["files"][0]["path"],
        "municipalities": muni["files"][0]["path"],
        "population": "data/derived/function_spending_panel/h/town_year.parquet",
    }
    if population is not None:
        store.create(paths["population"], population_file(tmp_path, population))
    return Recording(store), paths


def synth(seed, n_in=40, n_out=20):
    """Random payments for `n_in` exploration towns and `n_out` confirmation towns."""
    rng = np.random.default_rng(seed)
    inside = [code(i) for i in range(n_in)]
    outside = [code(1000 + i) for i in range(n_out)]
    rows = edges(inside[0])
    expected = {}
    for cd in [*inside, *outside]:
        pix = other = 0.0
        if cd == inside[0]:  # the build needs one Pix payment to a town hall in the window
            rows.append(row(cd, 202006, 1_000.0, PIX))
            pix += 1_000.0
        for _ in range(int(rng.integers(0, 6))):
            ym = int(rng.integers(2020, 2025)) * 100 + int(rng.integers(1, 13))
            value = round(float(rng.uniform(1_000, 900_000)), 2)
            if rng.random() < 0.5:
                rows.append(row(cd, ym, value, PIX))
                pix += value
            else:
                rows.append(row(cd, ym, value, TIED, FUND))
                other += value
        if pix + other > 0:
            expected[cd] = pix / (pix + other)
    population = {cd: int(rng.integers(2_000, 80_000)) for cd in [*inside, *outside]}
    return rows, inside, outside, expected, population


def run(tmp_path, rows, inside, outside, population=None):
    store, paths = make_store(tmp_path, rows, inside, outside, population)
    out = gate.run(store, paths)
    assert store.asked and not [p for p in store.asked if not p.startswith("data/derived/")]
    return out


def panel_of(rows):
    """The derived table from hand rows (cd_ibge, ym, pix, value, gov), by the build's code."""
    located = pl.DataFrame(rows, schema=["cd_ibge", "ym", "pix", "value", "gov"], orient="row")
    codes = sorted({r[0] for r in rows})
    towns = pl.DataFrame({"cd_ibge": codes, "uf": ["MG"] * len(codes)})
    return tia.town_year_table(located.with_columns(pl.col("ym").cast(pl.Int64)), towns)


# --- Tests


@pytest.mark.parametrize("seed", SEEDS)
def test_confirmation_half_towns_never_enter_any_count(seed, tmp_path):
    rows, inside, outside, expected, population = synth(seed)
    summary, with_other_half = run(tmp_path / "a", rows, inside, outside, population)
    # the same file without one row of a confirmation-half town, and with their values changed
    names = {name_of(c) for c in outside}
    kept = [r for r in rows if r[4] not in names]
    changed = kept + [row(c, 202203, 5e9, PIX) for c in outside]
    assert len(kept) < len(rows)
    variants = ((kept, []), (kept, outside), (changed, outside))
    for i, (other_rows, other_towns) in enumerate(variants):
        pop = {c: population[c] for c in [*inside, *other_towns]}
        _, again = run(tmp_path / f"b{i}", other_rows, inside, other_towns, pop)
        assert again == with_other_half
    assert with_other_half["coverage"]["towns"] == len(inside)
    in_half = [c for c in expected if c in inside]
    assert with_other_half["coverage"]["towns_with_money"] == len(in_half)
    assert with_other_half["share"]["n"] == len(in_half)
    assert sum(d["towns"] for d in with_other_half["by_population_class"].values()) == len(inside)
    assert sum(d["towns_paid"] for d in with_other_half["by_year"].values()) <= 5 * len(inside)
    for cd in outside:
        assert cd not in summary and cd not in json.dumps(with_other_half)


def test_the_script_asks_for_no_raw_path(tmp_path, monkeypatch):
    rows, inside, outside, _, population = synth(2)
    store, paths = make_store(tmp_path, rows, inside, outside, population)
    assert any(p.startswith("data/raw/") for p in store.inner.list(""))  # the build's input
    gate.run(store, paths)
    assert len(store.asked) >= 5  # two lists and three files
    assert [p for p in store.asked if p.startswith("data/raw/")] == []
    assert all(p.startswith("data/derived/") for p in store.asked)
    assert all(p.startswith("data/derived/") for p in paths.values())
    # a raw path is refused before anything is read, whatever the key
    for name in paths:
        other = Recording(store.inner)
        with pytest.raises(SystemExit, match="not under data/derived/"):
            gate.run(other, {**paths, name: "data/raw/cgu/amendments/d/EmendasParlamentares.zip"})
        assert other.asked == []
    # and the manifests the script resolves can only give derived paths
    manifests = tmp_path / "manifests" / "build"
    manifests.mkdir(parents=True)
    raw = {"files": [{"path": "data/raw/x/d/town_year.parquet"}]}
    (manifests / "town_individual_amendments.json").write_text(json.dumps(raw), encoding="utf-8")
    monkeypatch.setattr(gate, "MANIFESTS", tmp_path / "manifests")
    with pytest.raises(SystemExit, match="no file under data/derived/"):
        gate._paths("town_individual_amendments", r"town_year\.parquet$")
    source = (REPO / "explore" / "0052_pixshare_gate.py").read_text(encoding="utf-8")
    assert '"acquire"' not in source and "cgu_amendments" not in source
    assert "ibge_population_annual" not in source and ".zip" not in source


def test_restricted_frames_hold_exploration_towns_only(tmp_path):
    rows, inside, outside, _, population = synth(3)
    store, paths = make_store(tmp_path, rows, inside, outside, population)
    half = gate.exploration_municipalities(store, national=True)
    for name in paths:
        store.download(paths[name], tmp_path / name)
    towns = gate.read_towns(tmp_path / "municipalities", half)
    assert set(towns["cd_ibge"]) == set(inside) and towns.columns == ["cd_ibge", "uf"]
    panel = gate.read_panel(tmp_path / "town_individual_amendments", half)
    assert set(panel["cd_ibge"]) == set(inside) and panel.columns == gate.PANEL_COLUMNS
    population_frame = gate.read_population(tmp_path / "population", half)
    assert set(population_frame["cd_ibge"]) == set(inside)
    assert population_frame.columns == ["cd_ibge", "population"]
    assert population_frame["population"].min() >= 2_000  # the POP_YEAR rows, not 2013's


@pytest.mark.parametrize("seed", SEEDS)
def test_a_table_with_confirmation_rows_is_restricted_before_any_count(seed, tmp_path):
    """If the derived table ever held the other half, the script's own `restrict` drops it."""
    rows, inside, outside, _, population = synth(seed)
    store, paths = make_store(tmp_path / "a", rows, inside, outside, population)
    summary, clean = gate.run(store, paths)
    built = pl.read_parquet(io.BytesIO(store.inner.read_bytes(paths["town_individual_amendments"])))
    assert set(built["cd_ibge"]) == set(inside)  # the build wrote the exploration half only
    planted = pl.concat(
        [
            built,
            built.head(len(outside) * 12).with_columns(
                pl.Series("cd_ibge", [c for c in outside for _ in range(12)]),
                pl.lit(5e9).alias("gov_pix"),
                pl.lit(5e9).alias("all_pix"),
                pl.lit(7).cast(pl.Int64).alias("n_gov_pix"),
                pl.lit(7).cast(pl.Int64).alias("n_all_pix"),
            ),
        ]
    )
    local = tmp_path / "planted.parquet"
    planted.write_parquet(local)
    dirty = "data/derived/town_individual_amendments/planted/town_year.parquet"
    store.inner.create(dirty, local)
    summary_dirty, again = gate.run(store, {**paths, "town_individual_amendments": dirty})
    assert again == clean and summary_dirty == summary
    assert clean["coverage"]["towns"] == len(inside)


@pytest.mark.parametrize("seed", SEEDS)
def test_share_statistics_match_a_direct_computation(seed, tmp_path):
    rows, inside, outside, expected, population = synth(seed)
    _, results = run(tmp_path, rows, inside, outside, population)
    shares = np.array([expected[c] for c in inside if c in expected])
    sh, pw = results["share"], results["power"]
    assert sh["n"] == shares.size
    assert sh["mean"] == pytest.approx(shares.mean())
    assert sh["sd"] == pytest.approx(shares.std(ddof=1))
    for q in (10, 25, 50, 75, 90):
        assert sh[f"p{q}"] == pytest.approx(np.percentile(shares, q))
    assert sh["share_zero"] == pytest.approx((shares == 0).mean())
    assert sh["share_one"] == pytest.approx((shares == 1).mean())
    assert pw["sd_share"] == sh["sd"] and pw["mean_share"] == sh["mean"]
    mde = z_multiplier() * sh["sd"] * math.sqrt(1 / 975 + 1 / 1785)
    assert pw["mde_at_design"] == pytest.approx(mde)
    assert pw["mde_at_design"] == pytest.approx(2.8016 * sh["sd"] * 0.039823, rel=1e-4)
    assert pw["margin"] == pytest.approx(mde / 0.04) and pw["bar"] == 0.04
    assert pw["bar_restated"] == pytest.approx(0.08 * shares.mean())
    assert pw["margin_restated"] == pytest.approx(mde / (0.08 * shares.mean()))
    assert (pw["n_drawn_assumed"], pw["n_never_assumed"]) == (975, 1785)
    assert results["estimates"]["finite"] is True


def test_the_bar_on_the_sd_is_the_margin_bar():
    stats = {"sd": gate.THRESHOLDS["sd_max"], "mean": 0.5}
    block = gate.power_block(stats)
    assert block["margin"] == pytest.approx(gate.THRESHOLDS["margin_max"], abs=2e-3)
    assert block["mde_at_design"] == pytest.approx(0.032, abs=1e-3)
    assert gate.power_block({"sd": 0.5, "mean": 0.5})["mde_at_design"] == pytest.approx(
        0.056, abs=1e-3
    )  # the first row of the screen's table


def test_shares_by_hand(tmp_path):
    a, b, c, d, e, f = (code(i) for i in range(6))
    rows = edges(f) + [
        row(a, 202001, 300.0, PIX),
        row(a, 202412, 100.0, TIED, FUND),  # a: 300 / 400 = 0.75
        row(b, 202106, 500.0, PIX),  # b: all Pix = 1
        row(c, 202207, 800.0, TIED),  # c: no Pix = 0
        row(d, 202303, 200.0, PIX),
        row(d, 202304, -200.0, PIX),  # refunded: Pix 0
        row(d, 202305, 50.0, TIED),  # d: 0 / 50 = 0
        row(e, 202008, 100.0, PIX),
        row(e, 202009, 900.0, TIED, CHARITY),  # e: gov share 1; every recipient 0.1
        # f: nothing in the window (its edge rows are of 2015 and 2026)
        row(a, 201912, 9e6, TIED),  # before the window
        row(a, 202501, 9e6, PIX),  # after the window
        row(a, 202201, 9e6, PIX.replace("Individual", "de Bancada")),  # a bench Pix
        row(a, 202201, 9e6, BENCH),  # not individual
        row(a, 202202, 9e6, PIX, STATE),  # to the state government: not the town's
    ]
    _, results = run(tmp_path, rows, [a, b, c, d, e, f], [])
    cov, sh = results["coverage"], results["share"]
    assert (cov["towns"], cov["towns_with_money"], cov["towns_no_money"]) == (6, 5, 1)
    assert (cov["towns_pix_any"], cov["towns_other_any"]) == (3, 3)
    assert cov["payment_rows"] == 8 and cov["payment_rows_not_gov"] == 2
    assert (cov["pix_floored"], cov["other_floored"]) == (0, 0)
    shares = np.array([0.75, 1.0, 0.0, 0.0, 1.0])
    assert sh["n"] == 5 and sh["mean"] == pytest.approx(0.55)
    assert sh["sd"] == pytest.approx(shares.std(ddof=1))
    assert sh["share_zero"] == pytest.approx(0.4) and sh["share_one"] == pytest.approx(0.4)
    assert sh["p50"] == pytest.approx(0.75)
    assert sh["pooled_share"] == pytest.approx(900.0 / 1850.0)
    every = results["share_all_recipients"]
    assert every["towns_with_money"] == 5 and every["payment_rows"] == 10
    # a now has the 9e6 Pix paid to the state government, e the charity's 900
    assert every["mean"] == pytest.approx(((300 + 9e6) / (400 + 9e6) + 1.0 + 0.0 + 0.0 + 0.1) / 5)
    assert results["by_year"]["2020"] == {"towns_paid": 2, "pooled_share": pytest.approx(1.0)}
    assert results["by_year"]["2023"]["pooled_share"] == pytest.approx(0.0)
    assert results["by_population_class"] == {
        "unknown": {
            "towns": 6,
            "towns_with_money": 5,
            "mean": pytest.approx(0.55),
            "sd": pytest.approx(shares.std(ddof=1)),
            "p50": pytest.approx(0.75),
            "share_zero": pytest.approx(0.4),
            "share_one": pytest.approx(0.4),
        }
    }
    assert results["population_error"] is not None  # no population file in this store


def test_a_net_refund_floors_the_town_sum_at_zero():
    a, b = code(0), code(1)
    panel = panel_of(
        [
            (a, 202101, True, 100.0, True),
            (a, 202202, True, -400.0, True),  # another year: the town sum is floored, not a year
            (a, 202103, False, 50.0, True),
            (b, 202101, False, -10.0, True),
        ]
    )
    towns = pl.DataFrame({"cd_ibge": [a, b], "uf": ["MG", "PA"]})
    results = gate.build_results(panel, towns, None, "KeyError")
    cov = results["coverage"]
    assert (cov["pix_floored"], cov["other_floored"]) == (1, 1)
    assert (cov["towns_with_money"], cov["towns_no_money"]) == (1, 1)
    assert cov["payment_rows"] == 4 and cov["payment_rows_not_gov"] == 0
    assert results["share"]["mean"] == 0.0 and results["share"]["sd"] is None
    assert results["power"]["mde_at_design"] is None and results["power"]["margin"] is None
    assert results["by_year"]["2021"] == {"towns_paid": 2, "pooled_share": pytest.approx(100 / 140)}
    assert results["estimates"]["finite"] is False


def test_years_outside_the_window_are_not_summed():
    a = code(0)
    panel = panel_of(
        [
            (a, 201912, False, 9e6, True),
            (a, 202001, True, 30.0, True),
            (a, 202412, False, 10.0, False),
            (a, 202501, True, 9e6, True),
            (a, 202606, True, 9e6, False),
        ]
    )
    results = gate.build_results(panel, pl.DataFrame({"cd_ibge": [a], "uf": ["MG"]}), None)
    assert results["share"]["mean"] == 1.0 and results["coverage"]["payment_rows"] == 1
    assert results["coverage"]["payment_rows_not_gov"] == 1
    assert results["share_all_recipients"]["mean"] == pytest.approx(0.75)
    assert sorted(results["by_year"]) == ["2020", "2021", "2022", "2023", "2024"]


def test_population_classes_and_within_sd_by_hand():
    assert [gate.pop_class(p) for p in (None, 0, 1, 5_000, 5_001, 20_000, 500_000, 500_001)] == [
        "unknown",
        "unknown",
        "to_5k",
        "to_5k",
        "5k_10k",
        "10k_20k",
        "100k_500k",
        "above_500k",
    ]
    towns = pl.DataFrame({"cd_ibge": ["1", "2", "3", "4", "5"], "uf": ["MG"] * 3 + ["PA"] * 2})
    cds = ["1", "1", "2", "3", "4", "4", "5"]
    pix = [True, False, True, False, True, False, True]
    value = [1.0, 3.0, 5.0, 5.0, 1.0, 1.0, 2.0]
    located = panel_of([(c, 202201, p, v, True) for c, p, v in zip(cds, pix, value, strict=True)])
    population = pl.DataFrame(
        {"cd_ibge": ["1", "2", "3", "4"], "population": [4_000, 4_000, 30_000, 30_000]}
    )
    results = gate.build_results(located, towns, population)
    # shares: 0.25, 1, 0 (MG) and 0.5, 1 (PA)
    classes = results["by_population_class"]
    assert list(classes) == ["to_5k", "20k_50k", "unknown"]
    assert classes["to_5k"]["mean"] == pytest.approx(0.625)
    assert classes["20k_50k"]["mean"] == pytest.approx(0.25)
    assert classes["unknown"] == {
        "towns": 1,
        "towns_with_money": 1,
        "mean": 1.0,
        "sd": None,
        "p50": 1.0,
        "share_zero": 0.0,
        "share_one": 1.0,
    }
    mg = np.array([0.25, 1.0, 0.0])
    ss = ((mg - mg.mean()) ** 2).sum() + 2 * 0.25**2
    assert results["power"]["sd_within_state"] == pytest.approx(math.sqrt(ss / 3))
    # four cells for five towns: only towns 1 and 2 share one (MG, to_5k)
    assert results["power"]["sd_within_state_class"] == pytest.approx(math.sqrt(2 * 0.375**2))
    assert results["population_error"] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key_and_no_name(seed, tmp_path):
    rows, inside, outside, _, population = synth(seed)
    summary, results = run(tmp_path, rows, inside, outside, population)
    assert sorted(results) == sorted(KEYS) and all("." not in k for k in results)
    assert set(results["power"]) == POWER_KEYS
    assert set(results["share"]) == SHARE_KEYS
    assert set(results["coverage"]) == COVERAGE_KEYS
    assert set(results["share_all_recipients"]) == (SHARE_KEYS | COVERAGE_KEYS) - {
        "payment_rows_not_gov"
    }
    assert sorted(results["by_year"]) == ["2020", "2021", "2022", "2023", "2024"]
    assert results["thresholds"] == {"sd_max": 0.287, "margin_max": 0.8}
    assert results["design"]["counts_are_assumptions"] is True
    assert results["population_error"] is None
    assert results["design"]["payments_from"] == "town_individual_amendments"
    assert "Nothing under data/raw/ was read" in summary
    text = summary + json.dumps(results, allow_nan=False)
    assert "SECRET" not in text and "Cidade" not in text
    assert "exploration half only" in summary and "No audit list was read" in summary
    assert "assumptions, not counts" in summary and "Nothing here is a finding" in summary
    gate.write_results(tmp_path / "out", summary, results)


def test_the_script_reads_no_author_recipient_or_audit_field():
    source = (REPO / "explore" / "0052_pixshare_gate.py").read_text(encoding="utf-8")
    for word in ('Favorecido"', "Autor", "read_cgu", "sealed/outcomes", "fepois", "feols"):
        assert word not in source
    assert "national=True" in source
    assert "terrain.builds" not in source  # the payment rules run in the build, not here
    assert "total_spending" not in source and "fn_" not in source  # population only
    assert set(tia.PAYMENT_COLUMNS.values()) == set(HEADER[:6])
    assert set(gate.PANEL_COLUMNS) <= set(tia.SCHEMA)


def test_finite_by_hand():
    good = {"towns_with_money": 10, "mean": 0.5, "sd_share": 0.3, "mde_at_design": 0.03}
    assert gate.finite(good) is True
    for bad in (None, float("nan"), float("inf"), True, "0.3"):
        assert gate.finite({**good, "sd_share": bad}) is False


def test_paths_skip_sealed_and_missing_manifests(tmp_path, monkeypatch):
    manifest = {
        "files": [{"path": "sealed/x/h/a.parquet"}, {"path": "data/derived/x/h/a.parquet"}],
        "sealed_files": [{"path": "data/derived/x/h/a.parquet"}],
    }
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "x.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(gate, "MANIFESTS", tmp_path)
    with pytest.raises(SystemExit):
        gate._paths("x", r"a\.parquet$")
    manifest["sealed_files"] = []
    (tmp_path / "build" / "x.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert gate._paths("x", r"a\.parquet$") == "data/derived/x/h/a.parquet"
    with pytest.raises(SystemExit, match="stage=build target=town_individual_amendments"):
        gate._paths("town_individual_amendments", r"town_year\.parquet$")


def test_the_inputs_are_derived_files_of_build_manifests():
    """The table's manifest reaches main only after its data-pipeline run: until then the
    script stops with the step to take, and never falls back to a raw file."""
    assert gate._paths("municipalities", r"(^|/)municipalities\.parquet$").startswith(
        "data/derived/municipalities/"
    )
    assert gate._paths("function_spending_panel", r"(^|/)town_year\.parquet$").startswith(
        "data/derived/function_spending_panel/"
    )
    if (gate.MANIFESTS / "build" / "town_individual_amendments.json").exists():
        paths = gate.input_paths()
        assert sorted(paths) == ["municipalities", "population", "town_individual_amendments"]
        assert all(p.startswith("data/derived/") for p in paths.values())
    else:
        with pytest.raises(SystemExit, match="stage=build target=town_individual_amendments"):
            gate.input_paths()
