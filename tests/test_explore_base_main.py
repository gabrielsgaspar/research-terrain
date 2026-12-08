import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


bm = _load("base_main", "0035_base_main.py")
bg = _load("base_gate_for_main_test", "0035_base_gate.py")

SEEDS = [1, 2, 3, 4, 5]
AMAZON = ["1500001", "1500002", "1500003", "1500004", "1500005", "1500006"]
REST = ["3500001", "3500002", "3500003", "3500004", "3500005", "3500006"]
OUTSIDE = ["9999991", "9999992"]
TOWNS_IN = AMAZON + REST
EFFECT = 0.02
N_DEPUTIES = 30
T0 = 2014
YEARS = [2015, 2016, 2017, 2018, 2025]


class FakeStore:
    """Holds the two exploration lists, as `terrain.explore` reads them."""

    def __init__(self, amazon: list[str], rest: list[str]):
        self.files = {
            "data/derived/split/explore_municipalities.csv": amazon,
            "data/derived/split/explore_municipalities_non_amazon.csv": rest,
        }

    def read_bytes(self, path: str) -> bytes:
        return ("code_ibge\n" + "\n".join(self.files[path]) + "\n").encode("utf-8")


def fake_read(frames: dict[str, pl.DataFrame]):
    asked: dict[str, list[str]] = {}

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        asked[name] = list(columns)
        return frames[name].select(columns)

    read.asked = asked  # type: ignore[attr-defined]
    return read


def make_frames(seed: int, mention_zero: bool = False) -> dict[str, pl.DataFrame]:
    """A panel with pair and deputy-year effects and a 0.02 effect of the shock on `mention`."""
    rng = np.random.default_rng(seed)
    pair_eff = {}
    dep_year = {}
    py_rows, pr_rows, pre_rows = [], [], []
    for dep in range(1, N_DEPUTIES + 1):
        linked = dep % 3 != 0
        for year in YEARS:
            dep_year[dep, year] = float(rng.normal(0, 0.1))
        for i, town in enumerate(TOWNS_IN):
            pair_eff[dep, town] = float(rng.normal(0.3, 0.1))
            ran = bool(rng.uniform() < 0.7)
            top = bool(rng.uniform() < 0.5)
            shock_term = bool(rng.uniform() < 0.4)
            pr_rows.append(
                {
                    "t0": T0,
                    "deputy_id": dep,
                    "cd_ibge": town,
                    "rgint": f"R{i % 6}",
                    "share_t0": float(rng.uniform(0.05, 0.6)),
                    "top_t0": top,
                    "ran_t1": ran,
                    "share_t1": float(rng.uniform()) if ran else None,
                    "d_share": float(rng.normal(0, 0.05)) if ran else None,
                    "shock_term": shock_term,
                }
            )
            for year in YEARS:
                shock = None if rng.uniform() < 0.05 else bool(rng.uniform() < 0.3)
                mention = (
                    0.0
                    if mention_zero
                    else pair_eff[dep, town]
                    + dep_year[dep, year]
                    + EFFECT * bool(shock)
                    + float(rng.normal(0, 0.05))
                )
                paid = float(rng.uniform(0, 100)) if rng.uniform() < 0.5 else 0.0
                py_rows.append(
                    {
                        "t0": T0,
                        "deputy_id": dep,
                        "cd_ibge": town,
                        "year": year,
                        "rgint": f"R{i % 6}",
                        "spoke": bool(rng.uniform() < 0.85),
                        "mentions": float(rng.integers(0, 3)),
                        "mention": mention,
                        "shock": shock,
                        "months_above_p99": float(rng.integers(0, 3)),
                        "drought": bool(rng.uniform() < 0.1),
                        "author_linked": linked,
                        "paid_now_any": bool(rng.uniform() < 0.3) if linked else None,
                        "paid_next": paid if linked else None,
                        "paid_next_any": (paid > 0) if linked else None,
                        "pix_next": float(rng.uniform(0, 10)) if linked else None,
                    }
                )
            for year in range(2011, 2015):
                pre_rows.append(
                    {
                        "deputy_id": dep,
                        "cd_ibge": town,
                        "year": year,
                        "spoke": bool(rng.uniform() < 0.8),
                        "mention": bool(rng.uniform() < 0.2),
                    }
                )
    return {
        "pair_years": pl.DataFrame(py_rows, infer_schema_length=None),
        "pairs": pl.DataFrame(pr_rows, infer_schema_length=None),
        "pre_pair_years": pl.DataFrame(pre_rows, infer_schema_length=None),
    }


