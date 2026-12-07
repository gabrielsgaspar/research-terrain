"""Town tags in Câmara speech metadata (idea 0035) on synthetic inputs.

Every town code, deputy and text is made up, except the official forms of the tags.
"""

from __future__ import annotations

import hashlib
import io
import random
from datetime import date

import polars as pl
import pytest

from terrain import camara_speeches as cs
from terrain.builds import camara_speech_towns as cst
from terrain.builds.camara_speech_towns import BuildError, town_mentions
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/camara_speech_towns/"
SEEDS = [0, 1, 2, 3, 4]

# --- The parser: the three official forms


def test_old_keyword_form():
    assert town_mentions("ENERGIA, TARIFAS, MUNICÍPIO, UNAÍ, MG.", "") == {("UNAI", "MG")}


def test_old_keyword_form_with_the_state_name_and_line_breaks():
    kw = "SECA\r\nMUNICÍPIO, NOVA ESPERANÇA, MINAS GERAIS; FPM"
    assert town_mentions(kw, "") == {("NOVA ESPERANCA", "MG")}


def test_no_state_heading_is_not_counted():
    assert town_mentions("MUNICÍPIO, FPM, RECEITA TRIBUTÁRIA.", "") == set()
    assert town_mentions("REPASSE, MUNICÍPIO", "") == set()
    assert town_mentions("MUNICÍPIO, UNAÍ.", "") == set()
    assert town_mentions("", "Repasse do FPM ao Município de Unaí.") == set()
    assert town_mentions("", "Crise financeira do Município.") == set()


def test_recent_keyword_form():
    kw = "Deputado federal,Barretos (SP),Rodeio\r\nMarília (SP),São Paulo (Estado)"
    assert town_mentions(kw, "") == {("BARRETOS", "SP"), ("MARILIA", "SP")}


def test_recent_keyword_form_ignores_acronyms_and_unknown_codes():
    kw = "Comissão Parlamentar (CPMI),Gabinete (GSI-PR),Órgão (XX),Alegrete (RS)"
    assert town_mentions(kw, "") == {("ALEGRETE", "RS")}


def test_summary_with_state_name():
    s = "Apelo no Município de São Miguel do Iguaçu, Estado do Paraná. Outro assunto."
    assert town_mentions("", s) == {("SAO MIGUEL DO IGUACU", "PR")}
    s = "Enchente no Município de Marília, no Estado de São Paulo, em 2023."
    assert town_mentions("", s) == {("MARILIA", "SP")}


def test_summary_longest_state_name_wins():
    s = "Obras no Município de Dourados, Estado de Mato Grosso do Sul."
    assert town_mentions("", s) == {("DOURADOS", "MS")}
    s = "Obras no Município de Sinop, Estado de Mato Grosso."
    assert town_mentions("", s) == {("SINOP", "MT")}


@pytest.mark.parametrize(
    ("adjective", "uf"),
    [
        ("gaúcho", "RS"),
        ("paulista", "SP"),
        ("mineiro", "MG"),
        ("sul-mato-grossense", "MS"),
        ("mato-grossense", "MT"),
        ("fluminense", "RJ"),
        ("catarinense", "SC"),
    ],
)
def test_summary_with_state_adjective(adjective, uf):
    s = f"Chuvas no Município {adjective} de Passo Fundo e região."
    assert town_mentions("", s) == {("PASSO FUNDO", uf)}


def test_summary_unknown_adjective_is_not_counted():
    assert town_mentions("", "no Município vizinho de Passo Fundo.") == set()


def test_summary_with_state_code():
    assert town_mentions("", "Obras no Município de Unaí-MG.") == {("UNAI", "MG")}
    assert town_mentions("", "Obras no Município de Unaí (MG).") == {("UNAI", "MG")}
    assert town_mentions("", "Obras no Município de Unaí, MG.") == {("UNAI", "MG")}
    assert town_mentions("", "Obras no Município de Unaí/MG.") == {("UNAI", "MG")}
    assert town_mentions("", "no Município gaúcho de Passo Fundo-RS.") == {("PASSO FUNDO", "RS")}


