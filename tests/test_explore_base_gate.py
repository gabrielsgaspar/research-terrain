import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("base_gate", REPO / "explore" / "0035_base_gate.py")
bg = importlib.util.module_from_spec(SPEC)
sys.modules["base_gate"] = bg
SPEC.loader.exec_module(bg)

SEEDS = [1, 2, 3, 4, 5]
AMAZON = ["1500001", "1500002", "1500003"]
REST = ["3500001", "3500002"]
OUTSIDE = ["9999991", "9999992"]
TOWNS_IN = AMAZON + REST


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
    """A reader that honours `columns`, like the real one, and records what it was asked."""
    asked: dict[str, list[str]] = {}

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        asked[name] = list(columns)
        return frames[name].select(columns)

    read.asked = asked  # type: ignore[attr-defined]
    return read


# --- Hand-sized panels


def eight_rows(shock: dict, paid: dict) -> pl.DataFrame:
    """Deputies 1 and 2, towns A and B, years 2015 and 2016; `shock` and `paid` by key."""
    rows = []
    for dep in (1, 2):
        for town in ("A", "B"):
            for year in (2015, 2016):
                key = (dep, town, year)
                rows.append(
                    {
                        "t0": 2014,
                        "deputy_id": dep,
                        "cd_ibge": town,
                        "year": year,
                        "spoke": True,
                        "shock": bool(shock.get(key, False)),
                        "drought": False,
                        "author_linked": True,
                        "paid_now_any": bool(paid.get(key, False)),
                    }
                )
    return pl.DataFrame(rows)


def codes_of(frame: pl.DataFrame, cols: list[str]):
    return bg._codes(frame, cols)


def pre_panel(mention_values: dict[tuple[str, int], bool], spoke: bool = True) -> pl.DataFrame:
    return pl.DataFrame(
        [
            {
                "deputy_id": 1,
                "cd_ibge": town,
                "year": year,
                "spoke": spoke,
                "mention": value,
            }
            for (town, year), value in mention_values.items()
        ]
    )


PRE_2X2 = {("A", 2011): True, ("A", 2012): False, ("B", 2011): False, ("B", 2012): False}
SHOCK_CORNER = {(1, "A", 2015): True}


# --- Random inputs


def random_frames(seed: int) -> dict[str, pl.DataFrame]:
    rng = np.random.default_rng(seed)
    pair_rows, pairs_rows, pre_rows = [], [], []
    for t0 in (2014, 2018):
        for dep in range(1, 7):
            for town in TOWNS_IN:
                pairs_rows.append(
                    {
                        "t0": t0,
                        "deputy_id": dep,
                        "cd_ibge": town,
                        "share_t0": float(rng.uniform(0.05, 0.6)),
                        "ran_t1": bool(rng.uniform() < 0.7),
                        "shock_term": bool(rng.uniform() < 0.4),
                        "share_t1": float(rng.uniform()),
                        "d_share": float(rng.normal()),
                    }
                )
                for year in range(t0 + 1, t0 + 5):
                    pair_rows.append(
                        {
                            "t0": t0,
                            "deputy_id": dep,
                            "cd_ibge": town,
                            "year": year,
                            "spoke": bool(rng.uniform() < 0.8),
                            "shock": bool(rng.uniform() < 0.3),
                            "drought": bool(rng.uniform() < 0.1),
                            "author_linked": bool(rng.uniform() < 0.7),
                            "paid_now_any": bool(rng.uniform() < 0.3),
                            "mention": bool(rng.uniform() < 0.2),
                            "mentions": int(rng.integers(0, 3)),
                            "paid_next": float(rng.uniform(0, 100)),
                        }
                    )
    for dep in range(1, 7):
        for town in TOWNS_IN:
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
    link = pl.DataFrame(
        {
            "t0": [2014, 2018, 2022],
            "speech_share": [0.95, 0.92, 0.97],
            "money_share": [0.7, 0.6, 0.8],
        }
    )
    return {
        "pair_years": pl.DataFrame(pair_rows),
        "pairs": pl.DataFrame(pairs_rows),
        "pre_pair_years": pl.DataFrame(pre_rows),
        "link": link,
    }


def results_of(frames: dict[str, pl.DataFrame]) -> dict:
    half = frozenset(TOWNS_IN)
    return bg.build_results(bg.load_inputs(fake_read(frames), half))


# --- Done when 1: restrict


