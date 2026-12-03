"""The religious-title rule of idea 0022. Every name here is made up."""

import pytest

from terrain import religioustitles as rt


@pytest.mark.parametrize(
    ("name", "occupation", "expected"),
    [
        ("PASTOR JOAO", None, (rt.TITLE, "PASTOR")),
        ("Pastora Ana", None, (rt.TITLE, "PASTORA")),
        ("JOÃO PASTOR", None, (rt.TITLE, "PASTOR")),  # anywhere
        ("Missionária Lúcia", None, (rt.TITLE, "MISSIONARIA")),
        ("BISPO ZÉ", None, (rt.TITLE, "BISPO")),
        ("Apóstolo Paulo", None, (rt.TITLE, "APOSTOLO")),
        ("PADRE BETO", None, (rt.TITLE, "PADRE")),
        ("Diácono Marcos", None, (rt.TITLE, "DIACONO")),
        ("IRMÃO CARLOS", None, (rt.TITLE, "IRMAO")),
        ("Irmã Dulce", None, (rt.TITLE, "IRMA")),
        ("PR. JOSÉ", None, (rt.TITLE, "PR")),
        ("PRA ROSA", None, (rt.TITLE, "PRA")),
        ("Ev. Tiago", None, (rt.TITLE, "EV")),
        ("OBREIRO TONHO", None, (rt.TITLE, "OBREIRO")),
        ("FREI CHICO", None, (rt.TITLE, "FREI")),
        ("PAULO DO IRMAO", None, (None, None)),  # first-word titles only lead
        ("ZE DA PRAIA", None, (None, None)),  # "PRA" only as a whole first word
        ("PASTORAL ZE", None, (None, None)),  # a whole word only
        ("CARLINHOS", "SACERDOTE OU MEMBRO DE ORDEM OU SEITA RELIGIOSA", (rt.OCCUPATION, None)),
        ("carlinhos", "Sacerdote ou Membro de Ordem ou Seita Religiosa", (rt.OCCUPATION, None)),
        ("TONINHO", "SACERDOTE OU MEMBRO DE ORDENS OU SEITAS RELIGIOSAS", (rt.OCCUPATION, None)),
        ("PASTOR ZE", "SACERDOTE OU MEMBRO DE ORDEM OU SEITA RELIGIOSA", (rt.TITLE, "PASTOR")),
        ("ZE DO POSTO", "COMERCIANTE", (None, None)),
        (None, None, (None, None)),
        ("", "", (None, None)),
    ],
)
def test_classify(name, occupation, expected):
    assert rt.classify(name, occupation) == expected


def test_is_religious_and_evangelical():
    assert rt.is_religious("Pastor Zé") and not rt.is_religious("Zé")
    assert rt.is_evangelical_title("PASTOR") and not rt.is_evangelical_title("PADRE")
    assert not rt.is_evangelical_title(None)


def test_the_lists_are_pinned():
    assert len(rt.ANYWHERE) == 16 and len(rt.FIRST_WORD) == 10
    assert not set(rt.ANYWHERE) & set(rt.FIRST_WORD)
    assert rt.EVANGELICAL <= set(rt.ANYWHERE) | set(rt.FIRST_WORD)
    assert {"PADRE", "DIACONO", "DIACONISA", "FREI", "IRMAO", "IRMA"}.isdisjoint(rt.EVANGELICAL)
