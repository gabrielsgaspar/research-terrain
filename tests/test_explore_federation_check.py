import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "explore" / "0012_federation_check.py"
SPEC = importlib.util.spec_from_file_location("federation_check_0012", SCRIPT)
fc = importlib.util.module_from_spec(SPEC)
sys.modules["federation_check_0012"] = fc
SPEC.loader.exec_module(fc)

gate = fc.gate
H = fc.H
SEEDS = [1, 2, 3, 4, 5]


def reject_nan(token: str):
    raise ValueError(f"not standard JSON: {token}")


def make_panel(races: int = 600, seed: int = 1, flip: float = 0.1) -> pl.DataFrame:
    """Two rows per race, five elections. Y = not win before 2020 and win in 2020, each flipped
    with probability `flip`. In 2020 the winner's row of every even race is a federation row."""
    rng = np.random.default_rng(seed)
    parts = []
    for e in gate.ELECTIONS:
        m = np.repeat(rng.uniform(0.0005, 0.2, races), 2)
        sign = np.tile([1, -1], races)
        margin = sign * m
        win = margin > 0
        index = np.repeat(np.arange(races), 2)
        noise = rng.random(2 * races) < flip
        y = (win if e == 2020 else ~win) ^ noise
        party = np.where(sign > 0, "13", "45")
        fed = (e == 2020) & win & (index % 2 == 0)
        parts.append(
            pl.DataFrame(
                {
                    "election": np.full(2 * races, e),
                    "cd_ibge": [f"15{i:05d}" for i in index],
                    "party": party,
                    "margin": margin,
                    "win": win,
                    "party_wins_next": y,
                    "party_next": np.where(fed, "F1", party),
                }
            )
        )
    return pl.concat(parts)


def ally_winners(races: int = 600) -> pl.DataFrame:
    """Every town's 2024 winner is the ally "65": no federation row keeps its win."""
    return pl.DataFrame({"cd_ibge": [f"15{i:05d}" for i in range(races)], "winner_party": "65"})


WINNER_COUNTS = {"towns_with_winner": 0, "winners_without_party": 0, "towns_with_two_winners": 0}


def draws_for(panel: pl.DataFrame, n: int = 20) -> np.ndarray:
    return gate.sign_draws(gate.n_races(panel), draws=n)


# --- (b) the own-party recode


def small_table() -> pl.DataFrame:
    rows = {
        # town, party, party_next, Y
        "0000001": ("13", "F1", True),  # winner own party -> stays true
        "0000002": ("13", "F1", True),  # winner an ally -> false
        "0000003": ("25", "F2", True),  # 25 became 44 in 2022; winner 44 -> true
        "0000004": ("13", "F1", None),  # no 2024 election -> stays null
        "0000005": ("13", "F1", True),  # no winner found -> false
        "0000006": ("13", "13", True),  # not a federation row -> unchanged
        "0000007": ("13", "F1", False),  # false stays false
    }
    winners = pl.DataFrame(
        {
            "cd_ibge": ["0000001", "0000002", "0000003", "0000006", "0000007"],
            "winner_party": ["13", "65", "44", "65", "65"],
        }
    )
    table = pl.DataFrame(
        {
            "election": [2020] * len(rows),
            "cd_ibge": list(rows),
            "party": [v[0] for v in rows.values()],
            "party_next": [v[1] for v in rows.values()],
            "party_wins_next": pl.Series([v[2] for v in rows.values()], dtype=pl.Boolean),
            "margin": [0.01] * len(rows),
            "race": list(range(len(rows))),
        }
    )
    return fc.add_own_party(table, winners)


def test_own_party_recode_follows_mergers_not_federations():
    out = small_table().sort("cd_ibge")
    assert out[fc.Y_OWN].to_list() == [True, False, True, None, False, True, False]
    assert out["is_fed"].to_list() == [True, True, True, True, True, False, True]
    assert out["own_then"].to_list()[2] == "44"