@pytest.mark.parametrize("seed", SEEDS)
def test_towns_outside_the_lists_are_dropped(seed):
    store = FakeStore(AMAZON, REST)
    half = bg.exploration_municipalities(store, national=True)
    assert half == frozenset(TOWNS_IN)
    frames = random_frames(seed)
    extra = {
        name: frames[name]
        .filter(pl.col("cd_ibge") == TOWNS_IN[0])
        .with_columns(pl.lit(OUTSIDE[0]).alias("cd_ibge"))
        for name in bg.TOWN_FRAMES
    }
    mixed = {
        name: pl.concat([frames[name], extra[name]]) if name in extra else frames[name]
        for name in frames
    }
    read = fake_read(mixed)
    loaded = bg.load_inputs(read, half)
    for name in bg.TOWN_FRAMES:
        assert set(loaded[name]["cd_ibge"].unique()) <= set(TOWNS_IN)
        assert loaded[name].height == frames[name].height
    assert loaded["link"].height == 3
    assert read.asked == bg.INPUT_COLUMNS
    # the results do not change when outside rows are added
    assert bg.build_results(loaded) == results_of(frames)


# --- Done when 2: r2_fe


def test_r2_fe_pair_shock_is_one_and_interaction_matches_hand_value():
    frame = pl.DataFrame(
        {
            "t0": [2014] * 4,
            "deputy_id": [1] * 4,
            "cd_ibge": ["A", "A", "B", "B"],
            "year": [2015, 2016, 2015, 2016],
        }
    )
    codes = [codes_of(frame, bg.PAIR), codes_of(frame, bg.DYEAR)]
    by_pair = np.array([1.0, 1.0, 0.0, 0.0])
    assert bg.r2_fe(by_pair, codes) == pytest.approx(1.0, abs=1e-12)
    corner = np.array([1.0, 0.0, 0.0, 0.0])
    # residuals are +-0.25 (variance 1/16); var(x) = 1/4 - 1/16 = 3/16; R2 = 1 - 1/3
    assert bg.r2_fe(corner, codes) == pytest.approx(2 / 3, abs=1e-12)
    assert bg.resid_sd(corner, codes) == pytest.approx(0.25, abs=1e-12)


def test_r2_fe_keeps_singletons_and_handles_no_variation():
    frame = pl.DataFrame({"g": ["a", "b", "b"]})
    codes = [codes_of(frame, ["g"])]
    assert bg.r2_fe(np.array([5.0, 1.0, 3.0]), codes) == pytest.approx(0.75)  # 1 - (2/3) / (8/3)
    assert math.isnan(bg.r2_fe(np.array([1.0, 1.0, 1.0]), codes))
    assert math.isnan(bg.r2_fe(np.zeros(0), [np.zeros(0, dtype=np.int64)]))


def test_anova_icc_by_hand():
    groups = np.array([0, 0, 1, 1])
    assert bg.anova_icc(np.array([1.0, 1.0, -1.0, -1.0]), groups) == pytest.approx(1.0)
    assert bg.anova_icc(np.array([1.0, 3.0, 2.0, 6.0]), groups) == 0.0  # negative, floored
    assert bg.anova_icc(np.array([0.0, 2.0, 10.0, 12.0]), groups) == pytest.approx(98 / 102)
    assert bg.anova_icc(np.array([1.0, 2.0, 3.0]), np.array([0, 1, 2])) == 0.0  # N = k
    assert bg.anova_icc(np.array([1.0, 2.0, 3.0]), np.array([0, 0, 0])) == 0.0  # k < 2


# --- Done when 3: k1


def test_pre_block_by_hand():
    block = bg.pre_block(pre_panel(PRE_2X2))
    assert block["n"] == 4
    assert block["base"] == pytest.approx(0.25)
    assert block["sd"] == pytest.approx(0.25)
    assert block["icc"] == 0.0  # every town-year has one row
    assert block["idea_base"] == 0.0452 and block["idea_sd"] == 0.1646
    assert block["idea_icc"] == 0.036


def test_pre_block_leaves_out_rows_without_speech():
    quiet = pre_panel({("A", 2011): True, ("B", 2011): True}, spoke=False)
    block = bg.pre_block(pl.concat([pre_panel(PRE_2X2), quiet]))
    assert block["n"] == 4 and block["base"] == pytest.approx(0.25)


