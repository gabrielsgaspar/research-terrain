"""Tests for explore/0039_claim_main.py, on synthetic frames built here (idea 0039, s3)."""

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

from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("claim_main", REPO / "explore" / "0039_claim_main.py")
cm = importlib.util.module_from_spec(SPEC)
sys.modules["claim_main"] = cm
SPEC.loader.exec_module(cm)

SEEDS = [1, 2, 3, 4, 5]
AMAZON = [f"15{i:05d}" for i in range(1, 7)]
REST = [f"35{i:05d}" for i in range(1, 7)]
TOWNS = AMAZON + REST
IN_A, IN_B, OUT = TOWNS[0], TOWNS[6], "9900001"
SECRET_CODE, SECRET_NAME = "7771234", "Autor Muito Secreto"
PY_SCHEMA = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "rgint": pl.Utf8,
    "spoke": pl.Boolean,
    "mention": pl.Float64,
    "mentions": pl.Float64,
    "shock": pl.Boolean,
    "author_linked": pl.Boolean,
    "paid_now": pl.Float64,
    "paid_now_any": pl.Boolean,
    "paid_next": pl.Float64,
    "paid_next_any": pl.Boolean,
    "pix_next": pl.Float64,
}
PAIRS_SCHEMA = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "valid_t0": pl.Float64,
}


def prow(t0, dep, town, year, paid=False, mention=0.0, pix_next=0.0, **kw):
    row = {
        "t0": t0,
        "deputy_id": dep,
        "cd_ibge": town,
        "year": year,
        "rgint": "R1",
        "spoke": True,
        "mention": mention,
        "mentions": mention,
        "shock": True,
        "author_linked": True,
        "paid_now": 100.0 if paid else 0.0,
        "paid_now_any": paid,
        "paid_next": 0.0,
        "paid_next_any": False,
        "pix_next": pix_next,
    }
    row.update(kw)
    return row


def py_frame(rows):
    return pl.DataFrame(rows, schema=PY_SCHEMA)


def sim_panel(seed, effect=0.02, n_dep=40, noise=0.1):
    """Pair and deputy-year effects plus `effect` x paid_now_any, and no lead effect."""
    rng = np.random.default_rng(seed)
    years = list(range(2015, 2025))
    rows, pairs = [], []
    dy = rng.normal(0, 0.05, size=(n_dep, len(years)))
    for dep in range(1, n_dep + 1):
        for t in rng.choice(len(TOWNS), size=5, replace=False):
            town = TOWNS[int(t)]
            level = rng.uniform(0.05, 0.3)
            paid = rng.random(len(years) + 1) < 0.3
            pix = rng.random(len(years) + 1) < 0.5
            pairs.append(
                {"t0": 2014, "deputy_id": dep, "cd_ibge": town, "valid_t0": rng.uniform(1e3, 5e3)}
            )
            for i, year in enumerate(years):
                y = level + dy[dep - 1, i] + effect * paid[i] + rng.normal(0, noise)
                rows.append(
                    prow(
                        2014,
                        dep,
                        town,
                        year,
                        bool(paid[i]),
                        mention=float(y),
                        paid_next=100.0 * paid[i + 1],
                        paid_next_any=bool(paid[i + 1]),
                        pix_next=100.0 * paid[i + 1] * pix[i + 1],
                        shock=bool(rng.random() < 0.5),
                        rgint=f"R{int(t) // 3}",
                    )
                )
    return py_frame(rows), pl.DataFrame(pairs, schema=PAIRS_SCHEMA)


