"""Idea 0012's registered analysis (`terrain.registered.r0012`), on synthetic data only.

The panel is made up inside the test; nothing here reads confirm/, sealed/ or GCS. The
analysis runs through `terrain.confirm.run` on a MemoryStore that holds a synthetic sealed
split, the confirmation half's panel under `sealed/outcomes/` and the exploration half's
under `data/derived/`, with a build manifest written to a temporary folder.
"""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import importlib.util
import io
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest
import yaml

from terrain import confirm
from terrain.registered.r0012 import analysis as A
from terrain.registered.r0012 import frozen as fz
from terrain.registered.r0012 import frozen_checks as fc
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
DRAWS = 100
SEEDS = (0, 1, 2, 3, 4)
HASH = "f00dfeedf00dfeed"
SEALED = f"sealed/outcomes/mayor_incumbency_panel/{HASH}/"
DERIVED = f"data/derived/mayor_incumbency_panel/{HASH}/"
ENV = {
    confirm.SHUFFLED: {
        "GITHUB_ACTIONS": "true",
        "GITHUB_WORKFLOW_REF": "o/r/.github/workflows/confirm-run.yml@refs/heads/main",
    },
    confirm.REAL: {
        "GITHUB_ACTIONS": "true",
        "GITHUB_WORKFLOW_REF": "o/r/.github/workflows/unblind.yml@refs/heads/main",
    },
}