def test_accents_hyphens_and_apostrophes():
    s = (
        "Obras no Município de Embu-Guaçu, Estado de São Paulo; e no Município de "
        "Santa Bárbara d'Oeste (SP); e no Município de Pau-d'Arco, Estado do Pará."
    )
    assert town_mentions("", s) == {
        ("EMBU GUACU", "SP"),
        ("SANTA BARBARA D OESTE", "SP"),
        ("PAU D ARCO", "PA"),
    }
    assert town_mentions("MUNICÍPIO, SANT'ANA DO LIVRAMENTO, RS", "") == {
        ("SANT ANA DO LIVRAMENTO", "RS")
    }


def test_e_does_not_join_two_towns():
    s = "Chuvas no Município de Cruzeiro do Sul e Tarauacá, Estado do Acre."
    assert town_mentions("", s) == set()


def test_lowercase_municipio_and_no_accent():
    assert town_mentions("", "no municipio de Unaí, Estado de Minas Gerais") == {("UNAI", "MG")}


def test_keywords_and_summary_together_count_once():
    kw = "MUNICÍPIO, UNAÍ, MG."
    s = "Homenagem ao Município de Unaí, Estado de Minas Gerais."
    assert town_mentions(kw, s) == {("UNAI", "MG")}


def test_town_named_like_a_state_is_kept():
    assert town_mentions("MUNICÍPIO, SÃO PAULO, SP", "") == {("SAO PAULO", "SP")}
    assert town_mentions("", "no Município de Mato Grosso, Estado da Paraíba") == {
        ("MATO GROSSO", "PB")
    }


# --- The build

A1, A2 = "3100001", "3100002"  # MG, exploration
C1 = "3100003"  # MG, confirmation half (in no list)
P1 = "4300001"  # RS, exploration
TWIN = "3500001"  # SP town with the same name as A1: matched only within its state
MUNIS = pl.DataFrame(
    {
        "cd_ibge": [A1, A2, C1, P1, TWIN],
        "uf": ["MG", "MG", "MG", "RS", "SP"],
        "name_ibge": ["Unaí", "Pará de Minas", "Cidade Selada", "Passo Fundo", "Unaí"],
    }
)


