"""The service-claim ballot-name rule (idea 0021). Every name here is made up."""

import pytest

from terrain import servicenames as sn


@pytest.mark.parametrize(
    ("name", "category", "word"),
    [
        ("ZÉ DA AMBULÂNCIA", sn.HEALTH, "AMBULANCIA"),
        ("Zé da Ambulancia", sn.HEALTH, "AMBULANCIA"),
        ("TONHO DO POSTO", sn.HEALTH, "POSTO"),
        ("LIA DO POSTINHO", sn.HEALTH, "POSTINHO"),
        ("MARIA DA SAÚDE", sn.HEALTH, "SAUDE"),
        ("BETO DA FARMÁCIA", sn.HEALTH, "FARMACIA"),
        ("CIDA DA DROGARIA", sn.HEALTH, "DROGARIA"),
        ("NENÊ DOS REMÉDIOS", sn.HEALTH, "REMEDIOS"),
        ("PAULO DO HOSPITAL", sn.HEALTH, "HOSPITAL"),
        ("DUDA DA CLÍNICA", sn.HEALTH, "CLINICA"),
        ("TICO DO SAMU", sn.HEALTH, "SAMU"),
        ("RITA DA UBS", sn.HEALTH, "UBS"),
        ("NEGO DO PSF", sn.HEALTH, "PSF"),
        ("PEDRO DO TRANSPORTE", sn.OTHER, "TRANSPORTE"),
        ("JUCA DA VAN", sn.OTHER, "VAN"),
        ("BIA DO ÔNIBUS", sn.OTHER, "ONIBUS"),
        ("DINHO DA KOMBI", sn.OTHER, "KOMBI"),
        ("LELO DO ESCOLAR", sn.OTHER, "ESCOLAR"),
        ("TETÉ DA ÁGUA", sn.OTHER, "AGUA"),
        ("ZÉ DO CAMINHÃO-PIPA", sn.OTHER, "CAMINHAO PIPA"),
        ("ZÉ DO CARRO PIPA", sn.OTHER, "CARRO PIPA"),
        ("ZÉ DO PIPA", sn.OTHER, "PIPA"),
        ("NINA DAS CISTERNAS", None, None),  # plural is not on the list
        ("NINA DA CISTERNA", sn.OTHER, "CISTERNA"),
        ("ZÉ DE AMBULÂNCIA", sn.HEALTH, "AMBULANCIA"),
    ],
)
def test_claims_are_found(name, category, word):
    assert sn.classify(name) == (category, word)


@pytest.mark.parametrize(
    "name",
    [
        "MARIA SAUDE",  # no preposition
        "JOÃO DA SAUDADE",  # a word that starts like one on the list
        "ANA DA LUZ",  # surname, not on the list
        "CARLOS DO POSTE",
        "VANDA DA SILVA",
        "PROFESSORA ANA",
        "DR. PAULO",
        "",
        None,
    ],
)
def test_other_names_are_not_claims(name):
    assert sn.classify(name) == (None, None)


def test_health_wins_over_other():
    assert sn.classify("ZÉ DA VAN DA SAÚDE") == (sn.HEALTH, "SAUDE")


def test_longest_other_word_wins():
    assert sn.classify("TOM DO CAMINHAO PIPA") == (sn.OTHER, "CAMINHAO PIPA")


def test_fold():
    assert sn.fold("  Zé-da  Ambulância! ") == "ZE DA AMBULANCIA"


def test_the_word_lists_are_fixed():
    """The measure is declared before any name is read; a change must be deliberate."""
    assert sn.HEALTH_WORDS == (
        "AMBULANCIA",
        "POSTO",
        "POSTINHO",
        "SAUDE",
        "FARMACIA",
        "DROGARIA",
        "REMEDIO",
        "REMEDIOS",
        "HOSPITAL",
        "CLINICA",
        "SAMU",
        "UBS",
        "PSF",
    )
    assert sn.OTHER_WORDS == (
        "TRANSPORTE",
        "VAN",
        "ONIBUS",
        "KOMBI",
        "ESCOLAR",
        "AGUA",
        "CAMINHAO PIPA",
        "CARRO PIPA",
        "PIPA",
        "CISTERNA",
    )
    assert sn.AMBIGUOUS_WORDS == frozenset({"POSTO"})
    assert not set(sn.HEALTH_WORDS) & set(sn.OTHER_WORDS)
