import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain import explore_figures

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "landowner_main", REPO / "explore" / "0017_landowner_main.py"
)
lm = importlib.util.module_from_spec(SPEC)
sys.modules["landowner_main"] = lm
SPEC.loader.exec_module(lm)
gate = lm.gate

H = lm.H
SEEDS = range(5)
N_DRAWS = 200


def code(i: int) -> str:
    return f"15{i:05d}"


def make_panel(
    seed: int = 1,
    jump: float = 0.0,
    races: int = 250,
    elections=(2008, 2012, 2016, 2020, 2024),
    agree_jump: float = 0.0,
) -> pl.DataFrame:
    """One row per race and election, with the four outcomes after the election."""
    rng = np.random.default_rng(seed)
    rows = []
    for e in elections:
        for i in range(races):
            m = float(rng.uniform(-0.2, 0.2))
            pre = float(rng.normal(0, 1))
            pre_pc = float(rng.normal(0, 1))
            at_risk = bool(rng.integers(0, 4) > 0)
            p_agree = min(max(0.4 + agree_jump * (m > 0), 0.0), 1.0)
            rows.append(
                {
                    "election": e,
                    "cd_ibge": code(i),
                    "uf": "PA",
                    "northeast": int(i % 2),
                    "main_cycle": 1,
                    "n_in_assets": 2,
                    "n_rural": 1,
                    "n_cms": int(rng.integers(0, 2)),
                    "margin_rural": m,
                    "party_rural": 11,
                    "margin_cms": float(rng.uniform(-0.2, 0.2)),
                    "population_e": 1000.0,
                    "farm_ha": 100.0,
                    "itr_pre": 1.0,
                    "itr_lag": 1.0,
                    "itr_lag_control": 1.0,
                    "ln_itr_ha_pre": pre,
                    "ln_itr_ha_lag": 0.0,
                    "ln_itr_ha_lag_control": 0.0,
                    "ln_itr_pc_pre": pre_pc,
                    "at_risk": at_risk,
                    "itr_post": 1.0,
                    "ln_itr_ha_post": float(
                        1.0 + 0.5 * m + jump * (m > 0) + 0.7 * pre + rng.normal(0, 0.1)
                    ),
                    "ln_itr_pc_post": float(0.5 * pre_pc + rng.normal(0, 0.3)),
                    "agree_in_term": (bool(rng.random() < p_agree) if at_risk else None),
                }
            )
    return pl.DataFrame(rows, infer_schema_length=None)


def draws_for(table: pl.DataFrame) -> np.ndarray:
    return gate.sign_draws(gate.n_races(table), draws=N_DRAWS)


# --- Done when 1: a planted jump


def test_h1_recovers_a_planted_jump():
    for seed in SEEDS:
        table = gate.prepare(make_panel(seed, jump=-2.0))
        est = lm.h1_block(table, draws_for(table))
        assert est["b"] == pytest.approx(-2.0, rel=0.1)
        assert est["ri_p"] < 0.05


def test_h1_without_a_jump_is_not_flagged():
    for seed in SEEDS:
        table = gate.prepare(make_panel(seed, jump=0.0))
        assert lm.h1_block(table, draws_for(table))["ri_p"] >= 0.05


# --- Done when 2: one control slope per election, against pyfixest


def pyfixest_h1(table: pl.DataFrame) -> tuple[float, float]:
    import pyfixest as pf

    w = gate.kernel_weights(table["margin"].to_numpy(), H, "triangular")
    rows = table.filter(pl.Series(w > 0)).with_columns(pl.Series("w", w[w > 0]))
    margin = rows["margin"].to_numpy()
    win = (margin > 0).astype(float)
    election = rows["election"].to_numpy()
    control = rows["ln_itr_ha_pre"].to_numpy()
    data: dict[str, np.ndarray] = {
        "y": rows["ln_itr_ha_post"].to_numpy(),
        "w": rows["w"].to_numpy(),
    }
    terms = []
    for i, e in enumerate(lm.MAIN):
        mask = (election == e).astype(float)
        data[f"d{i}"], data[f"m{i}"] = mask, mask * margin
        data[f"wm{i}"], data[f"k{i}"] = mask * win * margin, mask * control
        terms += [f"d{i}", f"m{i}", f"wm{i}", f"k{i}"]
    data["g"] = win
    terms.append("g")
    frame = pl.DataFrame({**data, "cd_ibge": rows["cd_ibge"].to_list()})
    model = pf.feols(
        "y ~ " + " + ".join(terms) + " - 1", data=frame, weights="w", vcov={"CRV1": "cd_ibge"}
    )
    return float(model.coef()["g"]), float(model.se()["g"])


