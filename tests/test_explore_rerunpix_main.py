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
    "rerunpix_main", REPO / "explore" / "0043_rerunpix_main.py"
)
em = importlib.util.module_from_spec(SPEC)
sys.modules["rerunpix_main"] = em
SPEC.loader.exec_module(em)

H = 0.075
POP = 50_000
JUMP = 0.5  # in y_late, where the party won
RACES = 110
SEEDS = [1, 2, 3, 4, 5]
MONTHS = [y * 100 + m for y in (2023, 2024) for m in range(1, 13) if y * 100 + m <= 202410]
FIT_KEYS = {"b", "se", "ci_low", "ci_high", "ri_p", "p_cluster", "mean", "n_units", "n_races"}


def monthly_rows(deputy, town, pix=None, total=None, year=2023, n_pay=1):
    """One key, all 22 months; `pix` / `total` map a month to reais (others are 0)."""
    pix, total = pix or {}, total or {}
    return [
        {
            "cycle": "B",
            "deputy": deputy,
            "cd_ibge": town,
            "ym": ym,
            "budget_year": year,
            "amend_total": float(total.get(ym, pix.get(ym, 0.0))),
            "amend_pix": float(pix.get(ym, 0.0)),
            "n_pay": n_pay if ym in pix or ym in total else 0,
        }
        for ym in MONTHS
    ]


def make_data(
    seed: int,
    jump: float = JUMP,
    races: int = RACES,
    office: bool = True,
    zeros: float = 0.2,
):
    """Panel and monthly frames: two deputies per race; `y_late` is noise plus `jump` if won.

    With `office` False no deputy is paid a budget-year 2024 payment, so none is in office. A share
    `zeros` of the rows get no late money (the known-jump test sets it to 0).
    """
    rng = np.random.default_rng(seed)
    panel, monthly = [], []
    for i in range(races):
        code = f"15{i:05d}"
        m = float(rng.uniform(0.001, 0.07))
        sign = 1 if rng.uniform() > 0.5 else -1
        for k in range(2):
            margin = sign * m * (1 if k == 0 else -1)
            win = margin > 0
            idx = int(rng.integers(0, 8))
            deputy = f"B-{k}-{idx}"
            late = POP * (np.exp(0.5 + rng.normal(0, 0.05) + (jump if win else 0.0)) - 1.0)
            late = 0.0 if rng.uniform() < zeros else late
            early = POP * (np.exp(0.3 + rng.normal(0, 0.05)) - 1.0)
            panel.append(
                {
                    "cycle": "B",
                    "cd_ibge": code,
                    "deputy": deputy,
                    "margin": margin,
                    "win": win,
                    "population_m": POP,
                    "amend_pre_total": 1000.0,
                    "amend_post_pix": float(early),
                }
            )
            year = 2024 if (office and idx % 2 == 0) else 2023
            month = 202305 if rng.uniform() < 0.5 else 202403  # both years have money and zeros
            monthly += monthly_rows(deputy, code, pix={month: float(late)}, year=year)
    return pl.DataFrame(panel), pl.DataFrame(monthly)


def prepared_for(seed: int, **kwargs):
    panel, monthly = make_data(seed, **kwargs)
    return em.prepare_rows(panel, monthly)


def results_for(seed: int, **kwargs):
    prepared, draws = prepared_for(seed, **kwargs)
    return em.build_results(prepared, draws, H)


# --- Done when 1: outcomes and in_office by hand


def hand_tables():
    monthly = pl.DataFrame(
        # d1: 20 in 2023-02, 30 in 2024-01, and 500 in 2024-10 (outside the late window)
        monthly_rows("d1", "1", pix={202302: 20.0, 202401: 30.0, 202410: 500.0})
        # d2: no late money, only a payment in 2024-10
        + monthly_rows("d2", "2", pix={202410: 7.0})
        # d3: a budget-year 2024 payment, 40 in 2024-05, 5 of other money in 2023-03
        + monthly_rows("d3", "3", pix={202405: 40.0}, total={202303: 5.0, 202405: 40.0}, year=2024)
    )
    panel = pl.DataFrame(
        {
            "cycle": ["B"] * 3,
            "deputy": ["d1", "d2", "d3"],
            "cd_ibge": ["1", "2", "3"],
            "margin": [0.01, -0.01, 0.02],
            "win": [True, False, True],
            "population_m": [100.0, 100.0, 200.0],
            "amend_pre_total": [0.0, 0.0, 0.0],
            "amend_post_pix": [30.0, 0.0, 0.0],
        }
    )
    return panel, monthly


