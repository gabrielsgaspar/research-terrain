import importlib.util
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "explore" / "0014_link_gate_ratio_f1.py"
SPEC = importlib.util.spec_from_file_location("link_gate_ratio_under_test", SCRIPT)
fk = importlib.util.module_from_spec(SPEC)
sys.modules["link_gate_ratio_under_test"] = fk
SPEC.loader.exec_module(fk)

link = fk.link
gate = fk.gate12
H = fk.H
SEEDS = [1, 2, 3, 4, 5]


def make_panels(races: int = 100, seed: int = 1) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Mayor rows (two per race, 2016 and 2020) and the amendment rows that join to them.

    S and P are drawn at random and independently, so R = S / P varies.
    """
    rng = np.random.default_rng(seed)
    mayor, amend = [], []
    for e in link.ELECTIONS:
        n = 2 * races
        margin = np.repeat(rng.uniform(0.0005, 0.25, races), 2) * np.tile([1, -1], races)
        win = margin > 0
        number = np.where(win, 13, 45)
        s = rng.uniform(0.0, 0.2, n)
        joined = rng.random(n) < 0.8
        town = np.repeat(np.arange(races), 2)
        pop = np.repeat(rng.integers(5000, 50000, races), 2)
        mayor.append(
            pl.DataFrame(
                {
                    "election": np.full(n, e),
                    "cd_ibge": [f"15{i:05d}" for i in town],
                    "uf": ["PA" if i % 2 else "MA" for i in town],
                    "party": [str(x) for x in number],
                    "margin": margin,
                    "win": win,
                    "fin_female": rng.random(n) < 0.3,
                    "fin_age": np.round(rng.normal(50, 8, n)),
                    "fin_higher_ed": rng.random(n) < 0.5,
                    "party_held_mayor_lag": rng.random(n) < 0.4,
                    "ln_pop": np.repeat(rng.normal(9, 1, races), 2),
                    "bench_fed": rng.integers(0, 3, n),
                    "finalist_eligible": rng.random(n) < 0.8,
                }
            )
        )
        value = 0.5 + rng.normal(0, 0.3, n)
        for r in np.flatnonzero(joined):
            p_share = rng.uniform(0.1, 0.5)
            amend.append(
                {
                    "cycle": link.CYCLE_OF[e],
                    "m": e,
                    "cd_ibge": f"15{town[r]:05d}",
                    "deputy": f"{e}_{r}_0",
                    "deputy_party": str(number[r]),
                    "deputy_elected": True,
                    "population_m": int(pop[r]),
                    "margin": float(margin[r]),
                    "share_t0": float(s[r]),
                    "party_share_t0": float(p_share),
                    "amend_pre_total": float(pop[r] * (math.exp(value[r]) - 1)),
                }
            )
    return pl.concat(mayor), pl.DataFrame(amend)


def run(mayor, amend, n: int = 200):
    table, _ = link.join(mayor, link.party_cells(amend))
    draws = gate.sign_draws(gate.n_races(table), draws=n)
    return fk.build_results(mayor, amend, draws)


def frame(rows):
    """rows: (election, margin, joined, S, P)."""
    return pl.DataFrame(
        {
            "election": [r[0] for r in rows],
            "margin": [r[1] for r in rows],
            "joined": [r[2] for r in rows],
            "S": [r[3] for r in rows],
            "P": [r[4] for r in rows],
        },
        schema_overrides={"S": pl.Float64, "P": pl.Float64},
    )


# --- R = S / P


def test_r_is_s_over_p_and_zero_where_p_is_zero_or_null():
    table = frame(
        [
            (2016, 0.01, True, 0.1, 0.4),
            (2016, 0.02, True, 0.2, 0.0),
            (2016, 0.03, True, 0.3, None),
            (2020, 0.04, True, 0.6, 0.3),  # R above 1
            (2020, 0.05, True, None, 0.3),  # S null
            (2020, 0.06, False, 0.0, None),  # not joined: R stays null
            (2020, 0.07, True, 0.0, 0.0),
        ]
    )
    out, counts = fk.add_r(table)
    r = out["R"].to_list()
    assert r[0] == pytest.approx(0.25)
    assert r[1] == 0.0
    assert r[2] == 0.0
    assert r[3] == pytest.approx(2.0)
    assert r[4] == 0.0
    assert r[5] is None
    assert r[6] == 0.0
    assert counts == {"e2016": 2, "e2020": 2}
    # the real S is untouched
    assert out["S"].to_list() == table["S"].to_list()


def test_high_follows_the_median_of_r_and_not_the_median_of_s():
    # S: 0.1, 0.2, 0.3, 0.4 (median 0.25) splits {0.1, 0.2} | {0.3, 0.4}.
    # P makes R = 0.5, 0.1, 0.6, 0.2 (median 0.35) split {0.1, 0.2} | {0.5, 0.6}:
    # the rows with S = 0.2 and S = 0.3 swap sides.
    table = frame(
        [
            (2016, 0.01, True, 0.1, 0.2),
            (2016, -0.01, True, 0.2, 2.0),
            (2020, 0.02, True, 0.3, 0.5),
            (2020, -0.02, True, 0.4, 2.0),
            (2020, 0.03, False, 0.0, None),
        ]
    )
    table, _ = fk.add_r(table)
    median_s, _ = link.measure_cuts(table)
    median_r, _ = fk.r_cuts(table)
    assert median_s == pytest.approx(0.25)
    assert median_r == pytest.approx(0.35)
    by_s = link.add_cells(table, median_s)["high"].to_list()
    marked = fk.add_cells_r(table, median_r)
    assert by_s[:4] == [0, 0, 1, 1]
    assert marked["high"].to_list() == [1, 0, 1, 0, None]
    assert marked["cell"].to_list() == ["2016_1", "2016_0", "2020_1", "2020_0", None]
    # R equal to the median is high
    assert fk.add_cells_r(table, 0.1)["high"].to_list()[1] == 1
    assert marked["S"].to_list() == table["S"].to_list()


# --- The median, the terciles and the bins


def test_median_terciles_and_eleven_bins_on_a_small_table():
    rows = [
        # inside h and joined: R = 0.0, 0.2, 0.5, 1.0, 1.0, 2.0
        (2016, 0.01, True, 0.0, 0.5),
        (2016, -0.02, True, 0.1, 0.5),
        (2016, 0.03, True, 0.25, 0.5),
        (2016, -0.04, True, 0.5, 0.5),
        (2020, 0.05, True, 0.3, 0.3),
        (2020, -0.06, True, 0.6, 0.3),
        # not used: outside h, exactly at h, not joined
        (2016, 0.30, True, 0.9, 0.1),
        (2016, H, True, 0.9, 0.1),
        (2020, 0.01, False, 0.0, None),
    ]
    table, _ = fk.add_r(frame(rows))
    median, cuts = fk.r_cuts(table)
    r = np.array([0.0, 0.2, 0.5, 1.0, 1.0, 2.0])
    assert median == pytest.approx(float(np.median(r)))
    assert cuts == pytest.approx(list(np.quantile(r, [1 / 3, 2 / 3])))
    out = fk.measure_r(table, median, cuts, {"e2016": 0, "e2020": 0})
    edges = link.BIN_EDGES
    assert len(edges) == 11
    # 2016: R = 0.0, 0.2, 0.5, 1.0 -> bins [0, .02), [.2, .3), [.5, .75), [.75, 1] closed
    assert out["r_bins"]["e2016"] == [1, 0, 0, 0, 0, 1, 0, 0, 1, 1, 0]
    # 2020: R = 1.0, 2.0 -> the tenth bin closed at 1, then the open bin above 1
    assert out["r_bins"]["e2020"] == [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1]
    assert all(len(v) == 11 for v in out["r_bins"].values())
    assert out["r_mean"]["e2016"] == pytest.approx(np.mean([0.0, 0.2, 0.5, 1.0]))
    assert out["r_p_zero"] == {"e2016": 0, "e2020": 0}


def test_correlations_of_r_with_s_and_with_p_use_joined_rows_inside_h():
    rows = [
        (2016, 0.01, True, 0.1, 0.5),
        (2016, 0.02, True, 0.2, 0.4),
        (2016, 0.03, True, 0.1, 0.1),
        (2016, 0.04, True, 0.4, 0.8),
        (2016, 0.50, True, 0.9, 0.9),  # outside h
        (2020, 0.01, True, 0.2, 0.2),  # one row: no correlation
    ]
    table, _ = fk.add_r(frame(rows))
    median, cuts = fk.r_cuts(table)
    out = fk.measure_r(table, median, cuts, {"e2016": 0, "e2020": 0})
    s = np.array([0.1, 0.2, 0.1, 0.4])
    p = np.array([0.5, 0.4, 0.1, 0.8])
    r = s / p
    assert out["corr_rs"]["e2016"] == pytest.approx(np.corrcoef(r, s)[0, 1])
    assert out["corr_rp"]["e2016"] == pytest.approx(np.corrcoef(r, p)[0, 1])
    assert math.isnan(out["corr_rs"]["e2020"])


def test_r_cuts_raise_without_a_joined_row_inside_h():
    table, _ = fk.add_r(frame([(2016, 0.5, True, 0.1, 0.2), (2016, 0.01, False, 0.0, None)]))
    with pytest.raises(gate.GateError):
        fk.r_cuts(table)


# --- Kill-rule keys


@pytest.mark.parametrize("seed", SEEDS)
def test_every_kill_rule_key_is_written_and_finite(seed):
    mayor, amend = make_panels(seed=seed)
    table, results = run(mayor, amend)
    for field in (
        "counts.join_rate",
        "balance.omnibus_p",
        "placebo.fail",
        "power.mde_link",
        "counts.min_cell_races",
        "estimates.finite",
        "measure.median_r",
        "measure.tercile_cuts_r",
    ):
        value = gate._get(results, field)
        values = value if isinstance(value, list) else [value]
        assert all(v is not None for v in values), field
        assert all(math.isfinite(float(v)) for v in values), field
    assert results["estimates"]["finite"] is True
    assert results["fork"] == "fK"
    assert results["parent_run"] == "46432676397"
    m = results["measure"]
    for e in ("e2016", "e2020"):
        assert len(m["r_bins"][e]) == 11
        assert sum(m["r_bins"][e]) == results["counts"]["joined_rows_h"][e]
        assert m["r_p_zero"][e] == 0
        assert math.isfinite(m["r_mean"][e])
        assert math.isfinite(m["corr_rs"][e]) and math.isfinite(m["corr_rp"][e])
        assert len(m["s_bins"][e]) == 10  # the parent's S descriptives stay
    assert len(m["tercile_cuts"]) == 2
    # high is cut at the median of R, not of S
    inside = link.joined_inside(table)
    assert set(inside["high"].unique().to_list()) == {0, 1}
    assert (inside["high"] == (inside["R"] >= m["median_r"]).cast(pl.Int64)).all()
    assert m["median_r"] != m["median_s"]


def test_the_parents_kill_rule_keys_are_all_required():
    for field in link.REQUIRED:
        assert field in fk.REQUIRED
    assert "measure.median_r" in fk.REQUIRED
    assert "measure.tercile_cuts_r" in fk.REQUIRED


def test_results_parse_as_standard_json_and_the_summary_has_the_fork_lines(tmp_path):
    from terrain.explore import write_results

    mayor, amend = make_panels(seed=2)
    _, results = run(mayor, amend)
    write_results(tmp_path, fk.summarize(results), results)

    def reject(token: str):
        raise ValueError(f"not standard JSON: {token}")

    parsed = json.loads(
        (tmp_path / "results.json").read_text(encoding="utf-8"), parse_constant=reject
    )
    assert parsed["fork"] == "fK"
    assert parsed["parent_run"] == "46432676397"
    assert parsed["design"]["h"] == 0.135
    assert parsed["design"]["seed"] == 20261122
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "Fork fK of campaign 0016: high is defined by S / P, not S" in summary
    assert "A fork result is never a finding (decision 0015)." in summary
    for section in ("## The join", "## Balance", "## Placebos", "## Power", "## Caveats"):
        assert section in summary


# --- Columns read, the parent is loaded, the exploration half


def test_the_columns_read_are_the_parents_and_hold_no_e_plus_4_or_post_window_column():
    assert fk.MAYOR_COLUMNS is link.MAYOR_COLUMNS
    assert fk.AMEND_COLUMNS is link.AMEND_COLUMNS
    patterns = [r"_next$", r"^amend_after_", r"^amend_post_", r"_t1$", r"_post"]
    for column in link.MAYOR_COLUMNS + link.AMEND_COLUMNS:
        assert not any(re.search(p, column) for p in patterns), column
    assert "amend_pre_total" in link.AMEND_COLUMNS
    source = SCRIPT.read_text(encoding="utf-8")
    assert "columns=columns" in source  # main reads only what load_* asks for
    for name in ("party_next", "n_pay_post", "ran_t1", "d_share", "amend_post_total"):
        assert f'"{name}"' not in source


def test_the_script_loads_the_parent_and_does_not_copy_it():
    source = SCRIPT.read_text(encoding="utf-8")
    assert '"0014_link_gate.py"' in source
    assert "importlib" in source
    for name in (
        "def fit(",
        "def ri_draws(",
        "def sign_draws(",
        "def kernel_weights(",
        "def estimate(",
        "def add_cells(",
        "def join(",
        "def party_cells(",
        "def balance_at(",
        "def placebo_at(",
        "def power_at(",
        "def measure_cuts(",
    ):
        assert name not in source
    assert "exploration_municipalities(store, national=True)" in source
    assert "restrict(" in source
    assert (fk.H, fk.KERNEL, fk.DRAWS, fk.SEED) == (0.135, "triangular", 2000, 20261122)
    assert link.main12.gate is gate


def test_every_open_and_text_io_names_utf8():
    source = SCRIPT.read_text(encoding="utf-8")
    for match in re.finditer(r"\b(open|read_text|write_text)\(", source):
        end = source.find(")", match.end())
        assert "encoding=" in source[match.start() : end + 1]


def test_rows_outside_the_half_are_dropped_before_anything_is_counted():
    mayor, amend = make_panels(races=60)
    half = frozenset(f"15{i:05d}" for i in range(0, 40))

    def read_mayor(name, columns):
        return mayor.filter(pl.col("election") == int(name.split("_")[1])).select(columns)

    def read_amend(name, columns):
        return amend.filter(pl.col("cycle") == name.split("_")[1]).select(columns)

    loaded_m = link.load_mayor(read_mayor, half)
    loaded_a = link.load_amendments(read_amend, half)
    assert set(loaded_m["cd_ibge"].unique().to_list()) <= half
    assert set(loaded_a["cd_ibge"].unique().to_list()) <= half
    _, results = run(loaded_m, loaded_a)
    # races: 40 towns in each of the two elections; no row of the other 20 towns is counted
    assert gate.n_races(gate.prepare(link.join(loaded_m, link.party_cells(loaded_a))[0])) == 80
    counts = results["counts"]
    for e in ("e2016", "e2020"):
        # at most two rows per town, 40 towns
        assert counts["joined_rows_h"][e] + counts["no_seat_rows_h"][e] <= 80
    assert counts["join_cells"] == loaded_a.height