def test_k1_by_hand():
    frame = eight_rows(SHOCK_CORNER, {})
    pre = {"base": 0.1, "sd": 0.2, "icc": 0.5}
    block = bg.power_block(frame, pre)
    # deputy 1: interaction residuals +-0.25, deputy 2: none; var(resid) = 1/32, var(x) = 7/64
    r2 = 1 - (1 / 32) / (7 / 64)
    f = 1 / math.sqrt(1 - r2)
    deff = 1 + (2 - 1) * 0.5
    mde = 2.8 * 0.2 * f * math.sqrt(deff) / math.sqrt(8 * (1 / 8) * (7 / 8))
    assert block["n"] == 8
    assert block["shock_share"] == pytest.approx(1 / 8)
    assert block["r2"] == pytest.approx(5 / 7)
    assert block["f"] == pytest.approx(f)
    assert block["m"] == pytest.approx(2.0)
    assert block["deff"] == pytest.approx(1.5)
    assert block["mde"] == pytest.approx(mde)
    assert block["mde_share"] == pytest.approx(mde / 0.1)


def test_k1_in_results_uses_pre_period_numbers_and_leaves_out_rows():
    pair_years = eight_rows(SHOCK_CORNER, {})
    # a row without speech and a row with an unknown shock must not count
    noise = pair_years.head(2).with_columns(
        pl.Series("spoke", [False, True]),
        pl.Series("shock", [True, None], dtype=pl.Boolean),
        pl.lit(7, dtype=pl.Int64).alias("deputy_id"),
    )
    frames = {
        "pair_years": pl.concat([pair_years, noise]),
        "pairs": pl.DataFrame(
            schema={
                "t0": pl.Int64,
                "deputy_id": pl.Int64,
                "cd_ibge": pl.Utf8,
                "share_t0": pl.Float64,
                "ran_t1": pl.Boolean,
                "shock_term": pl.Boolean,
            }
        ),
        "pre_pair_years": pre_panel(PRE_2X2),
        "link": pl.DataFrame({"t0": [2014], "speech_share": [0.9], "money_share": [0.5]}),
    }
    out = bg.build_results({k: v for k, v in frames.items()})
    assert out["pre"]["base"] == pytest.approx(0.25)
    assert out["pre"]["sd"] == pytest.approx(0.25)
    assert out["power"]["n"] == 8
    assert out["power_all"]["n"] == 9  # speech ignored: the shocked no-speech row counts
    assert out["power"]["idea_mde_share"] == 0.167
    assert out["coverage"]["pair_years"] == 10
    assert out["coverage"]["pair_years_spoke"] == 9
    assert out["coverage"]["shock_known_share"] == pytest.approx(8 / 9)


def test_power_block_all_rows_with_speech_ignored():
    frame = eight_rows(SHOCK_CORNER, {}).with_columns(pl.Series("spoke", [True, False] * 4))
    pre = {"base": 0.1, "sd": 0.2, "icc": 0.0}
    only = bg.power_block(frame.filter(pl.col("spoke")), pre)
    assert only["n"] == 4
    assert bg.power_block(frame, pre)["n"] == 8


def test_k1_is_99_when_every_row_is_shocked_or_no_mention():
    pre = {"base": 0.1, "sd": 0.2, "icc": 0.0}
    every = eight_rows({(d, t, y): True for d in (1, 2) for t in "AB" for y in (2015, 2016)}, {})
    assert bg.power_block(every, pre)["mde_share"] == 99
    none = eight_rows({}, {})
    assert bg.power_block(none, pre)["mde_share"] == 99
    empty = every.head(0)
    assert bg.power_block(empty, pre)["mde_share"] == 99
    corner = eight_rows(SHOCK_CORNER, {})
    assert bg.power_block(corner, {"base": 0.0, "sd": 0.0, "icc": 0.0})["mde_share"] == 99
    assert bg.power_block(corner, {"base": math.nan, "sd": 0.2, "icc": 0.0})["mde_share"] == 99
    no_mention = bg.pre_block(pre_panel({k: False for k in PRE_2X2}))
    assert no_mention["base"] == 0.0
    assert bg.power_block(corner, no_mention)["mde_share"] == 99
    assert math.isnan(bg.pre_block(pre_panel(PRE_2X2).head(0))["base"])
    assert bg.power_block(corner, bg.pre_block(pre_panel(PRE_2X2).head(0)))["mde_share"] == 99


@pytest.mark.parametrize("seed", SEEDS)
def test_power_block_matches_formula_on_random_panels(seed):
    frames = random_frames(seed)
    rows = frames["pair_years"].filter(pl.col("spoke"))
    pre = bg.pre_block(frames["pre_pair_years"])
    block = bg.power_block(rows, pre)
    n = rows.height
    s = float(rows["shock"].cast(pl.Float64).mean())
    assert block["n"] == n and block["shock_share"] == pytest.approx(s)
    assert block["f"] == pytest.approx(1 / math.sqrt(1 - block["r2"]))
    n_ty = rows.select(["cd_ibge", "year"]).unique().height
    assert block["m"] == pytest.approx(n / n_ty)
    assert block["deff"] == pytest.approx(1 + (n / n_ty - 1) * pre["icc"])
    mde = 2.8 * pre["sd"] * block["f"] * math.sqrt(block["deff"]) / math.sqrt(n * s * (1 - s))
    assert block["mde_share"] == pytest.approx(mde / pre["base"])
    assert 0 <= block["r2"] < 1