def test_outcomes_and_in_office_by_hand_on_three_rows():
    panel, monthly = hand_tables()
    prepared, _ = em.prepare_rows(panel, monthly)
    row = {r["deputy"]: r for r in prepared.iter_rows(named=True)}
    d1, d2, d3 = row["d1"], row["d2"], row["d3"]
    assert d1["y_late"] == pytest.approx(math.log(1 + 50 / 100))
    assert d1["y_new"] == pytest.approx(math.log(1 + 50 / 100))
    assert d1["y_2023"] == pytest.approx(math.log(1 + 20 / 100))
    assert d1["y_2024"] == pytest.approx(math.log(1 + 30 / 100))  # January only: 202410 is out
    assert d1["ext_late"] == 1.0 and d1["ext_2023"] == 1.0 and d1["ext_2024"] == 1.0
    assert d1["y_early"] == pytest.approx(math.log(1 + 30 / 100))
    assert d1["d_late_early"] == pytest.approx(math.log(1.5) - math.log(1.3))
    assert d1["y_all_late"] == pytest.approx(math.log(1.5))
    assert d1["in_office"] is False
    # no late money (the only payment is in 2024-10)
    assert d2["y_late"] == 0.0 and d2["y_new"] == 0.0 and d2["y_2023"] == 0.0
    assert d2["ext_late"] == 0.0 and d2["ext_2024"] == 0.0
    assert d2["d_late_early"] == pytest.approx(0.0)
    assert d2["in_office"] is False
    # d3: population 200, a budget-year 2024 payment
    assert d3["y_late"] == pytest.approx(math.log(1 + 40 / 200))
    assert d3["y_2023"] == 0.0 and d3["ext_2023"] == 0.0
    assert d3["y_2024"] == pytest.approx(math.log(1 + 40 / 200))
    assert d3["y_all_late"] == pytest.approx(math.log(1 + 45 / 200))
    assert d3["d_late_early"] == pytest.approx(math.log(1.2))
    assert d3["in_office"] is True


def test_rows_without_a_population_are_left_out():
    panel, monthly = hand_tables()
    panel = panel.with_columns(
        pl.when(pl.col("deputy") == "d2")
        .then(0.0)
        .otherwise(pl.col("population_m"))
        .alias("population_m")
    )
    prepared, _ = em.prepare_rows(panel, monthly)
    assert sorted(prepared["deputy"].to_list()) == ["d1", "d3"]


def test_a_month_outside_the_range_raises():
    panel, monthly = hand_tables()
    early = monthly.head(1).with_columns(pl.lit(202212, dtype=pl.Int64).alias("ym"))
    with pytest.raises(em.GateError):
        em.prepare_rows(panel, pl.concat([monthly, early]))
    with pytest.raises(em.GateError):  # a key misses a month
        em.prepare_rows(panel, monthly.filter(pl.col("ym") != 202308))


# --- Done when 2: a known jump, the MDE and the terms gap


@pytest.mark.parametrize("seed", SEEDS)
def test_contrast_finds_the_known_jump(seed):
    r = results_for(seed, zeros=0.0)
    c = r["contrast"]
    assert abs(c["b"] - JUMP) < 4 * c["se"]
    assert r["power"]["se"] == pytest.approx(c["se"])
    assert r["power"]["mde"] == pytest.approx(2.8016 * c["se"], abs=1e-3)
    assert r["power"]["smallest_effect"] == 0.223
    assert r["power"]["margin"] == pytest.approx(r["power"]["mde"] / 0.223)
    assert r["checks"]["terms_gap"] < 1e-8
    assert c["ci_high"] == pytest.approx(c["b"] + 1.96 * c["se"])
    assert c["ci_low"] == pytest.approx(c["b"] - 1.96 * c["se"])
    assert r["reading"] == "consistent"


@pytest.mark.parametrize("seed", SEEDS)
def test_terms_gap_raises_above_the_limit(monkeypatch, seed):
    prepared, draws = prepared_for(seed, races=30)
    assert em.terms_gap(prepared, draws, H) < 1e-8
    real = em.full_fit

    def skewed(table, d, w, column):
        out = real(table, d, w, column)
        if column == "y_early":
            out = {**out, "b": out["b"] + 1e-3}
        return out

    monkeypatch.setattr(em, "full_fit", skewed)
    with pytest.raises(em.GateError):
        em.terms_gap(prepared, draws, H)


