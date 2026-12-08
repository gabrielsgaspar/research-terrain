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
    "brokertime_main", REPO / "explore" / "0044_brokertime_main.py"
)
em = importlib.util.module_from_spec(SPEC)
sys.modules["brokertime_main"] = em
SPEC.loader.exec_module(em)

H = 0.075
POP = 50_000
JUMP = 0.5  # in d_time, where the party won
RACES = 110  # per cycle
SEEDS = [1, 2, 3, 4, 5]


def make_data(
    seed: int,
    jump: float = JUMP,
    races: int = RACES,
    cycles=("B", "C"),
    aj_t1: bool = False,
):
    """Panel and monthly frames: `races` races per cycle, two deputies each.

    Pix in January-September of t1 is noise plus `jump` (in ln(1 + Pix per inhabitant)) where the
    party won; the year before it is fixed. Pix is 0 in a window on 15% of rows. With `aj_t1` the
    t1 payment is in May (April-June), else in March.
    """
    rng = np.random.default_rng(seed)
    panel, monthly = [], []
    for cycle in cycles:
        t1 = em.T1[cycle]
        for i in range(races):
            code = f"15{i:05d}"
            m = float(rng.uniform(0.001, 0.07))
            sign = 1 if rng.uniform() > 0.5 else -1
            for k in range(2):
                margin = sign * m * (1 if k == 0 else -1)
                win = margin > 0
                deputy = f"{cycle}-{k}-{int(rng.integers(0, 8))}"
                panel.append(
                    {
                        "cycle": cycle,
                        "cd_ibge": code,
                        "deputy": deputy,
                        "margin": margin,
                        "win": win,
                        "population_m": POP,
                        "fin_female": float(rng.integers(0, 2)),
                        "fin_age": float(rng.uniform(30, 70)),
                        "fin_higher_ed": float(rng.integers(0, 2)),
                        "party_held_mayor": bool(rng.integers(0, 2)),
                        "share_t0": float(rng.uniform(0, 1)),
                        "amend_pre_total": None,
                    }
                )
                prev = float(POP * (math.e - 1.0))
                shift = jump if win else 0.0
                now = float(POP * (np.exp(1.0 + rng.normal(0, 0.05) + shift) - 1.0))
                # some towns get no Pix in a year, so the extensive margin varies
                now = 0.0 if rng.uniform() < 0.15 else now
                prev = 0.0 if rng.uniform() < 0.15 else prev
                extra = float(rng.uniform(0, 5000))  # non-Pix money
                base = {"cycle": cycle, "deputy": deputy, "cd_ibge": code}
                monthly.append(
                    {
                        **base,
                        "ym": t1 * 100 + (5 if aj_t1 else 3),
                        "amend_total": now + extra,
                        "amend_pix": now,
                    }
                )
                monthly.append(
                    {
                        **base,
                        "ym": (t1 - 1) * 100 + 5,
                        "amend_total": prev + extra,
                        "amend_pix": prev,
                    }
                )
    return pl.DataFrame(panel, schema_overrides={"amend_pre_total": pl.Float64}), pl.DataFrame(
        monthly
    )


def prepared_for(seed: int, **kwargs):
    panel, monthly = make_data(seed, **kwargs)
    table = em.add_main_outcomes(em.join_tables(panel, em.main_sums(monthly)))
    prepared = em.prepare(table)
    return prepared, em.sign_draws(em.n_races(prepared))


# --- Done when 2: outcomes by hand