def parquet(frame: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def row(deputy: int, day: str, keywords: str = "", summary: str = "", leg: int = 55, n: int = 0):
    return {
        "deputy_id": deputy,
        "legislature": leg,
        "dt_start": f"{day}T10:{n:02d}",
        "date": date.fromisoformat(day),
        "year": int(day[:4]),
        "event_id": str(n),
        "phase": "Pequeno Expediente",
        "speech_type": "BREVES COMUNICAÇÕES",
        "keywords": keywords,
        "summary": summary,
    }


def default_rows() -> dict[int, list[dict]]:
    return {
        54: [
            row(1, "2012-05-01", "MUNICÍPIO, UNAÍ, MG.", leg=54, n=1),
            row(1, "2012-06-01", "MUNICÍPIO, FPM, RECEITA", leg=54, n=2),  # heading only
            row(2, "2013-01-01", "MUNICÍPIO, CIDADE SELADA, MG", leg=54, n=3),  # confirmation
        ],
        55: [
            row(1, "2016-03-01", "", "no Município de Unaí, Estado de Minas Gerais.", n=4),
            row(1, "2016-04-01", "MUNICÍPIO, UNAÍ, MG", "Município de Unaí (MG).", n=5),
            row(1, "2016-04-02", "", "no Município gaúcho de Passo Fundo.", n=6),
            row(2, "2016-05-01", "", "no Município de Lugar Nenhum, Estado do Acre.", n=7),
        ],
        56: [row(3, "2020-02-01", "Pará de Minas (MG),Saúde", leg=56, n=8)],
        57: [row(3, "2024-02-01", "Unaí (SP)", leg=57, n=9)],  # the SP twin, not A1
    }


def stage(store: MemoryStore, rows: dict[int, list[dict]] | None = None, seed: int = 0):
    store.create(EXPLORE_LIST, b"code_ibge\n1100001\n")  # an Amazon town no speech names
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{A1}\n{A2}\n{P1}\n".encode())
    rng = random.Random(seed)
    manifests = []
    for leg, items in (default_rows() if rows is None else rows).items():
        items = list(items)
        rng.shuffle(items)
        blob = parquet(pl.DataFrame(items, schema=cs.SPEECH_SCHEMA))
        prefix = f"data/raw/camara/speeches/leg{leg}/2026-12-08/"
        store.create(prefix + "speeches.parquet", blob)
        files = [
            {
                "path": prefix + "speeches.parquet",
                "sha256": hashlib.sha256(blob).hexdigest(),
                "bytes": len(blob),
            }
        ]
        manifests.append(
            {"dataset": f"camara_speeches_{leg}", "gcs_prefix": prefix, "files": files}
        )
    mblob = parquet(MUNIS)
    mprefix = "data/derived/municipalities/abc/"
    store.create(mprefix + "municipalities.parquet", mblob)
    muni = {
        "dataset": "municipalities",
        "gcs_prefix": mprefix,
        "files": [
            {
                "path": mprefix + "municipalities.parquet",
                "sha256": hashlib.sha256(mblob).hexdigest(),
                "bytes": len(mblob),
            }
        ],
    }
    return manifests, muni


def run(store, manifests, muni, tmp_path):
    return cst.build(
        store, manifests, muni, derived_root=DERIVED, tmp_dir=tmp_path, created_at="2026-12-08"
    )


def output(store: MemoryStore, m: dict, name: str) -> pl.DataFrame:
    path = next(f["path"] for f in m["files"] if f["path"].endswith(name))
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


@pytest.mark.parametrize("seed", SEEDS)
def test_build_counts_towns_per_deputy_and_year(tmp_path, seed):
    store = MemoryStore()
    manifests, muni = stage(store, seed=seed)
    m = run(store, manifests, muni, tmp_path)
    assert validate_manifest(m, stage="build", dataset="camara_speech_towns") == []
    towns = output(store, m, "towns.parquet")
    assert towns.columns == list(cst.TOWNS_SCHEMA)
    assert towns.rows() == [
        (1, A1, 2012, 1),
        (1, A1, 2016, 2),  # two speeches; the one naming Unaí twice counts once
        (1, P1, 2016, 1),
        (3, A2, 2020, 1),
    ]
    dy = output(store, m, "deputy_years.parquet")
    assert dy.rows() == [(1, 2012, 2), (1, 2016, 3), (2, 2013, 1), (2, 2016, 1), (3, 2020, 1),
                         (3, 2024, 1)]  # fmt: skip


def test_confirmation_half_towns_are_never_written(tmp_path):
    store = MemoryStore()
    manifests, muni = stage(store)
    m = run(store, manifests, muni, tmp_path)
    assert C1 not in output(store, m, "towns.parquet")["cd_ibge"].to_list()
    assert TWIN not in output(store, m, "towns.parquet")["cd_ibge"].to_list()
    assert not [p for p in store.list("") if p.startswith("sealed/")]


def test_notes_give_g2_shares_per_year(tmp_path):
    store = MemoryStore()
    manifests, muni = stage(store)
    notes = run(store, manifests, muni, tmp_path)["notes"]
    assert "2012: speeches=2, with_town_state=1 (0.5000), matched=1 (1.0000 of" in notes
    assert "2016: speeches=4, with_town_state=4 (1.0000), matched=3 (0.7500 of" in notes
    assert "all years: speeches=9, with_town_state=8" in notes
    assert "top unmatched: AC LUGAR NENHUM=1" in notes


def test_same_inputs_same_path_and_unchanged(tmp_path):
    store = MemoryStore()
    manifests, muni = stage(store)
    first = run(store, manifests, muni, tmp_path)
    store.create(first["gcs_prefix"] + MANIFEST_NAME, b'{"status": "created"}')
    again = run(store, manifests, muni, tmp_path)
    assert again["status"] == "unchanged"


def test_wrong_set_of_acquires_stops(tmp_path):
    store = MemoryStore()
    manifests, muni = stage(store)
    with pytest.raises(BuildError, match="expected the acquires"):
        run(store, manifests[:3], muni, tmp_path)


def test_years_outside_the_design_stop_above_one_percent(tmp_path):
    rows = default_rows()
    rows[57] = [*rows[57], row(3, "2025-02-01", leg=57, n=10)]
    store = MemoryStore()
    manifests, muni = stage(store, rows)
    with pytest.raises(BuildError, match="year outside 2011-2024"):
        run(store, manifests, muni, tmp_path)


def test_two_towns_with_one_key_stop():
    twins = pl.concat([MUNIS, pl.DataFrame({"cd_ibge": ["3100009"], "uf": ["MG"],
                                            "name_ibge": ["UNAÍ"]})])  # fmt: skip
    with pytest.raises(BuildError, match="share a state and a normalised name"):
        cst.town_key(twins)


def test_code_modules_include_the_normaliser():
    assert {p.name for p in cst.CODE_MODULES} >= {"camara_speech_towns.py", "municipalities.py"}