def test_non_2020_rows_are_never_federation_rows():
    table = pl.DataFrame(
        {
            "election": [2016, 2020],
            "party_next": ["F1", "F1"],
        }
    )
    assert fc.federation_flag(table).to_list() == [False, True]


def test_federation_counts_cross_baseline_and_own_party():
    c = fc.federation_counts(small_table())
    assert c["federation_rows_2020_h"] == 6
    assert c["null_y"] == 1
    assert c["true_baseline"] == 4
    assert c["true_own_party"] == 2
    assert c["true_both"] == 2
    assert c["true_baseline_false_own"] == 2
    assert c["false_baseline_true_own"] == 0
    assert c["false_both"] == 1
    assert c["flipped"] == 2
    assert c["share_flipped"] == pytest.approx(2 / 5)
    assert c["no_winner_or_party_2024"] == 1


# --- (c) the drops


def test_drop_races_removes_both_rows_and_drop_rows_only_one():
    panel = make_panel(races=40)
    table = fc.add_own_party(gate.prepare(panel), ally_winners(40))
    fed = table.filter(pl.col("is_fed"))
    assert fed.height == 20
    by_races = fc.drop_federation_races(table)
    by_rows = fc.drop_federation_rows(table)
    assert table.height - by_races.height == 40
    assert table.height - by_rows.height == 20
    assert by_races.filter(pl.col("race").is_in(fed["race"].to_list())).height == 0
    assert by_rows.filter(pl.col("race").is_in(fed["race"].to_list())).height == 20


# --- The four variants on a planted panel


@pytest.mark.parametrize("seed", SEEDS)
def test_planted_variants_are_recovered(seed):
    panel = make_panel(seed=seed)
    results = fc.build_results(panel, ally_winners(), WINNER_COUNTS, draws_for(panel))
    # baseline: jump -0.8 before, +0.8 in 2020
    base = results["baseline"]
    assert base["b_pre"] == pytest.approx(-0.8, abs=0.12)
    assert base["b_post"] == pytest.approx(0.8, abs=0.12)
    assert base["reading"] == fc.HOLDS
    # own party: half the 2020 winners' rows lose their win -> jump about 0.45 - 0.1
    own = results["own_party"]
    assert own["b_pre"] == pytest.approx(base["b_pre"])
    assert own["b_post"] == pytest.approx(0.35, abs=0.12)
    assert own["diff"]["b"] < base["diff"]["b"] - 0.2
    # drops: the 2020 jump stays about 0.8
    for name in ("drop_races", "drop_rows"):
        assert results[name]["b_post"] == pytest.approx(0.8, abs=0.12)
        assert results[name]["b_pre"] == pytest.approx(base["b_pre"])
    assert results["counts"]["flipped"] == results["counts"]["true_baseline"]
    assert results["counts"]["true_own_party"] == 0
    assert results["estimates"]["finite"] is True


def test_baseline_is_the_main_runs_h1():
    panel = make_panel(races=200, seed=3)
    draws = draws_for(panel, 15)
    table = gate.prepare(panel)
    h1 = fc.main.h1_difference(table, "party_wins_next", draws)
    results = fc.build_results(panel, ally_winners(200), WINNER_COUNTS, draws)
    base = results["baseline"]
    assert base["diff"]["b"] == pytest.approx(h1["b"], abs=1e-12)
    assert base["diff"]["ri_p"] == pytest.approx(h1["ri_p"], abs=1e-12)
    assert base["n_units"] == h1["n_units"]
    assert (fc.H, fc.KERNEL, fc.SEED, fc.DRAWS) == (0.135, "triangular", 20261122, 2000)
    assert (fc.PRE, fc.POST) == ((2008, 2012, 2016), (2020,))


