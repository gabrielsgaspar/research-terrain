import importlib.util
import json
import random
import sys
from pathlib import Path

import polars as pl
import pytest

from terrain.explore import restrict

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# The parent gate's test module supplies the synthetic world (made-up towns and ballot names, a
# fake store with both exploration lists). It is loaded, not copied; pytest collects nothing from
# it because only `base` is reachable from here.
base = _load(
    "brokers_nbr_gate_notrend_f1_base", REPO / "tests" / "test_explore_brokers_nbr_gate.py"
)
fork = _load(
    "brokers_nbr_gate_notrend_f1", REPO / "explore" / "0026_brokers_nbr_gate_notrend_f1.py"
)

SEEDS = [1, 2, 3, 4, 5]


def fork_results(seed: int, kind: str):
    cands, samu, _ = base.loaded(seed, kind)
    return fork.build_results(cands, samu, base.neighbours(), base.half())


def dotted_paths(node, prefix=""):
    return base.dotted_paths(node, prefix)


@pytest.mark.parametrize("seed", SEEDS)
def test_counts_controls_and_cells_equal_the_parents(seed):
    cands, samu, _ = base.loaded(seed, "none")
    parent_res = base.mod.build_results(cands, samu, base.neighbours(), base.half())
    res = fork.build_results(cands, samu, base.neighbours(), base.half())
    assert res["k1"] == parent_res["k1"]
    assert res["sample"] == parent_res["sample"]
    assert res["cells"] == parent_res["cells"]
    assert res["power"]["baseline_share_health"] == pytest.approx(
        parent_res["power"]["baseline_share_health"]
    )
    assert res["k1"]["towns_treated_clean"] == 20
    assert res["k1"]["towns_treated_all"] == 22


@pytest.mark.parametrize("seed", SEEDS)
def test_the_fit_has_one_regressor_and_no_row_at_or_after_g(seed, monkeypatch):
    calls = []
    real = fork.main_run.fit

    def spy(frame, outcome, regs):
        calls.append((list(regs), set(frame["e"].to_list()), frame["cycle"].max()))
        return real(frame, outcome, regs)

    monkeypatch.setattr(fork.main_run, "fit", spy)
    res = fork_results(seed, "none")
    assert len(calls) == 1
    regs, e_values, last_cycle = calls[0]
    assert regs == ["placebo_post"]
    assert "trend_treated" not in regs
    assert e_values == {-12, -8, -4}
    assert max(e_values) < 0
    assert last_cycle <= 2020
    assert "trend" not in res["estimates"]
    assert "estimates.trend.diff.coef" not in dotted_paths(res)
    assert res["spec"] == {"treated_trend": False}
    assert res["spec"]["treated_trend"] is False


@pytest.mark.parametrize("seed", SEEDS)
def test_a_planted_jump_fails_the_placebo(seed):
    res = fork_results(seed, "jump")
    assert res["estimates"]["finite"] is True
    assert res["placebo"]["fail"] == 1
    assert res["estimates"]["placebo"]["diff"]["coef"] > 0.1


def test_no_jump_and_no_trend_is_flagged_for_at_most_one_seed():
    fails = [fork_results(seed, "none")["placebo"]["fail"] for seed in SEEDS]
    assert sum(1 for f in fails if f == 0) >= 4


