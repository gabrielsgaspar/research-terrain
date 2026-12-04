import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "landowner_gate", REPO / "explore" / "0017_landowner_gate.py"
)
lg = importlib.util.module_from_spec(SPEC)
sys.modules["landowner_gate"] = lg
SPEC.loader.exec_module(lg)

H = lg.H
SEEDS = range(5)
OUTCOMES = ("itr_post", "ln_itr_ha_post", "ln_itr_pc_post", "agreement_year", "agree_in_term")


def code(i: int) -> str:
    return f"15{i:05d}"


def make_data(
    plant: str = "none",
    races: int = 80,
    seed: int = 5,
    margin_cap: float = 0.2,
    elections=lg.ELECTIONS,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """One panel row per race and election, and the incumbency panel (two rows per race).

    `plant` "female": the rural finalist's `fin_female` is 1 when it wins and 0 when it loses.
    """
    rng = np.random.default_rng(seed)
    panel_rows, cov_rows = [], []
    for e in elections:
        for i in range(races):
            m = float(rng.uniform(-margin_cap, margin_cap))
            female = (m > 0) if plant == "female" else bool(rng.integers(0, 2))
            panel_rows.append(
                {
                    "election": e,
                    "cd_ibge": code(i),
                    "uf": "PA",
                    "northeast": int(rng.integers(0, 2)),
                    "main_cycle": 1,
                    "n_in_assets": 2,
                    "n_rural": 1,
                    "n_cms": int(rng.integers(0, 2)),
                    "margin_rural": m,
                    "party_rural": 11,
                    "margin_cms": float(rng.uniform(-margin_cap, margin_cap)),
                    "population_e": float(np.exp(rng.normal(9, 1))),
                    "farm_ha": float(np.exp(rng.normal(8, 1))),
                    "itr_pre": 1.0,
                    "itr_lag": 1.0,
                    "itr_lag_control": 1.0,
                    "ln_itr_ha_pre": float(rng.normal(0, 1)),
                    "ln_itr_ha_lag": float(rng.normal(0, 1)),
                    "ln_itr_ha_lag_control": float(rng.normal(0, 1)),
                    "ln_itr_pc_pre": float(rng.normal(0, 1)),
                    "at_risk": bool(rng.integers(0, 2)),
                }
            )
            for party, is_rural in ((11, True), (12, False)):
                cov_rows.append(
                    {
                        "election": e,
                        "cd_ibge": code(i),
                        "party": party,
                        "fin_female": female if is_rural else bool(rng.integers(0, 2)),
                        "fin_age": float(np.round(rng.normal(50, 8))),
                        "fin_higher_ed": bool(rng.integers(0, 2)),
                        "finalist_eligible": bool(rng.integers(0, 2)),
                        "party_held_mayor_lag": bool(rng.integers(0, 2)),
                    }
                )
    return pl.DataFrame(panel_rows, infer_schema_length=None), pl.DataFrame(
        cov_rows, infer_schema_length=None
    )


def small_draws(table: pl.DataFrame, n: int = 200) -> np.ndarray:
    return lg.sign_draws(lg.n_races(table), draws=n)


def joined(panel: pl.DataFrame, covariates: pl.DataFrame) -> pl.DataFrame:
    return lg.join_covariates(lg.prepare(panel), covariates)


def planted_table(
    jump: float = 2.0, seed: int = 1, elections=(2012, 2016), slope: float = 0.7
) -> pl.DataFrame:
    """One row per race over 300 municipalities per election, y with a planted jump.

    `slope` is the effect of the column `control` on y.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for e in elections:
        for i in range(300):
            margin = float(rng.uniform(-0.2, 0.2))
            control = float(rng.normal(0, 1))
            rows.append(
                {
                    "election": e,
                    "cd_ibge": code(i),
                    "margin_rural": margin,
                    "n_rural": 1,
                    "control": control,
                    "y": 1.0
                    + 0.5 * margin
                    + jump * (margin > 0)
                    + slope * control
                    + rng.normal(0, 0.1),
                }
            )
    return lg.prepare(pl.DataFrame(rows))


# --- Done when 1: the model matches pyfixest


def pyfixest_fit(table: pl.DataFrame, kernel: str, groups, control: str | None = None):
    import pyfixest as pf

    w = lg.kernel_weights(table["margin"].to_numpy(), H, kernel)
    rows = table.filter(pl.Series(w > 0)).with_columns(pl.Series("w", w[w > 0]))
    margin = rows["margin"].to_numpy()
    win = (margin > 0).astype(float)
    cells = sorted({c for grp in groups for c in grp})
    data: dict[str, np.ndarray] = {"y": rows["y"].to_numpy(), "w": rows["w"].to_numpy()}
    terms = []
    for i, c in enumerate(cells):
        mask = (rows["election"].to_numpy() == c).astype(float)
        data[f"d{i}"], data[f"m{i}"], data[f"wm{i}"] = mask, mask * margin, mask * win * margin
        terms += [f"d{i}", f"m{i}", f"wm{i}"]
        if control is not None:
            data[f"k{i}"] = mask * rows[control].to_numpy()
            terms.append(f"k{i}")
    for j, grp in enumerate(groups):
        data[f"g{j}"] = win * np.isin(rows["election"].to_numpy(), list(grp)).astype(float)
        terms.append(f"g{j}")
    frame = pl.DataFrame({**data, "cd_ibge": rows["cd_ibge"].to_list()})
    model = pf.feols(
        "y ~ " + " + ".join(terms) + " - 1",
        data=frame,
        weights="w",
        vcov={"CRV1": "cd_ibge"},
    )
    names = [f"g{j}" for j in range(len(groups))]
    return model.coef()[names].to_numpy(), model.se()[names].to_numpy()


@pytest.mark.parametrize("kernel", ["triangular", "uniform"])
@pytest.mark.parametrize("control", [None, "control"])
def test_fit_matches_pyfixest_weighted_clustered(kernel, control):
    for seed in SEEDS:
        table = planted_table(2.0, seed=seed)
        mine = lg.fit(table, "y", H, [[2012, 2016]], kernel, control=control)
        b, se = pyfixest_fit(table, kernel, [[2012, 2016]], control)
        assert mine["b"] == pytest.approx(b, rel=1e-6)
        assert mine["se"] == pytest.approx(se, rel=1e-6)


def test_fit_with_two_groups_matches_pyfixest():
    table = planted_table(2.0, seed=2)
    mine = lg.fit(table, "y", H, [[2012], [2016]], control="control")
    b, se = pyfixest_fit(table, "triangular", [[2012], [2016]], "control")
    assert mine["b"] == pytest.approx(b, rel=1e-6)
    assert mine["se"] == pytest.approx(se, rel=1e-6)
    assert mine["cov"].shape == (2, 2)


# --- Done when 2: the kernel


def test_kernel_weights():
    m = np.array([0.0, 0.0675, -0.0675, 0.134, 0.135, -0.135, 0.2])
    tri = lg.kernel_weights(m, H, "triangular")
    assert tri == pytest.approx([1.0, 0.5, 0.5, 1 - 0.134 / 0.135, 0.0, 0.0, 0.0])
    uni = lg.kernel_weights(m, H, "uniform")
    assert uni.tolist() == [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0]
    with pytest.raises(lg.GateError):
        lg.kernel_weights(m, H, "gaussian")


# --- Done when 3: the re-flip


def test_reflip_changes_win_where_the_sign_is_minus_and_keeps_weights():
    for seed in SEEDS:
        panel, _ = make_data(races=30, seed=seed, elections=lg.MAIN)
        table = lg.prepare(panel)
        margin = table["margin"].to_numpy()
        race = table["race"].to_numpy()
        win = table["win"].to_numpy()
        signs = lg.sign_draws(lg.n_races(table), draws=1)[0]
        flipped, new_win = lg.flip(margin, race, signs)
        changed = new_win != win
        assert np.array_equal(changed, (signs[race] < 0) & (margin != 0))
        assert np.array_equal(np.abs(flipped), np.abs(margin))
        assert np.array_equal(
            lg.kernel_weights(flipped, H, "triangular"), lg.kernel_weights(margin, H, "triangular")
        )


def test_a_tie_is_not_a_win():
    panel, _ = make_data(races=5, seed=1, elections=lg.MAIN)
    table = lg.prepare(panel.with_columns(pl.lit(0.0).alias("margin_rural")))
    assert not table["win"].any()


def test_sign_draws_use_the_fixed_seed():
    draws = lg.sign_draws(50)
    assert draws.shape == (2000, 50)
    assert set(np.unique(draws).tolist()) == {-1, 1}
    assert lg.SEED == 20261203 and lg.DRAWS == 2000
    assert np.array_equal(draws, lg.sign_draws(50, 2000, 20261203))
    assert not np.array_equal(draws, lg.sign_draws(50, 2000, 1))


# --- Done when 4: a planted jump


@pytest.mark.parametrize("kernel", ["triangular", "uniform"])
def test_fit_recovers_a_planted_jump(kernel):
    for seed in SEEDS:
        table = planted_table(2.0, seed=seed, slope=0.0)
        result = lg.fit(table, "y", H, [[2012, 2016]], kernel)
        assert result["b"][0] == pytest.approx(2.0, rel=0.1)
    with_control = lg.fit(planted_table(2.0), "y", H, [[2012, 2016]], control="control")
    assert with_control["b"][0] == pytest.approx(2.0, rel=0.1)


def test_ri_draws_centre_on_zero_and_give_p():
    table = planted_table(2.0)
    draws = lg.sign_draws(lg.n_races(table), draws=100)
    b_draws = lg.ri_draws(table, "y", H, [[2012, 2016]], draws, (1.0,))
    assert b_draws.shape == (100,)
    assert np.all(np.isfinite(b_draws))
    observed = lg.fit(table, "y", H, [[2012, 2016]])["b"][0]
    assert lg.ri_p(observed, b_draws) == pytest.approx(1 / 101)
    assert lg.ri_p(0.0, b_draws) == 1.0
    assert np.isnan(lg.ri_p(float("nan"), b_draws))


def test_fit_counts_null_y_drops_null_control_and_other_cells():
    table = planted_table(2.0).with_columns(
        pl.when(pl.col("cd_ibge") == code(0)).then(None).otherwise(pl.col("y")).alias("y")
    )
    base = lg.fit(planted_table(2.0), "y", H, [[2012]])
    one = lg.fit(table, "y", H, [[2012]])
    assert one["n_null_y"] > 0
    assert one["n_units"] == base["n_units"] - one["n_null_y"]
    no_control = table.with_columns(
        pl.when(pl.col("cd_ibge") < code(100))
        .then(None)
        .otherwise(pl.col("control"))
        .alias("control")
    )
    with_c = lg.fit(no_control, "y", H, [[2012]], control="control")
    assert with_c["n_units"] < one["n_units"]


# --- Done when 5: balance


def omnibus(plant: str, seed: int) -> float:
    panel, covariates = make_data(plant, races=120, seed=seed, elections=lg.MAIN)
    table = joined(panel, covariates)
    return lg.balance_at(table, small_draws(table), H)["omnibus_p"]


def test_balance_flags_a_planted_jump():
    for seed in SEEDS:
        assert omnibus("female", seed) < 0.05


def test_balance_without_a_jump_is_not_flagged():
    for seed in SEEDS:
        assert omnibus("none", seed) >= 0.05


def test_balance_reports_the_seven_covariates_and_leaves_null_ones_out():
    panel, covariates = make_data("none", races=60, seed=3, elections=lg.MAIN)
    covariates = covariates.with_columns(
        pl.when(pl.col("cd_ibge") == code(0))
        .then(None)
        .otherwise(pl.col("fin_age"))
        .alias("fin_age")
    )
    table = joined(panel, covariates)
    out = lg.balance_at(table, small_draws(table, 20), H)
    assert set(out["covariates"]) == set(lg.BALANCE) and len(lg.BALANCE) == 7
    assert out["covariates"]["fin_age"]["n_units"] < out["covariates"]["fin_female"]["n_units"]
    assert set(out["covariates"]["ln_pop"]) == set(lg.FIT_FIELDS)
    assert out["min_p_covariate"] in lg.BALANCE
    assert out["omnibus_p"] >= out["min_p"]


def test_town_logs_are_null_when_not_positive():
    panel, covariates = make_data("none", races=10, seed=2, elections=lg.MAIN)
    panel = panel.with_columns(
        pl.when(pl.col("cd_ibge") == code(0))
        .then(0.0)
        .otherwise(pl.col("farm_ha"))
        .alias("farm_ha"),
        pl.when(pl.col("cd_ibge") == code(1))
        .then(None)
        .otherwise(pl.col("population_e"))
        .alias("population_e"),
    )
    table = joined(panel, covariates)
    assert table.filter(pl.col("cd_ibge") == code(0))["ln_farm_ha"].null_count() == 3
    assert table.filter(pl.col("cd_ibge") == code(1))["ln_pop"].null_count() == 3
    assert table.filter(pl.col("cd_ibge") == code(2))["ln_pop"].null_count() == 0


# --- Done when 6: the placebo rule


@pytest.mark.parametrize(
    ("b", "p", "fail"),
    [(0.2, 0.01, 1), (-0.2, 0.01, 1), (0.1, 0.01, 0), (0.2, 0.2, 0), (0.1, 0.2, 0)],
)
def test_placebo_fail_needs_both(b, p, fail):
    assert lg.placebo_fail(b, p) == fail
    assert isinstance(lg.placebo_fail(b, p), int)


def test_placebo_fail_edges_and_non_finite():
    assert lg.placebo_fail(0.15, 0.01) == 0
    assert lg.placebo_fail(0.2, 0.05) == 0
    with pytest.raises(lg.GateError):
        lg.placebo_fail(float("nan"), 0.01)


def test_placebo_reports_three_outcomes():
    panel, covariates = make_data("none", races=60, seed=4, elections=lg.MAIN)
    table = joined(panel, covariates)
    out = lg.placebo_at(table, small_draws(table, 20), H)
    assert out["fail"] in (0, 1)
    for name in ("ln_itr_pc_pre", "at_risk"):
        assert set(out[name]) == set(lg.FIT_FIELDS)
    assert set(lg.FIT_FIELDS) <= set(out)


# --- Done when 7: power


def test_mde_is_2_80_times_the_sd_of_the_draws():
    for seed in SEEDS:
        panel, covariates = make_data("none", races=60, seed=seed, elections=lg.MAIN)
        table = joined(panel, covariates)
        draws = small_draws(table, 100)
        power = lg.power_at(table, draws, H)
        b_draws = lg.ri_draws(
            table,
            "ln_itr_ha_lag",
            H,
            [list(lg.MAIN)],
            draws,
            (1.0,),
            control="ln_itr_ha_lag_control",
        )
        sd = float(np.std(b_draws[np.isfinite(b_draws)], ddof=1))
        assert power["sd"] == pytest.approx(sd)
        assert power["mde"] == pytest.approx(2.80 * power["sd"])
        assert power["mde_no_control"] > 0
        assert power["n_races"] == power["n_units"] > 0


# --- Done when 8: the sample


def test_sample_is_2012_to_2020_rows_with_one_rural_finalist():
    panel, _ = make_data("none", races=10, seed=1)
    n_rural = (
        pl.when(pl.col("cd_ibge") == code(0))
        .then(0)
        .when(pl.col("cd_ibge") == code(1))
        .then(2)
        .otherwise(pl.col("n_rural"))
    )
    panel = panel.with_columns(
        n_rural.alias("n_rural"),
        pl.when(pl.col("cd_ibge") == code(2))
        .then(None)
        .otherwise(pl.col("margin_rural"))
        .alias("margin_rural"),
    )
    table = lg.prepare(panel)
    assert set(table["election"].to_list()) == set(lg.MAIN)
    assert table.height == 3 * 7
    assert not set(table["cd_ibge"].to_list()) & {code(0), code(1), code(2)}
    assert table["race"].to_list() == list(range(table.height))
    assert table.select("election", "cd_ibge").equals(
        table.select("election", "cd_ibge").sort("election", "cd_ibge")
    )
    # rows of 2008, 2024 and n_rural 0 or 2 are in no fit
    joined_table = lg.join_covariates(table, make_data("none", races=10, seed=1)[1])
    result = lg.fit(joined_table, "ln_itr_ha_pre", 1.0, [list(lg.MAIN)])
    assert result["n_units"] <= table.height
    assert lg.fit(joined_table, "ln_itr_ha_pre", 1.0, [[2008, 2024]])["n_units"] == 0


def test_counts_separate_main_years_from_descriptive_years():
    panel, covariates = make_data("none", races=80, seed=2, margin_cap=0.3)
    table = joined(panel, covariates)
    counts = lg.counts_at(table, panel, H)

    def close(e: int) -> int:
        inside = (pl.col("election") == e) & (pl.col("margin_rural").abs() < H)
        return panel.filter(inside).height

    assert counts["races_h_e2012"] == close(2012)
    assert counts["races_h_e2008"] == close(2008)
    assert counts["races_h_e2024"] == close(2024)
    assert counts["races_h"] == sum(counts[f"races_h_e{e}"] for e in lg.MAIN)
    assert counts["wins_h"] <= counts["races_h"]
    assert counts["races_h_northeast"] <= counts["races_h"]
    cms = panel.filter(
        pl.col("election").is_in(list(lg.MAIN))
        & (pl.col("n_cms") == 1)
        & (pl.col("margin_cms").abs() < H)
    ).height
    assert counts["cms_races_h"] == cms
    assert counts["with_stand_in_h"] == counts["with_itr_pre_h"] == counts["races_h"]
    assert counts["unjoined_h"] == 0


def test_counts_use_the_triangular_edge():
    panel, covariates = make_data("none", races=20, seed=2, margin_cap=0.1)
    panel = panel.with_columns(
        pl.when((pl.col("election") == 2012) & (pl.col("cd_ibge") == code(0)))
        .then(H)
        .otherwise(pl.col("margin_rural"))
        .alias("margin_rural")
    )
    table = joined(panel, covariates)
    assert lg.counts_at(table, panel, H)["races_h_e2012"] == 19


# --- Done when 9: what is read


def test_read_columns_hold_no_outcome():
    for column in OUTCOMES:
        assert column not in lg.READ_COLUMNS
        assert column not in lg.COVARIATE_COLUMNS
    assert len(lg.READ_COLUMNS) == len(set(lg.READ_COLUMNS)) == 21
    for column in lg.COVARIATE_COLUMNS:
        assert not column.endswith("_next"), column
        assert not column.startswith("amend_"), column
        assert column != "party_next"
    assert lg.COVARIATE_COLUMNS == [
        "election",
        "cd_ibge",
        "party",
        "fin_female",
        "fin_age",
        "fin_higher_ed",
        "finalist_eligible",
        "party_held_mayor_lag",
    ]


# --- Done when 10: the exploration half


def test_load_panel_and_covariates_restrict_before_anything_else():
    panel, covariates = make_data("none", races=6, seed=1)
    half = frozenset(code(i) for i in range(3))
    calls = []

    def read_panel(name: str, columns: list[str]) -> pl.DataFrame:
        calls.append((name, columns))
        return panel.filter(pl.col("election") == int(name.removeprefix("panel_"))).select(columns)

    def read_cov(name: str, columns: list[str]) -> pl.DataFrame:
        calls.append((name, columns))
        return covariates.filter(pl.col("election") == int(name.removeprefix("panel_"))).select(
            columns
        )

    loaded = lg.load_panel(read_panel, half)
    assert [c[0] for c in calls] == [f"panel_{e}" for e in lg.ELECTIONS]
    assert all(c[1] == lg.READ_COLUMNS for c in calls)
    assert set(loaded["cd_ibge"].to_list()) == set(half)
    assert loaded.height == 5 * 3
    calls.clear()
    cov = lg.load_covariates(read_cov, half)
    assert [c[0] for c in calls] == [f"panel_{e}" for e in lg.MAIN]
    assert all(c[1] == lg.COVARIATE_COLUMNS for c in calls)
    assert set(cov["cd_ibge"].to_list()) == set(half)
    assert cov.height == 3 * 3 * 2


def test_main_restricts_with_the_national_half():
    source = (REPO / "explore" / "0017_landowner_gate.py").read_text(encoding="utf-8")
    assert "exploration_municipalities(store, national=True)" in source
    assert "restrict(" in source
    assert "sealed/" in source  # the manifest reader skips sealed copies


# --- Done when 11: the covariate join


def test_join_uses_party_rural_and_leaves_an_unjoined_race_null():
    panel, covariates = make_data("none", races=10, seed=2, elections=lg.MAIN)
    # the other finalist has party 12: make its fin_age recognisable
    covariates = covariates.with_columns(
        pl.when(pl.col("party") == 12).then(-1.0).otherwise(pl.col("fin_age")).alias("fin_age")
    )
    # race 0 of 2012 has no row in the incumbency panel; race 1 names the other party
    covariates = covariates.filter(~((pl.col("election") == 2012) & (pl.col("cd_ibge") == code(0))))
    panel = panel.with_columns(
        pl.when((pl.col("election") == 2012) & (pl.col("cd_ibge") == code(1)))
        .then(12)
        .otherwise(pl.col("party_rural"))
        .alias("party_rural")
    )
    table = lg.join_covariates(lg.prepare(panel), covariates)
    assert table.height == 30
    first = table.filter((pl.col("election") == 2012) & (pl.col("cd_ibge") == code(0)))
    assert first["joined"].null_count() == 1
    assert first["fin_age"].null_count() == 1 and first["fin_female"].null_count() == 1
    second = table.filter((pl.col("election") == 2012) & (pl.col("cd_ibge") == code(1)))
    assert second["fin_age"].to_list() == [-1.0]
    other = table.filter((pl.col("election") == 2016) & (pl.col("cd_ibge") == code(1)))
    assert other["fin_age"].item() > 0
    counts = lg.counts_at(table, panel, 1.0)
    assert counts["unjoined_h"] == 1


def test_join_refuses_duplicate_party_rows():
    panel, covariates = make_data("none", races=5, seed=2, elections=lg.MAIN)
    with pytest.raises(lg.GateError):
        lg.join_covariates(lg.prepare(panel), pl.concat([covariates, covariates.head(1)]))


def test_prepare_refuses_two_rows_in_a_race():
    panel, _ = make_data("none", races=5, seed=2, elections=lg.MAIN)
    with pytest.raises(lg.GateError):
        lg.prepare(pl.concat([panel, panel.head(1)]))


# --- Done when 12: results.json


def refuse(token: str):
    raise AssertionError(f"non-standard JSON constant {token}")


def test_results_carry_every_kill_rule_key_and_parse_as_json(tmp_path):
    from terrain.explore import write_results

    panel, covariates = make_data("none", races=60, seed=3, margin_cap=0.3)
    table = lg.prepare(panel)
    results = lg.build_results(panel, covariates, small_draws(table, 50))
    summary = lg.summarize(results)
    write_results(tmp_path, summary, results)
    parsed = json.loads(
        (tmp_path / "results.json").read_text(encoding="utf-8"), parse_constant=refuse
    )
    for field in (*lg.RULE_FIELDS, "estimates.finite", "design.h", "design.kernel"):
        assert lg._get(parsed, field) is not None
    assert parsed["design"] == {"h": 0.135, "kernel": "triangular", "seed": 20261203, "draws": 50}
    assert parsed["placebo"]["fail"] in (0, 1)
    assert isinstance(parsed["estimates"]["finite"], bool)
    assert parsed["estimates"]["finite"] is True
    assert isinstance(parsed["counts"]["races_h"], int)
    for key in (
        "races_h_e2012",
        "races_h_e2016",
        "races_h_e2020",
        "races_h_northeast",
        "wins_h",
        "cms_races_h",
        "with_stand_in_h",
        "with_itr_pre_h",
        "unjoined_h",
        "races_h_e2008",
        "races_h_e2024",
    ):
        assert key in parsed["counts"]
    assert set(parsed["balance"]["covariates"]) == set(lg.BALANCE)
    assert set(parsed["balance"]["covariates"]["fin_age"]) == set(lg.FIT_FIELDS)
    for name in lg.PLACEBO_REPORTED:
        assert set(parsed["placebo"][name]) == set(lg.FIT_FIELDS)
    assert set(parsed["power"]) == {"sd", "mde", "mde_no_control", "n_races", "n_units"}
    assert parsed["power"]["mde"] == pytest.approx(2.80 * parsed["power"]["sd"])
    assert "stand-in outcome read before the term" in summary
    assert "not proof of balance" in summary
    assert "nothing on the exploration half is a finding" in summary.lower()


def test_non_finite_numbers_become_null_and_make_estimates_not_finite():
    panel, covariates = make_data("none", races=60, seed=3, margin_cap=0.3)
    panel = panel.with_columns(pl.lit(None, dtype=pl.Float64).alias("ln_pop_unused"))
    covariates = covariates.with_columns(pl.lit(None, dtype=pl.Boolean).alias("fin_higher_ed"))
    table = lg.prepare(panel)
    results = lg.build_results(panel, covariates, small_draws(table, 20))
    assert results["balance"]["covariates"]["fin_higher_ed"]["b"] is None
    assert results["estimates"]["finite"] is False
    json.dumps(results, allow_nan=False)


def test_k_fields_raise_when_they_cannot_be_computed():
    panel, covariates = make_data("none", races=40, seed=1, elections=(2012,))
    table = lg.prepare(panel)
    with pytest.raises(lg.GateError):
        lg.build_results(panel, covariates, small_draws(table, 20))


def test_clean_turns_nan_into_null():
    assert lg._clean({"a": float("nan"), "b": np.float64(1.5), "c": np.int64(3)}) == {
        "a": None,
        "b": 1.5,
        "c": 3,
    }
    assert lg._all_finite({"a": 1.0, "b": [2.0]})
    assert not lg._all_finite({"a": float("inf")})
    assert not lg._all_finite({"a": None})


# --- The functions step s3 reuses


def test_functions_s3_reuses_exist():
    for name in (
        "load_panel",
        "load_covariates",
        "prepare",
        "n_races",
        "sign_draws",
        "flip",
        "kernel_weights",
        "fit",
        "ri_draws",
        "ri_p",
    ):
        assert callable(getattr(lg, name))
    assert lg.H == 0.135 and lg.MAIN == (2012, 2016, 2020)
    for name in ("SEED", "DRAWS", "READ_COLUMNS", "COVARIATE_COLUMNS"):
        assert hasattr(lg, name)
    table = planted_table(2.0)
    result = lg.fit(table, "y", H, [[2012]], control="control")
    assert {"b", "se", "cov", "n_units", "n_races", "n_null_y"} <= set(result)
