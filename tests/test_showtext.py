"""The single-show rule (idea 0015). Every text and name here is made up."""

import random
from datetime import date

import pytest

from terrain import showtext
from terrain.showtext import classify

SHOW_ITEM = {"element": "39", "item": "23", "subfunction": "392", "no_bid": True}


def verdict(text: str, year: int = 2024, **codes):
    kwargs = {**SHOW_ITEM, **codes}
    return classify(text, commitment_year=year, **kwargs)


def test_normalise_strips_accents_and_case():
    assert showtext.normalise("  Apresentação   Artística & Cia ") == "APRESENTACAO ARTISTICA E CIA"


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("Contratação de show artístico com a Dupla Zeca e Juca, a ser realizado", "ZECA E JUCA"),
        ("Show com a banda Vento Norte na praça central", "VENTO NORTE"),
        ("SHOW DA BANDA VENTO NORTE PARA A FESTA DO MUNICIPIO", "VENTO NORTE"),
        (
            "realização de 01 (uma) apresentação artística - SHOW - com o artista Tico Lima.",
            "TICO LIMA",
        ),
        ("show com o cantor Rob Silva e sua banda, para a festa", "ROB SILVA"),
        ("Show com a dupla Ana & Bia no dia 10/05/2024", "ANA E BIA"),
        ("CONTRATACAO DE SHOW COM GAITEIRO DO SUL PARA O DIA 20 DE JULHO", "GAITEIRO DO SUL"),
    ],
)
def test_artist_names(text, name):
    assert showtext.artist_names(text) == [name]


def test_role_word_not_part_of_key():
    a = showtext.artist_names("show com o cantor Tico Lima, na praça")
    b = showtext.artist_names("show com o artista Tico Lima, na praça")
    assert a == b == ["TICO LIMA"]


def test_no_artist_named():
    assert showtext.artist_names("Contratação de show para o aniversário do município") == []
    assert showtext.artist_names("Show de natal na praça") == []


@pytest.mark.parametrize(
    ("text", "year", "expected"),
    [
        ("show no dia 15/03/2024 na praça", 2024, date(2024, 3, 15)),
        ("show no dia 15/03/24 na praça", 2024, date(2024, 3, 15)),
        ("show no dia 5 de julho, festa do agricultor", 2024, date(2024, 7, 5)),
        ("réveillon dia 31 de dezembro de 2023", 2024, date(2023, 12, 31)),
        ("show no dia 31/02/2024", 2024, None),
        ("show no dia 15/03/2010", 2024, None),
        ("show para a festa", 2024, None),
        ("Memorando 12/2024 show em 01/01/2025", 2024, date(2025, 1, 1)),
    ],
)
def test_show_date(text, year, expected):
    assert showtext.show_date(text, year) == expected


def test_one_show():
    v = verdict("Contratação de show artístico com a banda Vento Norte, dia 10/05/2024.")
    assert v.verdict == showtext.ONE_SHOW
    assert v.artist == "VENTO NORTE"
    assert v.show_date == date(2024, 5, 10)
    assert not v.includes_travel


def test_not_show():
    v = verdict("Aquisição de pneus para a frota municipal")
    assert v.verdict == showtext.NOT_SHOW
    assert v.artist is None


def test_teaching_is_not_a_show():
    text = "Serviços de ensino de música, através de aulas, apresentações e formação de grupos"
    assert verdict(text).verdict == showtext.NOT_SHOW
    assert verdict("Oficina de música com show da banda Vento Norte").verdict == showtext.NOT_SHOW


@pytest.mark.parametrize(
    "text",
    [
        "Locação de palco e sonorização para show da banda Vento Norte",
        "Contratação de empresa para show com estrutura de tendas e banheiros",
        "show pirotécnico no réveillon",
    ],
)
def test_bundle(text):
    assert verdict(text).verdict == showtext.BUNDLE


@pytest.mark.parametrize(
    "text",
    [
        "Contratação de 2 (dois) shows com a banda Vento Norte",
        "duas apresentações artísticas da dupla Zeca e Juca",
        "shows com a banda Vento Norte nos dias 1 e 2 de maio",
    ],
)
def test_multi_show(text):
    assert verdict(text).verdict == showtext.MULTI_SHOW


def test_single_counted_show_is_one():
    v = verdict("realização de 01 (uma) apresentação artística - SHOW - com o artista Tico Lima.")
    assert v.verdict == showtext.ONE_SHOW


def test_multi_artist():
    v = verdict("Show com a banda Vento Norte e a dupla Zeca e Juca na festa")
    assert v.verdict == showtext.MULTI_ARTIST
    assert v.artist is None


def test_no_artist():
    assert verdict("Contratação de show para a festa do peão").verdict == showtext.NO_ARTIST


def test_show_item_or_no_bid_needed():
    text = "Show com a banda Vento Norte na festa"
    other = {"element": "30", "item": "15", "subfunction": "122", "no_bid": False}
    assert verdict(text, **other).verdict == showtext.NO_SHOW_ITEM
    assert verdict(text, **{**other, "no_bid": True}).verdict == showtext.ONE_SHOW
    assert verdict(text, **{**other, "subfunction": "392"}).verdict == showtext.ONE_SHOW
    assert verdict(text, **{**other, "element": "39", "item": "05"}).verdict == showtext.ONE_SHOW


def test_travel_flag_keeps_the_show():
    v = verdict(
        "contratação do cantor Tico Lima, por conta da contratada o transporte e hospedagem"
    )
    assert v.verdict == showtext.ONE_SHOW
    assert v.includes_travel


def test_tabular_text_flag():
    v = verdict("CÓDIGO   PRODUTO   MARCA   UM   QUANTIDADE   VALOR   Show com a banda Vento")
    assert v.tabular_text
    assert v.verdict == showtext.ONE_SHOW


def test_verdict_never_holds_the_text():
    text = "Show com a banda Vento Norte; credor 00000000000191 conta 1234"
    v = verdict(text)
    assert all(text not in str(value) for value in vars(v).values())
    assert "00000000000191" not in repr(v)


ARTISTS = ["Vento Norte", "Pedra Azul", "Rio Claro", "Zeca e Juca", "Tico Lima"]
ROLES = ["banda", "dupla", "cantor", "grupo"]
INFRA = ["palco", "sonorização", "tendas", "gerador"]


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_generated_texts(seed):
    rng = random.Random(seed)
    for _ in range(200):
        artist = rng.choice(ARTISTS)
        role = rng.choice(ROLES)
        day, month = rng.randint(1, 28), rng.randint(1, 12)
        kind = rng.choice(["one", "bundle", "multi", "two_artists"])
        if kind == "one":
            text = f"Contratação de show com a {role} {artist}, no dia {day:02d}/{month:02d}/2024."
            v = verdict(text)
            assert v.verdict == showtext.ONE_SHOW
            assert v.artist == showtext.normalise(artist)
            assert v.show_date == date(2024, month, day)
        elif kind == "bundle":
            text = f"Show com a {role} {artist} e locação de {rng.choice(INFRA)}"
            assert verdict(text).verdict == showtext.BUNDLE
        elif kind == "multi":
            n = rng.randint(2, 6)
            text = f"Contratação de {n} shows com a {role} {artist}"
            assert verdict(text).verdict == showtext.MULTI_SHOW
        else:
            other = rng.choice([a for a in ARTISTS if a != artist])
            text = f"Show com a banda {artist} e com a dupla {other}, na festa"
            assert verdict(text).verdict == showtext.MULTI_ARTIST