def load_explore(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


MAIN = load_explore("test_reg12_main", "0012_incumbency_main.py")
GATE = MAIN.gate
RIVALS = load_explore("test_reg12_rivals", "0012_curse_rivals.py")
SPEC_FILE = REPO / "confirm" / "specs" / "0012-incumbency-curse.yaml"
PAP_FILE = REPO / "confirm" / "pap" / "0012-incumbency-curse.md"


class Recording(MemoryStore):
    """A MemoryStore that remembers every path downloaded."""

    def __init__(self) -> None:
        super().__init__()
        self.downloaded: list[str] = []

    def download(self, path: str, local_file: Path) -> None:
        self.downloaded.append(path)
        super().download(path, local_file)


# --- The synthetic world


def split_csv(codes: list[str]) -> tuple[bytes, frozenset[str], frozenset[str]]:
    half = {c: ("confirm" if i % 2 else "explore") for i, c in enumerate(codes)}
    data = ("code_ibge,half\n" + "".join(f"{c},{half[c]}\n" for c in codes)).encode()
    return (
        data,
        frozenset(c for c in codes if half[c] == "confirm"),
        frozenset(c for c in codes if half[c] == "explore"),
    )


def make_panel(seed: int, codes: list[str], effect: float = 0.5) -> pl.DataFrame:
    """Two finalists per race. In 2020 the narrow winner's party wins again more often by
    `effect`; before 2020 a little less often (a small curse). Six 2020 races have no Y."""
    rng = np.random.default_rng(seed)
    rows = []
    null_y_left = 6
    for e in fz.ELECTIONS:
        for c in codes:
            if rng.random() < 0.05:  # no race in this election
                continue
            m = 0.0 if rng.random() < 0.01 else float(rng.uniform(0.0, 0.2))
            uf = ("PA", "SP", "MG")[int(c) % 3]
            bench = [int(rng.integers(0, 4)), int(rng.integers(0, 4))]
            pop = int(rng.integers(2_000, 200_000))
            no_y = e == 2020 and null_y_left > 0 and abs(m) < 0.1
            null_y_left -= int(no_y)
            for side, margin in enumerate((m, -m)):
                win = margin > 0
                base = 0.4
                p = base + (effect if e == 2020 else -0.05) * win
                eligible = bool(rng.random() < 0.8)
                rows.append(
                    {
                        "election": e,
                        "cd_ibge": c,
                        "uf": uf,
                        "party": f"P{int(rng.integers(10, 40))}",
                        "margin": margin,
                        "win": win,
                        "fin_female": bool(rng.random() < 0.15),
                        "fin_age": None if rng.random() < 0.01 else int(rng.integers(25, 75)),
                        "fin_higher_ed": bool(rng.random() < 0.5),
                        "party_held_mayor_lag": bool(rng.random() < 0.3),
                        "ln_pop": math.log(pop),
                        "n_mayor_cands": int(rng.integers(2, 6)),
                        "bench_fed": None if e < 2012 else bench[side],
                        "finalist_eligible": eligible,
                        "party_wins_next": None if no_y else bool(rng.random() < p),
                        "party_runs_next": None if no_y else bool(rng.random() < 0.7),
                        "finalist_wins_next": (
                            bool(rng.random() < p) if eligible and not no_y else None
                        ),
                        "finalist_runs_next": (
                            bool(rng.random() < 0.6) if eligible and not no_y else None
                        ),
                        "party_next": "F1" if rng.random() < 0.1 else f"P{side}",
                        "amend_after_total": (
                            None if e < 2016 else float(rng.lognormal(12, 1) * (1 + 0.3 * win))
                        ),
                        "amend_after_pix": None if e < 2016 else float(rng.lognormal(10, 1)),
                        "population_e": pop,
                    }
                )
    return pl.DataFrame(
        rows,
        schema={
            "election": pl.Int64,
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "party": pl.Utf8,
            "margin": pl.Float64,
            "win": pl.Boolean,
            "fin_female": pl.Boolean,
            "fin_age": pl.Int64,
            "fin_higher_ed": pl.Boolean,
            "party_held_mayor_lag": pl.Boolean,
            "ln_pop": pl.Float64,
            "n_mayor_cands": pl.Int64,
            "bench_fed": pl.Int64,
            "finalist_eligible": pl.Boolean,
            "party_wins_next": pl.Boolean,
            "party_runs_next": pl.Boolean,
            "finalist_wins_next": pl.Boolean,
            "finalist_runs_next": pl.Boolean,
            "party_next": pl.Utf8,
            "amend_after_total": pl.Float64,
            "amend_after_pix": pl.Float64,
            "population_e": pl.Int64,
        },
    )


def _parquet(frame: pl.DataFrame) -> bytes:
    buffer = io.BytesIO()
    frame.write_parquet(buffer)
    return buffer.getvalue()


class World:
    """Two sealed splits, the panel's halves in the store, and the build manifest."""

    def __init__(self, seed: int, manifests: Path) -> None:
        amazon = [str(1_500_001 + i) for i in range(120)]
        rest = [str(3_500_001 + i) for i in range(200)]
        self.split, amazon_c, amazon_x = split_csv(amazon)
        self.split_rest, rest_c, rest_x = split_csv(rest)
        self.confirm_half = amazon_c | rest_c
        self.store = Recording()
        self.store.create(confirm.SPLIT_PATH, self.split)
        self.store.create(confirm.SPLIT_PATH_NON_AMAZON, self.split_rest)
        self.panel = make_panel(seed, amazon + rest)
        files, sealed = [], []
        for e in fz.ELECTIONS:
            year = self.panel.filter(pl.col("election") == e)
            for folder, half, entries in (
                (SEALED, self.confirm_half, sealed),
                (DERIVED, amazon_x | rest_x, files),
            ):
                data = _parquet(year.filter(pl.col("cd_ibge").is_in(sorted(half))))
                path = f"{folder}panel_{e}.parquet"
                self.store.create(path, data)
                entries.append({"path": path, "sha256": hashlib.sha256(data).hexdigest()})
        manifests.mkdir(parents=True, exist_ok=True)
        (manifests / "mayor_incumbency_panel.json").write_text(
            json.dumps({"files": files, "sealed_files": sealed}), encoding="utf-8"
        )
        self.manifests = manifests

    @property
    def hashes(self) -> tuple[str, str]:
        return hashlib.sha256(self.split).hexdigest(), hashlib.sha256(self.split_rest).hexdigest()

    def run(self, mode: str, spec: confirm.Spec | None = None) -> dict:
        spec = spec or confirm.load_spec(spec_bytes())
        split_hash, rest_hash = self.hashes
        old = A.MANIFESTS
        A.MANIFESTS = self.manifests
        try:
            return confirm.run(spec, self.store, mode, split_hash, ENV[mode], rest_hash)
        finally:
            A.MANIFESTS = old


def spec_bytes(draws: int = DRAWS, **overrides: object) -> bytes:
    raw: dict[str, object] = {
        "id": "0012-incumbency-curse",
        "analysis": A.ANALYSIS,
        "pap_commit": "a" * 40,
        "params": {"h": 0.135, "kernel": "triangular", "ri_seed": 20261122, "alpha": 0.05},
        "idea": "research/ideas/0012-incumbency-curse.md",
        "registered": dt.date(2026, 12, 1),
        "hypothesis": "Synthetic specification for tests.",
        "predicted_sign": "positive",
        "sample": "confirm",
        "outcome": {
            "dataset": "mayor_incumbency_panel",
            "variable": "party_wins_next",
            "window": "term_years",
        },
        "treatment": {"design": "close_pair_swap", "bandwidth_rule": "h = 0.135, triangular"},
        "exposure": "party_won_race",
        "fixed_effects": ["election"],
        "inference": {"method": "randomisation", "draws": draws, "cluster": "municipality"},
        "seed_policy": "fixed in the workflow, logged in the ledger",
    }
    raw.update(overrides)
    return yaml.safe_dump(raw).encode("utf-8")


@pytest.fixture(scope="module", params=SEEDS)
def world(request, tmp_path_factory):
    w = World(request.param, tmp_path_factory.mktemp(f"manifests{request.param}"))
    w.real = w.run(confirm.REAL)
    w.shuffled = w.run(confirm.SHUFFLED)
    return w


def estimate(output: dict, name: str) -> dict:
    return next(e for e in output["results"]["estimates"] if e["name"] == name)


def explore_panel(w: World) -> pl.DataFrame:
    """The confirmation half's rows with the main run's columns, as the explore scripts read."""
    half = w.confirm_half
    return pl.concat(
        [
            w.panel.filter((pl.col("election") == e) & pl.col("cd_ibge").is_in(sorted(half)))
            .select(MAIN.MAIN_COLUMNS)
            .with_columns(pl.col("cd_ibge").cast(pl.Utf8), pl.col("election").cast(pl.Int64))
            for e in GATE.ELECTIONS
        ],
        how="vertical_relaxed",
    )


def explore_results(w: World) -> dict:
    """explore/0012_incumbency_main.py on the confirmation half's rows, same draws."""
    panel = explore_panel(w)
    draws = GATE.sign_draws(GATE.n_races(panel), DRAWS)
    return MAIN.build_results(panel, draws)[1]


def explore_checks(w: World) -> dict:
    """The rivals script's R2 and R3, the gate's balance and placebo, and H1's contrast on
    the lagged outcome, on the confirmation half's rows with the same draws."""
    panel = explore_panel(w)
    table = GATE.prepare(panel)
    draws = GATE.sign_draws(GATE.n_races(panel), DRAWS)
    return GATE._clean(
        {
            "r2": RIVALS.r2_outcome(table, "party_wins_next", draws),
            "r3": RIVALS.r3_estimates(table, draws),
            "balance": GATE.balance_at(table, draws, GATE.H, GATE.KERNEL),
            "placebo": GATE.placebo_at(table, draws, GATE.H),
            "lag": MAIN.h1_difference(table, "party_held_mayor_lag", draws),
        }
    )


# --- The frozen copies


def test_frozen_functions_are_verbatim_copies_of_the_explore_scripts():
    """Same syntax tree as the original, once the main run's `gate.` prefix is removed."""
    text = (REPO / "src" / "terrain" / "registered" / "r0012" / "frozen.py").read_text(
        encoding="utf-8"
    )
    frozen = {
        n.name: n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef | ast.ClassDef)
    }
    sections = re.findall(r"# --- From explore/(\S+) at", text)
    assert sections == ["0012_incumbency_gate.py", "0012_incumbency_main.py"]
    checked = 0
    for file in sections:
        source = (REPO / "explore" / file).read_text(encoding="utf-8")
        originals = {
            n.name: n
            for n in ast.parse(source).body
            if isinstance(n, ast.FunctionDef | ast.ClassDef)
        }
        block = text.split(f"# --- From explore/{file} at")[1].split("# --- From explore/")[0]
        for name in re.findall(r"^(?:def|class) (\w+)", block, flags=re.M):
            original = re.sub(r"\bgate\.", "", ast.get_source_segment(source, originals[name]))
            assert ast.dump(ast.parse(original)) == ast.dump(
                ast.parse(ast.get_source_segment(text, frozen[name]))
            ), f"{name} differs from explore/{file}"
            checked += 1
    assert checked == 33