def results_of(frames: dict[str, pl.DataFrame]) -> dict:
    half = frozenset(TOWNS_IN)
    return bm.build_results(bm.load_inputs(fake_read(frames), half))


# --- Done when 1: restrict


@pytest.mark.parametrize("seed", SEEDS)
def test_towns_outside_the_lists_are_dropped(seed):
    store = FakeStore(AMAZON, REST)
    half = bm.exploration_municipalities(store, national=True)
    assert half == frozenset(TOWNS_IN)
    frames = make_frames(seed)
    mixed = {}
    for name, frame in frames.items():
        extra = frame.filter(pl.col("cd_ibge") == TOWNS_IN[0]).with_columns(
            pl.lit(OUTSIDE[0]).alias("cd_ibge")
        )
        mixed[name] = pl.concat([frame, extra])
    read = fake_read(mixed)
    loaded = bm.load_inputs(read, half)
    for name in bm.TOWN_FRAMES:
        assert set(loaded[name]["cd_ibge"].unique()) <= set(TOWNS_IN)
        assert loaded[name].height == frames[name].height
    assert read.asked == bm.INPUT_COLUMNS


# --- Done when 2: known effect and formulas


@pytest.mark.parametrize("seed", SEEDS)
def test_known_attention_effect_and_formulas(seed):
    r = results_of(make_frames(seed))
    a, m, p = r["attention"], r["main"], r["power"]
    assert a["error"] is None
    assert abs(a["b"] - EFFECT) <= 3 * a["se_used"]
    assert a["se_used"] > 0
    assert p["mde_share"] == pytest.approx(2.8 * a["se_used"] / a["base"])
    assert m["ci_high_share"] == pytest.approx((a["b"] + 1.959964 * a["se_used"]) / a["base"])
    assert m["ci_low_share"] == pytest.approx((a["b"] - 1.959964 * a["se_used"]) / a["base"])
    assert m["effect_share"] == pytest.approx(a["b"] / a["base"])
    z = abs(a["b"] / a["se_used"])
    assert a["p"] == pytest.approx(math.erfc(z / math.sqrt(2)))


# --- Done when 3: se_used and the attention rows


@pytest.mark.parametrize("seed", SEEDS)
def test_se_used_is_the_larger_and_rows_are_filtered(seed):
    frames = make_frames(seed)
    r = results_of(frames)
    a = r["attention"]
    assert a["se_region"] > 0 and a["se_town"] > 0
    assert a["se_used"] == max(a["se_region"], a["se_town"])
    for block in (r["money"], r["votes"]["by_response"]["terms"]["shock_term_f"]):
        if block.get("se_region") is not None and block.get("se_town") is not None:
            assert block["se_used"] == max(block["se_region"], block["se_town"])
    d = frames["pair_years"].filter(pl.col("spoke") & pl.col("shock").is_not_null())
    assert a["n"] == d.height
    assert a["base"] == pytest.approx(d["mention"].mean())
    # poison the rows that must not enter: the answer does not move
    poisoned = frames["pair_years"].with_columns(
        pl.when(pl.col("spoke") & pl.col("shock").is_not_null())
        .then(pl.col("mention"))
        .otherwise(50.0)
        .alias("mention")
    )
    r2 = results_of({**frames, "pair_years": poisoned})
    assert r2["attention"]["b"] == pytest.approx(a["b"])
    assert r2["attention"]["n"] == a["n"]
    assert a["n_pairs"] <= N_DEPUTIES * len(TOWNS_IN)
    assert a["n_deputies"] == N_DEPUTIES
    assert a["n_clusters_town"] == len(TOWNS_IN)


# --- Done when 4: money rows, vote rows and the pre-checks