def test_power_is_nan_without_a_positive_se():
    for se in (0.0, float("nan"), float("inf")):
        block = em.power_block({"se": se})
        assert math.isnan(block["mde"]) and math.isnan(block["margin"])
    assert em.power_block({"se": 0.05})["mde"] == pytest.approx(2.8016 * 0.05, abs=1e-3)


# --- Done when 3: the reading


def fit_like(b, ri_p, ci_high):
    return {"b": b, "ri_p": ri_p, "ci_high": ci_high}


@pytest.mark.parametrize(
    ("contrast", "expected"),
    [
        (fit_like(0.3, 0.01, 0.5), "consistent"),
        (fit_like(0.05, 0.4, 0.15), "against"),
        (fit_like(0.2, 0.3, 0.4), "undecided"),
        (fit_like(0.1, 0.01, 0.2), "consistent"),  # both hold: "consistent" first
        (fit_like(-0.3, 0.01, 0.1), "against"),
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


# --- Done when 4: the in-office fits


@pytest.mark.parametrize("seed", SEEDS)
def test_in_office_fits_use_only_their_deputies(seed):
    prepared, draws = prepared_for(seed, races=60)
    r = em.build_results(prepared, draws, H)
    blocks = r["reported"]["in_office"]
    inside = em.in_window(prepared, H)
    assert blocks["in_office"]["rows"] + blocks["not_in_office"]["rows"] == inside.height
    assert blocks["in_office"]["deputies"] + blocks["not_in_office"]["deputies"] == (
        inside["deputy"].n_unique()
    )
    for flag, name in ((True, "in_office"), (False, "not_in_office")):
        rows = inside.filter(pl.col("in_office") == flag)
        block = blocks[name]
        assert block["rows"] == rows.height
        assert block["deputies"] == rows["deputy"].n_unique()
        assert block["races"] == em.n_races(rows)
        assert block["n_units"] == rows.height
        assert block["races"] <= r["counts"]["races_h"]
        assert set(block) == {"rows", "deputies", "races", *FIT_KEYS}
        alone = em.fit_at(rows, draws, H, "y_late")
        assert block["b"] == pytest.approx(alone["b"])
        assert block["se"] == pytest.approx(alone["se"])
    # a race can have a deputy of each group, so the races of the two groups cover all races
    assert blocks["in_office"]["races"] + blocks["not_in_office"]["races"] >= r["counts"]["races_h"]
    assert r["counts"]["units_h"] == inside.height == r["contrast"]["n_units"]


# --- Done when 5: the gate-record finder


def test_find_gate_record(tmp_path):
    def put(name: str, header: str, with_json: bool = True):
        (tmp_path / f"{name}.md").write_text(f"{header}\n\nbody\n", encoding="utf-8")
        if with_json:
            (tmp_path / f"{name}.json").write_text("{}", encoding="utf-8")

    assert em.find_gate_record(tmp_path) is None
    assert em.gate_rows(tmp_path) is None
    put("100", "# 0043_rerunpix_gate, run 100")
    put("900", "# 0043_rerunpix_gate_f1, run 900")  # another header
    put("950", "# 0043_rerunpix_gate, run 950", with_json=False)  # no .json beside it
    put("20", "# 0043_rerunpix_gate, run 20")
    (tmp_path / "notes.md").write_text("# 0043_rerunpix_gate, run 5\n", encoding="utf-8")
    found = em.find_gate_record(tmp_path)
    assert found is not None and found.name == "100.md"
    assert em.gate_rows(tmp_path) is None  # the record has no counts
    payload = {"counts": {"h": {"rows": 3971}}}
    (tmp_path / "100.json").write_text(json.dumps(payload), encoding="utf-8")
    assert em.gate_rows(tmp_path) == 3971


def test_the_real_gate_record_is_found():
    found = em.find_gate_record(em.RUNS)
    assert found is not None
    assert em.gate_rows(em.RUNS) == 3971


@pytest.mark.parametrize("seed", SEEDS)
def test_gate_rows_gap_is_reported_not_raised(seed):
    prepared, draws = prepared_for(seed, races=60)
    none = em.build_results(prepared, draws, H)
    assert none["checks"]["gate_rows_gap"] is None
    n = none["contrast"]["n_units"]
    given = em.build_results(prepared, draws, H, record_rows=n + 7)
    assert given["checks"]["gate_rows_gap"] == 7
    assert given["estimates"]["finite"] is True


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
    "estimates",
}


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key(seed):
    r = results_for(seed, races=60)
    assert set(r) == TOP_KEYS
    assert r["window"]["h_pct"] == pytest.approx(7.5)
    assert r["window"]["check_pcts"] == [5.0, 10.0]
    assert set(r["window"]) == {"h_pct", "check_pcts", "source"}
    assert r["months"] == {"read": [202301, 202410], "late": [202301, 202409]}
    assert set(r["counts"]) == {"units_h", "races_h", "deputies_h"}
    assert set(r["checks"]) == {"terms_gap", "gate_rows_gap"}
    assert set(r["contrast"]) == FIT_KEYS
    assert set(r["power"]) == {"se", "mde", "smallest_effect", "margin"}
    assert r["smallest_effect"] == 0.223
    assert r["reading"] in {"consistent", "against", "undecided"}
    rep = r["reported"]
    assert set(rep) == {
        "bandwidths",
        "all_money",
        "new_money",
        "by_year",
        "extensive",
        "late_minus_early",
        "early",
        "in_office",
        "zero_share",
    }
    assert set(rep["bandwidths"]) == {"5", "10"}
    assert set(rep["by_year"]) == {"2023", "2024"}
    assert set(rep["extensive"]) == {"late", "2023", "2024"}
    assert set(rep["in_office"]) == {"in_office", "not_in_office"}
    for fit in (
        *rep["bandwidths"].values(),
        rep["all_money"],
        rep["new_money"],
        *rep["by_year"].values(),
        *rep["extensive"].values(),
        rep["late_minus_early"],
        rep["early"],
    ):
        assert set(fit) == FIT_KEYS
    assert 0.0 <= rep["zero_share"] <= 1.0
    assert r["estimates"] == {"finite": True}
    assert r["power"]["mde"] is not None and r["contrast"]["ci_high"] is not None
    assert r["counts"]["units_h"] == r["contrast"]["n_units"]
    assert r["counts"]["races_h"] == r["contrast"]["n_races"]
    # linear model: the late-minus-early line is the difference of its two terms
    late = rep["late_minus_early"]["b"]
    assert late == pytest.approx(r["contrast"]["b"] - rep["early"]["b"])

    def no_dots(node):  # every key is a flat name: no dots inside a key
        if isinstance(node, dict):
            for k, v in node.items():
                assert "." not in k
                no_dots(v)

    no_dots(r)
    json.dumps(r)  # NaN was cleaned to null


@pytest.mark.parametrize("seed", SEEDS)
def test_estimates_finite_is_false_when_a_subset_has_no_rows_inside_h(seed):
    r = results_for(seed, races=40, office=False)  # nobody is in office
    block = r["reported"]["in_office"]["in_office"]
    assert block["rows"] == 0 and block["deputies"] == 0 and block["races"] == 0
    assert block["b"] is None
    assert r["contrast"]["b"] is not None
    assert r["estimates"]["finite"] is False
    em.summarize(r)


# --- Summary and figure


@pytest.mark.parametrize("seed", SEEDS)
def test_summary_has_the_required_sentences(seed):
    r = results_for(seed, races=40)
    text = em.summarize(r, "123")
    assert text.splitlines()[0] == "# 0043_rerunpix_main, run 123"
    assert "post hoc (R-POSTHOC)" in text
    assert "Campaigns 0037 and 0042" in text
    assert "nothing on the exploration half is a finding" in text
    assert "Only the declared jump is tested" in text
    assert "descriptive" in text
    assert "proxy" in text and "misses some re-elected deputies" in text
    assert "mostly zeros" in text
    assert f"{r['reported']['zero_share']:.3g}" in text
    assert f"**{r['reading']}**" in text
    assert "MDE" in text


@pytest.mark.parametrize("seed", SEEDS)
def test_figure_is_a_small_png(tmp_path, seed):
    prepared, _ = prepared_for(seed, races=40)
    data = em.binned(prepared, H)
    assert data["x"].size > 0
    assert np.allclose((data["x"] - em.BIN_WIDTH / 2) % em.BIN_WIDTH, 0.0)
    path = em.write_figure(prepared, H, tmp_path)
    assert path.name == "late_binned.png" and path.parent.name == "figures"
    assert 0 < path.stat().st_size < 400_000
