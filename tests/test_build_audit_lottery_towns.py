"""The audit_lottery_towns build (idea 0052) on a small synthetic world.

The audit file is made here in the acquire's layout (gzipped JSON lines, nine text columns,
fixed timestamp). Towns, codes and rows are all made up. T1 and T2 (Ceará), T3 (Minas Gerais)
and T5 (Rondônia) are exploration towns (T1, T3 and T5 on one list, T2 on the other); T4 (São
Paulo, in no list) is the confirmation half. CAP is a real capital code (Fortaleza), on a list.
"""

import gzip
import io
import json
import random
from pathlib import Path

import polars as pl
import pytest

from terrain.builds import amendments_panel as ap
from terrain.builds import audit_lottery_towns as alt
from terrain.builds.audit_lottery_towns import BuildError, build
from terrain.catalog import REPO
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import sha256_file, write_manifest
from terrain.storage import MemoryStore

T1, T2, T3, T4, T5 = "2300101", "2300202", "3100101", "3500101", "1100101"
CAP = "2304400"
TOWNS = [
    (T1, "CE", "Alfa d'Oeste"),
    (T2, "CE", "Beta"),
    (T3, "MG", "São Gama"),
    (T4, "SP", "Epsilon"),
    (T5, "RO", "Zeta"),
    (CAP, "CE", "Fortaleza"),
]
HALF = [T1, T2, T3, T5, CAP]
DERIVED = "data/derived/audit_lottery_towns/"
SEEDS = [1, 2, 3, 4, 5]


def audit(edition, uf, muni, i=0):
    return {
        "id_tarefa": str(1000 + i),
        "id_auditoria": str(2000 + i),
        "data_publicacao": "01/02/2016",
        "uf": uf,
        "municipio": muni,
        "tipo_servico": "Avaliação",
        "linha_acao": "Auditoria Interna Governamental",
        "grupo_atividade": "",
        "edicao_sorteio_fef": edition,
    }


def audits():
    return [
        audit("001", "CE", "ALFA D'OESTE"),  # case, accents and the apostrophe do not matter
        audit("003", "CE", "Alfa d'Oeste"),
        audit("003", "CE", "Alfa d'Oeste"),  # a second report of the same draw
        audit("040", "CE", "alfa d'oeste"),
        audit("002", "CE;MG", "Beta;Sao Gama"),  # two towns, two states, by position
        audit("005", "CE", "Beta; Alfa d'Oeste"),  # two towns, one state
        audit("005", "SP", "Epsilon"),  # the confirmation half
        audit("006", "SP;CE", "Epsilon;Beta"),  # one of each half
        audit("000", "RO", "Zeta"),  # not a draw
        audit("V03", "MG", "São Gama"),  # not a draw
        audit("041", "CE", "Fortaleza"),  # a later number is not a draw either
        audit("E01", "SP", "Epsilon"),
        audit("", "RO", "Zeta"),  # an ordinary audit
        audit("007", "", ""),  # a draw row with no town
        audit("", "", ""),
    ]


