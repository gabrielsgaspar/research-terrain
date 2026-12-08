import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "pixtied_main", REPO / "explore" / "0038_pixtied_main.py"
)
em = importlib.util.module_from_spec(SPEC)
sys.modules["pixtied_main"] = em
SPEC.loader.exec_module(em)

H = 0.075
POP = 50_000
JUMP = 0.5  # in d_post, where the party won
RACES = 110  # per cycle
SEEDS = [1, 2, 3, 4, 5]


def make_data(seed: int, jump: float = JUMP, races: int = RACES, cycles=("B", "C")):
    """Panel and objects: `races` races per cycle, two deputies per race.

    ln(1 + Pix per inhabitant) - ln(1 + tied per inhabitant) is noise plus `jump` where the party
    won in the post window.
    """
    rng = np.random.default_rng(seed)
    panel, objects = [], []
    for cycle in cycles:
        for i in range(races):
            code = f"15{i:05d}"
            m = float(rng.uniform(0.001, 0.07))
            sign = 1 if rng.uniform() > 0.5 else -1
            for k in range(2):
                margin = sign * m * (1 if k == 0 else -1)
                win = margin > 0
                deputy = f"{cycle}-{k}-{int(rng.integers(0, 8))}"
                pre_pix = float(POP * (np.exp(1.0 + rng.normal(0, 0.05)) - 1.0))
                shift = jump if win else 0.0
                post_pix = float(POP * (np.exp(1.0 + rng.normal(0, 0.05) + shift) - 1.0))
                # tied money varies, and is 0 on a tenth of the rows: no outcome is constant
                tied = float(POP * (np.exp(1.0 + rng.normal(0, 0.05)) - 1.0))
                post_tied = 0.0 if rng.uniform() < 0.1 else tied
                health = 2000.0 * (1.0 + float(rng.uniform()))
                panel.append(
                    {
                        "cycle": cycle,
                        "cd_ibge": code,
                        "deputy": deputy,
                        "margin": margin,
                        "win": win,
                        "population_m": POP,
                        "amend_pre_total": pre_pix + tied + 1000.0,
                        "amend_post_total": post_pix + post_tied + health,
                        "fin_female": float(rng.integers(0, 2)),
                        "fin_age": float(rng.uniform(30, 70)),
                        "fin_higher_ed": float(rng.integers(0, 2)),
                        "party_held_mayor": bool(rng.integers(0, 2)),
                        "share_t0": float(rng.uniform(0, 1)),
                    }
                )
                objects.append(
                    {
                        "cycle": cycle,
                        "deputy": deputy,
                        "cd_ibge": code,
                        "obj_pre_pix": pre_pix,
                        "obj_pre_health": 1000.0,
                        "obj_pre_tied": tied,
                        "obj_post_pix": post_pix,
                        "obj_post_health": health,
                        "obj_post_tied": post_tied,
                    }
                )
    return pl.DataFrame(panel), pl.DataFrame(objects)


def joined_for(seed: int, **kwargs) -> pl.DataFrame:
    panel, objects = make_data(seed, **kwargs)
    return em.join_tables(panel, objects)


def prepared_for(joined: pl.DataFrame):
    table, _ = em.add_outcomes(joined, H)
    prepared = em.prepare(em.add_main_outcomes(table))
    return prepared, em.sign_draws(em.n_races(prepared))


# --- Done when 1: outcomes by hand


def test_outcomes_by_hand_on_three_rows():
    rows = pl.DataFrame(
        {
            "cycle": ["B", "B", "C"],
            "cd_ibge": ["1", "1", "2"],
            "deputy": ["d0", "d1", "d2"],
            "margin": [0.01, -0.01, 0.02],
            "win": [True, False, True],
            "population_m": [100.0, 100.0, 200.0],
            "obj_pre_pix": [0.0, 0.0, 0.0],
            "obj_pre_tied": [0.0, 0.0, 0.0],
            "obj_post_pix": [99.0, 0.0, 0.0],
            "obj_post_health": [0.0, 50.0, 400.0],
            "obj_post_tied": [0.0, 300.0, 200.0],
        }
    )
    table, _ = em.add_outcomes(rows, H)
    out = em.add_main_outcomes(table)
    first, second, third = (out.row(i, named=True) for i in range(3))
    assert first["d_post"] == pytest.approx(math.log(1.99))
    assert first["ln_pix"] == pytest.approx(math.log(1.99))
    assert first["ln_tied"] == pytest.approx(0.0)
    assert first["ln_health"] == pytest.approx(0.0)
    assert first["d_health"] == pytest.approx(math.log(1.99))
    assert first["d_nonpix"] == pytest.approx(math.log(1.99))
    assert first["d_ext"] == 1.0
    assert second["d_post"] == pytest.approx(-math.log(4.0))
    assert second["ln_tied"] == pytest.approx(math.log(4.0))
    assert second["d_health"] == pytest.approx(-math.log(1.5))
    assert second["d_nonpix"] == pytest.approx(-math.log(1 + 350 / 100))
    assert second["d_ext"] == -1.0
    assert third["d_post"] == pytest.approx(-math.log(2.0))
    assert third["ln_health"] == pytest.approx(math.log(3.0))
    assert third["d_health"] == pytest.approx(-math.log(3.0))
    assert third["d_nonpix"] == pytest.approx(-math.log(1 + 600 / 200))
    assert third["d_ext"] == -1.0