def test_own_party_equals_baseline_when_the_own_party_wins_exactly_where_the_federation_did():
    panel = make_panel(races=200, seed=2)
    fed = panel.filter((pl.col("election") == 2020) & pl.col("party_next").str.starts_with("F"))
    winners = fed.select(
        "cd_ibge",
        pl.when(pl.col("party_wins_next"))
        .then(pl.lit("13"))
        .otherwise(pl.lit("65"))
        .alias("winner_party"),
    )
    results = fc.build_results(panel, winners, WINNER_COUNTS, draws_for(panel, 10))
    assert results["own_party"]["diff"] == results["baseline"]["diff"]
    assert results["counts"]["flipped"] == 0


def test_period_counts_count_rows_and_races_inside_h():
    panel = make_panel(races=100, seed=4)
    results = fc.build_results(panel, ally_winners(100), WINNER_COUNTS, draws_for(panel, 5))
    inside = panel.filter(pl.col("margin").abs() < H)
    pre = inside.filter(pl.col("election").is_in([2008, 2012, 2016]))
    post = inside.filter(pl.col("election") == 2020)
    by = results["baseline"]["by_period"]
    assert by["pre"]["rows"] == pre.height
    assert by["post"]["rows"] == post.height
    assert by["post"]["races"] == post["cd_ibge"].n_unique()
    drop = results["drop_rows"]["by_period"]["post"]["rows"]
    assert drop == post.height - results["counts"]["federation_rows_2020_h"]


def test_reading():
    assert fc.reading({"b": 0.2, "ci_low": 0.01}) == fc.HOLDS
    assert fc.reading({"b": 0.2, "ci_low": -0.01}) == fc.NOT_SEPARATED
    assert fc.reading({"b": -0.2, "ci_low": -0.3}) == fc.NOT_SEPARATED
    assert fc.reading({"b": None, "ci_low": None}) == fc.NOT_SEPARATED
    assert fc.reading({"b": 0.2, "ci_low": float("nan")}) == fc.NOT_SEPARATED


# --- Results and summary


def test_results_keys_and_standard_json(tmp_path):
    panel = make_panel(races=150, seed=5)
    summary, results = fc.run(panel, ally_winners(150), WINNER_COUNTS, draws_for(panel, 5))
    for key in ("baseline", "own_party", "drop_races", "drop_rows", "counts", "estimates"):
        assert key in results
    assert set(results["estimates"]) == {"finite"}
    for name in fc.VARIANTS:
        v = results[name]
        assert v["reading"] in (fc.HOLDS, fc.NOT_SEPARATED)
        assert set(v["diff"]) == {"b", "se", "ci_low", "ci_high", "p_cluster", "ri_p"}
        assert set(v["by_period"]) == {"pre", "post"}
    assert "share_flipped" in results["own_party"]
    fc.write_results(tmp_path, summary, results)
    json.loads((tmp_path / "results.json").read_text(encoding="utf-8"), parse_constant=reject_nan)
    text = (tmp_path / "summary.md").read_text(encoding="utf-8")
    for phrase in ("post hoc", "R-POSTHOC", "Exploration half only", "PR #836", "is a finding"):
        assert phrase in text


def test_record_constants_and_reproduction_flag():
    record = fc.read_record(fc.RECORD)
    assert record["b"] == pytest.approx(0.21589807203706968)
    assert record["b_pre"] == pytest.approx(-0.07264442472839923)
    assert record["b_post"] == pytest.approx(0.14325364730867043)
    panel = make_panel(races=100, seed=1)
    results = fc.build_results(panel, ally_winners(100), WINNER_COUNTS, draws_for(panel, 5))
    assert results["record"]["reproduced"] is False


# --- Reading the 2024 winners


