"""The MiDES shows panel (idea 0034) on synthetic inputs. Every town and value is made up."""

import hashlib
import io
import json
import random
from pathlib import Path

import polars as pl
import pytest

from terrain.builds import mides_shows_panel as panel
from terrain.builds.polling_place_tenure import BuildError
from terrain.catalog import dataset
from terrain.datarule import rules_in_notes
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.profile import ENV
from terrain.storage import MemoryStore

DERIVED = "data/derived/mides_shows_panel/"
A1, A2, A3 = "3500001", "3500002", "3500003"  # SP: A1, A2 exploration; A3 confirmation
M1 = "3100001"  # MG, exploration
P1 = "2600001"  # PE, exploration, counts but no show rows
OUTSIDE = "3599999"  # in no list
SEEDS = [0, 1, 2, 3, 4]


def parquet(frame: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def entry(path: str, blob: bytes) -> dict:
    return {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}


def show(uf="SP", muni=A1, ano=2016, mes=3, **extra) -> dict:
    row = {
        "sigla_uf": uf,
        "id_municipio": muni,
        "ano": ano,
        "mes": mes,
        "id_empenho_bd": f"{uf}-{muni}-{ano}-{mes}-{extra.pop('n', 1)}",
        "value": 6000.0,
        "valor_anulacao": None,
        "element": "39",
        "item": "23",
        "element_from": "code",
        "subfunction": "392",
        "verdict": "one_show",
        "show_date": None,
    }
    row.update(extra)
    return row


def shows_frame(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=panel.SHOWS_TYPES)


def prepared(rows: list[dict]) -> pl.DataFrame:
    return panel.keys(shows_frame(rows))[0]


def counts_rows(uf: str, muni: str, skip: tuple[int, ...] = ()) -> list[dict]:
    return [
        {"ano": ym // 100, "mes": ym % 100, "sigla_uf": uf, "id_municipio": muni, "n_empenhos": 5}
        for ym in panel.all_months()
        if ym not in skip
    ]


def counts_frame(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=panel.COUNTS_TYPES)


def default_shows() -> list[dict]:
    return [
        show(muni=A1, mes=3, n=1),  # element 39: counts
        show(muni=A1, mes=3, n=2, element="30", subfunction="", verdict="bundle"),  # no
        show(muni=A1, mes=4, element="30", subfunction="392", verdict="bundle"),  # 392: counts
        show(muni=A1, mes=5, n=1, valor_anulacao=6000.0),  # fully annulled: no
        show(muni=A1, mes=5, n=2, value=10000.0, valor_anulacao=2500.0),  # net 7500
        show(muni=A3, mes=3),  # confirmation half: never written
        show(muni=OUTSIDE, mes=3),  # in no list: never written
        # MG: most rows have no element, so the text rule applies there
        show(uf="MG", muni=M1, mes=1, n=1, element="", element_from="none", subfunction=""),
        show(uf="MG", muni=M1, mes=1, n=2, element="30", element_from="none", subfunction=""),
        show(
            uf="MG",
            muni=M1,
            mes=2,
            element="",
            element_from="none",
            subfunction="",
            valor_anulacao=9000.0,
        ),  # fully annulled: no
        show(uf="MG", muni=M1, mes=2, n=2, element="39", element_from="code"),
    ]


def default_counts() -> list[dict]:
    rows = counts_rows("SP", A1) + counts_rows("SP", A3) + counts_rows("MG", M1)
    rows += counts_rows("SP", A2, skip=(202305,))
    rows += counts_rows("PE", P1)  # a state with counts but no show row
    rows += counts_rows("SP", OUTSIDE)
    return rows


def stage(store, shows: list[dict] | None = None, counts: list[dict] | None = None):
    store.create(EXPLORE_LIST, f"code_ibge\n{P1}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{A1}\n{A2}\n{M1}\n".encode())
    shows_blob = parquet(shows_frame(default_shows() if shows is None else shows))
    counts_blob = parquet(counts_frame(default_counts() if counts is None else counts))
    sp = "data/raw/mides/shows/2026-12-05/"
    cp = "data/raw/mides/commitment_counts/2026-12-05/"
    store.create(sp + "mides_shows.parquet", shows_blob)
    store.create(cp + "mides_commitment_counts.parquet", counts_blob)
    return (
        {
            "dataset": "mides_shows",
            "gcs_prefix": sp,
            "files": [entry(sp + "mides_shows.parquet", shows_blob)],
        },
        {
            "dataset": "mides_commitment_counts",
            "gcs_prefix": cp,
            "files": [entry(cp + "mides_commitment_counts.parquet", counts_blob)],
        },
    )


def run(store, manifests, tmp_path):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return panel.build(
        store,
        *manifests,
        derived_root=DERIVED,
        tmp_dir=work,
        code_commit="abc",
        created_at="2026-12-05T00:00:00+00:00",
    )


def read(store, path) -> pl.DataFrame:
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def files_by_name(manifest) -> dict[str, str]:
    return {f["path"].rsplit("/", 1)[-1]: f["path"] for f in manifest["files"]}


@pytest.fixture
def built(tmp_path):
    store = MemoryStore()
    manifests = stage(store)
    return store, manifests, run(store, manifests, tmp_path)


def table(built_fixture, name) -> pl.DataFrame:
    store, _, manifest = built_fixture
    return read(store, files_by_name(manifest)[name])


# --- Done when 1: towns outside the lists, unmeasured states


def test_manifest_and_files(built):
    _, _, m = built
    assert m["status"] == "created"
    assert validate_manifest(m, stage="build", dataset="mides_shows_panel") == []
    assert sorted(files_by_name(m)) == sorted(panel.OUTPUT_FILES)
    assert all(p.startswith(DERIVED) for p in files_by_name(m).values())
    assert "sealed_files" not in m


def test_no_row_of_a_town_outside_the_lists_or_an_unmeasured_state(built):
    for name in panel.OUTPUT_FILES:
        frame = table(built, name)
        if "cd_ibge" in frame.columns:
            assert set(frame["cd_ibge"]) <= {A1, A2, M1}, name
        assert "PE" not in frame["sigla_uf"].to_list(), name
    assert set(table(built, panel.PAYMENTS)["cd_ibge"]) == {A1, M1}
    assert set(table(built, panel.COVERAGE)["sigla_uf"]) == {"MG", "SP"}
    notes = built[2]["notes"]
    assert "unmeasured: PE" in notes
    assert "SP: rows=7" in notes and "MG: rows=4" in notes


def test_payments_columns_and_order(built):
    pay = table(built, panel.PAYMENTS)
    assert pay.columns == list(panel.PAYMENTS_SCHEMA)
    keys = pay.select("cd_ibge", "ym", "id_empenho_bd")
    assert keys.equals(keys.sort("cd_ibge", "ym", "id_empenho_bd"))
    assert pay.height == 5 + 4  # SP A1 and MG M1 rows; A3 and OUTSIDE are left out
    assert "descricao" not in pay.columns


# --- Done when 2: the payment rule


def payment_flags(rows: list[dict]) -> list[bool]:
    frame = prepared(rows)
    rules = panel.element_rules(frame)
    return panel.payments(frame, rules)["payment"].to_list()


def test_payment_rule_by_hand():
    rows = [
        show(n=1, element="39"),
        show(n=2, element="36"),
        show(n=3, element="30", subfunction="122"),
        show(n=4, element="30", subfunction="392"),
        show(n=5, element="39", valor_anulacao=6000.0),  # fully annulled
        show(n=6, element="39", valor_anulacao=7000.0),  # more than annulled
        show(n=7, element="39", valor_anulacao=5999.0),  # net 1
        show(n=8, element=None, subfunction=None),
    ]
    frame = prepared(rows)
    out = panel.payments(frame, panel.element_rules(frame)).sort("id_empenho_bd")
    assert out["element_rule"].unique().to_list() == ["code"]
    assert out["payment"].to_list() == [True, True, False, True, False, False, True, False]
    assert out["fully_reversed"].to_list() == [False] * 4 + [True, True, False, False]


def test_text_rule_when_more_than_half_have_no_element():
    rows = [
        show(n=1, element="", element_from="none", subfunction=""),
        show(n=2, element="30", element_from="none", subfunction="122"),
        show(n=3, element="39", element_from="code"),
        show(n=4, element="", element_from="none", subfunction="", valor_anulacao=6000.0),
    ]
    frame = prepared(rows)
    assert panel.element_rules(frame) == {"SP": "text"}
    out = panel.payments(frame, {"SP": "text"}).sort("id_empenho_bd")
    assert out["payment"].to_list() == [True, True, True, False]  # all but the annulled


def test_exactly_half_none_keeps_the_code_rule():
    rows = [show(n=1, element_from="none"), show(n=2, element_from="code")]
    assert panel.element_rules(prepared(rows)) == {"SP": "code"}


def test_element_rule_reads_all_of_the_states_rows_not_only_the_half(tmp_path):
    none = {"element": "30", "element_from": "none", "subfunction": ""}
    code = {"element": "30", "element_from": "code", "subfunction": ""}
    rows = [
        # SP: the half (A1) has no `none` row, the whole state has 4 of 6 -> text
        show(muni=A1, n=1, **code),
        show(muni=A1, n=2, **code),
        *[show(muni=A3, n=i, **none) for i in range(1, 5)],
        # MG: the half (M1) has 2 of 2 `none`, the whole state 2 of 6 -> code
        show(uf="MG", muni=M1, n=1, **none),
        show(uf="MG", muni=M1, n=2, **none),
        *[show(uf="MG", muni=OUTSIDE, n=i, **code) for i in range(1, 5)],
    ]
    store = MemoryStore()
    manifests = stage(store, shows=rows, counts=counts_rows("SP", A1) + counts_rows("MG", M1))
    manifest = run(store, manifests, tmp_path)
    pay = read(store, files_by_name(manifest)["payments.parquet"])
    by_state = {
        uf: (
            pay.filter(pl.col("sigla_uf") == uf)["element_rule"].unique().to_list(),
            pay.filter(pl.col("sigla_uf") == uf)["payment"].to_list(),
        )
        for uf in ("SP", "MG")
    }
    assert by_state["SP"] == (["text"], [True, True])
    assert by_state["MG"] == (["code"], [False, False])


@pytest.mark.parametrize("seed", SEEDS)
def test_payment_rule_against_an_oracle(seed):
    rng = random.Random(seed)
    rows = []
    for n in range(60):
        value = rng.choice([5000.0, 8000.0, 12000.0])
        rows.append(
            show(
                n=n,
                element=rng.choice(["36", "39", "30", "", None]),
                subfunction=rng.choice(["392", "122", "", None]),
                element_from=rng.choice(["code", "name", "none"]),
                value=value,
                valor_anulacao=rng.choice([None, 0.0, value, value / 2, value * 2]),
            )
        )
    frame = prepared(rows)
    rule = "text" if 2 * sum(r["element_from"] == "none" for r in rows) > len(rows) else "code"
    out = panel.payments(frame, panel.element_rules(frame)).sort("id_empenho_bd")
    expected = {}
    for r in rows:
        net = r["value"] - (r["valor_anulacao"] or 0.0)
        expected[r["id_empenho_bd"]] = net > 0 and (
            rule == "text" or r["element"] in ("36", "39") or r["subfunction"] == "392"
        )
    assert dict(zip(out["id_empenho_bd"], out["payment"], strict=True)) == expected
    assert set(out["element_rule"]) == {rule}


# --- Done when 3: town_month


def test_town_month(built):
    tm = table(built, panel.TOWN_MONTH)
    assert tm.columns == list(panel.TOWN_MONTH_SCHEMA)
    per_town = tm.group_by("cd_ibge").len()
    assert dict(zip(per_town["cd_ibge"], per_town["len"], strict=True)) == {
        A1: 276,
        A2: 276,
        M1: 276,
    }

    def row(town, ym):
        return tm.filter((pl.col("cd_ibge") == town) & (pl.col("ym") == ym)).row(0, named=True)

    mar = row(A1, 201603)
    assert (mar["payments"], mar["payments_one_show"], mar["reais"]) == (1, 1, 6000.0)
    apr = row(A1, 201604)  # element 30 with subfunction 392, verdict bundle
    assert (apr["payments"], apr["payments_one_show"], apr["reais"]) == (1, 0, 6000.0)
    may = row(A1, 201605)  # one fully annulled row (no) and one with net 7500
    assert (may["payments"], may["payments_one_show"], may["reais"]) == (1, 1, 7500.0)
    quiet = row(A1, 201606)
    assert (quiet["payments"], quiet["payments_one_show"], quiet["reais"]) == (0, 0, 0.0)
    assert quiet["reported"] is True and quiet["n_empenhos"] == 5
    missing = row(A2, 202305)
    assert (missing["reported"], missing["n_empenhos"], missing["payments"]) == (False, 0, 0)
    assert row(A2, 202304)["reported"] is True
    assert (row(A1, 200301)["year"], row(A1, 200301)["month"]) == (2003, 1)
    assert row(M1, 201601)["payments"] == 2  # text rule: the row with element 30 counts too
    assert row(M1, 201602)["payments"] == 1  # the annulled row does not, element 39 does


def test_town_month_sums_match_payments(built):
    pay = table(built, panel.PAYMENTS).filter(pl.col("payment"))
    tm = table(built, panel.TOWN_MONTH)
    assert tm["payments"].sum() == pay.height
    assert tm["reais"].sum() == pytest.approx(pay["vl_net"].sum())
    assert tm["payments_one_show"].sum() == pay.filter(pl.col("verdict") == "one_show").height
    assert tm.select(pl.struct("cd_ibge", "ym").is_duplicated().any()).item() is False


# --- Done when 4: windows


def test_windows(built):
    win = table(built, panel.WINDOWS)
    assert win.columns == list(panel.WINDOWS_SCHEMA)
    assert win.height == 3 * len(panel.ELECTIONS)

    def row(town, e):
        return win.filter((pl.col("cd_ibge") == town) & (pl.col("election") == e)).row(
            0, named=True
        )

    assert row(A2, 2024)["covered"] is False  # 202305 is missing
    assert row(A2, 2024)["months_reported"] == 35
    assert row(A2, 2016)["covered"] is True
    assert row(A2, 2016)["months_reported"] == 36
    assert row(A2, 2022)["covered"] is False  # 2021-2023 holds the gap
    assert row(A2, 2024)["in_design"] is False
    assert row(A2, 2016)["in_design"] is True
    assert row(A1, 2020)["covered"] is True and row(A1, 2020)["in_design"] is False
    assert row(A1, 2016)["arm"] == "municipal" and row(A1, 2018)["arm"] == "general"
    assert win.filter(pl.col("election") == 2020)["in_design"].any() is False
    assert sorted(win["election"].unique()) == list(range(2004, 2025, 2))
    assert "in_design town-windows:" in built[2]["notes"]


def test_coverage(built):
    cov = table(built, panel.COVERAGE)
    assert cov.columns == list(panel.COVERAGE_SCHEMA)
    assert cov.height == 2 * len(panel.YEARS)
    sp16 = cov.filter((pl.col("sigla_uf") == "SP") & (pl.col("year") == 2016)).row(0, named=True)
    assert (sp16["towns"], sp16["town_months_reported"], sp16["rows"], sp16["payments"]) == (
        2,
        24,
        5,
        3,
    )
    sp23 = cov.filter((pl.col("sigla_uf") == "SP") & (pl.col("year") == 2023)).row(0, named=True)
    assert sp23["town_months_reported"] == 23


def test_counts_outside_the_towns_are_ignored(built):
    # A3 and OUTSIDE have counts and shows but belong to no list; PE has no shows
    tm = table(built, panel.TOWN_MONTH)
    assert set(tm["cd_ibge"]) == {A1, A2, M1}


# --- Done when 5: checks


def bad_key_rows(n_bad: int, n_rows: int = 200) -> list[dict]:
    rows = [show(n=i, mes=1 + i % 12, ano=2010 + i % 5) for i in range(n_rows)]
    for i in range(n_bad):
        kind = i % 4
        if kind == 0:
            rows[i]["mes"] = 13
        elif kind == 1:
            rows[i]["ano"] = None
        elif kind == 2:
            rows[i]["id_municipio"] = "12345"
        else:
            rows[i]["ano"] = 1999
    return rows


@pytest.mark.parametrize("seed", SEEDS)
def test_bad_key_at_the_limit_drops_and_counts(seed):
    rows = bad_key_rows(2)
    random.Random(seed).shuffle(rows)  # the order of the rows is irrelevant
    good, bad = panel.keys(shows_frame(rows))
    assert bad == {"SP": 2}
    assert good.height == 198
    assert "cd_ibge" in good.columns


@pytest.mark.parametrize("seed", SEEDS)
def test_bad_key_above_the_limit_raises_with_a_profile(seed, monkeypatch, tmp_path):
    out = tmp_path / "profile.json"
    monkeypatch.setenv(ENV, str(out))
    rows = bad_key_rows(3)
    random.Random(seed).shuffle(rows)
    with pytest.raises(BuildError, match=r"bad key.*SP: 3 of 200"):
        panel.keys(shows_frame(rows))
    written = json.loads(out.read_text(encoding="utf-8"))
    assert written["check"] == "mides_shows_panel_key"
    categories = {c for _, c, _ in written["counts"]}
    assert categories == {"ok", "out_of_range"}
    assert sum(n for _, _, n in written["counts"]) == 200
    assert {p for p, _, _ in written["counts"]} <= {*map(str, panel.YEARS), "all"}


def test_bad_key_is_judged_per_state():
    rows = bad_key_rows(0, 200) + [show(uf="MG", muni=M1, id_empenho_bd="x", mes=13)] * 1
    with pytest.raises(BuildError, match="MG: 1 of 1"):
        panel.keys(shows_frame(rows))


def duplicate_rows(n_pairs: int, exact: bool) -> list[dict]:
    rows = [show(n=i, mes=1 + i % 12, ano=2010 + i % 5) for i in range(200)]
    for i in range(n_pairs):
        twin = dict(rows[i])
        if not exact:
            twin["value"] = 7000.0
        rows.append(twin)
    return rows


@pytest.mark.parametrize("seed", SEEDS)
def test_exact_duplicates_below_the_limit_are_dropped_and_counted(seed):
    rows = duplicate_rows(2, exact=True)
    random.Random(seed).shuffle(rows)
    kept, dropped = panel.dedupe(prepared(rows))
    assert dropped == {"SP": 2}
    assert kept.height == 200
    assert kept["id_empenho_bd"].n_unique() == 200


@pytest.mark.parametrize("exact", [True, False])
def test_duplicates_above_the_limit_raise(exact, monkeypatch, tmp_path):
    out = tmp_path / "profile.json"
    monkeypatch.setenv(ENV, str(out))
    with pytest.raises(BuildError, match=r"repeated commitment ids.*SP: 3 of 203"):
        panel.dedupe(prepared(duplicate_rows(3, exact)))
    written = json.loads(out.read_text(encoding="utf-8"))
    assert written["check"] == "mides_shows_panel_dup"
    assert {c for _, c, _ in written["counts"]} == {"ok", "duplicate"}
    assert sum(n for _, c, n in written["counts"] if c == "duplicate") == 6


def test_null_ids_never_raise():
    rows = [show(n=i, mes=1 + i % 12, ano=2010 + i % 5) for i in range(100)]
    rows += [{**show(n=i), "id_empenho_bd": None, "value": 5000.0 + i} for i in range(20)]
    kept, dropped = panel.dedupe(prepared(rows))
    assert kept.height == 120 and dropped == {}


# --- Annulment rows and ids shared by several commitments (run 47905138669)


def annulment_rows(muni=A1, ano=2012, n="r", value=6000.0, annulments=(1000.0, 2000.0)):
    """One commitment given one row per annulment, as MiDES does in RJ."""
    return [
        show(muni=muni, ano=ano, mes=6, id_empenho_bd=f"id-{n}", value=value, valor_anulacao=a)
        for a in annulments
    ]


def shared_rows(commitments: int, annulments: int, ano=2012) -> list[dict]:
    """`commitments` under one id, each repeated once per annulment of the id (a fan-out)."""
    return [
        show(ano=ano, mes=7, id_empenho_bd="id-shared", value=6000.0 + c, valor_anulacao=a)
        for c in range(commitments)
        for a in [100.0 * (k + 1) for k in range(annulments)]
    ]


@pytest.mark.parametrize("seed", SEEDS)
def test_annulment_rows_are_merged_by_sum(seed):
    rows = [show(n=i, mes=1 + i % 12) for i in range(50)]
    rows += annulment_rows(n="a", annulments=(1000.0, 2000.0, 3000.0))
    rows += annulment_rows(n="b", annulments=(500.0, 500.0))  # equal annulments still add
    rows += [{**show(n=99), "id_empenho_bd": None, "valor_anulacao": 10.0}] * 2  # no id
    random.Random(seed).shuffle(rows)
    merged, n_merged = panel.combine_annulments(prepared(rows))
    assert n_merged == {"SP": 3}
    assert merged.height == 50 + 2 + 2
    by_id = {r["id_empenho_bd"]: r for r in merged.iter_rows(named=True)}
    assert by_id["id-a"]["valor_anulacao"] == 6000.0 and by_id["id-a"]["value"] == 6000.0
    assert by_id["id-b"]["valor_anulacao"] == 1000.0
    assert merged.columns == prepared(rows).columns
    pay = panel.payments(merged, {"SP": "code"})
    assert pay.filter(pl.col("id_empenho_bd") == "id-a")["fully_reversed"].to_list() == [True]
    assert pay.filter(pl.col("id_empenho_bd") == "id-b")["vl_net"].to_list() == [5000.0]


def test_rows_without_an_annulment_are_not_merged():
    rows = [show(n=1), show(n=1), show(n=2, valor_anulacao=0.0), show(n=2, valor_anulacao=0.0)]
    merged, n_merged = panel.combine_annulments(prepared(rows))
    assert merged.height == 4 and n_merged == {}


def test_rows_that_differ_beyond_the_annulment_are_not_merged():
    rows = annulment_rows(n="a") + [
        show(ano=2012, mes=8, id_empenho_bd="id-a", value=6000.0, valor_anulacao=300.0)
    ]
    merged, n_merged = panel.combine_annulments(prepared(rows))
    assert merged.height == 2 and n_merged == {"SP": 1}


def test_a_shared_id_with_annulments_is_dropped_under_the_rule():
    # 400 commitments in 2012, plus one id that MiDES gives to 2 commitments with 3
    # annulments: 6 rows, merged to 2, both dropped (2 of 402 = 0.50%).
    rows = [show(n=i, ano=2012, mes=1 + i % 12) for i in range(400)]
    rows += shared_rows(commitments=2, annulments=3)
    merged, n_merged = panel.combine_annulments(prepared(rows))
    assert n_merged == {"SP": 4}
    kept, dropped, line = panel.drop_shared_annulments(merged)
    assert dropped == {"SP": 2} and kept.height == 400
    assert "id-shared" not in kept["id_empenho_bd"].to_list()
    assert line.startswith("data_rule shared_id_annulments: ")
    assert "weight rows" in line and "2012 0.50% (2 of 402)" in line
    assert "2011 0.00% (0 of 0)" in line
    panel.dedupe(kept)  # nothing repeats any more


def test_a_shared_id_without_annulments_is_kept_for_check_3():
    rows = [show(n=i, ano=2012, mes=1 + i % 12) for i in range(400)]
    rows += [show(ano=2012, id_empenho_bd="id-two", value=v) for v in (6000.0, 7000.0)]
    merged, _ = panel.combine_annulments(prepared(rows))
    kept, dropped, _ = panel.drop_shared_annulments(merged)
    assert dropped == {} and kept.height == 402
    deduped, exact = panel.dedupe(kept)
    assert deduped.height == 402 and exact == {}


def test_a_shared_id_above_one_percent_in_a_year_stops(tmp_path):
    rows = [show(n=i, ano=2012, mes=1 + i % 12) for i in range(100)]
    rows += shared_rows(commitments=2, annulments=2)  # 2 of 102 in 2012
    merged, _ = panel.combine_annulments(prepared(rows))
    with pytest.raises(BuildError, match="shared_id_annulments covers .* in 2012"):
        panel.drop_shared_annulments(merged)
    store = MemoryStore()
    manifests = stage(store, shows=default_shows() + shared_rows(2, 2, ano=2016))
    with pytest.raises(BuildError, match="above the 1% limit"):
        run(store, manifests, tmp_path)
    assert store.list(DERIVED) == []


def test_annulment_rows_in_the_full_build(tmp_path):
    store = MemoryStore()
    extra = annulment_rows(ano=2016, n="a", annulments=(1000.0, 2000.0))
    manifests = stage(store, shows=default_shows() + extra)
    manifest = run(store, manifests, tmp_path)
    assert manifest["status"] == "created"
    pay = read(store, files_by_name(manifest)[panel.PAYMENTS])
    assert pay.filter(pl.col("id_empenho_bd") == "id-a")["vl_net"].to_list() == [3000.0]
    assert "SP: rows=9, bad_key=0, annulment_rows_merged=1, " in manifest["notes"]
    assert "shared_id_annulments_dropped=0, exact_duplicates_dropped=0" in manifest["notes"]
    assert "outside_half=2," in manifest["notes"]
    rules = rules_in_notes(manifest["notes"])
    assert rules[-1].startswith("data_rule shared_id_annulments: ")


def test_a_town_month_twice_in_the_counts_stops(tmp_path, monkeypatch):
    out = tmp_path / "profile.json"
    monkeypatch.setenv(ENV, str(out))
    twice = counts_frame(counts_rows("SP", A1) + counts_rows("SP", A1)[:1])
    with pytest.raises(BuildError, match="repeat a town-month"):
        panel.check_counts(twice)
    assert json.loads(out.read_text(encoding="utf-8"))["check"] == "mides_shows_panel_counts"
    panel.check_counts(counts_frame(counts_rows("SP", A1)))  # once is fine


def test_a_count_cell_that_does_not_cast_stops(tmp_path):
    path = tmp_path / "counts.parquet"
    frame = pl.DataFrame(
        {
            "ano": ["2016", "x"],
            "mes": [1, 2],
            "sigla_uf": ["SP", "SP"],
            "id_municipio": [A1, A1],
            "n_empenhos": [3, 4],
        }
    )
    frame.write_parquet(path)
    with pytest.raises(BuildError, match="cannot be read"):
        panel.read_counts(path)


def no_town_rows(ano: int, n_empenhos: int, mes: int = 1) -> list[dict]:
    row = {"ano": ano, "mes": mes, "sigla_uf": "SP", "id_municipio": None}
    return [{**row, "n_empenhos": n_empenhos}]


def test_counts_without_a_town_are_dropped_and_the_rule_written(tmp_path):
    # Five towns of 5 commitments a month: 300 in 2016, plus 3 with no town (0.99%).
    counts = counts_rows("SP", A1) + counts_rows("SP", A2) + counts_rows("MG", M1)
    counts += counts_rows("SP", A3) + counts_rows("SP", OUTSIDE) + no_town_rows(2016, 3)
    path = tmp_path / "counts.parquet"
    counts_frame(counts).write_parquet(path)
    typed = panel.read_counts(path)
    assert typed["id_municipio"].null_count() == 1
    kept, line = panel.drop_no_town(typed)
    assert kept.height == typed.height - 1 and kept["id_municipio"].null_count() == 0
    assert line.startswith("data_rule counts_no_town: ")
    assert "weight n_empenhos" in line and "2016 0.99% (3 of 303)" in line
    assert "2015 0.00% (0 of 300)" in line

    store = MemoryStore()
    manifests = stage(store, counts=default_counts() + no_town_rows(2016, 3))
    manifest = run(store, manifests, tmp_path)
    assert manifest["status"] == "created"
    assert validate_manifest(manifest, stage="build", dataset="mides_shows_panel") == []
    rules = rules_in_notes(manifest["notes"])
    assert [r.split(":")[0] for r in rules] == [
        "data_rule counts_no_town",
        "data_rule shared_id_annulments",
    ]
    tm = read(store, files_by_name(manifest)[panel.TOWN_MONTH])
    assert tm["cd_ibge"].null_count() == 0


def test_counts_without_a_town_above_one_percent_in_a_year_stop(tmp_path):
    counts = counts_frame(counts_rows("SP", A1) + no_town_rows(2010, 1))  # 1 of 61
    with pytest.raises(BuildError, match="counts_no_town covers .* in 2010"):
        panel.drop_no_town(counts)
    store = MemoryStore()
    manifests = stage(store, counts=default_counts() + no_town_rows(2010, 400))
    with pytest.raises(BuildError, match="above the 1% limit"):
        run(store, manifests, tmp_path)
    assert store.list(DERIVED) == []


@pytest.mark.parametrize("col", ["ano", "mes", "sigla_uf", "n_empenhos"])
def test_a_null_count_cell_outside_id_municipio_still_stops(col, tmp_path):
    rows = counts_rows("SP", A1)[:3]
    rows[1][col] = None
    path = tmp_path / "counts.parquet"
    counts_frame(rows).write_parquet(path)
    with pytest.raises(BuildError, match=f"1 cells of {col} cannot be read"):
        panel.read_counts(path)


def test_an_id_municipio_that_does_not_cast_stops(tmp_path):
    path = tmp_path / "counts.parquet"
    frame = pl.DataFrame(
        {
            "ano": [2016, 2016],
            "mes": [1, 2],
            "sigla_uf": ["SP", "SP"],
            "id_municipio": [[1], [2]],  # a list cell cannot be read as text
            "n_empenhos": [3, 4],
        }
    )
    frame.write_parquet(path)
    with pytest.raises(BuildError, match="cannot be read"):
        panel.read_counts(path)


def test_a_missing_column_stops(tmp_path):
    path = tmp_path / "shows.parquet"
    shows_frame([show()]).drop("verdict").write_parquet(path)
    with pytest.raises(BuildError, match="verdict"):
        panel.read_shows(path)


def test_a_missing_input_file_stops(tmp_path):
    store = MemoryStore()
    shows_m, counts_m = stage(store)
    shows_m["files"] = []
    with pytest.raises(BuildError):
        run(store, (shows_m, counts_m), tmp_path)


def test_a_file_that_differs_from_its_manifest_stops(tmp_path):
    store = MemoryStore()
    shows_m, counts_m = stage(store)
    shows_m["files"][0]["sha256"] = "0" * 64
    with pytest.raises(BuildError, match="sha256"):
        run(store, (shows_m, counts_m), tmp_path)


def test_a_failed_check_uploads_nothing(tmp_path):
    for shows in (bad_key_rows(5), duplicate_rows(5, exact=True)):
        store = MemoryStore()
        manifests = stage(store, shows=shows, counts=counts_rows("SP", A1))
        before = store.list("")
        with pytest.raises(BuildError):
            run(store, manifests, tmp_path)
        assert store.list("") == before
        assert store.list(DERIVED) == []


def test_a_duplicated_town_month_in_the_counts_uploads_nothing(tmp_path):
    store = MemoryStore()
    manifests = stage(store, counts=default_counts() + counts_rows("SP", A1)[:1])
    with pytest.raises(BuildError, match="town-month"):
        run(store, manifests, tmp_path)
    assert store.list(DERIVED) == []


def test_check_outputs_refuses_changed_columns(built):
    pay, tm, win, cov = (table(built, n) for n in panel.OUTPUT_FILES)
    panel.check_outputs(pay, tm, win, cov)
    with pytest.raises(BuildError, match="columns"):
        panel.check_outputs(pay, tm.drop("reais"), win, cov)
    with pytest.raises(BuildError, match="twice"):
        panel.check_outputs(pay, pl.concat([tm, tm.head(1)]), win, cov)
    with pytest.raises(BuildError, match="twice"):
        panel.check_outputs(pay, tm, pl.concat([win, win.head(1)]), cov)


def test_empty_shows_stop(tmp_path):
    store = MemoryStore()
    manifests = stage(store, shows=[])
    with pytest.raises(BuildError, match="no rows"):
        run(store, manifests, tmp_path)


def test_second_run_is_unchanged(built, tmp_path):
    store, manifests, first = built
    store.create(first["gcs_prefix"] + MANIFEST_NAME, json.dumps(first).encode())
    again = run(store, manifests, tmp_path)
    assert again["status"] == "unchanged"
    assert again["gcs_prefix"] == first["gcs_prefix"]


def test_no_reais_in_the_notes(built):
    notes = built[2]["notes"]
    assert "6000" not in notes and "7500" not in notes
    assert "element_rule=text" in notes and "element_rule=code" in notes


# --- Done when 6: catalog entry and hash


def test_catalog_entry():
    entry_ = dataset("mides_shows_panel")
    assert entry_["derived"] == "data/derived/mides_shows_panel/"
    assert "sealed" not in entry_
    assert entry_["contract"] == "data/contracts/mides_shows_panel.md"
    assert Path(__file__).resolve().parents[1].joinpath(entry_["contract"]).exists()
    assert entry_["status"] == "planned"


FILES = [{"sha256": "a" * 64}, {"sha256": "b" * 64}]


def test_hash_changes_with_the_code_or_an_input():
    base = panel.input_hash(FILES, ["l1", "l2"], ["code"])
    assert panel.input_hash(FILES, ["l1", "l2"], ["code"]) == base
    assert panel.input_hash(FILES, ["l1", "l2"], ["other code"]) != base
    assert panel.input_hash([FILES[0], {"sha256": "c" * 64}], ["l1", "l2"], ["code"]) != base
    assert panel.input_hash(FILES, ["l1", "l3"], ["code"]) != base
    assert panel.input_hash(list(reversed(FILES)), ["l1", "l2"], ["code"]) == base


def test_hash_reads_the_code_of_every_listed_module(monkeypatch, tmp_path):
    names = {p.name for p in panel.CODE_MODULES}
    assert names == {
        "mides_shows_panel.py",
        "place_outcomes.py",
        "polling_place_tenure.py",
        "cell_outcomes.py",
        "datarule.py",
    }
    copy = tmp_path / "mides_shows_panel.py"
    copy.write_text("changed", encoding="utf-8")
    original = panel.code_sources()
    changed = panel.code_sources(
        tuple(copy if p.name == "mides_shows_panel.py" else p for p in panel.CODE_MODULES)
    )
    assert original != changed
    assert panel.input_hash(FILES, ["l1"]) != panel.input_hash(FILES, ["l1"], changed)