def test_frozen_checks_are_verbatim_copies_of_the_explore_scripts():
    """Same syntax tree as the original, once the rivals script's `main.` prefix is removed."""
    text = (REPO / "src" / "terrain" / "registered" / "r0012" / "frozen_checks.py").read_text(
        encoding="utf-8"
    )
    frozen = {
        n.name: n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef | ast.ClassDef)
    }
    sections = re.findall(r"# --- From explore/(\S+) at", text)
    assert sections == ["0012_incumbency_gate.py", "0012_curse_rivals.py"]
    checked = []
    for file in sections:
        source = (REPO / "explore" / file).read_text(encoding="utf-8")
        originals = {
            n.name: n
            for n in ast.parse(source).body
            if isinstance(n, ast.FunctionDef | ast.ClassDef)
        }
        block = text.split(f"# --- From explore/{file} at")[1].split("# --- From explore/")[0]
        for name in re.findall(r"^(?:def|class) (\w+)", block, flags=re.M):
            original = re.sub(r"\bmain\.", "", ast.get_source_segment(source, originals[name]))
            assert ast.dump(ast.parse(original)) == ast.dump(
                ast.parse(ast.get_source_segment(text, frozen[name]))
            ), f"{name} differs from explore/{file}"
            checked.append(name)
    assert checked == [
        "_draw_p",
        "balance_at",
        "placebo_fail",
        "placebo_at",
        "r2_outcome",
        "r2_estimates",
        "r3_rows",
        "incumbent_party_rows",
        "r3_fits",
        "r3_estimates",
        "holm",
    ]
    # The functions they call are frozen.py's, checked by the test above.