def synthetic_stacked(seed: int, n_towns: int = 240) -> pl.DataFrame:
    """One stack (G = 2016), independent noise, no trend and no jump, through the parent's code."""
    rng = random.Random(seed)
    cycles = list(range(2004, 2024, 4))
    towns = [f"t{i:04d}" for i in range(n_towns)]
    panel = pl.DataFrame(
        {
            "cd_ibge": [t for t in towns for _ in cycles],
            "cycle": [c for _ in towns for c in cycles],
            "diff": [rng.gauss(0, 1) for _ in range(n_towns * len(cycles))],
            "share_health": [0.1] * (n_towns * len(cycles)),
        },
        schema={
            "cd_ibge": pl.Utf8,
            "cycle": pl.Int64,
            "diff": pl.Float64,
            "share_health": pl.Float64,
        },
    )
    members = pl.DataFrame(
        {
            "cd_ibge": towns,
            "stack": [2016] * n_towns,
            "treated": [1 if i < n_towns // 2 else 0 for i in range(n_towns)],
            "kept": [True] * n_towns,
        },
        schema={"cd_ibge": pl.Utf8, "stack": pl.Int64, "treated": pl.Int64, "kept": pl.Boolean},
    )
    return fork.parent.pre_stacks(panel, members)


@pytest.mark.parametrize("seed", SEEDS)
def test_the_standard_error_is_below_the_parents(seed):
    stacked = synthetic_stacked(seed)
    mine = fork.main_run.fit(stacked, "diff", [fork.PLACEBO])[fork.PLACEBO]
    theirs = fork.main_run.fit(stacked, "diff", [fork.PLACEBO, fork.parent.TREND])[fork.PLACEBO]
    assert mine["se"] is not None and theirs["se"] is not None
    assert mine["se"] < theirs["se"]


@pytest.mark.parametrize("seed", SEEDS)
def test_all_keys_restrict_and_no_name_is_written(seed, tmp_path):
    df = pl.DataFrame(
        {"cd_ibge": [base.ibge(1), base.OUTSIDER], "x": [1, 2]},
        schema={"cd_ibge": pl.Utf8, "x": pl.Int64},
    )
    assert restrict(df, base.half())["cd_ibge"].to_list() == [base.ibge(1)]

    cands, samu, rows = base.loaded(seed, "none")
    assert base.OUTSIDER not in cands["cd_ibge"].to_list()
    res = fork.build_results(cands, samu, base.neighbours(), base.half())
    json.dumps(res)
    expected = {
        "k1.towns_treated_clean",
        "k1.towns_treated_all",
        *(f"k1.by_cohort.{g}.{k}" for g in (2016, 2020, 2024) for k in ("all", "kept")),
        *(f"sample.controls.{g}.{k}" for g in (2016, 2020, 2024) for k in ("all", "kept")),
        "sample.no_neighbour",
        "sample.n_clusters",
        "sample.n_obs",
        *(
            f"cells.{g}.{e}.{k}"
            for g in (2016, 2020, 2024)
            for e in ("e_m12", "e_m8", "e_m4")
            for k in ("treated", "control")
        ),
        *(f"estimates.placebo.diff.{k}" for k in ("coef", "se", "p", "n_obs", "n_towns")),
        "estimates.finite",
        "power.baseline_share_health",
        "power.se_placebo",
        "power.mde_level",
        "power.mde_share",
        "placebo.fail",
        "placebo.abs_coef",
        "placebo.p",
        "spec.treated_trend",
    }
    assert dotted_paths(res) == expected

    summary = fork.summarize(res)
    fork.write_results(tmp_path, summary, res)
    text = (
        (tmp_path / "results.json").read_text(encoding="utf-8")
        + (tmp_path / "summary.md").read_text(encoding="utf-8")
    ).upper()
    assert {r["nm_urna_candidato"] for r in rows} == set(base.NAMES)
    assert not any(name.upper() in text for name in base.NAMES)
    assert "only pre-period cycles" in summary
    assert "no treated trend" in summary
    assert "one fork tried at s2" in summary
    assert "Nothing here is a finding." in summary


def test_the_script_follows_the_explore_rules():
    source = (REPO / "explore" / "0026_brokers_nbr_gate_notrend_f1.py").read_text(encoding="utf-8")
    assert "national=True" in source
    assert "restrict(" in source
    assert "exploration_municipalities(" in source
    assert "0026_brokers_nbr_gate.py" in source
    for word in (
        "def neighbour_first",
        "def pre_stacks",
        "def power",
        "def placebo_rule",
        "fepois",
    ):
        assert word not in source