def make_store(tmp_path, py, pairs, with_cgu=False):
    store = MemoryStore()
    store.create(EXPLORE_LIST, ("code_ibge\n" + "\n".join(AMAZON) + "\n").encode())
    store.create(EXPLORE_LIST_NON_AMAZON, ("code_ibge\n" + "\n".join(REST) + "\n").encode())
    paths = {}
    frames = {"pair_years": py, "pairs": pairs}
    for name, frame in frames.items():
        local = tmp_path / f"{name}_src.parquet"
        frame.write_parquet(local)
        remote = f"data/derived/deputy_base_panel/h/{name}.parquet"
        store.create(remote, local)
        paths[name] = remote
    if with_cgu:
        header = ["Código da Emenda", "Tipo de Emenda", "Código do Autor da Emenda"]
        header += ["Nome do Autor da Emenda", "Ano/Mês", "UF Favorecido"]
        header += ["Município Favorecido", "Valor Recebido"]
        line = ["1", "Emenda Individual - Transferências com finalidade definida", SECRET_CODE]
        line += [SECRET_NAME, "2016/03", "PA", "Cidade Um", "1.000,00"]
        text = ";".join(header) + "\n" + ";".join(line) + "\n"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            info = zipfile.ZipInfo("EmendasParlamentares_PorFavorecido.csv", (2026, 1, 1, 0, 0, 0))
            zf.writestr(info, text.encode("utf-8"))
        store.create("data/raw/cgu/amendments/d/EmendasParlamentares.zip", buf.getvalue())
        munis = pl.DataFrame({"cd_ibge": [AMAZON[0]], "uf": ["PA"], "name_ibge": ["Cidade Um"]})
        local = tmp_path / "munis.parquet"
        munis.write_parquet(local)
        store.create("data/derived/municipalities/h/municipalities.parquet", local)
        paths["cgu_amendments"] = "data/raw/cgu/amendments/d/EmendasParlamentares.zip"
        paths["municipalities"] = "data/derived/municipalities/h/municipalities.parquet"
    return store, paths


def run_main(tmp_path, py, pairs, with_cgu=False):
    store, paths = make_store(tmp_path, py, pairs, with_cgu)
    return cm.run(store, paths)


# --- Done when 1: restrict


@pytest.mark.parametrize("seed", SEEDS)
def test_rows_of_a_town_outside_the_lists_are_dropped(tmp_path, seed):
    py, pairs = sim_panel(seed, n_dep=15)
    extra = py.filter(pl.col("cd_ibge") == IN_A).with_columns(
        pl.lit(OUT).alias("cd_ibge"), (pl.col("deputy_id") + 100).alias("deputy_id")
    )
    extra_pairs = pairs.filter(pl.col("cd_ibge") == IN_A).with_columns(
        pl.lit(OUT).alias("cd_ibge"), (pl.col("deputy_id") + 100).alias("deputy_id")
    )
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    _, clean = run_main(tmp_path / "a", py, pairs)
    _, mixed = run_main(tmp_path / "b", pl.concat([py, extra]), pl.concat([pairs, extra_pairs]))
    assert extra.height > 0
    assert mixed["main"] == clean["main"]
    assert mixed["reais"] == clean["reais"]


# --- Done when 2: a known effect, and the formulas


@pytest.mark.parametrize("seed", SEEDS)
def test_known_effect_and_formulas(tmp_path, seed):
    py, pairs = sim_panel(seed)
    _, res = run_main(tmp_path, py, pairs)
    main, power = res["main"], res["power"]
    assert main["error"] is None
    assert abs(main["b_pay"] - 0.02) <= 3 * main["b_pay_se_used"]
    base, se = main["base"], main["b_pay_se_used"]
    assert power["mde_share"] == pytest.approx(cm.Z * se / base)
    assert main["ci_high_share"] == pytest.approx((main["b_pay"] + 1.959964 * se) / base)
    assert main["ci_low_share"] == pytest.approx((main["b_pay"] - 1.959964 * se) / base)
    assert main["effect_share"] == pytest.approx(main["b_pay"] / base)
    assert main["lead_share"] == pytest.approx(main["b_lead"] / base)
    assert main["lag_share"] == pytest.approx(main["b_lag"] / base)
    assert main["pay_minus_lead"] == pytest.approx(main["b_pay"] - main["b_lead"])
    assert main["b_pay_p"] == pytest.approx(math.erfc(abs(main["b_pay"] / se) / math.sqrt(2)))
    assert cm.Z == pytest.approx(2.8016, abs=1e-3)
    for key in ("n", "n_pairs", "n_deputies", "n_paid", "n_clusters_region", "n_clusters_town"):
        assert main[key] > 0


