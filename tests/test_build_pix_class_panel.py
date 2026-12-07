"""The Pix-by-class panel (idea 0028, build 2) on a small synthetic world.

Town A is in the exploration half, town B in the other half. Every code, amendment number,
author and value is made up here.
"""

import csv
import hashlib
import io
import json
import random
import zipfile

import polars as pl
import pytest

from terrain.builds import pix_class_panel as pcp
from terrain.builds.pix_class_panel import BuildError, build
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.storage import MemoryStore

A, B = "1100015", "3550308"
DERIVED = "data/derived/pix_class_panel/"
PIX = "Emenda Individual - Transferências Especiais"
TIED = "Emenda Individual - Transferências com Finalidade Definida"
CGU_HEADER = [
    "Código da Emenda",
    "Código do Autor da Emenda",
    "Nome do Autor da Emenda",
    "Número da emenda",
    "Tipo de Emenda",
    "Ano/Mês",
    "Código do Favorecido",
    "Favorecido",
    "Natureza Jurídica",
    "Tipo Favorecido",
    "UF Favorecido",
    "Município Favorecido",
    "Valor Recebido",
]


def amendment(year, i):
    return f"{year}1234{i:04d}"


def pay(code, ym, uf, muni, value, author="1234", kind=PIX):
    return [code, author, "x", "1", kind, ym, "0", "x", "x", "x", uf, muni, value]


def base_rows():
    rows = []
    for year in pcp.YEARS:
        rows.append(
            pay(amendment(year, 1), f"{year}/03", "RO", "ALTA FLORESTA D'OESTE", "1.000,00")
        )
        rows.append(pay(amendment(year, 1), f"{year}/04", "SP", "SÃO PAULO", "500,00", author="99"))
    rows.append(pay(amendment(2021, 2), "2021/05", "RO", "ALTA FLORESTA D'OESTE", "100,00"))
    rows.append(pay(amendment(2021, 3), "2021/06", "RO", "ALTA FLORESTA D'OESTE", "50,00"))
    rows.append(
        pay(amendment(2021, 9), "2021/06", "RO", "ALTA FLORESTA D'OESTE", "7,00", kind=TIED)
    )
    rows.append(pay(amendment(2019, 1), "2019/06", "RO", "ALTA FLORESTA D'OESTE", "70,00"))
    return rows


def base_plans():
    rows = []
    for year in pcp.YEARS:
        rows.append((amendment(year, 1), A, 100.0, ["10"]))
        rows.append((amendment(year, 1), A, 300.0, ["15", "17"]))
    rows.append((amendment(2021, 3), A, 50.0, []))
    return rows


def csv_bytes(header, data):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(data)
    return buf.getvalue().encode("latin-1")


def cgu_zip(rows):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        info = zipfile.ZipInfo("EmendasParlamentares_PorFavorecido.csv", (2026, 1, 1, 0, 0, 0))
        zf.writestr(info, csv_bytes(CGU_HEADER, rows))
    return buf.getvalue()


def parquet(frame):
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def municipalities():
    return pl.DataFrame(
        {
            "cd_ibge": [A, B],
            "cd_tse": ["00001", "00002"],
            "uf": ["RO", "SP"],
            "name_ibge": ["Alta Floresta D'Oeste", "São Paulo"],
        }
    )


def plans_frame(rows):
    return pl.DataFrame(
        rows,
        schema={
            "amendment": pl.Utf8,
            "cd_ibge": pl.Utf8,
            "value": pl.Float64,
            "functions": pl.List(pl.Utf8),
        },
        orient="row",
    )


def manifest(store, dataset, path, blob):
    store.create(path, blob)
    prefix = path.rsplit("/", 1)[0] + "/"
    entry = {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}
    return {"dataset": dataset, "gcs_prefix": prefix, "files": [entry]}


def world(rows=None, plans=None):
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{A}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, b"code_ibge\n5300108\n")
    mans = (
        manifest(
            store,
            "cgu_amendments",
            "data/raw/cgu/amendments/2026-11-16/EmendasParlamentares.zip",
            cgu_zip(base_rows() if rows is None else rows),
        ),
        manifest(
            store,
            "municipalities",
            "data/derived/municipalities/h/municipalities.parquet",
            parquet(municipalities()),
        ),
        manifest(
            store,
            "transferegov_pix_plans",
            "data/derived/transferegov_pix_plans/h/plans.parquet",
            parquet(plans_frame(base_plans() if plans is None else plans)),
        ),
    )
    return store, mans


def run(tmp_path, rows=None, plans=None):
    store, mans = world(rows, plans)
    man = build(store, *mans, derived_root=DERIVED, tmp_dir=tmp_path / "work")
    return store, mans, man


def read(store, man, name):
    path = next(f["path"] for f in man["files"] if f["path"].endswith("/" + name))
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def test_splits_payments_by_official_function(tmp_path):
    store, _, man = run(tmp_path)
    assert man["status"] == "created"
    t = read(store, man, "town_author_year.parquet")
    assert set(t["cd_ibge"]) == {A}  # the other half is never written
    row = t.filter((pl.col("year") == 2021) & (pl.col("author_code") == "1234")).row(0, named=True)
    # 1,000 over plans of 100 (function 10) and 300 (15 and 17): 250 to saude, 375 to obras
    # (half of 750), 375 to other (17); 100 with no plan; 50 to a plan with no function.
    assert row["pix"] == pytest.approx(1150.0)
    assert row["pix_saude"] == pytest.approx(250.0)
    assert row["pix_obras"] == pytest.approx(375.0)
    assert row["pix_other"] == pytest.approx(375.0)
    assert row["pix_no_plan"] == pytest.approx(100.0)
    assert row["pix_no_code"] == pytest.approx(50.0)
    assert row["pix_educ_social"] == 0.0
    assert row["n_payments"] == 3
    assert t["year"].min() == 2020 and t["year"].max() == 2024  # 2019 and tied money left out