def gz_bytes(rows):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        for row in rows:
            gz.write((json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    return buf.getvalue()


def parquet(frame):
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def put(store, prefix, name, data, dataset, tmp_path):
    path = tmp_path / f"{dataset}_{name}"
    path.write_bytes(data)
    store.create(prefix + name, data)
    return {
        "dataset": dataset,
        "stage": "build" if prefix.startswith("data/derived") else "acquire",
        "status": "created",
        "gcs_prefix": prefix,
        "created_at": "2026-12-20T00:00:00+00:00",
        "code_commit": "x",
        "sources": [],
        "files": [{"path": prefix + name, "sha256": sha256_file(path), "bytes": len(data)}],
        "notes": "",
    }


def world(tmp_path, *, rows=None, towns=None, amazon=(T1, T3, T5), rest=(T2, CAP)):
    tmp_path.mkdir(parents=True, exist_ok=True)
    store = MemoryStore()
    store.create(EXPLORE_LIST, ("code_ibge\n" + "".join(f"{c}\n" for c in amazon)).encode())
    store.create(
        EXPLORE_LIST_NON_AMAZON, ("code_ibge\n" + "".join(f"{c}\n" for c in rest)).encode()
    )
    cgu = put(store, "data/raw/cgu/audits/2026-12-20/", "cgu_audits.jsonl.gz",
              gz_bytes(audits() if rows is None else rows), "cgu_audits", tmp_path)  # fmt: skip
    munis = pl.DataFrame(towns or TOWNS, schema=["cd_ibge", "uf", "name_ibge"], orient="row")
    muni = put(store, "data/derived/municipalities/m1/", "municipalities.parquet",
               parquet(munis), "municipalities", tmp_path)  # fmt: skip
    return store, (cgu, muni)


def run(tmp_path, store, manifests, **kw):
    m = build(store, *manifests, derived_root=DERIVED, tmp_dir=tmp_path / "work",
              code_commit="abc", created_at="2026-12-20T01:00:00+00:00", **kw)  # fmt: skip
    if m["status"] == "created":
        write_manifest(m, store, tmp_path / "out.json")
    return m


def read(store, m, name):
    return pl.read_parquet(io.BytesIO(store.read_bytes(m["gcs_prefix"] + name)))


@pytest.fixture
def built(tmp_path):
    store, manifests = world(tmp_path)
    m = run(tmp_path, store, manifests)
    assert m["status"] == "created"
    return store, m, manifests


def town(frame, cd):
    found = frame.filter(pl.col("cd_ibge") == cd)
    assert found.height == 1
    return found.row(0, named=True)


def note(m, start):
    found = [n for n in m["notes"].split("; ") if n.startswith(start)]
    assert len(found) == 1, start
    return found[0]


# --- The towns and the halves


def test_every_exploration_town_has_a_row_drawn_or_not(built):
    store, m, _ = built
    towns, draws = read(store, m, alt.TOWNS_FILE), read(store, m, alt.DRAWS_FILE)
    assert [f["path"].rsplit("/", 1)[-1] for f in m["files"]] == [alt.TOWNS_FILE, alt.DRAWS_FILE]
    assert towns["cd_ibge"].to_list() == sorted(HALF)
    assert towns.columns == list(alt.TOWNS_SCHEMA) and towns.schema == pl.Schema(alt.TOWNS_SCHEMA)
    assert draws.columns == list(alt.DRAWS_SCHEMA) and draws.schema == pl.Schema(alt.DRAWS_SCHEMA)
    assert set(draws["cd_ibge"]) <= set(HALF)
    assert [p for p in store.list("") if "sealed" in p] == []
    assert [p for p in store.list(DERIVED) if not p.startswith(m["gcs_prefix"])] == []
    assert m["dataset"] == "audit_lottery_towns" and m["stage"] == "build"


def test_draws_by_hand(built):
    store, m, _ = built
    towns, draws = read(store, m, alt.TOWNS_FILE), read(store, m, alt.DRAWS_FILE)
    assert town(towns, T1) == {
        "cd_ibge": T1, "uf": "CE", "n_draws": 4, "first_draw": 1, "last_draw": 40,
        "drawn": True, "in_other_edition": False, "is_capital": False,
    }  # fmt: skip
    assert town(towns, T2) | {"uf": "CE"} == {
        "cd_ibge": T2, "uf": "CE", "n_draws": 3, "first_draw": 2, "last_draw": 6,
        "drawn": True, "in_other_edition": False, "is_capital": False,
    }  # fmt: skip
    t3 = town(towns, T3)
    assert (t3["n_draws"], t3["first_draw"], t3["last_draw"]) == (1, 2, 2)
    assert t3["drawn"] and t3["in_other_edition"]
    # '000' is not a draw: the town is never drawn, and flagged
    t5 = town(towns, T5)
    assert (t5["n_draws"], t5["first_draw"], t5["last_draw"], t5["drawn"]) == (0, None, None, False)
    assert t5["in_other_edition"] and not t5["is_capital"]
    # '041' is not a draw; the capital is flagged
    cap = town(towns, CAP)
    assert not cap["drawn"] and cap["in_other_edition"] and cap["is_capital"]
    assert draws.rows() == [
        (1, T1, "CE", 1),
        (2, T2, "CE", 1),
        (2, T3, "MG", 1),
        (3, T1, "CE", 2),
        (5, T1, "CE", 1),
        (5, T2, "CE", 1),
        (6, T2, "CE", 1),
        (40, T1, "CE", 1),
    ]
    assert int(towns["n_draws"].sum()) == draws.height


def test_the_confirmation_half_is_in_no_file(tmp_path, built):
    """T4's rows and T4 itself leave both files unchanged, byte for byte."""
    store, m, _ = built
    base = {n: store.read_bytes(m["gcs_prefix"] + n) for n in (alt.TOWNS_FILE, alt.DRAWS_FILE)}
    without = [r for r in audits() if "Epsilon" not in r["municipio"]] + [
        audit("006", "CE", "Beta")
    ]
    more = [*audits(), *(audit(f"{e:03d}", "SP", "Epsilon") for e in range(8, 30))]
    for i, rows in enumerate((without, more)):
        other_store, manifests = world(tmp_path / f"v{i}", rows=rows)
        other = run(tmp_path / f"v{i}", other_store, manifests)
        for name, data in base.items():
            assert other_store.read_bytes(other["gcs_prefix"] + name) == data
        assert note(other, "exploration_towns_written") == note(m, "exploration_towns_written")
    for data in base.values():
        assert T4.encode("utf-8") not in data
    assert T4 not in m["notes"] and "EPSILON" not in m["notes"].upper()


def test_rerun_is_unchanged(tmp_path, built):
    store, m, manifests = built
    again = run(tmp_path, store, manifests)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == m["gcs_prefix"]


# --- Editions, cells and the match


def test_edition_kinds():
    assert alt.edition_kind("001") == ("draw", 1) and alt.edition_kind(" 040 ") == ("draw", 40)
    for value in ("000", "041", "V01", "V07", "E01", "E02", "GM1", "1", "0001", "abc"):
        assert alt.edition_kind(value) == ("other", None), value
    for value in ("", "   ", None):
        assert alt.edition_kind(value) == ("none", None)


def test_cells_with_several_towns():
    assert alt.pairs_of("CE", "Alfa") == [("CE", "Alfa", True)]
    assert alt.pairs_of("ce;mg", "Alfa; Gama") == [("CE", "Alfa", True), ("MG", "Gama", True)]
    assert alt.pairs_of("CE", "Alfa;Beta;") == [("CE", "Alfa", True), ("CE", "Beta", True)]
    # another number of states, or none: the towns have no state
    assert alt.pairs_of("CE;MG;SP", "Alfa;Beta") == [("", "Alfa", False), ("", "Beta", False)]
    assert alt.pairs_of("CE;MG", "Alfa;Beta;Gama") == [
        ("", t, False) for t in ("Alfa", "Beta", "Gama")
    ]
    assert alt.pairs_of("", "Alfa") == [("", "Alfa", False)]
    assert alt.pairs_of("CE", "") == [] and alt.pairs_of("", " ; ") == []


def test_the_match_is_the_recipient_rule_of_amendments_panel():
    munis = pl.DataFrame(TOWNS, schema=["cd_ibge", "uf", "name_ibge"], orient="row")
    pairs = pl.DataFrame(
        [
            ("draw", 1, "CE", "ALFA D'OESTE", True),
            ("draw", 1, "MG", "sao gama", True),
            ("draw", 1, "MG", "Alfa d'Oeste", True),  # the right name in the wrong state
            ("draw", 1, "", "Beta", False),
        ],
        schema=alt.PAIR_SCHEMA,
        orient="row",
    )
    matched = alt.match_towns(pairs, munis)
    assert matched["cd_ibge"].to_list() == [T1, T3, None, None]
    # the rule drops an apostrophe and keeps a space: "D OESTE" is another name (counted)
    spaced = pairs.head(1).with_columns(pl.lit("ALFA D OESTE").alias("muni"))
    assert alt.match_towns(spaced, munis)["cd_ibge"].to_list() == [None]
    assert matched["name_key"].to_list() == [ap.normalise_name(n) for n in pairs["muni"]]
    twice = pl.DataFrame(
        [(T1, "CE", "Alfa"), (T2, "CE", "ALFÁ")],
        schema=["cd_ibge", "uf", "name_ibge"],
        orient="row",
    )
    with pytest.raises(BuildError, match="share a state and a normalised name"):
        alt.match_towns(pairs, twice)


def test_notes_count_each_draw_nationally(built):
    _, m, _ = built
    assert note(m, "draw_001:") == (
        "draw_001: rows=1, rows_no_town=0, rows_several_towns=0, pairs=1, matched=1, "
        "municipalities=1, unmatched=0 (no state for the town: 0)"
    )
    assert "rows=2, rows_no_town=0, rows_several_towns=0, pairs=1" in note(m, "draw_003:")
    # draw 005 names two exploration towns and one of the other half: a national count
    assert "rows=2, rows_no_town=0, rows_several_towns=1, pairs=3, matched=3" in note(
        m, "draw_005:"
    )
    assert "rows=1, rows_no_town=1, rows_several_towns=0, pairs=0" in note(m, "draw_007:")
    assert "rows=0" in note(m, "draw_039:")
    assert len([n for n in m["notes"].split("; ") if n.startswith("draw_0")]) == 40
    assert note(m, "pairs_total").startswith(
        "pairs_total=10, unmatched_total=0, unmatched_share=0.000000"
    )
    assert note(m, "other_edition_rows").endswith("000=1, 041=1, E01=1, V03=1")
    assert note(m, "exploration_towns_written") == (
        "exploration_towns_written=5, of_those_drawn=3, never_drawn=2, in_other_edition=3, "
        "capitals=1, draw_rows=8"
    )
    assert note(m, "exploration_towns_by_number_of_draws") == (
        "exploration_towns_by_number_of_draws=1:1,3:1,4:1"
    )
    assert "file_rows=15, rows_without_edition=2, rows_in_draws=9" in m["notes"]
    assert "rows_in_draws=9, rows_in_other_editions=4" in m["notes"]
    assert note(m, "draws_with_no_row").startswith("draws_with_no_row=004,008,009")


def test_unmatched_pairs_are_counted_and_listed(tmp_path):
    rows = [
        *audits(),
        audit("010", "CE", "Vila Nova"),  # no such town
        audit("011", "CE", "Vila Nova"),
        audit("012", "CE;MG;SP", "Beta;Alfa d'Oeste"),  # no state for the towns
    ]
    store, manifests = world(tmp_path, rows=rows)
    m = run(tmp_path, store, manifests, max_unmatched=0.5)
    assert "unmatched=1 (no state for the town: 0)" in note(m, "draw_010:")
    assert "pairs=2, matched=0, municipalities=0, unmatched=2 (no state for the town: 2)" in note(
        m, "draw_012:"
    )
    assert note(m, "pairs_total").startswith(
        "pairs_total=14, unmatched_total=4, unmatched_share=0.285714"
    )
    assert "CE/VILA NOVA=2" in note(m, "top_unmatched")
    towns = read(store, m, alt.TOWNS_FILE)
    assert town(towns, T2)["n_draws"] == 3  # draw 012 gave it no state: not counted


@pytest.mark.parametrize("seed", SEEDS)
def test_random_draws_match_a_hand_count(seed, tmp_path):
    rng = random.Random(seed)
    names = {T1: ("CE", "Alfa d'Oeste"), T2: ("CE", "Beta"), T3: ("MG", "São Gama"),
             T4: ("SP", "Epsilon"), T5: ("RO", "Zeta")}  # fmt: skip
    expected: dict[str, set[int]] = {c: set() for c in names}
    other: set[str] = set()
    rows = []
    for _ in range(120):
        picked = rng.sample(sorted(names), rng.choice([1, 1, 1, 2, 3]))
        edition = rng.choice([*range(1, 41), 0, 0, "V02", "E01", "GM1", ""])
        text = edition if isinstance(edition, str) else f"{edition:03d}"
        same_state = len({names[c][0] for c in picked}) == 1 and rng.random() < 0.5
        uf = names[picked[0]][0] if same_state else ";".join(names[c][0] for c in picked)
        rows.append(audit(text, uf, ";".join(names[c][1] for c in picked)))
        for c in picked:
            if isinstance(edition, int) and edition >= 1:
                expected[c].add(edition)
            elif text:
                other.add(c)
    rng.shuffle(rows)
    store, manifests = world(tmp_path, rows=rows)
    m = run(tmp_path, store, manifests)
    towns, draws = read(store, m, alt.TOWNS_FILE), read(store, m, alt.DRAWS_FILE)
    for cd in (T1, T2, T3, T5):
        got = town(towns, cd)
        assert got["n_draws"] == len(expected[cd])
        assert got["first_draw"] == (min(expected[cd]) if expected[cd] else None)
        assert got["last_draw"] == (max(expected[cd]) if expected[cd] else None)
        assert got["in_other_edition"] == (cd in other)
        assert set(draws.filter(pl.col("cd_ibge") == cd)["edition"]) == expected[cd]
    assert T4 not in set(towns["cd_ibge"]) | set(draws["cd_ibge"])
    assert draws.height == sum(len(expected[c]) for c in (T1, T2, T3, T5))


# --- The hash, the catalog and the script


def test_hash_changes_with_code_and_inputs():
    files = [{"sha256": "a"}, {"sha256": "b"}]
    base = alt.input_hash(files, ["s1", "s2"], code=["x"])
    assert alt.input_hash(list(reversed(files)), ["s1", "s2"], code=["x"]) == base
    assert alt.input_hash(files, ["s1", "s2"], code=["y"]) != base
    assert alt.input_hash([{"sha256": "a"}, {"sha256": "c"}], ["s1", "s2"], code=["x"]) != base
    assert alt.input_hash(files, ["s1", "s3"], code=["x"]) != base


def test_the_hash_covers_the_modules_it_reads():
    names = [p.name for p in alt.CODE_MODULES]
    assert len(names) == len(set(names))
    assert {
        "audit_lottery_towns.py", "amendments_panel.py", "explore.py", "place_outcomes.py",
        "cell_outcomes.py", "polling_place_tenure.py",
    } <= set(names)  # fmt: skip
    assert {p.name for p in ap.CODE_MODULES} <= set(names)


def test_the_hash_changes_when_an_input_changes(tmp_path):
    store, manifests = world(tmp_path / "a")
    first = run(tmp_path / "a", store, manifests)["gcs_prefix"]
    store2, manifests2 = world(tmp_path / "b", rows=[*audits(), audit("020", "CE", "Beta")])
    assert run(tmp_path / "b", store2, manifests2)["gcs_prefix"] != first


def test_catalog_entry_has_a_derived_path_and_no_sealed_line():
    text = (REPO / "data" / "catalog.yaml").read_text(encoding="utf-8")
    start = text.index("  - name: audit_lottery_towns\n")
    rest = text[start + 1 :]
    end = rest.find("\n  - name: ")
    block = rest if end < 0 else rest[:end]
    assert "derived: data/derived/audit_lottery_towns/" in block
    assert "sealed" not in block.replace("no sealed line", "")
    assert "status: planned" in block
    assert "contract: data/contracts/audit_lottery_towns.md" in block
    contract = (REPO / "data" / "contracts" / "audit_lottery_towns.md").read_text(encoding="utf-8")
    assert "Exploration half only" in contract
    assert "exactly as `town_individual_amendments`" in contract
    assert "a treatment assigned by lottery, not an outcome" in contract
    assert "No eligibility rule is applied here" in contract
    for column in [*alt.TOWNS_SCHEMA, *alt.DRAWS_SCHEMA]:
        assert f"`{column}`" in contract


def test_the_repo_has_the_pipeline_script_and_reads_three_columns():
    script = (REPO / "pipeline" / "build" / "audit_lottery_towns.py").read_text(encoding="utf-8")
    assert "SystemExit" in script and "sealed" not in script
    assert 'dataset("audit_lottery_towns")' in script
    assert '_load("acquire", "cgu_audits")' in script
    assert '_load("build", "municipalities")' in script
    assert alt.AUDIT_COLUMNS == ("uf", "municipio", "edicao_sorteio_fef")
    source = Path(alt.__file__).read_text(encoding="utf-8")
    assert "500_000" not in source and "eligible" not in source  # no eligibility rule here


def test_the_capitals_are_27_one_per_state():
    assert len(alt.CAPITALS) == 27
    assert len({code[:2] for code in alt.CAPITALS}) == 27
    assert all(len(code) == 7 and code.isdigit() for code in alt.CAPITALS)
    assert all(name == ap.normalise_name(name) for name in alt.CAPITALS.values())


# --- Every failing check uploads nothing


def _fails(tmp_path, match, **kw):
    store, manifests = world(tmp_path, **kw)
    with pytest.raises(BuildError, match=match):
        run(tmp_path, store, manifests)
    assert store.list(DERIVED) == []


def test_unmatched_pairs_above_five_percent_upload_nothing(tmp_path, monkeypatch):
    profile = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(profile))
    rows = [*audits(), audit("010", "CE", "Vila Nova"), audit("011", "", "Beta;Zeta")]
    _fails(tmp_path / "w", "3 of 13 .* pairs of draws 001-040 match no municipality", rows=rows)
    assert json.loads(profile.read_text(encoding="utf-8")) == {
        "check": "lottery_town_match",
        "counts": [["all", "inconsistent", 2], ["all", "not_in_reference", 1], ["all", "ok", 10]],
    }
    assert "VILA" not in profile.read_text(encoding="utf-8").upper()


def test_the_limit_is_five_percent_of_the_pairs(tmp_path):
    assert alt.MAX_UNMATCHED == 0.05
    counts = {1: {"pairs": 100, "matched": 95, "unmatched": 5, "unpaired": 0, "towns": 95}}
    assert alt.check_match(counts, max_unmatched=alt.MAX_UNMATCHED) == 0.05
    counts[2] = {"pairs": 20, "matched": 18, "unmatched": 2, "unpaired": 1, "towns": 18}
    with pytest.raises(BuildError, match="7 of 120"):
        alt.check_match(counts, max_unmatched=alt.MAX_UNMATCHED)


def test_no_draw_row_uploads_nothing(tmp_path):
    rows = [audit("000", "CE", "Beta"), audit("V01", "CE", "Beta"), audit("", "CE", "Beta")]
    _fails(tmp_path, "no row of draws 001-040 names a town", rows=rows)


def test_a_capital_code_with_another_name_uploads_nothing(tmp_path):
    towns = [*TOWNS[:-1], (CAP, "CE", "Outra Cidade")]
    _fails(tmp_path, "1 capital codes carry another name", towns=towns)


def test_no_exploration_town_uploads_nothing(tmp_path):
    _fails(tmp_path, "no exploration town", amazon=("9999991",), rest=("9999992",))


def test_a_missing_column_uploads_nothing(tmp_path):
    rows = [{k: v for k, v in r.items() if k != "edicao_sorteio_fef"} for r in audits()]
    _fails(tmp_path, "lacks a column", rows=rows)


def test_a_changed_file_stops_the_build(tmp_path):
    store, (cgu, muni) = world(tmp_path)
    cgu["files"][0]["sha256"] = "0" * 64
    with pytest.raises(BuildError, match="does not match the sha256"):
        run(tmp_path, store, (cgu, muni))
    assert store.list(DERIVED) == []


def test_a_missing_exploration_list_stops_the_build(tmp_path):
    store, manifests = world(tmp_path)
    other = MemoryStore()
    for path in store.list(""):
        if path != EXPLORE_LIST_NON_AMAZON:
            other.create(path, store.read_bytes(path))
    with pytest.raises(BuildError, match="exploration list cannot be read"):
        run(tmp_path, other, manifests)
    assert other.list(DERIVED) == []


def _good():
    towns = pl.DataFrame(
        [(T1, "CE", 2, 3, 9, True, False, False), (T2, "CE", 0, None, None, False, True, False)],
        schema=alt.TOWNS_SCHEMA,
        orient="row",
    )
    draws = pl.DataFrame(
        [(3, T1, "CE", 1), (9, T1, "CE", 2)], schema=alt.DRAWS_SCHEMA, orient="row"
    )
    return towns, draws


def test_output_checks_accept_good_tables_and_refuse_each_fault():
    towns, draws = _good()
    ids = [T1, T2]
    alt.check_outputs(towns, draws, ids)
    i64 = pl.Int64
    faults = {
        "columns differ": (towns.rename({"drawn": "ever"}), draws),
        "outside the exploration towns": (towns, draws.with_columns(pl.lit(T4).alias("cd_ibge"))),
        "exactly one row": (towns.head(1), draws),
        "appears twice": (towns, pl.concat([draws, draws.head(1)])),
        "edition outside": (towns, draws.with_columns(pl.col("edition") + 38)),
        "no audit report": (towns, draws.with_columns(pl.lit(0).cast(i64).alias("n_reports"))),
        "never drawn carries": (towns.with_columns(pl.lit(False).alias("drawn")), draws),
        "do not add up": (towns.with_columns(pl.lit(True).alias("drawn")), draws),
        "disagree on the number": (towns, draws.head(1)),
    }
    for match, (t, d) in faults.items():
        with pytest.raises(BuildError, match=match):
            alt.check_outputs(t, d, ids)