def test_frozen_checks_constants_equal_the_explore_scripts():
    for name in ("STAND_IN", "PLACEBO_B", "PLACEBO_P", "BALANCE"):
        assert getattr(fc, name) == getattr(GATE, name), name
    for name in ("FIELDS", "R3_ELECTIONS", "R3_UNIFORM_H"):
        assert getattr(fc, name) == getattr(RIVALS, name), name
    assert (RIVALS.H, RIVALS.KERNEL, RIVALS.SEED) == (fz.H, fz.KERNEL, fz.SEED)


def test_frozen_constants_equal_the_explore_scripts():
    for name in ("READ_COLUMNS", "ELECTIONS", "CYCLE_ELECTIONS", "PRE", "POST", "H", "KERNEL"):
        assert getattr(fz, name) == getattr(GATE, name), name
    for name in ("DRAWS", "SEED", "EDGE", "PTOL"):
        assert getattr(fz, name) == getattr(GATE, name), name
    for name in (
        "OUTCOMES",
        "MAIN_COLUMNS",
        "Z",
        "ROBUSTNESS",
        "CONTROLS",
        "S4_ELECTIONS",
        "S4_GROUPS",
        "S4_WEIGHTS",
        "CELL_STATES",
        "INTERVAL",
        "DIFF_FIELDS",
    ):
        assert getattr(fz, name) == getattr(MAIN, name), name
    assert (fz.H, fz.KERNEL, fz.DRAWS, fz.SEED) == (0.135, "triangular", 2000, 20261122)
    assert (fz.PRE, fz.POST) == ((2008, 2012, 2016), (2020,))


# --- Equal to the explore script


def test_the_real_run_reproduces_the_exploration_scripts_h1_to_1e_6(world):
    want = explore_results(world)
    got = estimate(world.real, "h1_diff")
    assert got["confirmatory"] is True
    assert got["estimate"] == pytest.approx(want["h1"]["diff"]["b"], abs=1e-6)
    assert got["clustered_se"] == pytest.approx(want["h1"]["diff"]["se"], abs=1e-6)
    assert got["p_value"] == pytest.approx(want["h1"]["diff"]["ri_p"], abs=1e-6)
    assert estimate(world.real, "h1_b_pre")["estimate"] == pytest.approx(
        want["h1"]["b_pre"], abs=1e-6
    )
    assert estimate(world.real, "h1_b_post")["estimate"] == pytest.approx(
        want["h1"]["b_post"], abs=1e-6
    )
    counts = world.real["results"]["counts"]
    assert counts["h1_rows"] == want["h1"]["n_units"]
    assert counts["h1_null_y"] == want["h1"]["n_null_y"]
    assert counts["h1_races"] == want["h1"]["n_races"]
    assert estimate(world.real, "h1_diff")["estimate"] > 0.15  # the world has an effect