MAIN = 619
VOTE_ROWS = [
    # sg_ue, cd_ibge, sq, turno, cd_eleicao, votes
    ("00001", "1500001", "c1", 1, MAIN, 60),  # town 1: c1 wins round 1 (60 + 50 over zones)
    ("00001", "1500001", "c1", 1, MAIN, 50),
    ("00001", "1500001", "c2", 1, MAIN, 90),
    ("00002", "1500002", "c3", 1, MAIN, 100),  # town 2: c4 wins the run-off
    ("00002", "1500002", "c4", 1, MAIN, 90),
    ("00002", "1500002", "c3", 2, MAIN + 1, 110),
    ("00002", "1500002", "c4", 2, MAIN + 1, 120),
    ("00003", "2900003", "c5", 1, MAIN, 100),  # town 3: outside the half
    ("00004", "1500004", "c6", 1, MAIN, 70),  # town 4: a supplementary election is ignored
    ("00004", "1500004", "c7", 1, MAIN, 40),
    ("00004", "1500004", "c7", 1, 700, 999),
]
CANDIDATE_ROWS = [
    # ano, cd_eleicao, sg_ue, sq, party
    (2024, MAIN, "00001", "c1", " 13 "),
    (2024, MAIN, "00001", "c2", "45"),
    (2024, MAIN, "00002", "c3", "13"),
    (2024, MAIN, "00002", "c4", "44"),
    (2024, MAIN, "00003", "c5", "22"),
    (2024, MAIN, "00004", "c6", "55"),
    (2024, MAIN, "00004", "c7", "15"),
    (2020, 400, "00001", "c1", "99"),  # another year: never used
]
HALF = frozenset({"1500001", "1500002", "1500004"})


def fake_votes(columns):
    frame = pl.DataFrame(
        {
            "cd_cargo": ["11"] * len(VOTE_ROWS),
            "nr_turno": [r[3] for r in VOTE_ROWS],
            "cd_eleicao": [r[4] for r in VOTE_ROWS],
            "sg_ue": [r[0] for r in VOTE_ROWS],
            "sq_candidato": [r[2] for r in VOTE_ROWS],
            "qt_votos_nominais": [r[5] for r in VOTE_ROWS],
            "qt_votos_nominais_validos": [r[5] for r in VOTE_ROWS],
            "nm_tipo_destinacao_votos": ["Válido"] * len(VOTE_ROWS),
            "cd_ibge": [r[1] for r in VOTE_ROWS],
        }
    )
    return frame.select(columns)


def fake_candidates(columns):
    frame = pl.DataFrame(
        {
            "ano_eleicao": [r[0] for r in CANDIDATE_ROWS],
            "cd_eleicao": [r[1] for r in CANDIDATE_ROWS],
            "sg_ue": [r[2] for r in CANDIDATE_ROWS],
            "sq_candidato": [r[3] for r in CANDIDATE_ROWS],
            "nr_partido": [r[4] for r in CANDIDATE_ROWS],
        }
    )
    return frame.select(columns)


def test_load_winners_takes_the_deciding_rounds_top_candidacy_in_the_half():
    winners, counts = fc.load_winners(fake_votes, fake_candidates, HALF)
    assert winners.columns == ["cd_ibge", "winner_party"]
    got = dict(winners.iter_rows())
    assert got == {"1500001": "13", "1500002": "44", "1500004": "55"}
    assert counts == {
        "towns_with_winner": 3,
        "winners_without_party": 0,
        "towns_with_two_winners": 0,
    }


def test_load_winners_reads_no_identifier_column():
    asked: list[str] = []

    def votes(columns):
        asked.extend(columns)
        return fake_votes(columns)

    def cands(columns):
        asked.extend(columns)
        return fake_candidates(columns)

    fc.load_winners(votes, cands, HALF)
    banned = re.compile(r"cpf|titulo|nm_candidato|nm_urna|nm_social|email")
    assert asked and not [c for c in asked if banned.search(c)]


def test_the_script_restricts_reads_no_sealed_path_and_names_encodings():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "exploration_municipalities(store, national=True)" in source
    assert source.count("restrict(") >= 3
    assert "sealed/" not in source.replace("never `sealed/`", "")
    for match in re.finditer(r"read_text\(([^)]*)\)", source):
        assert "encoding=" in match.group(1)