def test_outcomes_by_hand_on_three_rows():
    panel = pl.DataFrame(
        {
            "cycle": ["B", "B", "C"],
            "cd_ibge": ["1", "1", "2"],
            "deputy": ["d0", "d1", "d2"],
            "margin": [0.01, -0.01, 0.02],
            "win": [True, False, True],
            "population_m": [100.0, 100.0, 200.0],
        }
    )

    def month(cycle, deputy, code, ym, total, pix):
        return {
            "cycle": cycle,
            "deputy": deputy,
            "cd_ibge": code,
            "ym": ym,
            "amend_total": total,
            "amend_pix": pix,
        }

    monthly = pl.DataFrame(
        [
            month("B", "d0", "1", 202205, 99.0, 99.0),
            month("B", "d0", "1", 202102, 30.0, 0.0),
            month("B", "d1", "1", 202107, 100.0, 100.0),  # no month in t1: that window is 0
            month("C", "d2", "2", 202604, 300.0, 100.0),
            month("C", "d2", "2", 202506, 50.0, 0.0),
            month("C", "d2", "2", 202610, 999.0, 999.0),  # outside every window
        ]
    )
    out = em.add_main_outcomes(em.join_tables(panel, em.main_sums(monthly))).sort("deputy")
    first, second, third = (out.row(i, named=True) for i in range(3))
    ln = math.log
    assert first["d_time"] == pytest.approx(ln(1.99))
    assert first["ln_pix_t1"] == pytest.approx(ln(1.99))
    assert first["ln_pix_prev"] == pytest.approx(0.0)
    assert first["d_all"] == pytest.approx(ln(1.99) - ln(1.3))
    assert first["d_nonpix"] == pytest.approx(-ln(1.3))
    assert first["d_ext"] == 1.0
    assert first["d_aj_pix"] == pytest.approx(ln(1.99))
    assert second["pix_t1"] == 0.0 and second["all_t1"] == 0.0
    assert second["d_time"] == pytest.approx(-ln(2.0))
    assert second["d_all"] == pytest.approx(-ln(2.0))
    assert second["d_nonpix"] == pytest.approx(0.0)
    assert second["d_ext"] == -1.0
    assert second["d_aj_pix"] == pytest.approx(0.0)  # July is not in April-June
    assert third["d_time"] == pytest.approx(ln(1.5))
    assert third["d_all"] == pytest.approx(ln(2.5) - ln(1.25))
    assert third["d_nonpix"] == pytest.approx(ln(2.0) - ln(1.25))
    assert third["d_ext"] == 1.0
    assert third["d_aj_pix"] == pytest.approx(ln(1.5))
    assert third["all_aj_prev"] == 50.0


def test_rows_without_a_population_are_dropped():
    panel, monthly = make_data(1, races=2)
    panel = panel.with_columns(
        pl.when(pl.col("cd_ibge") == "1500000")
        .then(None)
        .otherwise(pl.col("population_m"))
        .alias("population_m")
    )
    out = em.add_main_outcomes(em.join_tables(panel, em.main_sums(monthly)))
    assert set(out["cd_ibge"]) == {"1500001"}


def test_towns_outside_the_half_are_dropped_before_the_outcomes():
    panel, monthly = make_data(1, races=4)
    half = frozenset({"1500000", "1500001"})

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        assert not any(c.startswith("amend_") for c in columns)
        return panel.filter(pl.col("cycle") == name[-1]).select(columns)

    p = em.load_panels(read, half)
    assert set(p["cd_ibge"]) == half
    kept = em.restrict(monthly, half)
    out = em.add_main_outcomes(em.join_tables(p, em.main_sums(kept)))
    assert out.height == 2 * 2 * 2
    assert {"1500002", "1500003"}.isdisjoint(set(out["cd_ibge"]))


def test_a_cycle_c_month_before_2025_raises():
    panel, monthly = make_data(1, races=2)
    early = (
        monthly.filter(pl.col("cycle") == "C")
        .head(1)
        .with_columns(ym=pl.lit(202412, dtype=monthly.schema["ym"]))
    )
    with pytest.raises(em.GateError):
        em.build_results(panel, pl.concat([monthly, early]), H)


# --- Done when 3: a known jump