def test_every_secondary_estimate_equals_the_exploration_script(world):
    want = explore_results(world)
    pairs = {"s1_pooled_2004_2012": want["s1"]["pooled_2004_2012"]}
    pairs |= {f"s1_{k}": v for k, v in want["s1"]["by_election"].items()}
    for prefix, block in (
        ("s2", want["s2"]),
        ("s3_party_runs", want["s3"]["party_runs"]),
        ("s3_finalist_runs", want["s3"]["finalist_runs"]),
    ):
        pairs[f"{prefix}_diff"] = block["diff"]
        pairs |= {f"{prefix}_{k}": v for k, v in block["by_election"].items()}
    pairs["s4_diff"] = want["s4"]["diff"]
    pairs |= {f"s5_{k}": want["s5"][k] for k in ("e2016_total", "e2020_total", "e2020_pix")}
    pairs["s5_diff_total"] = want["s5"]["diff_total"]
    pairs |= {f"rob_{k}": v for k, v in want["robustness"].items()}
    for e, states in want["s4"]["cells"].items():
        pairs |= {f"s4_{e}_{s}": v for s, v in states.items()}
    for name, w in pairs.items():
        got = estimate(world.real, name)
        assert got["confirmatory"] is False, name
        for field, key in (("estimate", "b"), ("clustered_se", "se")):
            if w[key] is None:
                assert got[field] is None, name
            else:
                assert got[field] == pytest.approx(w[key], abs=1e-6), name
        p = w.get("ri_p", w.get("p_cluster")) if not name.startswith("s4_e") else None
        if p is not None:
            assert got["p_value"] == pytest.approx(p, abs=1e-6), name
    for g, b in want["s4"]["b"].items():
        assert estimate(world.real, f"s4_{g}")["estimate"] == pytest.approx(b, abs=1e-6)


def test_r2_r3_and_the_validity_checks_equal_the_explore_scripts(world):
    want = explore_checks(world)
    pairs = {
        "r2_2016_minus_pre": want["r2"]["d2016_minus_pre"],
        "r2_2020_minus_2016": want["r2"]["d2020_minus_2016"],
        "r3_incumbent_triangular": want["r3"]["incumbent_party"]["triangular"],
        "r3_incumbent_uniform_10pct": want["r3"]["incumbent_party"]["uniform_10pct"],
        "r3_all_triangular": want["r3"]["all_rows"]["triangular"],
        "r3_all_uniform_10pct": want["r3"]["all_rows"]["uniform_10pct"],
        "placebo_lag_diff": want["lag"],
        "placebo_lag_pooled": want["placebo"],
    }
    pairs |= {f"balance_{k}": v for k, v in want["balance"]["covariates"].items()}
    for name, w in pairs.items():
        got = estimate(world.real, name)
        assert got["confirmatory"] is False, name
        for field, key in (("estimate", "b"), ("clustered_se", "se"), ("p_value", "ri_p")):
            if w[key] is None:
                assert got[field] is None, name
            else:
                assert got[field] == pytest.approx(w[key], abs=1e-6), name
    for k, b in want["r2"]["b"].items():
        assert estimate(world.real, f"r2_b_{k}")["estimate"] == pytest.approx(b, abs=1e-6)
    for e, v in want["placebo"]["by_election"].items():
        assert estimate(world.real, f"placebo_lag_{e}")["estimate"] == pytest.approx(
            v["b"], abs=1e-6
        )
    values, counts = world.real["results"]["values"], world.real["results"]["counts"]
    assert values["balance_omnibus_p"] == pytest.approx(want["balance"]["omnibus_p"], abs=1e-9)
    assert counts["placebo_fail"] == want["placebo"]["fail"]
    assert counts["r3_incumbent_races_no_row"] == want["r3"]["incumbent_party"]["races_no_row"]
    assert counts["r2_races"] == want["r2"]["d2016_minus_pre"]["n_races"]
    assert counts["checks_finite"] == 1