# --- Done when 4: columns never read


@pytest.mark.parametrize("seed", SEEDS)
def test_never_read_columns_change_nothing(seed):
    frames = random_frames(seed)
    base = results_of(frames)
    rng = np.random.default_rng(seed + 100)
    changed = dict(frames)
    n = frames["pair_years"].height
    changed["pair_years"] = frames["pair_years"].with_columns(
        pl.Series("mention", rng.uniform(size=n) < 0.5),
        pl.Series("mentions", rng.integers(0, 9, size=n)),
        pl.Series("paid_next", rng.uniform(0, 1e6, size=n)),
    )
    m = frames["pairs"].height
    changed["pairs"] = frames["pairs"].with_columns(
        pl.Series("share_t1", rng.uniform(size=m)),
        pl.Series("d_share", rng.normal(size=m)),
    )
    assert results_of(changed) == base
    pre = frames["pre_pair_years"]
    flipped = dict(frames)
    flipped["pre_pair_years"] = pre.with_columns(
        pl.when(pl.col("spoke")).then(True).otherwise(pl.col("mention")).alias("mention")
    )
    assert results_of(flipped)["pre"]["base"] != base["pre"]["base"]
    assert results_of(flipped)["pre"]["base"] == 1.0


# --- Done when 5: link, coverage, money, votes


def test_link_and_coverage_by_hand():
    link = pl.DataFrame(
        {
            "t0": [2018, 2014, 2022],
            "speech_share": [0.92, 0.95, 0.88],
            "money_share": [0.6, 0.7, 0.8],
        }
    )
    block = bg.link_block(link)
    assert block["speech_share_min"] == pytest.approx(0.88)
    assert block["speech_share"] == {"2014": 0.95, "2018": 0.92, "2022": 0.88}
    assert block["money_share"]["2022"] == 0.8
    frame = eight_rows(SHOCK_CORNER, {}).with_columns(
        pl.Series("spoke", [True, True, True, True, True, True, False, False]),
        pl.Series("shock", [True, False, None, False, False, False, None, True], dtype=pl.Boolean),
    )
    pairs = pl.DataFrame(
        {
            "t0": [2014, 2014, 2014, 2018],
            "deputy_id": [1, 1, 2, 1],
            "cd_ibge": ["A", "B", "A", "A"],
        }
    )
    cov = bg.coverage_block(frame, pairs)
    assert cov["shock_known_share"] == pytest.approx(5 / 6)
    assert cov["pair_years"] == 8 and cov["pair_years_spoke"] == 6
    assert cov["pairs"] == {"2014": 3, "2018": 1}
    assert cov["base_towns_per_deputy"] == pytest.approx(4 / 3)
    assert cov["shock_share_by_year"] == {"2015": pytest.approx(0.5), "2016": 0.0}
    assert cov["drought_share"] == 0.0
    empty = bg.coverage_block(frame.head(0), pairs)
    assert empty["shock_known_share"] == 0.0


def test_money_block_by_hand_and_99_when_nothing_is_paid():
    frame = eight_rows(SHOCK_CORNER, SHOCK_CORNER)
    pre = {"base": 0.1, "sd": 0.2, "icc": 0.0}
    block = bg.money_block(frame, pre)
    sd = math.sqrt(1 / 32)
    f = 1 / math.sqrt(2 / 7)
    mde = 2.8 * sd * f / math.sqrt(8 * (1 / 8) * (7 / 8))
    assert block["n"] == 8
    assert block["base"] == pytest.approx(1 / 8)
    assert block["sd"] == pytest.approx(sd)
    assert block["mde_share"] == pytest.approx(mde / (1 / 8))
    assert block["powered"] == (1 if block["mde_share"] <= 0.25 else 0)
    nothing = bg.money_block(eight_rows(SHOCK_CORNER, {}), pre)
    assert nothing["mde_share"] == 99 and nothing["powered"] == 0
    unlinked = bg.money_block(frame.with_columns(pl.lit(False).alias("author_linked")), pre)
    assert unlinked["n"] == 0 and unlinked["mde_share"] == 99