def test_author_year_counts_both_halves_without_towns(tmp_path):
    store, _, man = run(tmp_path)
    a = read(store, man, "author_year.parquet")
    assert a.columns == ["author_code", "year", "pix_all_towns", "towns_all"]
    row = a.filter((pl.col("author_code") == "99") & (pl.col("year") == 2022)).row(0, named=True)
    assert row["pix_all_towns"] == pytest.approx(500.0)
    assert row["towns_all"] == 1


def test_no_sealed_folder_and_unchanged_rerun(tmp_path):
    store, mans, man = run(tmp_path)
    assert not store.list("sealed/")
    assert all(f["path"].startswith(man["gcs_prefix"]) for f in man["files"])
    assert man["gcs_prefix"].startswith(DERIVED)
    store.create(man["gcs_prefix"] + "_MANIFEST.json", json.dumps(man).encode())
    again = build(store, *mans, derived_root=DERIVED, tmp_dir=tmp_path / "again")
    assert again["status"] == "unchanged"


def test_notes_hold_counts_not_codes(tmp_path):
    _, _, man = run(tmp_path)
    assert "plan_matched_value_share" in man["notes"]
    assert amendment(2021, 1) not in man["notes"]
    assert A not in man["notes"]


def test_plans_split_by_count_when_values_are_zero():
    shares = pcp.plan_shares(
        plans_frame([("a", A, 0.0, ["10"]), ("a", A, 0.0, ["12"]), ("b", A, -5.0, ["20"])])
    )
    got = {(k, t): s for k, _, t, s in shares.iter_rows()}
    assert got[("a", "saude")] == pytest.approx(0.5)
    assert got[("a", "educ_social")] == pytest.approx(0.5)
    assert got[("b", "maquinas")] == pytest.approx(1.0)


def test_negative_plan_value_counts_as_zero():
    shares = pcp.plan_shares(plans_frame([("a", A, 300.0, ["10"]), ("a", A, -100.0, ["13"])]))
    got = {t: s for _, _, t, s in shares.iter_rows()}
    assert got["saude"] == pytest.approx(1.0)
    assert got["eventos"] == pytest.approx(0.0)


def test_every_mapped_function_has_its_class():
    shares = pcp.plan_shares(
        plans_frame([("a", A, 1.0, [f]) for f in ("04", "08", "10", "12", "13", "15", "20")])
    )
    targets = set(shares["target"])
    assert targets == {"admin", "educ_social", "saude", "eventos", "obras", "maquinas"}


def test_stops_on_a_plan_outside_the_exploration_half(tmp_path):
    with pytest.raises(BuildError, match="outside the exploration lists"):
        run(tmp_path, plans=[*base_plans(), (amendment(2021, 1), B, 1.0, ["10"])])


def test_stops_on_a_year_without_payments(tmp_path):
    rows = [r for r in base_rows() if not r[5].startswith("2023")]
    with pytest.raises(BuildError, match="no Pix payment to an exploration-half town in 2023"):
        run(tmp_path, rows=rows)


def test_stops_when_too_little_value_has_a_plan(tmp_path):
    rows = [
        *base_rows(),
        pay(amendment(2022, 7), "2022/08", "RO", "ALTA FLORESTA D'OESTE", "500,00"),
    ]
    with pytest.raises(BuildError, match="2022: only .* has a matched plan"):
        run(tmp_path, rows=rows)


def test_check_outputs_refuses_a_split_that_does_not_add_up():
    table = pl.DataFrame({c: [1.0] for c in pcp.COLUMNS}).with_columns(
        pl.lit(A).alias("cd_ibge"), pl.lit("1").alias("author_code"), pl.lit(2021).alias("year")
    )
    with pytest.raises(BuildError, match="does not add up"):
        pcp.check_outputs(table)


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_random_worlds_add_up(tmp_path, seed):
    rng = random.Random(seed)
    functions = ["04", "08", "10", "12", "13", "15", "17", "20", "26", "27"]
    rows, plans = [], []
    for year in pcp.YEARS:
        for i in range(1, 6):
            code = amendment(year, i)
            value = rng.randint(1, 10_000)
            rows.append(pay(code, f"{year}/0{i}", "RO", "ALTA FLORESTA D'OESTE", f"{value},00",
                            author=str(rng.randint(1, 3))))  # fmt: skip
            for _ in range(rng.randint(1, 3)):
                fs = rng.sample(functions, rng.randint(0, 3))
                plans.append((code, A, float(rng.randint(0, 500)), fs))
    store, _, man = run(tmp_path, rows=rows, plans=plans)
    t = read(store, man, "town_author_year.parquet")
    parts = t.select(pl.sum_horizontal([pl.col(c) for c in pcp.COLUMNS[1:]])).to_series()
    assert (parts - t["pix"]).abs().max() < 1e-6
    total = sum(float(r[12].replace(",", ".")) for r in rows)
    assert t["pix"].sum() == pytest.approx(total)
    assert t["pix_no_plan"].sum() == pytest.approx(0.0)