def test_the_four_declared_secondaries_are_holm_adjusted_together(world):
    values = world.real["results"]["values"]
    p = [estimate(world.real, name)["p_value"] for name in A.DECLARED]
    want = RIVALS.holm(p)
    assert A.DECLARED == (
        "s2_diff",
        "r2_2016_minus_pre",
        "r2_2020_minus_2016",
        "r3_incumbent_triangular",
    )
    for name, adjusted in zip(A.DECLARED, want, strict=True):
        assert values[f"holm_{name}"] == pytest.approx(adjusted, abs=1e-9), name
        assert values[f"holm_{name}"] >= estimate(world.real, name)["p_value"] - 1e-12
    for name in A.DECLARED:
        assert any(e["name"] == name for e in world.real["results"]["estimates"])


def test_holm_values_are_missing_when_a_declared_p_is_missing():
    rows = [{"name": n, "p_value": 0.01} for n in A.DECLARED]
    rows[2]["p_value"] = None
    assert set(A.holm_values(rows).values()) == {None}
    rows[2]["p_value"] = 0.04
    assert A.holm_values(rows) == pytest.approx({f"holm_{n}": 0.04 for n in A.DECLARED}, abs=1e-12)


# --- Through confirm-run and unblind


def test_only_h1_is_confirmatory_and_the_results_pass_the_runner(world):
    for output in (world.real, world.shuffled):
        confirmatory = [e["name"] for e in output["results"]["estimates"] if e["confirmatory"]]
        assert confirmatory == ["h1_diff"]
        assert output["results"]["counts"]["estimates_finite"] == 1
        values = output["results"]["values"]
        assert {k: values[k] for k in ("alpha", "h", "ri_seed")} == {
            "alpha": 0.05,
            "h": 0.135,
            "ri_seed": 20261122.0,
        }
        assert set(values) == {"alpha", "h", "ri_seed", "balance_omnibus_p"} | {
            f"holm_{n}" for n in A.DECLARED
        }


def test_the_shuffle_swaps_races_and_the_effect_goes_away(world):
    real, shuffled = world.real, world.shuffled
    n_codes = len(world.confirm_half)
    assert real["pairs"] == shuffled["pairs"] == n_codes * len(fz.ELECTIONS)
    assert 0.35 < shuffled["pairs_flipped"] / shuffled["pairs"] < 0.65
    assert real["results"]["counts"]["races_swapped"] == 0
    assert shuffled["results"]["counts"]["races_swapped"] > 0
    assert real["municipalities"] == shuffled["municipalities"] == n_codes
    r, s = estimate(real, "h1_diff"), estimate(shuffled, "h1_diff")
    assert r["estimate"] > 0.3 and r["p_value"] < 0.1  # the world has an effect
    assert abs(s["estimate"]) < abs(r["estimate"]) / 2
    assert shuffled["shuffled_check"] == {"alpha": 0.05, "passed": True, "failing": []}
    # Same rows, same races: the shuffle changes sides, never the sample.
    for key in (
        "panel_rows",
        "panel_races",
        "h1_rows",
        "h1_races",
        "h1_null_y",
        "r2_rows",
        "r3_incumbent_rows",
        "r3_all_rows",
        "placebo_lag_diff_rows",
        "placebo_lag_pooled_rows",
    ):
        assert real["results"]["counts"][key] == shuffled["results"]["counts"][key], key


def test_the_run_reads_only_the_five_sealed_panels_after_the_treatment(tmp_path):
    w = World(0, tmp_path / "m")
    w.run(confirm.REAL)
    panels = [p for p in w.store.downloaded if p.startswith("sealed/outcomes/")]
    assert panels == [f"{SEALED}panel_{e}.parquet" for e in fz.ELECTIONS]
    assert not [p for p in w.store.downloaded if p.startswith("data/derived/")]


def test_the_real_run_is_deterministic(tmp_path):
    w = World(1, tmp_path / "m")
    assert json.dumps(w.run(confirm.REAL), sort_keys=True) == json.dumps(
        w.run(confirm.REAL), sort_keys=True
    )