def test_base_is_the_mean_of_mention_over_p(tmp_path):
    py, pairs = sim_panel(1, n_dep=10)
    _, res = run_main(tmp_path, py, pairs)
    prim = cm.primary_rows(cm.add_prev(py))
    assert res["main"]["base"] == pytest.approx(prim["mention"].mean())
    assert res["main"]["n"] == prim.height


# --- Done when 3: lag and pix_now


def test_lag_and_pix_now_come_from_the_previous_year_of_the_same_pair():
    rows = [
        prow(2014, 1, IN_A, 2015, True, pix_next=7.0, paid_now=250.0),
        prow(2014, 1, IN_A, 2016, False),
        prow(2014, 1, IN_A, 2018, True),  # 2017 is missing: no lag
        prow(2018, 1, IN_A, 2019, True),  # t0 2018: the 2018 row of t0 2014 is not its previous
        prow(2018, 1, IN_B, 2019, True),
        prow(2018, 1, IN_B, 2020, False),
    ]
    out = cm.add_prev(py_frame(rows)).sort("t0", "cd_ibge", "year")
    assert out["paid_prev_any"].to_list() == [None, True, None, None, None, True]
    assert out["paid_prev"].to_list() == [None, 250.0, None, None, None, 100.0]
    assert out["pix_now"].to_list() == [None, 7.0, None, None, None, 0.0]
    prim = cm.primary_rows(out)
    assert sorted(zip(prim["t0"], prim["year"], prim["cd_ibge"], strict=True)) == [
        (2014, 2016, IN_A),
        (2018, 2020, IN_B),
    ]


# --- Done when 4: se_used and the filters


@pytest.mark.parametrize("seed", SEEDS)
def test_se_used_is_the_larger_of_the_two(tmp_path, seed):
    py, pairs = sim_panel(seed, n_dep=20)
    _, res = run_main(tmp_path, py, pairs)
    for block in ("main", "count", "reais", "all_years"):
        for name in ("pay", "lead", "shock"):
            region = res[block][f"b_{name}_se_region"]
            town = res[block][f"b_{name}_se_town"]
            assert res[block][f"b_{name}_se_used"] == max(region, town)


@pytest.mark.parametrize("seed", SEEDS)
def test_rows_failing_a_filter_do_not_enter_the_primary_fit(tmp_path, seed):
    py, pairs = sim_panel(seed, n_dep=20)
    extra = []
    cases = [
        (2016, {"spoke": False}),
        (2016, {"author_linked": False}),
        (2016, {"shock": None}),
        (2015, {}),  # year before 2016
        (2025, {}),  # year after 2024
    ]
    for k, (year, kw) in enumerate(cases):
        dep = 500 + k
        extra.append(prow(2014, dep, IN_A, year - 1, True, mention=0.9))
        extra.append(prow(2014, dep, IN_A, year, True, mention=0.9, **kw))
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    _, clean = run_main(tmp_path / "a", py, pairs)
    _, mixed = run_main(tmp_path / "b", pl.concat([py, py_frame(extra)]), pairs)
    assert mixed["main"] == clean["main"]
    prim = cm.primary_rows(cm.add_prev(pl.concat([py, py_frame(extra)])))
    assert prim.filter(pl.col("deputy_id") >= 500).height == 0


# --- Done when 5: other_authors