@pytest.mark.parametrize("seed", SEEDS)
def test_contrast_finds_the_known_jump(seed):
    panel, monthly = make_data(seed)
    r = em.build_results(panel, monthly, H)
    c = r["contrast"]
    assert abs(c["b"] - JUMP) < 4 * c["se"]
    assert r["power"]["se"] == pytest.approx(c["se"])
    assert r["power"]["mde"] == pytest.approx(2.8016 * c["se"], abs=1e-3)
    assert r["power"]["margin"] == pytest.approx(r["power"]["mde"] / 0.223)
    assert r["checks"]["terms_gap"] < 1e-8
    assert c["ci_high"] == pytest.approx(c["b"] + 1.96 * c["se"])
    assert r["reading"] in {"consistent", "against", "undecided"}
    assert r["estimates"]["finite"] is True


def test_power_is_nan_without_a_positive_se():
    for se in (0.0, float("nan")):
        block = em.power_block({"se": se})
        assert math.isnan(block["mde"]) and math.isnan(block["margin"])
    assert em.power_block({"se": 0.1})["mde"] == pytest.approx(0.28016, abs=1e-4)


@pytest.mark.parametrize("seed", SEEDS)
def test_terms_gap_raises_above_the_limit(monkeypatch, seed):
    prepared, draws = prepared_for(seed, races=30)
    assert em.terms_gap(prepared, draws, H) < 1e-8
    real = em.full_fit

    def skewed(table, d, w, column):
        out = real(table, d, w, column)
        if column == "ln_pix_prev":
            out = {**out, "b": out["b"] + 1e-3}
        return out

    monkeypatch.setattr(em, "full_fit", skewed)
    with pytest.raises(em.GateError):
        em.terms_gap(prepared, draws, H)


# --- Done when 3: the reading


def fit_like(b, ri_p, ci_high):
    return {"b": b, "ri_p": ri_p, "ci_high": ci_high}


@pytest.mark.parametrize(
    ("contrast", "expected"),
    [
        (fit_like(0.3, 0.01, 0.5), "consistent"),
        (fit_like(0.05, 0.4, 0.15), "against"),
        (fit_like(0.2, 0.3, 0.4), "undecided"),
        (fit_like(-0.3, 0.01, 0.1), "against"),
        (fit_like(0.1, 0.01, 0.2), "consistent"),  # both hold: "consistent" first
        (fit_like(0.1, 0.05, 0.2), "against"),  # p must be below 0.05
        (fit_like(None, None, None), "undecided"),
        (fit_like(float("nan"), float("nan"), float("nan")), "undecided"),
    ],
)
def test_reading(contrast, expected):
    assert em.reading(contrast) == expected


def test_precedence_keeps_the_upper_bound_for_the_kill_rule():
    assert em.SMALLEST_EFFECT == 0.223
    contrast = fit_like(0.1, 0.01, 0.2)
    assert em.reading(contrast) == "consistent"
    assert contrast["ci_high"] < em.SMALLEST_EFFECT


# --- Done when 4: the April-June guard


@pytest.mark.parametrize("seed", SEEDS)
def test_april_june_is_not_fitted_below_the_guard(seed):
    # t1 Pix is paid in March: no April-June row in t1, so neither line is fitted
    panel, monthly = make_data(seed)
    r = em.build_results(panel, monthly, H)
    for line in r["april_june"].values():
        assert line["rows_t1"] == 0
        assert line["rows_prev"] >= em.AJ_MIN_ROWS
        assert line["fitted"] is False
        assert all(line[k] is None for k in em.FIT_KEYS)
    assert r["estimates"]["finite"] is True
    json.dumps(r)


@pytest.mark.parametrize("seed", SEEDS)
def test_april_june_is_fitted_with_enough_rows(seed):
    panel, monthly = make_data(seed, aj_t1=True)
    r = em.build_results(panel, monthly, H)
    for line in r["april_june"].values():
        assert line["rows_t1"] >= em.AJ_MIN_ROWS and line["rows_prev"] >= em.AJ_MIN_ROWS
        assert line["fitted"] is True
        assert set(em.FIT_KEYS) <= set(line)
        assert line["n_units"] > 0