def test_a_file_that_does_not_match_its_manifest_stops_the_run(tmp_path):
    w = World(2, tmp_path / "m")
    manifest = tmp_path / "m" / "mayor_incumbency_panel.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["sealed_files"][3]["sha256"] = "0" * 64
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(confirm.ConfirmError, match="does not match its manifest"):
        w.run(confirm.REAL)


def test_the_analysis_refuses_a_half_that_is_not_national(tmp_path):
    w = World(3, tmp_path / "m")
    ctx = confirm.RunContext(
        store=w.store,
        mode=confirm.REAL,
        params={},
        spec=confirm.load_spec(spec_bytes()).raw,
        municipalities=w.confirm_half,
        seed=1,
        national=False,
    )
    with pytest.raises(confirm.ConfirmError, match="national"):
        A.analyse(ctx)
    assert ctx.assigned is False and w.store.downloaded == []
    assert A.ANALYSIS in confirm.NATIONAL


@pytest.mark.parametrize(
    "overrides, message",
    [
        (
            {"params": {"h": 0.1, "kernel": "triangular", "ri_seed": 20261122, "alpha": 0.05}},
            "params",
        ),
        (
            {"params": {"h": 0.135, "kernel": "uniform", "ri_seed": 20261122, "alpha": 0.05}},
            "params",
        ),
        ({"predicted_sign": "negative"}, "predicted_sign"),
        (
            {
                "outcome": {
                    "dataset": "mayor_incumbency_panel",
                    "variable": "finalist_wins_next",
                    "window": "term_years",
                }
            },
            "outcome.variable",
        ),
        ({"exposure": "win"}, "exposure"),
        ({"fixed_effects": ["municipality_by_year"]}, "fixed_effects"),
    ],
)
def test_the_specification_must_describe_this_design(overrides, message):
    raw = dict(confirm.load_spec(spec_bytes(**overrides)).raw)
    with pytest.raises(confirm.ConfirmError, match=message):
        A.check_spec(raw)


def test_the_specification_needs_enough_draws():
    with pytest.raises(confirm.ConfirmError, match="draws"):
        A.check_spec(dict(confirm.load_spec(spec_bytes(draws=50)).raw))
    assert A.check_spec(dict(confirm.load_spec(spec_bytes(draws=2000)).raw)).draws == 2000


def test_a_swapped_race_has_both_margins_negated_and_win_recomputed():
    panel = pl.DataFrame(
        {
            "election": [2020, 2020, 2016, 2016],
            "cd_ibge": ["1", "1", "2", "2"],
            "margin": [0.05, -0.05, 0.1, -0.1],
            "win": [True, False, True, False],
        }
    )
    signs = pl.DataFrame({"election": [2020, 2016], "cd_ibge": ["1", "2"], "sign": [-1.0, 1.0]})
    out, swapped = A.apply_signs(panel, signs)
    assert swapped == 1
    assert out["margin"].to_list() == [-0.05, 0.05, 0.1, -0.1]
    assert out["win"].to_list() == [False, True, True, False]
    with pytest.raises(confirm.ConfirmError, match="no assigned treatment"):
        A.apply_signs(panel, signs.head(1))


def test_the_assignment_table_has_one_row_per_election_and_municipality():
    table = A.assignment_table(frozenset({"3", "1", "2"}))
    assert table.height == 15 and not table.select("election", "cd_ibge").is_duplicated().any()
    assert set(table["sign"].to_list()) == {1.0}


# --- The registered specification and its plan


def test_the_registered_specification_loads_and_describes_this_analysis():
    spec = confirm.load_spec(SPEC_FILE.read_bytes())
    assert spec.id == "0012-incumbency-curse"
    assert spec.analysis == A.ANALYSIS
    assert A.check_spec(dict(spec.raw)).draws == 2000
    hypothesis = " ".join(str(spec.raw["hypothesis"]).split())
    assert "Forks tried in campaign 0014: f1 (1)." in hypothesis
    assert "Forks tried in campaign 0017: f1 (1)." in hypothesis


def test_the_plan_names_every_declared_secondary_and_the_placebo():
    text = PAP_FILE.read_text(encoding="utf-8")
    for name in (*A.DECLARED, "h1_diff", "placebo_lag_diff", "placebo_lag_pooled"):
        assert f"`{name}`" in text, name
    assert "confirm/specs/0012-incumbency-curse.yaml" in text