@pytest.mark.parametrize("seed", SEEDS)
def test_towns_outside_the_half_are_dropped_before_the_outcomes(seed):
    panel, objects = make_data(seed, races=4)
    half = frozenset({"1500000", "1500001"})  # towns 1500002 and 1500003 are outside

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        source = panel if name.startswith("panel") else objects
        return source.filter(pl.col("cycle") == name[-1]).select(columns)

    p = em.load_panels(read, half)
    o = em.load_objects(read, half)
    assert set(p["cd_ibge"]) == half
    assert set(o["cd_ibge"]) == half
    assert set(p["cycle"]) == {"B", "C"}
    assert {"1500002", "1500003"}.isdisjoint(set(p["cd_ibge"]))
    joined = em.join_tables(p, o)
    table, _ = em.add_outcomes(joined, H)
    out = em.add_main_outcomes(table)
    assert set(out["cd_ibge"]) <= half
    assert out.height == joined.height == 2 * 2 * 2  # two towns, two deputies, two cycles
    for column in ("d_post", "d_health", "d_nonpix", "d_ext"):
        assert column in out.columns


def test_both_instruments_positive_gives_zero_extensive():
    rows = pl.DataFrame(
        {
            "cycle": ["B"],
            "cd_ibge": ["1"],
            "deputy": ["d0"],
            "margin": [0.01],
            "win": [True],
            "population_m": [100.0],
            "obj_pre_pix": [0.0],
            "obj_pre_tied": [0.0],
            "obj_post_pix": [10.0],
            "obj_post_health": [0.0],
            "obj_post_tied": [10.0],
        }
    )
    table, _ = em.add_outcomes(rows, H)
    out = em.add_main_outcomes(table)
    assert out["d_ext"][0] == 0.0
    assert out["d_post"][0] == pytest.approx(0.0)


# --- Done when 2: a known jump


@pytest.mark.parametrize("seed", SEEDS)
def test_contrast_finds_the_known_jump(seed):
    r = em.build_results(joined_for(seed), H)
    c = r["contrast"]
    assert abs(c["b"] - JUMP) < 4 * c["se"]
    assert r["checks"]["terms_gap"] < 1e-8
    assert c["ci_high"] == pytest.approx(c["b"] + 1.96 * c["se"])
    assert c["ci_low"] == pytest.approx(c["b"] - 1.96 * c["se"])
    z = c["b"] / c["se"]
    assert c["p_cluster"] == pytest.approx(math.erfc(abs(z) / math.sqrt(2)))
    assert r["reading"] == "consistent"


@pytest.mark.parametrize("seed", SEEDS)
def test_interval_is_95_not_the_975_of_full_fit(seed):
    prepared, draws = prepared_for(joined_for(seed, races=40))
    raw = em.full_fit(prepared, draws, H, "d_post")
    kept = em.contrast_fit(raw)
    assert raw["ci_high"] - raw["b"] == pytest.approx(2.2414 * raw["se"])
    assert kept["ci_high"] - kept["b"] == pytest.approx(1.96 * raw["se"])


def test_contrast_fit_p_is_nan_without_a_positive_se():
    fit = {"b": 0.1, "se": 0.0, "ri_p": 0.5, "mean": 0.0, "n_units": 3, "n_races": 2}
    assert math.isnan(em.contrast_fit(fit)["p_cluster"])
    fit["se"] = float("nan")
    assert math.isnan(em.contrast_fit(fit)["p_cluster"])