def test_april_june_guard_counts_one_short():
    prepared, draws = prepared_for(1, aj_t1=True)
    inside = em.in_window(prepared, H)
    assert inside.height > em.AJ_MIN_ROWS
    at_guard = em.AJ_MIN_ROWS
    for kept, fitted in ((at_guard, True), (at_guard - 1, False)):
        # zero the t1 April-June Pix of every inside row after the first `kept` ones
        keys = inside.filter(pl.col("pix_aj_t1") > 0).select(em.KEYS).head(kept)
        marked = prepared.join(keys.with_columns(pl.lit(True).alias("_k")), on=em.KEYS, how="left")
        limited = marked.with_columns(
            pl.when(pl.col("_k").is_null() & (pl.col("margin").abs() <= H))
            .then(0.0)
            .otherwise(pl.col("pix_aj_t1"))
            .alias("pix_aj_t1")
        ).drop("_k")
        line = em.april_june(limited, draws, H)["pix"]
        assert line["rows_t1"] == kept
        assert line["fitted"] is fitted


# --- Done when 5: the gate-record finder


def test_find_gate_record(tmp_path):
    def put(name: str, header: str, with_json: bool = True):
        (tmp_path / f"{name}.md").write_text(f"{header}\n\nbody\n", encoding="utf-8")
        if with_json:
            (tmp_path / f"{name}.json").write_text("{}", encoding="utf-8")

    assert em.find_gate_record(tmp_path) is None
    assert em.gate_rows(tmp_path) is None
    put("100", "# 0044_brokertime_gate, run 100")
    put("900", "# 0044_brokertime_gate_f1, run 900")  # another header
    put("950", "# 0044_brokertime_gate, run 950", with_json=False)  # no .json beside it
    put("20", "# 0044_brokertime_gate, run 20")
    (tmp_path / "notes.md").write_text("# 0044_brokertime_gate, run 5\n", encoding="utf-8")
    found = em.find_gate_record(tmp_path)
    assert found is not None and found.name == "100.md"
    assert em.gate_rows(tmp_path) is None  # the record has no counts
    payload = {"counts": {"pooled": {"rows": 321}}}
    (tmp_path / "100.json").write_text(json.dumps(payload), encoding="utf-8")
    assert em.gate_rows(tmp_path) == 321


def test_the_real_gate_record_is_found():
    found = em.find_gate_record(em.RUNS)
    assert found is not None
    assert isinstance(em.gate_rows(em.RUNS), int)


# --- Done when 6: results keys and finiteness