@pytest.mark.parametrize("seed", SEEDS)
def test_money_and_vote_rows_and_pre_checks(seed):
    frames = make_frames(seed)
    r = results_of(frames)
    py, pr = frames["pair_years"], frames["pairs"]
    money_rows = py.filter(
        pl.col("author_linked") & pl.col("shock").is_not_null() & (pl.col("year") <= 2024)
    )
    assert r["money"]["n"] == money_rows.height
    vote_rows = pr.filter(
        pl.col("ran_t1") & pl.col("shock_term").is_not_null() & pl.col("d_share").is_not_null()
    )
    assert r["votes"]["n"] == vote_rows.height
    # year 2025 rows and pairs that did not run again do not move the fits
    poisoned_py = py.with_columns(
        pl.when(pl.col("year") == 2025)
        .then(True)
        .otherwise(pl.col("paid_next_any"))
        .alias("paid_next_any")
    )
    poisoned_pr = pr.with_columns(
        pl.when(pl.col("ran_t1")).then(pl.col("d_share")).otherwise(9.0).alias("d_share")
    )
    r2 = results_of({**frames, "pair_years": poisoned_py, "pairs": poisoned_pr})
    assert r2["money"]["b"] == pytest.approx(r["money"]["b"])
    assert r2["votes"]["b_pp"] == pytest.approx(r["votes"]["b_pp"])
    # the pre-checks are the gate's formulas on the same inputs
    gate_pre = bg.pre_block(frames["pre_pair_years"])
    gate_money = bg.money_block(py, gate_pre)
    gate_votes = bg.votes_block(pr)
    assert r["money"]["mde_share_pre"] == pytest.approx(gate_money["mde_share"])
    assert r["money"]["powered"] == gate_money["powered"]
    assert r["votes"]["mde_pp_pre"] == pytest.approx(gate_votes["mde_pp"])
    assert r["votes"]["powered"] == gate_votes["powered"]


# --- Done when 5: keys and the finite flag


@pytest.mark.parametrize("seed", SEEDS)
def test_result_keys_and_finite_flag(seed, tmp_path):
    frames = make_frames(seed)
    r = results_of(frames)
    assert set(r) == set(bm.DECLARED_KEYS)
    assert "mde_share" in r["power"]
    assert "ci_high_share" in r["main"]
    assert r["estimates"]["finite"] is True
    summary = bm.summarize(r)
    assert summary.index("## Attention") < summary.index("## Money") < summary.index("## Votes")
    assert "Not a finding until the confirmation half" in summary
    assert "descriptive" in summary
    bm.write_results(tmp_path, summary, r)
    assert set(json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))) == set(
        bm.DECLARED_KEYS
    )

    zero = results_of(make_frames(seed, mention_zero=True))
    assert zero["attention"]["base"] == 0
    assert zero["main"]["ci_high_share"] is None
    assert zero["main"]["effect_share"] is None
    assert zero["power"]["mde_share"] is None
    assert zero["estimates"]["finite"] is False
    assert set(zero) == set(bm.DECLARED_KEYS)


def test_script_restricts_to_the_exploration_half():
    text = (REPO / "explore" / "0035_base_main.py").read_text(encoding="utf-8")
    assert "exploration_municipalities(store, national=True)" in text
    assert "restrict(" in text
    assert "0035_base_gate" not in text.replace("explore/0035_base_gate.py", "")


def test_paths_reads_the_manifest_and_skips_sealed(tmp_path, monkeypatch):
    names = ["pair_years", "pairs", "pre_pair_years"]
    files = [{"path": f"data/derived/deputy_base_panel/abc/{n}.parquet"} for n in names]
    files += [{"path": f"sealed/deputy_base_panel/abc/{n}.parquet"} for n in names]
    files.append({"path": "data/derived/deputy_base_panel/abc/_MANIFEST.json"})
    (tmp_path / "deputy_base_panel.json").write_text(json.dumps({"files": files}), encoding="utf-8")
    monkeypatch.setattr(bm, "MANIFESTS", tmp_path)
    for name in names:
        got = bm._paths("deputy_base_panel", rf"(^|/){name}\.parquet$")
        assert got == [f"data/derived/deputy_base_panel/abc/{name}.parquet"]
    with pytest.raises(SystemExit):
        bm._paths("deputy_base_panel", r"(^|/)missing\.parquet$")