@pytest.mark.parametrize("seed", SEEDS)
def test_pooled_and_cycle_fits_share_the_draws(seed):
    prepared, draws = prepared_for(joined_for(seed, races=60))
    pooled = em.fit_at(prepared, draws, H, "d_post")
    b = em.fit_at(prepared.filter(pl.col("cycle") == "B"), draws, H, "d_post")
    c = em.fit_at(prepared.filter(pl.col("cycle") == "C"), draws, H, "d_post")
    assert b["n_races"] + c["n_races"] == pooled["n_races"]
    assert b["n_units"] + c["n_units"] == pooled["n_units"]
    assert 0 < b["ri_p"] <= 1 and 0 < c["ri_p"] <= 1


# --- Done when 3: the reading


def fit_like(b, ri_p, ci_high):
    return {"b": b, "ri_p": ri_p, "ci_high": ci_high}


@pytest.mark.parametrize(
    ("contrast", "expected"),
    [
        (fit_like(0.3, 0.01, 0.5), "consistent"),
        (fit_like(0.05, 0.4, 0.15), "against"),
        (fit_like(0.2, 0.3, 0.4), "undecided"),
        (fit_like(-0.3, 0.01, 0.1), "against"),  # significant but the wrong sign
        (fit_like(0.1, 0.01, 0.2), "consistent"),  # both hold: "consistent" first
        (fit_like(0.1, 0.05, 0.2), "against"),  # p must be below 0.05
        (fit_like(None, None, None), "undecided"),
        (fit_like(float("nan"), float("nan"), float("nan")), "undecided"),
    ],
)
def test_reading(contrast, expected):
    assert em.reading(contrast) == expected


def test_precedence_keeps_the_upper_bound_for_the_kill_rule():
    # b > 0 and p < 0.05 and ci_high < 0.223: "consistent", and ci_high is still written
    assert em.SMALLEST_EFFECT == 0.223
    contrast = fit_like(0.1, 0.01, 0.2)
    assert em.reading(contrast) == "consistent"
    assert contrast["ci_high"] < em.SMALLEST_EFFECT


# --- Done when 4: the gate-record finder


def test_find_gate_record(tmp_path):
    def put(name: str, header: str, with_json: bool = True):
        (tmp_path / f"{name}.md").write_text(f"{header}\n\nbody\n", encoding="utf-8")
        if with_json:
            (tmp_path / f"{name}.json").write_text("{}", encoding="utf-8")

    assert em.find_gate_record(tmp_path) is None
    assert math.isnan(em.gate_se(tmp_path))
    put("100", "# 0038_pixtied_gate, run 100")
    put("900", "# 0038_pixtied_gate_f1, run 900")  # a fork-like record: another header
    put("950", "# 0038_pixtied_gate, run 950", with_json=False)  # no .json beside it
    put("20", "# 0038_pixtied_gate, run 20")
    (tmp_path / "notes.md").write_text("# 0038_pixtied_gate, run 5\n", encoding="utf-8")
    found = em.find_gate_record(tmp_path)
    assert found is not None and found.name == "100.md"
    (tmp_path / "100.json").write_text(json.dumps({"power": {"se": 0.05}}), encoding="utf-8")
    assert em.gate_se(tmp_path) == pytest.approx(0.05)


def test_the_real_gate_record_is_found():
    found = em.find_gate_record(em.RUNS)
    assert found is not None
    assert em.gate_se(em.RUNS) == pytest.approx(0.0465, abs=1e-3)


# --- Done when 5: results keys and finiteness

