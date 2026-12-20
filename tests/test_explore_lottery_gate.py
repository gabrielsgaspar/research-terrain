"""Tests for explore/0052_lottery_gate.py (idea 0052, gate part 1).

An audit file is made here and the real build `audit_lottery_towns` turns it into the derived
tables the script reads. The script itself is given a store that records every path it asks
for: none may start with `data/raw/`. Towns, codes and draws are all made up, except the two
real capital codes the eligibility rule needs.
"""

import gzip
import importlib.util
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.builds import audit_lottery_towns as alt
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import sha256_file
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "lottery_gate", REPO / "explore" / "0052_lottery_gate.py"
)
gate = importlib.util.module_from_spec(SPEC)
sys.modules["lottery_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
CAPITALS = {"3106200": "Belo Horizonte", "1501402": "Belém"}  # real codes: MG and PA
KEYS = [
    "thresholds",
    "design",
    "eligibility",
    "coverage",
    "no_rule",
    "by_n_draws",
    "by_edition",
    "by_state",
    "balance",
    "power",
    "estimates",
]
COVERAGE_KEYS = {
    "towns",
    "eligible",
    "drawn",
    "never",
    "drawn_in_other_edition",
    "never_in_other_edition",
}
POWER_KEYS = {
    "n_drawn",
    "n_never",
    "sd_assumed",
    "bar",
    "margin_max",
    "mde_at_sd_0287",
    "margin_at_sd_0287",
    "sd_max_for_margin",
}


# --- Inputs


def code(i):
    return f"{31 if i % 2 else 15}{i:05d}"


def uf_of(cd):
    return "MG" if cd.startswith("31") else "PA"


def name_of(cd):
    return CAPITALS.get(cd) or "Cidade " + "".join("abcdefghij"[int(d)] for d in cd)


def audit(edition, towns):
    """One audit row naming `towns` (codes), in the acquire's layout."""
    text = edition if isinstance(edition, str) else f"{edition:03d}"
    return {
        "id_tarefa": "1",
        "id_auditoria": "1",
        "data_publicacao": "01/02/2016",
        "uf": ";".join(uf_of(c) for c in towns),
        "municipio": ";".join(name_of(c) for c in towns),
        "tipo_servico": "Avaliação",
        "linha_acao": "Auditoria Interna Governamental",
        "grupo_atividade": "",
        "edicao_sorteio_fef": text,
    }


class Recording:
    """A store that passes every call on and keeps the paths it was asked for."""

    def __init__(self, inner):
        self.inner, self.asked = inner, []

    def __getattr__(self, name):
        method = getattr(self.inner, name)

        def call(path, *args, **kwargs):
            self.asked.append(str(path))
            return method(path, *args, **kwargs)

        return call


def _entry(store, path, local, dataset):
    store.create(path, local)
    return {
        "dataset": dataset,
        "gcs_prefix": path.rsplit("/", 1)[0] + "/",
        "files": [{"path": path, "sha256": sha256_file(local), "bytes": local.stat().st_size}],
    }


def population_file(tmp_path, population):
    """`function_spending_panel`'s town_year.parquet: two years a town, and a spending column
    the script must not read."""
    frame = pl.DataFrame(
        {
            "cd_ibge": [c for c in population for _ in range(2)],
            "uf": [uf_of(c) for c in population for _ in range(2)],
            "year": [y for _ in population for y in (2013, gate.POP_YEAR)],
            "total_spending": [9e9 for _ in population for _ in range(2)],
            "population": [p for v in population.values() for p in (1, v)],
        },
        schema_overrides={"population": pl.Int64},
    )
    local = tmp_path / "pop.parquet"
    frame.write_parquet(local)
    return local


def make_store(tmp_path, rows, inside, outside, population):
    """A store with both lists, the audit file, municipalities, the built tables and the
    population.

    `inside` are exploration-half codes (split over the two lists), `outside` are towns of the
    confirmation half: in `municipalities`, in neither list. The audit file is under
    `data/raw/` and only the build reads it. Returns a recording store and the script's paths.
    """
    tmp_path.mkdir(parents=True, exist_ok=True)
    store = MemoryStore()
    amazon = [c for c in inside if c.startswith("15")] or ["1599999"]
    rest = [c for c in inside if not c.startswith("15")] or ["3199999"]
    store.create(EXPLORE_LIST, ("code_ibge\n" + "\n".join(amazon) + "\n").encode("utf-8"))
    store.create(EXPLORE_LIST_NON_AMAZON, ("code_ibge\n" + "\n".join(rest) + "\n").encode("utf-8"))
    gz_local = tmp_path / "cgu_audits.jsonl.gz"
    with open(gz_local, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        for r in rows:
            gz.write((json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    cgu = _entry(store, "data/raw/cgu/audits/d/cgu_audits.jsonl.gz", gz_local, "cgu_audits")
    towns = [*inside, *outside]
    munis = pl.DataFrame(
        {
            "cd_ibge": towns,
            "uf": [uf_of(c) for c in towns],
            "name_ibge": [name_of(c) for c in towns],
        }
    )
    local = tmp_path / "munis.parquet"
    munis.write_parquet(local)
    muni = _entry(
        store, "data/derived/municipalities/h/municipalities.parquet", local, "municipalities"
    )
    built = alt.build(
        store,
        cgu,
        muni,
        derived_root="data/derived/audit_lottery_towns/",
        tmp_dir=tmp_path / "work",
        code_commit="x",
        created_at="2026-12-20T00:00:00+00:00",
    )
    files = {f["path"].rsplit("/", 1)[-1]: f["path"] for f in built["files"]}
    paths = {
        "towns": files["towns.parquet"],
        "draws": files["draws.parquet"],
        "population": "data/derived/function_spending_panel/h/town_year.parquet",
    }
    store.create(paths["population"], population_file(tmp_path, population))
    return Recording(store), paths


def synth(seed, n_in=60, n_out=30):
    """Random draws for `n_in` exploration towns and `n_out` confirmation towns.

    Among the exploration towns: both capitals, two towns above the cap and one with no
    population on file. Returns the audit rows, the codes, each town's draws, the towns named
    in an edition that is no draw, and the population.
    """
    rng = np.random.default_rng(seed)
    inside = [*(code(i) for i in range(n_in - 2)), *CAPITALS]
    outside = [code(1000 + i) for i in range(n_out)]
    everyone = [*inside, *outside]
    draws = {cd: set() for cd in everyone}
    other = set()
    rows = []
    for edition in range(1, 41):
        picked = [str(c) for c in rng.choice(everyone, size=3, replace=False)]
        for cd in picked:
            draws[cd].add(edition)
        rows.append(audit(edition, picked[:2]))  # one row naming two towns
        rows.extend(audit(edition, [cd]) for cd in picked[2:])
        rows.append(audit(edition, picked[2:3]))  # a second report of the same town
    for cd in rng.choice(everyone, size=12, replace=False):
        other.add(str(cd))
        rows.append(audit(str(rng.choice(["000", "V03", "E01", "GM1"])), [str(cd)]))
    rows.append(audit("", [inside[0]]))  # an ordinary audit
    population = {cd: int(rng.integers(2_000, 80_000)) for cd in everyone}
    population[inside[3]] = 600_000
    population[inside[4]] = 500_001
    population[inside[5]] = 500_000  # at the cap: eligible
    del population[inside[6]]
    return rows, inside, outside, draws, other, population


def run(tmp_path, rows, inside, outside, population):
    store, paths = make_store(tmp_path, rows, inside, outside, population)
    out = gate.run(store, paths)
    assert store.asked and not [p for p in store.asked if not p.startswith("data/derived/")]
    return out


def eligible_of(inside, population):
    return [
        cd
        for cd in inside
        if cd not in CAPITALS and cd in population and population[cd] <= gate.ELIGIBLE_POP_MAX
    ]


# --- Tests


@pytest.mark.parametrize("seed", SEEDS)
def test_counts_match_a_hand_count(seed, tmp_path):
    rows, inside, outside, draws, other, population = synth(seed)
    summary, results = run(tmp_path, rows, inside, outside, population)
    assert list(results) == KEYS or sorted(results) == sorted(KEYS)
    eligible = eligible_of(inside, population)
    drawn = [cd for cd in eligible if draws[cd]]
    never = [cd for cd in eligible if not draws[cd]]
    cov = results["coverage"]
    assert set(cov) == COVERAGE_KEYS
    assert cov["towns"] == len(inside) and cov["eligible"] == len(eligible) == len(inside) - 5
    assert (cov["drawn"], cov["never"]) == (len(drawn), len(never))
    assert cov["drawn_in_other_edition"] == len([c for c in drawn if c in other])
    assert cov["never_in_other_edition"] == len([c for c in never if c in other])
    free = results["no_rule"]
    assert free["drawn"] == len([c for c in inside if draws[c]])
    assert free["drawn"] + free["never"] == free["towns"] == len(inside)
    el = results["eligibility"]
    assert el["is_assumption"] is True and el["rule"] == gate.ELIGIBLE
    assert (el["capitals"], el["above_population_max"], el["population_unknown"]) == (2, 2, 1)
    assert el["not_eligible"] == 5
    assert el["drawn_not_eligible"] == free["drawn"] - cov["drawn"]
    n = results["by_n_draws"]["eligible"]
    assert n["1"] == len([c for c in drawn if len(draws[c]) == 1])
    assert n["2"] == len([c for c in drawn if len(draws[c]) == 2])
    assert n["3_plus"] == len([c for c in drawn if len(draws[c]) >= 3])
    assert sum(n.values()) == cov["drawn"]
    assert sum(results["by_n_draws"]["no_rule"].values()) == free["drawn"]
    editions = results["by_edition"]
    assert list(editions) == [f"{e:03d}" for e in range(1, 41)]
    for e in range(1, 41):
        assert editions[f"{e:03d}"] == {
            "all": len([c for c in inside if e in draws[c]]),
            "eligible": len([c for c in eligible if e in draws[c]]),
        }
    states = results["by_state"]
    for uf in ("MG", "PA"):
        assert states[uf] == {
            "drawn": len([c for c in drawn if uf_of(c) == uf]),
            "never": len([c for c in never if uf_of(c) == uf]),
        }
    assert sum(d["drawn"] for d in states.values()) == cov["drawn"]
    assert sum(d["never"] for d in states.values()) == cov["never"]
    assert results["estimates"]["finite"] is True
    assert f"(coverage.drawn) = {len(drawn)}" in summary
    assert f"(coverage.never) = {len(never)}" in summary


@pytest.mark.parametrize("seed", SEEDS)
def test_balance_and_power_by_hand(seed, tmp_path):
    rows, inside, outside, draws, _, population = synth(seed)
    _, results = run(tmp_path, rows, inside, outside, population)
    eligible = eligible_of(inside, population)
    a = np.log([population[c] for c in eligible if draws[c]])
    b = np.log([population[c] for c in eligible if not draws[c]])
    bal = results["balance"]
    assert (bal["n_drawn"], bal["n_never"]) == (a.size, b.size)
    assert bal["mean_drawn"] == pytest.approx(a.mean()) and bal["mean_never"] == pytest.approx(
        b.mean()
    )
    assert bal["diff"] == pytest.approx(a.mean() - b.mean())
    se = math.sqrt(a.var(ddof=1) / a.size + b.var(ddof=1) / b.size)
    assert bal["se"] == pytest.approx(se) and bal["t"] == pytest.approx(bal["diff"] / se)
    pw = results["power"]
    assert set(pw) == POWER_KEYS
    assert (pw["n_drawn"], pw["n_never"]) == (a.size, b.size)
    root = math.sqrt(1 / a.size + 1 / b.size)
    assert pw["mde_at_sd_0287"] == pytest.approx(2.8016 * 0.287 * root, rel=1e-4)
    assert pw["sd_max_for_margin"] == pytest.approx(0.032 / (2.8016 * root), rel=1e-4)
    assert pw["margin_at_sd_0287"] == pytest.approx(pw["mde_at_sd_0287"] / 0.04)
    # at the SD the second number gives, the MDE is exactly 0.8 x 0.04
    assert gate.Z * pw["sd_max_for_margin"] * root == pytest.approx(0.032)


def test_power_at_the_assumed_design_and_the_bars():
    assert gate.THRESHOLDS == {"drawn_min": 900, "never_min": 1600}
    assert (gate.BAR_DRAWN, gate.BAR_NEVER) == (900, 1600)
    assert gate.ELIGIBLE_POP_MAX == 500_000 and gate.ELIGIBLE_EXCLUDES_CAPITALS is True
    assert "not a state capital" in gate.ELIGIBLE and "500,000" in gate.ELIGIBLE
    pw = gate.power_block(975, 1785)
    assert pw["mde_at_sd_0287"] == pytest.approx(0.032, abs=5e-5)
    assert pw["sd_max_for_margin"] == pytest.approx(0.287, abs=5e-4)
    empty = gate.power_block(0, 10)
    assert empty["mde_at_sd_0287"] is None and empty["sd_max_for_margin"] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_confirmation_half_towns_never_enter_any_count(seed, tmp_path):
    rows, inside, outside, _, _, population = synth(seed)
    summary, with_other_half = run(tmp_path / "a", rows, inside, outside, population)
    # the same world without the confirmation-half towns, and with them drawn in every draw
    names = {name_of(c) for c in outside}

    def without(row):
        pairs = [
            (u, m)
            for u, m in zip(row["uf"].split(";"), row["municipio"].split(";"), strict=True)
            if m not in names
        ]
        if not pairs:
            return None
        return row | {
            "uf": ";".join(u for u, _ in pairs),
            "municipio": ";".join(m for _, m in pairs),
        }

    kept = [r for r in map(without, rows) if r is not None]
    flooded = kept + [audit(e, [c]) for e in range(1, 41) for c in outside]
    assert len(kept) < len(rows)
    variants = ((kept, []), (kept, outside), (flooded, outside))
    for i, (other_rows, other_towns) in enumerate(variants):
        pop = {c: v for c, v in population.items() if c in [*inside, *other_towns]}
        if i == 2:
            pop |= {c: 5 for c in outside}  # another population for the other half
        _, again = run(tmp_path / f"b{i}", other_rows, inside, other_towns, pop)
        assert again == with_other_half
    assert with_other_half["coverage"]["towns"] == len(inside)
    assert with_other_half["no_rule"]["towns"] == len(inside)
    assert max(d["all"] for d in with_other_half["by_edition"].values()) <= 3
    for cd in outside:
        assert cd not in summary and cd not in json.dumps(with_other_half)


def test_frames_are_restricted_again_before_any_count(tmp_path):
    """Even if a derived file held a confirmation-half town, it would enter no count."""
    rows, inside, outside, _, _, population = synth(2)
    store, paths = make_store(tmp_path, rows, inside, outside, population)
    _, base = gate.run(store, paths)
    inner = store.inner
    towns = pl.read_parquet(io.BytesIO(inner.read_bytes(paths["towns"])))
    draws = pl.read_parquet(io.BytesIO(inner.read_bytes(paths["draws"])))
    leak_t = towns.head(len(outside)).with_columns(
        pl.Series("cd_ibge", outside),
        pl.lit(True).alias("drawn"),
        pl.lit(3, dtype=pl.Int64).alias("n_draws"),
    )
    leak_d = pl.DataFrame(
        {"edition": [7] * len(outside), "cd_ibge": outside, "uf": ["MG"] * len(outside),
         "n_reports": [1] * len(outside)},
        schema=draws.schema,
    )  # fmt: skip
    leaky = MemoryStore()
    for path in inner.list(""):
        if path not in (paths["towns"], paths["draws"]):
            leaky.create(path, inner.read_bytes(path))
    for path, frame in (
        (paths["towns"], pl.concat([towns, leak_t])),
        (paths["draws"], pl.concat([draws, leak_d])),
    ):
        buf = io.BytesIO()
        frame.write_parquet(buf)
        leaky.create(path, buf.getvalue())
    _, again = gate.run(leaky, paths)
    assert again == base
    half = frozenset(inside)
    for reader, key in ((gate.read_towns, "towns"), (gate.read_draws, "draws")):
        local = tmp_path / f"leak_{key}.parquet"
        local.write_bytes(leaky.read_bytes(paths[key]))
        assert set(reader(local, half)["cd_ibge"]) <= half
    pop_local = tmp_path / "leak_pop.parquet"
    pop_local.write_bytes(inner.read_bytes(paths["population"]))
    assert set(gate.read_population(pop_local, half)["cd_ibge"]) <= half


def test_the_script_asks_for_no_raw_path(tmp_path, monkeypatch):
    rows, inside, outside, _, _, population = synth(2)
    store, paths = make_store(tmp_path, rows, inside, outside, population)
    assert any(p.startswith("data/raw/") for p in store.inner.list(""))  # the build's input
    gate.run(store, paths)
    assert len(store.asked) >= 5  # two lists and three files
    assert [p for p in store.asked if p.startswith("data/raw/")] == []
    assert all(p.startswith("data/derived/") for p in store.asked)
    assert all(p.startswith("data/derived/") for p in paths.values())
    # a raw path is refused before anything is read, whatever the key
    for name in paths:
        other = Recording(store.inner)
        with pytest.raises(SystemExit, match="not under data/derived/"):
            gate.run(other, {**paths, name: "data/raw/cgu/audits/d/cgu_audits.jsonl.gz"})
        assert other.asked == []
    # and the manifests the script resolves can only give derived paths
    manifests = tmp_path / "manifests" / "build"
    manifests.mkdir(parents=True)
    raw = {"files": [{"path": "data/raw/x/d/towns.parquet"}]}
    (manifests / "audit_lottery_towns.json").write_text(json.dumps(raw), encoding="utf-8")
    monkeypatch.setattr(gate, "MANIFESTS", tmp_path / "manifests")
    with pytest.raises(SystemExit, match="no file under data/derived/"):
        gate._paths("audit_lottery_towns", r"towns\.parquet$")
    with pytest.raises(SystemExit, match="stage=build target=function_spending_panel"):
        gate._paths("function_spending_panel", r"town_year\.parquet$")
    source = (REPO / "explore" / "0052_lottery_gate.py").read_text(encoding="utf-8")
    assert '"acquire"' not in source and "cgu_audits" not in source
    assert "ibge_population_annual" not in source and ".gz" not in source


def test_no_outcome_is_read():
    """Part 1 reads who was drawn and a population: no payment table, no share."""
    source = (REPO / "explore" / "0052_lottery_gate.py").read_text(encoding="utf-8")
    code_only = source.split('"""', 2)[2]
    for word in (
        "gov_pix",
        "gov_other",
        "all_pix",
        "pixshare",
        "pyfixest",
        "feols",
        "total_spending",
    ):
        assert word not in code_only
    assert '_paths("town_individual_amendments"' not in source
    assert set(gate.input_paths.__code__.co_consts) & {"town_individual_amendments"} == set()
    assert gate.POPULATION_COLUMNS == ["cd_ibge", "year", "population"]
    assert "exploration_municipalities(store, national=True)" in source and "restrict(" in source


def test_results_fit_and_are_written(tmp_path):
    rows, inside, outside, _, _, population = synth(4)
    summary, results = run(tmp_path, rows, inside, outside, population)
    gate.write_results(tmp_path / "out", summary, results)
    written = json.loads((tmp_path / "out" / "results.json").read_text(encoding="utf-8"))
    assert written == results and sorted(written) == sorted(KEYS)
    assert written["design"]["outcome_read"] is False
    assert written["design"]["contrast_computed"] is False
    assert "not verified" in written["design"]["assumption"]
    assert "ASSUMPTION" in summary and "No outcome was read" in summary


def test_not_finite_when_a_group_is_empty(tmp_path):
    """Nobody drawn: the power numbers are null and `estimates.finite` is false."""
    inside = [code(i) for i in range(6)]
    outside = [code(1000)]
    rows = [audit(1, outside), audit("000", [inside[0]])]
    population = {c: 10_000 for c in [*inside, *outside]}
    _, results = run(tmp_path, rows, inside, outside, population)
    assert (results["coverage"]["drawn"], results["coverage"]["never"]) == (0, 6)
    assert results["coverage"]["never_in_other_edition"] == 1
    assert results["power"]["mde_at_sd_0287"] is None
    assert results["balance"]["diff"] is None
    assert results["estimates"]["finite"] is False