TOP_KEYS = {
    "window",
    "months",
    "counts",
    "checks",
    "contrast",
    "power",
    "smallest_effect",
    "reading",
    "reported",
    "april_june",
    "estimates",
}
FIT_KEYS = {"b", "se", "ci_low", "ci_high", "ri_p", "p_cluster", "mean", "n_units", "n_races"}


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key(seed):
    panel, monthly = make_data(seed, races=60)
    r = em.build_results(panel, monthly, H, gate_pooled_rows=10)
    assert set(r) == TOP_KEYS
    assert r["window"]["h_pct"] == pytest.approx(7.5)
    assert r["window"]["check_pcts"] == [5.0, 10.0]
    assert r["months"] == {"B": [201901, 202209], "C": [202501, 202609]}
    assert set(r["counts"]) == {"units_h", "races_h", "by_cycle"}
    assert set(r["counts"]["by_cycle"]) == {"B", "C"}
    assert set(r["checks"]) == {"terms_gap", "gate_rows_gap"}
    assert r["checks"]["gate_rows_gap"] == abs(r["contrast"]["n_units"] - 10)
    assert set(r["contrast"]) == FIT_KEYS
    assert set(r["power"]) == {"se", "mde", "smallest_effect", "margin"}
    assert r["smallest_effect"] == 0.223
    rep = r["reported"]
    assert set(rep) == {
        "by_cycle",
        "bandwidths",
        "terms",
        "all_money",
        "nonpix",
        "extensive",
        "zero_share",
    }
    assert set(rep["by_cycle"]) == {"B", "C"}
    assert set(rep["bandwidths"]) == {"5", "10"}
    assert set(rep["terms"]) == {"pix_t1", "pix_prev"}
    assert set(rep["zero_share"]) == {"B", "C"}
    for fit in (
        *rep["by_cycle"].values(),
        *rep["bandwidths"].values(),
        *rep["terms"].values(),
        rep["all_money"],
        rep["nonpix"],
        rep["extensive"],
    ):
        assert set(fit) == FIT_KEYS
    assert set(r["april_june"]) == {"pix", "all"}
    assert r["estimates"] == {"finite": True}
    assert r["counts"]["units_h"] == r["contrast"]["n_units"]
    assert rep["terms"]["pix_t1"]["b"] - rep["terms"]["pix_prev"]["b"] == pytest.approx(
        r["contrast"]["b"]
    )
    assert all(0.0 <= v <= 1.0 for v in rep["zero_share"].values())

    def no_dots(node):
        if isinstance(node, dict):
            for k, v in node.items():
                assert "." not in k
                no_dots(v)

    no_dots(r)
    json.dumps(r)


def test_gate_gap_is_null_without_a_record():
    panel, monthly = make_data(1, races=30)
    assert em.build_results(panel, monthly, H)["checks"]["gate_rows_gap"] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_estimates_finite_is_false_when_a_cycle_has_no_rows_inside_h(seed):
    panel, monthly = make_data(seed, races=40, cycles=("B",))
    r = em.build_results(panel, monthly, H)
    assert r["reported"]["by_cycle"]["C"]["b"] is None
    assert r["reported"]["by_cycle"]["C"]["n_units"] == 0
    assert r["reported"]["zero_share"]["C"] is None
    assert r["contrast"]["b"] is not None
    assert r["power"]["mde"] is not None
    assert r["estimates"]["finite"] is False
    em.summarize(r)


# --- Summary and figure


@pytest.mark.parametrize("seed", SEEDS)
def test_summary_has_the_required_sentences(seed):
    panel, monthly = make_data(seed, races=40)
    r = em.build_results(panel, monthly, H)
    text = em.summarize(r)
    assert "post hoc (R-POSTHOC)" in text
    assert "Campaign 0037 read the window sums on these rows" in text
    assert "campaign 0013 recorded month-by-month jumps" in text
    assert "research/explore-runs/0010/45036043356.md" in text
    assert "nothing on the exploration half is a finding" in text
    assert "Only the pooled jump is tested" in text
    assert "cycle lines are descriptive" in text
    assert "Pix is paid in few months of each year" in text
    assert "mostly zeros" in text
    assert "extensive-margin" in text
    assert "April-June" in text
    assert f"**{r['reading']}**" in text


@pytest.mark.parametrize("seed", SEEDS)
def test_figure_is_a_small_png(tmp_path, seed):
    prepared, _ = prepared_for(seed, races=60)
    path = em.write_figure(prepared, H, tmp_path)
    assert path == tmp_path / "figures" / "timing_binned.png"
    assert path.read_bytes()[:4] == b"\x89PNG"
    assert path.stat().st_size < 400 * 1024


@pytest.mark.parametrize("seed", SEEDS)
def test_binned_means_use_half_point_bins(seed):
    prepared, _ = prepared_for(seed, races=60)
    data = em.binned(prepared, H)
    steps = np.diff(data["x"])
    assert np.all(steps > 0)
    assert np.allclose(steps / 0.5, np.round(steps / 0.5))
    assert data["win"].shape == (2, 2) and data["lose"].shape == (2, 2)
