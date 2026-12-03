"""The shows panel (idea 0015) on synthetic inputs. Every town, artist and value is made up."""

import gzip
import hashlib
import io
import json
import random
from datetime import date
from pathlib import Path

import polars as pl
import pytest
from test_build_amendments_panel import CGU_HEADER, csv_bytes, make_zip

from terrain import tcepr
from terrain.builds import tcepr_shows_panel as panel
from terrain.builds.polling_place_tenure import BuildError
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/tcepr_shows_panel/"
SEALED = "sealed/outcomes/tcepr_shows_panel/"
PR_CODES = [f"41{i:04d}{i % 10}" for i in range(1, 400)]
T1, T2, T3 = PR_CODES[0], PR_CODES[1], PR_CODES[2]  # T1, T2 exploration; T3 confirmation
AMAZON = "1100015"
PIX = "Emenda Individual - Transferências Especiais"
IND = "Emenda Individual - Transferências com Finalidade Definida"
BANC = "Emenda de Bancada"


def town_name(i: int) -> str:
    """A letters-only name per number (the name matcher drops digits): 1 -> 'Cidade AB'."""
    letters = ""
    while True:
        i, r = divmod(i, 26)
        letters = chr(65 + r) + letters
        if i == 0:
            return f"Cidade {letters}B"


def six(code: str) -> str:
    return code[:6]