def test_money_block_reads_no_split_by_shock():
    # the spread of paid_now_any is the same whether it sits on shocked or unshocked rows
    pre = {"base": 0.1, "sd": 0.2, "icc": 0.0}
    a = bg.money_block(eight_rows(SHOCK_CORNER, {(1, "B", 2016): True}), pre)
    b = bg.money_block(eight_rows(SHOCK_CORNER, {(1, "A", 2016): True}), pre)
    assert a["sd"] == pytest.approx(b["sd"]) and a["base"] == pytest.approx(b["base"])


def test_votes_block_by_hand():
    pairs = pl.DataFrame(
        {
            "t0": [2014] * 7,
            "deputy_id": [1, 1, 2, 2, 3, 4, 4],
            "cd_ibge": ["A", "B", "A", "B", "A", "A", "B"],
            "share_t0": [0.5, 0.1, 0.3, 0.1, 0.9, 0.2, 0.4],
            "ran_t1": [True, True, True, True, False, True, True],
            "shock_term": [True, False, False, False, True, None, None],
        }
    )
    block = bg.votes_block(pairs)
    assert block["n"] == 4  # deputy 3 did not run; deputy 4 has an unknown shock
    sd = math.sqrt(2) * math.sqrt(0.025)
    f = 1 / math.sqrt(2 / 3)
    assert block["sd"] == pytest.approx(sd)
    assert block["shock_share"] == pytest.approx(0.25)
    assert block["r2"] == pytest.approx(1 / 3)
    assert block["mde_pp"] == pytest.approx(100 * 2.8 * sd * f / math.sqrt(4 * 0.25 * 0.75))
    assert block["powered"] == 0
    flat = pairs.with_columns(pl.lit(False).alias("shock_term"))
    assert bg.votes_block(flat)["mde_pp"] == 99
    assert bg.votes_block(pairs.head(0))["mde_pp"] == 99


@pytest.mark.parametrize("seed", SEEDS)
def test_votes_block_is_powered_when_the_mde_is_small(seed):
    rng = np.random.default_rng(seed)
    n = 40_000
    pairs = pl.DataFrame(
        {
            "t0": [2014] * n,
            "deputy_id": np.repeat(np.arange(n // 2), 2),
            "cd_ibge": ["A", "B"] * (n // 2),
            "share_t0": rng.uniform(0.05, 0.1, size=n),
            "ran_t1": [True] * n,
            "shock_term": rng.uniform(size=n) < 0.5,
        }
    )
    assert bg.votes_block(pairs)["powered"] == 1


# --- Done when 6: keys and finiteness


KEYS = [
    "thresholds",
    "pre",
    "power",
    "power_all",
    "link",
    "coverage",
    "money",
    "votes",
    "estimates",
]


@pytest.mark.parametrize("seed", SEEDS)
def test_results_keys_and_finite_flag(seed):
    frames = random_frames(seed)
    out = results_of(frames)
    assert sorted(out) == sorted(KEYS)
    assert out["power"]["mde_share"] is not None
    assert out["link"]["speech_share_min"] == pytest.approx(0.92)
    assert out["coverage"]["shock_known_share"] is not None
    assert out["estimates"]["finite"] is True
    assert out["thresholds"] == {
        "mde_max": 0.25,
        "link_min": 0.90,
        "shock_known_min": 0.95,
        "money_mde_max": 0.25,
        "vote_mde_max_pp": 1.0,
    }
    years = {str(y) for t0 in (2014, 2018) for y in range(t0 + 1, t0 + 5)}
    assert set(out["coverage"]["shock_share_by_year"]) == years
    broken = dict(frames)
    broken["link"] = frames["link"].with_columns(
        pl.Series("speech_share", [0.95, None, 0.97], dtype=pl.Float64)
    )
    bad = results_of(broken)
    assert bad["estimates"]["finite"] is False
    assert bad["link"]["speech_share_min"] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_99_counts_as_finite_but_other_nonfinite_values_do_not(seed):
    frames = random_frames(seed)
    frames["pre_pair_years"] = frames["pre_pair_years"].with_columns(pl.lit(False).alias("mention"))
    out = results_of(frames)
    assert out["power"]["mde_share"] == 99
    assert bg._all_finite({"x": 99.0}) and not bg._all_finite({"x": None})
    assert not bg._all_finite({"x": float("inf")})


@pytest.mark.parametrize("seed", SEEDS)
def test_summary_and_json_round_trip(tmp_path, seed):
    out = results_of(random_frames(seed))
    text = bg.summarize(out)
    assert "2011-2014" in text and "2003-2010" in text
    assert "Nothing here is a finding" in text
    assert "no 2015-2024 mention is read" in text
    bg.write_results(tmp_path, text, out)
    loaded = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert sorted(loaded) == sorted(KEYS)
    assert all("." not in key for key in loaded)