def test_h1_control_has_one_coefficient_per_election():
    for seed in range(3):
        table = gate.prepare(make_panel(seed, jump=-0.5, races=120))
        est = lm.h1_block(table, None)
        b, se = pyfixest_h1(table)
        assert est["b"] == pytest.approx(b, rel=1e-6)
        assert est["se"] == pytest.approx(se, rel=1e-6)
        assert est["ci_low"] == pytest.approx(est["b"] - 1.96 * est["se"])
        assert est["ci_high"] == pytest.approx(est["b"] + 1.96 * est["se"])


# --- Done when 3: H2 rows


def test_h2_uses_only_at_risk_rows_with_a_known_outcome():
    panel = make_panel(2, races=150)
    table = gate.prepare(panel)
    rows = lm.h2_table(table)
    assert rows["at_risk"].all()
    assert rows["agree_in_term"].null_count() == 0
    assert set(rows["agree_in_term"].unique().to_list()) <= {0.0, 1.0}
    # an at-risk row with an unknown outcome and a not-at-risk row with one are both out
    broken = panel.with_columns(
        pl.when(pl.col("cd_ibge") == code(0))
        .then(None)
        .otherwise(pl.col("agree_in_term"))
        .alias("agree_in_term"),
        pl.when(pl.col("cd_ibge") == code(1))
        .then(False)
        .otherwise(pl.col("at_risk"))
        .alias("at_risk"),
    )
    kept = lm.h2_table(gate.prepare(broken))
    assert code(0) not in kept["cd_ibge"].to_list()
    assert code(1) not in kept["cd_ibge"].to_list()
    est = lm.h2_block(table, None)
    inside = rows.filter(
        pl.Series(gate.kernel_weights(rows["margin"].to_numpy(), H, "triangular") > 0)
    )
    assert est["n_units"] == inside.height
    assert est["n_null_y"] == 0
    left = inside.filter((pl.col("margin") < 0) & (pl.col("margin") > -H))["agree_in_term"]
    assert est["mean_left"] == pytest.approx(left.mean())


# --- Done when 4: the Northeast cut


def test_northeast_diff_is_the_difference_of_the_two_groups():
    for seed in range(3):
        table = gate.prepare(make_panel(seed, jump=-0.5, races=200))
        draws = draws_for(table)
        ne = lm.northeast_cut(table, draws)
        assert ne["diff"] == pytest.approx(ne["b_ne"]["b"] - ne["b_rest"]["b"])
        rows = lm.northeast_table(table)
        res = gate.fit(
            rows,
            "ln_itr_ha_post",
            H,
            lm.northeast_groups(),
            cell="ne_cell",
            control="ln_itr_ha_pre",
        )
        cov = res["cov"]
        assert ne["diff_se"] == pytest.approx(
            np.sqrt(cov[0, 0] + cov[1, 1] - 2 * cov[0, 1]), rel=1e-9
        )
        assert ne["b_ne"]["se"] == pytest.approx(np.sqrt(cov[0, 0]))
        both = lm.northeast_draws(table, draws)
        groups = lm.northeast_groups()
        one = gate.ri_draws(
            rows, "ln_itr_ha_post", H, groups, draws, (1.0, 0.0), cell="ne_cell",
            control="ln_itr_ha_pre",
        )  # fmt: skip
        two = gate.ri_draws(
            rows, "ln_itr_ha_post", H, groups, draws, (0.0, 1.0), cell="ne_cell",
            control="ln_itr_ha_pre",
        )  # fmt: skip
        assert both == pytest.approx(one - two)
        assert ne["diff_ri_p"] == pytest.approx(gate.ri_p(ne["diff"], both))


def test_northeast_cut_has_six_cells_and_drops_a_null_northeast():
    table = gate.prepare(make_panel(1, races=40))
    rows = lm.northeast_table(table)
    assert rows["ne_cell"].n_unique() == 6
    nulled = lm.northeast_table(
        table.with_columns(
            pl.when(pl.col("cd_ibge") == code(0))
            .then(None)
            .otherwise(pl.col("northeast"))
            .alias("northeast")
        )
    )
    assert nulled.filter(pl.col("cd_ibge") == code(0))["ne_cell"].null_count() == 3


# --- Done when 5: the CMS measure


def test_cms_uses_margin_cms_rows_with_n_cms_one():
    for seed in range(3):
        panel = make_panel(seed, races=200)
        _, _, results = lm.build_results(panel, draws_for(gate.prepare(panel)))
        rows = panel.filter(
            pl.col("election").is_in(list(lm.MAIN)) & (pl.col("n_cms") == 1)
        ).filter(pl.col("margin_cms").abs() < H)
        assert results["cms"]["n_races"] == rows.height
        assert results["cms"]["n_races"] != results["h1"]["n_races"]
        cms = gate.prepare(panel, margin="margin_cms", n_col="n_cms")
        direct = lm.h1_block(cms, gate.sign_draws(gate.n_races(cms), draws=N_DRAWS))
        assert results["cms"]["b"] == pytest.approx(direct["b"])
        assert results["cms"]["ri_p"] == pytest.approx(direct["ri_p"])