def parquet(frame: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def entry(path: str, blob: bytes) -> dict:
    return {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}


def municipalities() -> pl.DataFrame:
    data = [(c, f"{i:05d}", "PR", town_name(i)) for i, c in enumerate(PR_CODES, start=1)]
    data.append((AMAZON, "00019", "RO", "Alta Floresta d'Oeste"))
    return pl.DataFrame(data, schema=["cd_ibge", "cd_tse", "uf", "name_ibge"], orient="row")


def population() -> pl.DataFrame:
    data = [(y, c, 1000 * (i + 1)) for y in range(2011, 2026) for i, c in enumerate(PR_CODES)]
    return pl.DataFrame(data, schema=["ano", "id_municipio", "populacao"], orient="row")


def incumbency(e: int) -> pl.DataFrame:
    # T1's mayor can run again in every term; T2's is term-limited; losers have the
    # opposite flag, to show that only the winner's row is read.
    data = [
        (T1, True, True),
        (T1, False, False),
        (T2, True, False),
        (T2, False, True),
    ]
    return pl.DataFrame(data, schema=["cd_ibge", "win", "finalist_eligible"], orient="row")


def pay(kind, ym, uf, muni, value):
    return ["1", "100", "Autor", "1", kind, ym, "FAV-CODE", "FAV NAME", "x", "y", uf, muni, value]


def cgu_zip() -> bytes:
    data = [
        pay(PIX, "2020/05", "PR", town_name(1), "1.000,00"),
        pay(PIX, "2021/03", "PR", town_name(1).upper(), "500,00"),
        pay(IND, "2021/04", "PR", town_name(1), "9.999,00"),  # tied money: not Pix
        pay(PIX, "2021/05", "RO", "Alta Floresta d'Oeste", "7,00"),  # another state
        pay(BANC, "2015/01", "PR", town_name(2), "5,00"),  # the file's first month
        pay(BANC, "2026/09", "PR", town_name(2), "5,00"),  # and its last
    ]
    return make_zip(
        {
            "EmendasParlamentares.csv": csv_bytes(["a"], [["b"]], "utf-8"),
            "EmendasParlamentares_PorFavorecido.csv": csv_bytes(CGU_HEADER, data, "utf-8"),
        }
    )


def commitment(code6, n, year, dt, *, artist="VENTO NORTE", value=30000.0, **extra):
    row = {
        "cd_ibge6": code6,
        "id_empenho": f"{code6}{year}{n:03d}",
        "entity_id": "12345",
        "year": year,
        "dt_empenho": dt,
        "dt_liquidacao": "",
        "vl_empenho": value,
        "vl_estorno": 0.0,
        "element": "39",
        "item": "23",
        "subfunction": "392",
        "fonte_origem": "Recursos Ordinários / Livres",
        "modality": "Processo Inexigibilidade",
        "no_bid": True,
        "creditor_is_firm": True,
        "creditor_n_artists": 1,
        "verdict": "one_show",
        "artist": artist,
        "show_date": "",
        "includes_travel": False,
        "tabular_text": False,
    }
    row.update(extra)
    return row


def commitments_by_year() -> dict[int, list[dict]]:
    by_year: dict[int, list[dict]] = {y: [] for y in panel.YEARS}
    by_year[2016] += [
        commitment(six(T1), 1, 2016, "2016-03-10"),
        commitment(six(T2), 1, 2016, "2016-03-20", artist="VENTO NORTE E SUA BANDA"),
        commitment(six(T3), 1, 2016, "2016-03-25"),
        commitment("419999", 1, 2016, "2016-08-01", value=12345.0),  # no such town
    ]
    by_year[2017] += [commitment(six(T1), 1, 2017, "2017-01-05", vl_estorno=30000.0)]
    by_year[2020] += [
        commitment(six(T1), 1, 2020, "2020-02-10"),
        commitment(six(T1), 2, 2020, "2020-05-01", verdict="bundle", artist=""),
    ]
    by_year[2022] += [commitment(six(T1), 1, 2022, "2022-07-07", creditor_n_artists=3)]
    by_year[2025] += [commitment(six(T1), 1, 2025, "2025-02-02")]
    return by_year


def gz_csv(rows: list[dict], columns: tuple[str, ...], tmp: Path) -> bytes:
    path = tmp / "x.csv.gz"
    tcepr.write_csv_gz(rows, columns, path)
    return path.read_bytes()


def stage(store, tmp: Path, *, years=panel.YEARS, munis=None):
    store.create(EXPLORE_LIST, f"code_ibge\n{AMAZON}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{T1}\n{T2}\n".encode())

    def put(path, blob):
        store.create(path, blob)
        return entry(path, blob)

    def manifest(name, prefix, files):
        return {"dataset": name, "gcs_prefix": prefix, "files": files}

    acquires = {}
    by_year = commitments_by_year()
    for y in years:
        p = f"data/raw/tcepr/shows/{y}/2026-12-04/"
        revenue = [
            {"cd_ibge6": six(c), "year": y, "current_revenue": 2_000_000.0, "revenue_months": 12}
            for c in (T1, T2, T3)
        ]
        files = [
            put(p + f"commitments_{y}.csv.gz", gz_csv(by_year[y], tcepr.COMMITMENT_COLUMNS, tmp)),
            put(p + f"revenue_{y}.csv.gz", gz_csv(revenue, tcepr.REVENUE_COLUMNS, tmp)),
        ]
        acquires[y] = manifest(f"tcepr_shows_{y}", p, files)
    mp, ip = "data/derived/municipalities/m1/", "data/derived/mayor_incumbency_panel/i1/"
    cp, pp = "data/raw/cgu/amendments/2026-11-16/", "data/raw/ibge/population_annual/p1/"
    frame = municipalities() if munis is None else munis
    return (
        acquires,
        manifest("municipalities", mp, [put(mp + "municipalities.parquet", parquet(frame))]),
        manifest(
            "mayor_incumbency_panel",
            ip,
            [put(ip + f"panel_{e}.parquet", parquet(incumbency(e))) for e in (2012, 2016, 2020)],
        ),
        manifest("cgu_amendments", cp, [put(cp + "EmendasParlamentares.zip", cgu_zip())]),
        manifest(
            "ibge_population_annual",
            pp,
            [put(pp + "ibge_population_annual.parquet", parquet(population()))],
        ),
    )


def run(store, manifests, tmp_path):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return panel.build(
        store,
        *manifests,
        derived_root=DERIVED,
        sealed_root=SEALED,
        tmp_dir=work,
        code_commit="abc",
        created_at="2026-12-04T00:00:00+00:00",
    )


def read(store, path) -> pl.DataFrame:
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


@pytest.fixture
def built(tmp_path):
    store = MemoryStore()
    manifests = stage(store, tmp_path)
    return store, manifests, run(store, manifests, tmp_path)


def files_by_name(manifest, key="files"):
    return {f["path"].rsplit("/", 1)[-1]: f["path"] for f in manifest[key]}


def test_manifest_and_split(built):
    store, _, m = built
    assert m["status"] == "created"
    assert validate_manifest(m, stage="build", dataset="tcepr_shows_panel") == []
    derived, sealed = files_by_name(m), files_by_name(m, "sealed_files")
    assert sorted(derived) == ["commitments.parquet", "coverage.parquet", "towns.parquet"]
    assert sorted(sealed) == ["commitments.parquet", "towns.parquet"]
    assert all(p.startswith(SEALED) for p in sealed.values())
    d = read(store, derived["commitments.parquet"])
    assert set(d["cd_ibge"]) == {T1, T2}
    assert d.columns == list(panel.SCHEMA)
    s = read(store, sealed["commitments.parquet"])
    assert set(s["cd_ibge"].to_list()) == {T3, None}  # the unmatched code is sealed too
    towns = read(store, derived["towns.parquet"])
    assert towns.height == 2 * len(panel.YEARS)


def test_drivers(built):
    store, _, m = built
    d = read(store, files_by_name(m)["commitments.parquet"])

    def row(code, ident):
        return d.filter((pl.col("cd_ibge") == code) & (pl.col("id_empenho") == ident)).row(
            0, named=True
        )

    a = row(T1, f"{six(T1)}2016001")
    assert (a["ym"], a["term_election"], a["pre_election"], a["covid"]) == (
        201603,
        2012,
        True,
        False,
    )
    assert a["eligible"] is True and a["term_limited"] is False
    assert a["population"] == 1000
    assert a["revenue_pc"] == pytest.approx(2_000_000.0 / 1000)
    b = row(T2, f"{six(T2)}2016001")
    assert b["eligible"] is False and b["term_limited"] is True
    assert row(T1, f"{six(T1)}2017001")["fully_reversed"] is True
    feb = row(T1, f"{six(T1)}2020001")
    assert (feb["pre_election"], feb["covid"], feb["term_election"]) == (True, False, 2016)
    may = row(T1, f"{six(T1)}2020002")
    assert (may["pre_election"], may["covid"], may["verdict"]) == (True, True, "bundle")
    mid = row(T1, f"{six(T1)}2022001")
    assert mid["middleman"] is True
    assert mid["pix_prev_reais"] == pytest.approx(500.0)  # Pix of 2021 only, not tied money
    assert mid["pix_prev_pc"] == pytest.approx(500.0 / 1000)
    assert row(T1, f"{six(T1)}2016001")["pix_prev_reais"] == 0.0  # defined, zero
    late = row(T1, f"{six(T1)}2025001")
    assert late["term_election"] == 2024 and late["eligible"] is None


def test_towns_and_coverage(built):
    store, _, m = built
    towns = read(store, files_by_name(m)["towns.parquet"])
    t1_2020 = towns.filter((pl.col("cd_ibge") == T1) & (pl.col("year") == 2020)).row(0, named=True)
    assert t1_2020["pix_reais"] == pytest.approx(1000.0)
    assert (t1_2020["commitments"], t1_2020["one_show"]) == (2, 1)
    t2_2013 = towns.filter((pl.col("cd_ibge") == T2) & (pl.col("year") == 2013)).row(0, named=True)
    assert (t2_2013["commitments"], t2_2013["pix_reais"], t2_2013["eligible"]) == (0, 0.0, False)
    cov = read(store, files_by_name(m)["coverage.parquet"])
    c16 = cov.filter(pl.col("year") == 2016).row(0, named=True)
    assert (c16["rows_explore"], c16["rows_sealed"], c16["rows_unmatched"]) == (2, 2, 1)
    assert c16["reais_unmatched"] == pytest.approx(12345.0)
    assert c16["towns_explore_without_eligibility"] == 0
    notes = m["notes"]
    assert "explore: commitments=7, one_show=6, artists=2, artist_keys=1, towns=2" in notes
    assert "artist keys (one_show, both halves): before=2, after=1" in notes


def test_artist_key_column(built):
    store, _, m = built
    d = read(store, files_by_name(m)["commitments.parquet"])
    one = d.filter(pl.col("verdict") == "one_show")
    assert set(one["artist_key"]) == {"VENTO NORTE"}
    assert d.filter(pl.col("verdict") == "bundle")["artist_key"].to_list() == [None]


@pytest.mark.parametrize(
    ("artists", "expected"),
    [
        # tails and articles
        (["Vento Norte e Banda", "VENTO NORTE"], {"VENTO NORTE"}),
        (["O Rappa Azul", "RAPPA AZUL e seus músicos"], {"RAPPA AZUL"}),
        (["Zeca e Juca ao vivo", "ZECA E JUCA"], {"ZECA E JUCA"}),
        # word-prefix merging only from keys of at least two words
        (["ZECA E JUCA", "ZECA E JUCA CONVIDA TICO"], {"ZECA E JUCA"}),
        (["VENTO", "VENTO NORTE"], {"VENTO", "VENTO NORTE"}),
        # a prefix inside a word is no word prefix
        (["JOAO E MARIA", "JOAO E MARIANA"], {"JOAO E MARIA", "JOAO E MARIANA"}),
        # the shortest qualifying key wins
        (["PEDRA AZUL", "PEDRA AZUL DO SUL", "PEDRA AZUL DO SUL BANDA"], {"PEDRA AZUL"}),
    ],
)
def test_artist_keys(artists, expected):
    keys = panel.artist_keys(artists)
    assert set(keys) == set(artists)
    assert set(keys.values()) == expected


def test_artist_key_ignores_empty():
    assert panel.artist_keys(["", "E BANDA"]) == {"E BANDA": "E BANDA"}


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_artist_keys_random(seed):
    rng = random.Random(seed)
    bases = ["VENTO NORTE", "PEDRA AZUL", "ZECA E JUCA", "TICO LIMA", "RIO CLARO"]
    tails = ["", " E BANDA", " E SUA BANDA", " AO VIVO", " E CONVIDADOS"]
    artists = []
    for _ in range(200):
        b = rng.choice(bases)
        extra = rng.choice(["", " DO SUL", " CONVIDA X"])
        artists.append(rng.choice(["", "O "]) + b + extra + rng.choice(tails))
    keys = panel.artist_keys(artists)
    for a, k in keys.items():
        assert k in bases and k in a  # every variant goes back to its two-word base
    assert set(keys.values()) <= set(bases)


def test_second_run_unchanged(built, tmp_path):
    store, manifests, m = built
    store.create(m["gcs_prefix"] + MANIFEST_NAME, json.dumps(m).encode())
    again = run(store, manifests, tmp_path)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == m["gcs_prefix"]


def test_a_missing_year_stops(tmp_path):
    store = MemoryStore()
    manifests = stage(store, tmp_path, years=panel.YEARS[:-1])
    with pytest.raises(BuildError, match="no tcepr_shows acquire manifest for 1 years"):
        run(store, manifests, tmp_path)


def test_wrong_number_of_parana_towns_stops(tmp_path):
    store = MemoryStore()
    manifests = stage(store, tmp_path, munis=municipalities().head(300))
    with pytest.raises(BuildError, match="Paraná municipalities"):
        run(store, manifests, tmp_path)


def test_unreadable_cell_stops(tmp_path):
    rows = [commitment("410001", 1, 2016, "2016-13-45")]
    path = tmp_path / "c.csv.gz"
    tcepr.write_csv_gz(rows, tcepr.COMMITMENT_COLUMNS, path)
    with pytest.raises(BuildError, match="1 cells of dt_empenho cannot be read"):
        panel.read_gz_csv(path, panel.COMMITMENT_TYPES)


def test_wrong_columns_stop(tmp_path):
    path = tmp_path / "c.csv.gz"
    path.write_bytes(gzip.compress(b"a,b\n1,2\n", mtime=0))
    with pytest.raises(BuildError, match="columns differ"):
        panel.read_gz_csv(path, panel.COMMITMENT_TYPES)


def test_identifier_shaped_text_stops(built):
    store, _, m = built
    d = read(store, files_by_name(m)["commitments.parquet"])
    towns = read(store, files_by_name(m)["towns.parquet"])
    bad = d.with_columns(pl.lit("x " + "1" * 11).alias("fonte_origem"))
    with pytest.raises(BuildError, match="fonte_origem"):
        panel.check_tables(bad, towns)


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_window_flags_random_dates(seed):
    rng = random.Random(seed)
    days = [
        date(rng.randint(2013, 2025), rng.randint(1, 12), rng.randint(1, 28)) for _ in range(300)
    ]
    frame = pl.DataFrame({"dt_empenho": days}).with_columns(
        pl.col("dt_empenho").dt.year().cast(pl.Int64).alias("year")
    )
    out = frame.with_columns(
        panel.term_of(pl.col("year")).alias("term"),
        (
            pl.col("year").is_in(list(panel.ELECTIONS))
            & pl.col("dt_empenho").dt.month().is_between(*panel.PRE_ELECTION_MONTHS)
        ).alias("pre"),
    )
    for d, term, pre in zip(days, out["term"], out["pre"], strict=True):
        assert term == max(e for e in (2012, 2016, 2020, 2024) if e < d.year)
        assert pre == (d.year in (2016, 2020, 2024) and d.month <= 6)