def test_other_authors_by_hand():
    paid = pl.DataFrame(
        {
            "code": ["1", "2", "1", None, "3"],
            "author": ["Autor A", "Autor B", "Autor A", "Autor C", "Autor D"],
            "ym": [201603, 201605, 201607, 201701, 201603],
            "cd_ibge": [IN_A, IN_A, IN_A, IN_A, IN_B],
        },
        schema={"code": pl.Utf8, "author": pl.Utf8, "ym": pl.Int64, "cd_ibge": pl.Utf8},
    )
    rows = py_frame(
        [
            prow(2014, 1, IN_A, 2016, True),  # two authors, own payment: 2 - 1
            prow(2014, 2, IN_A, 2016, False),  # two authors: 2
            prow(2014, 3, IN_A, 2017, False),  # author C only (code null): 1
            prow(2014, 4, IN_B, 2016, True),  # one author, own payment: floor at 0
            prow(2014, 5, IN_B, 2017, False),  # no payment that year: 0
            prow(2014, 6, IN_A, 2018, False),  # none: 0
        ]
    )
    out = cm.other_authors(paid, rows)
    assert out["other_authors"].to_list() == [1.0, 2.0, 1.0, 0.0, 0.0, 0.0]
    assert out.height == rows.height


@pytest.mark.parametrize("seed", SEEDS[:2])
def test_no_author_code_or_name_in_the_outputs(tmp_path, seed):
    py, pairs = sim_panel(seed, n_dep=15)
    summary, res = run_main(tmp_path, py, pairs, with_cgu=True)
    assert res["other_actors"]["error"] is None
    assert res["other_actors"]["n"] == res["main"]["n"]
    text = summary + json.dumps(res)
    assert SECRET_CODE not in text and SECRET_NAME not in text
    assert SECRET_NAME.upper() not in text.upper()


def test_other_actors_failure_writes_the_type_only(tmp_path):
    py, pairs = sim_panel(1, n_dep=10)
    _, res = run_main(tmp_path, py, pairs)  # no CGU path: the block fails, the rest runs
    assert res["other_actors"] == {"error": "KeyError"}
    assert res["main"]["error"] is None


# --- Done when 6: keys and finite


@pytest.mark.parametrize("seed", SEEDS)
def test_keys_and_finite(tmp_path, seed):
    py, pairs = sim_panel(seed, n_dep=20)
    summary, res = run_main(tmp_path, py, pairs)
    assert set(res) == {
        "main",
        "power",
        "count",
        "reais",
        "all_years",
        "other_actors",
        "pix",
        "estimates",
    }
    for key in ("ci_high_share", "pay_minus_lead", "b_pay", "b_lead", "b_pay_p"):
        assert res["main"][key] is not None
    assert res["power"]["mde_share"] is not None
    assert res["estimates"]["finite"] is True
    assert "not a finding" in summary
    assert "25%" in summary
    assert "descriptive" in summary
    assert summary.index("## Payment year") < summary.index("## Lead and lag")
    assert summary.index("## Lead and lag") < summary.index("## Reported only")
    for block in ("count", "reais", "all_years", "pix"):
        assert res[block]["error"] is None
        assert res[block]["n"] > 0
    assert res["pix"]["b_pix_minus_tied_se"] is not None


@pytest.mark.parametrize("seed", SEEDS)
def test_finite_is_false_when_every_mention_is_zero(tmp_path, seed):
    py, pairs = sim_panel(seed, n_dep=20)
    py = py.with_columns(pl.lit(0.0).alias("mention"), pl.lit(0.0).alias("mentions"))
    summary, res = run_main(tmp_path, py, pairs)
    assert res["main"]["base"] == 0
    assert res["main"]["effect_share"] is None
    assert res["power"]["mde_share"] is None
    assert res["estimates"]["finite"] is False
    assert "n/a" in summary


def test_a_missing_exploration_row_set_gives_nulls_not_a_crash(tmp_path):
    py, pairs = sim_panel(1, n_dep=5)
    py = py.filter(pl.col("year") < 2016)  # no row has a lag in 2016-2024
    _, res = run_main(tmp_path, py, pairs)
    assert res["main"]["n"] == 0
    assert res["estimates"]["finite"] is False


def test_no_vote_column_is_listed():
    listed = {c for cols in cm.COLUMNS.values() for c in cols}
    assert not any("vote" in c or c.startswith("votes") for c in listed)