TOP_KEYS = {
    "window",
    "counts",
    "checks",
    "contrast",
    "smallest_effect",
    "reading",
    "reported",
    "estimates",
}
FIT_KEYS = {"b", "se", "ci_low", "ci_high", "ri_p", "p_cluster", "mean", "n_units", "n_races"}


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key(seed):
    joined = joined_for(seed, races=60)
    r = em.build_results(joined, H, em.sum_gap(joined), record_se=0.05)
    assert set(r) == TOP_KEYS
    assert r["window"]["h_pct"] == pytest.approx(7.5)
    assert r["window"]["check_pcts"] == [5.0, 10.0]
    assert set(r["counts"]) == {"units_h", "races_h", "by_cycle"}
    assert set(r["counts"]["by_cycle"]) == {"B", "C"}
    assert set(r["checks"]) == {"sum_gap", "terms_gap", "gate_se_gap"}
    assert r["checks"]["gate_se_gap"] == pytest.approx(abs(r["contrast"]["se"] - 0.05))
    assert set(r["contrast"]) == FIT_KEYS
    assert r["smallest_effect"] == 0.223
    assert r["reading"] in {"consistent", "against", "undecided"}
    rep = r["reported"]
    assert set(rep) == {
        "by_cycle",
        "bandwidths",
        "terms",
        "pix_minus_health",
        "pix_minus_nonpix",
        "extensive",
        "zero_share",
    }
    assert set(rep["by_cycle"]) == {"B", "C"}
    assert set(rep["bandwidths"]) == {"5", "10"}
    assert set(rep["terms"]) == {"pix", "tied", "health"}
    assert set(rep["zero_share"]) == {"B", "C"}
    for fit in (
        *rep["by_cycle"].values(),
        *rep["bandwidths"].values(),
        *rep["terms"].values(),
        rep["pix_minus_health"],
        rep["pix_minus_nonpix"],
        rep["extensive"],
    ):
        assert set(fit) == FIT_KEYS
    assert r["estimates"] == {"finite": True}
    assert r["counts"]["units_h"] == r["contrast"]["n_units"]
    contrast_b = r["contrast"]["b"]
    assert rep["terms"]["pix"]["b"] - rep["terms"]["tied"]["b"] == pytest.approx(contrast_b)
    assert all(0.0 <= v <= 1.0 for v in rep["zero_share"].values())

    def no_dots(node):  # every key is a flat name: no dots inside a key
        if isinstance(node, dict):
            for k, v in node.items():
                assert "." not in k
                no_dots(v)

    no_dots(r)
    json.dumps(r)  # NaN was cleaned to null


@pytest.mark.parametrize("seed", SEEDS)
def test_estimates_finite_is_false_when_a_cycle_has_no_rows_inside_h(seed):
    joined = joined_for(seed, races=40, cycles=("B",))
    r = em.build_results(joined, H, em.sum_gap(joined))
    assert r["reported"]["by_cycle"]["C"]["b"] is None
    assert r["reported"]["by_cycle"]["C"]["n_units"] == 0
    assert r["reported"]["zero_share"]["C"] is None
    assert r["contrast"]["b"] is not None
    assert r["estimates"]["finite"] is False
    assert r["checks"]["gate_se_gap"] is None  # no record given: reported, not raised
    em.summarize(r)


@pytest.mark.parametrize("seed", SEEDS)
def test_terms_gap_raises_above_the_limit(monkeypatch, seed):
    prepared, draws = prepared_for(joined_for(seed, races=30))
    assert em.terms_gap(prepared, draws, H) < 1e-8
    real = em.full_fit

    def skewed(table, d, w, column):
        out = real(table, d, w, column)
        if column == "ln_tied":
            out = {**out, "b": out["b"] + 1e-3}
        return out

    monkeypatch.setattr(em, "full_fit", skewed)
    with pytest.raises(em.GateError):
        em.terms_gap(prepared, draws, H)


# --- Summary and figure


@pytest.mark.parametrize("seed", SEEDS)
def test_summary_has_the_required_sentences(seed):
    joined = joined_for(seed, races=40)
    r = em.build_results(joined, H, 0, record_se=0.05)
    text = em.summarize(r)
    assert "post hoc (R-POSTHOC)" in text
    assert "research/explore-runs/0013/45061701322.md" in text
    assert "nothing on the exploration half is a finding" in text
    assert "only the pooled contrast is powered" in text.lower()
    assert "cycle lines are descriptive" in text
    assert "mostly zeros" in text
    assert "extensive-margin" in text
    assert f"**{r['reading']}**" in text


@pytest.mark.parametrize("seed", SEEDS)
def test_figure_is_a_small_png(tmp_path, seed):
    prepared, _ = prepared_for(joined_for(seed, races=60))
    path = em.write_figure(prepared, H, tmp_path)
    assert path == tmp_path / "figures" / "contrast_binned.png"
    assert path.read_bytes()[:4] == b"\x89PNG"
    assert path.stat().st_size < 400 * 1024


@pytest.mark.parametrize("seed", SEEDS)
def test_binned_means_use_half_point_bins(seed):
    prepared, _ = prepared_for(joined_for(seed, races=60))
    data = em.binned(prepared, H)
    steps = np.diff(data["x"])
    assert np.all(steps > 0)
    assert np.allclose(steps / 0.5, np.round(steps / 0.5))
    assert data["x"].min() > -7.5 - 0.5 and data["x"].max() < 7.5 + 0.5
    assert data["win"].shape == (2, 2) and data["lose"].shape == (2, 2)