# --- Done when 6: robustness


def test_robustness_fits_use_the_declared_bandwidths_and_no_control():
    panel = make_panel(3, jump=-0.5, races=200)
    table = gate.prepare(panel)
    _, _, results = lm.build_results(panel, draws_for(table))
    assert (lm.H_LOW, lm.H_HIGH) == (0.10, 0.20)
    for key, h in (("h0_10", 0.10), ("h0_20", 0.20)):
        direct = gate.fit(table, "ln_itr_ha_post", h, [list(lm.MAIN)], control="ln_itr_ha_pre")
        assert results["robust"][key]["b"] == pytest.approx(float(direct["b"][0]))
        assert results["robust"][key]["n_races"] == direct["n_races"]
    plain = gate.fit(table, "ln_itr_ha_post", H, [list(lm.MAIN)])
    assert results["robust"]["no_control"]["b"] == pytest.approx(float(plain["b"][0]))
    assert set(results["robust"]["no_control"]) == set(lm.SHORT_KEYS)
    assert results["robust"]["h0_10"]["n_races"] < results["robust"]["h0_20"]["n_races"]


# --- Done when 7: the columns read


def test_the_script_reads_the_gate_columns_plus_four_outcomes():
    assert lm.MAIN_COLUMNS == [*gate.READ_COLUMNS, *lm.OUTCOMES]
    assert set(lm.OUTCOMES) == {"itr_post", "ln_itr_ha_post", "ln_itr_pc_post", "agree_in_term"}
    assert "agreement_year" not in lm.MAIN_COLUMNS
    panel = make_panel(1, races=10)
    asked: list[tuple[str, list[str]]] = []

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        asked.append((name, list(columns)))
        year = int(name.split("_")[1])
        return panel.filter(pl.col("election") == year).select(columns)

    half = frozenset(code(i) for i in range(5))
    loaded = lm.load(read, half)
    assert [name for name, _ in asked] == [f"panel_{e}" for e in gate.ELECTIONS]
    assert all(columns == lm.MAIN_COLUMNS for _, columns in asked)
    assert set(loaded["cd_ibge"].to_list()) == set(half)  # restricted to the half
    source = (REPO / "explore" / "0017_landowner_main.py").read_text(encoding="utf-8")
    assert "mayor_incumbency_panel" not in source.replace("never", "")
    assert "agreement_year" not in [line for line in lm.MAIN_COLUMNS]


# --- Done when 8 and 9: results.json and the figures


def no_constant(token: str):
    raise ValueError(f"not standard JSON: {token}")


def test_results_json_has_every_key_and_both_figures(tmp_path):
    panel = make_panel(4, jump=-0.5, agree_jump=0.2, races=200)
    draws = draws_for(gate.prepare(panel))
    summary, results = lm.run(panel, draws, tmp_path)
    lm.write_results(tmp_path, summary, results)
    parsed = json.loads(
        (tmp_path / "results.json").read_text(encoding="utf-8"), parse_constant=no_constant
    )
    assert isinstance(parsed["estimates"]["finite"], bool) and parsed["estimates"]["finite"]
    for name in ("h1", "pc", "h2", "cms"):
        assert set(parsed[name]) >= set(lm.BLOCK_KEYS)
    assert "mean_left" in parsed["h2"]
    ne = parsed["northeast"]
    assert {"b", "se"} <= set(ne["b_ne"]) and {"b", "se"} <= set(ne["b_rest"])
    assert {"diff", "diff_se", "diff_ri_p"} <= set(ne)
    for name in ("h0_10", "h0_20", "no_control"):
        assert set(parsed["robust"][name]) == set(lm.SHORT_KEYS)
    assert set(parsed["descriptive"]["e2008"]) == {"b", "se", "n_races"}
    text = (tmp_path / "summary.md").read_text(encoding="utf-8")
    for needle in ("2022", "Receita", "inferred from the transfer series", "is a finding"):
        assert needle in text
    assert explore_figures.check_figures(tmp_path) == sorted(lm.FIGURES)
    assert parsed["figures"]["count"] == 2


def test_a_missing_2008_control_makes_finite_false():
    panel = make_panel(2, races=120).with_columns(
        pl.when(pl.col("election") == 2008)
        .then(None)
        .otherwise(pl.col("ln_itr_ha_pre"))
        .alias("ln_itr_ha_pre")
    )
    _, _, results = lm.build_results(panel, draws_for(gate.prepare(panel)))
    assert results["estimates"]["finite"] is False
    assert results["descriptive"]["e2008"]["b"] is None
