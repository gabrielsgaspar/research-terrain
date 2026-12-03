"""The rural-asset rules of idea 0017 on made-up asset texts (no real declaration is used)."""

import pytest

from terrain import ruralassets as ra

CASA, TERRENO, TERRA_NUA, OUTROS_IMOVEIS = 12, 13, 14, 19
VEICULO, QUOTAS, POUPANCA, OUTROS_MOVEIS, OUTROS = 21, 32, 41, 29, 99


@pytest.mark.parametrize(
    "text",
    [
        "Fazenda Boa Vista com 120 hectares",
        "UMA PROPRIEDADE RURAL NO MUNICIPIO",
        "Sítio São José",
        "imóvel rural denominado Gleba 3",
        "lote rural nº 12",
        "Chácara rural às margens da rodovia",
        "área de 35,5 ha no lugar Barreiro",
        "terreno com 10HA",
        "2 alqueires de terra",
        "terra nua",
        "50 cabeças de gado nelore",
        "Rebanho bovino",
        "30 VACAS LEITEIRAS",
        "semoventes",
        "20 novilhas e 15 bezerros",
        "um boi",
    ],
)
def test_rural_words_match(text):
    assert ra.keyword_match(text)
    assert ra.is_rural_item(2016, TERRENO, text)
    assert ra.is_rural_item(2008, OUTROS, text)


@pytest.mark.parametrize(
    "text",
    [
        "Casa residencial na Rua das Flores, 100",
        "Apartamento no centro",
        "Chácara de recreio no bairro Jardim",  # chácara alone is not rural
        "Casa no bairro Sítio Cercado, Curitiba",
        "Terreno em Fazenda Rio Grande/PR",
        "Cédula de crédito rural junto ao banco",
        "Contribuição ao sindicato rural",
        "Saldo de financiamento rural",
        "Casa na Rua Fazenda Velha, 20",
        "Terreno urbano de 300 m2",
        "Haras Boituva",  # 'boi' only as part of a word
        "Lote 5 quadra 8, chapada",  # 'ha' only as part of a word
        "",
        None,
    ],
)
def test_false_matches_do_not_count(text):
    assert not ra.keyword_match(text)
    assert not ra.is_rural_item(2016, CASA, text)


def test_financial_and_vehicle_types_never_count_whatever_the_text():
    text = "Quotas da Agropecuária Fazenda Boa Vista Ltda, com gado"
    assert ra.keyword_match(text)
    for code in (VEICULO, QUOTAS, POUPANCA):
        assert not ra.is_rural_item(2020, code, text)
    assert ra.is_rural_item(2020, OUTROS_MOVEIS, "50 cabeças de gado")
    assert ra.is_rural_item(2020, OUTROS_IMOVEIS, "imóvel rural")


def test_terra_nua_type_counts_from_2012_only():
    assert ra.is_rural_item(2012, TERRA_NUA, "lote 4")
    assert ra.is_rural_item(2024, TERRA_NUA, None)
    assert not ra.is_rural_item(2008, TERRA_NUA, "lote 4")  # 2008 codes every item 99


def test_the_alternative_rule_words_and_any_type():
    assert ra.is_cms_item("Quotas da Agropecuária Boa Vista Ltda")
    assert ra.is_cms_item("SITIO")
    assert ra.is_cms_item("gado")
    assert not ra.is_cms_item("imóvel rural")  # not one of their four words
    assert ra.CMS_OCCUPATIONS == {"234", "601", "602", "606"}
    assert ra.CMS_VALUE == 500_000.0


@pytest.mark.parametrize(
    ("text", "value"),
    [("1234,56", 1234.56), ("0,00", 0.0), ("150000", 150000.0), (" 12,5 ", 12.5)],
)
def test_values_read(text, value):
    assert ra.parse_value(text) == pytest.approx(value)


@pytest.mark.parametrize("text", ["-10,00", "1.234,56", "abc", "", None, "12,3,4"])
def test_values_unread_are_none(text):
    assert ra.parse_value(text) is None


def test_normalise():
    assert ra.normalise("Sítio  São-José, 10,5ha") == "SITIO SAO JOSE 10 5 HA"
    assert ra.normalise(None) == ""
