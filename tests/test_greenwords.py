"""The green keyword rule of idea 0023 (terrain.greenwords) on made-up segments."""

from __future__ import annotations

import numpy as np
import pytest

from terrain import greenwords as gw


@pytest.mark.parametrize(
    ("segment", "found"),
    [
        ("Criar a Secretaria Municipal de Meio Ambiente.", ["environment"]),
        ("Programa de educação ambiental nas escolas.", ["environment"]),
        ("Licenciamento ambiental ágil e responsável.", ["environment"]),
        ("Proteger a biodiversidade, a fauna e a flora do município.", ["environment"]),
        ("Combater o desmatamento ilegal na zona rural.", ["forest_fire"]),
        ("Reflorestamento das matas ciliares do rio.", ["forest_fire"]),
        ("Recuperação de nascentes em parceria com produtores.", ["forest_fire"]),
        ("Prevenção e combate às queimadas no período seco.", ["forest_fire"]),
        ("Fiscalizar queimadas urbanas e terrenos baldios.", ["forest_fire"]),
        ("Brigada florestal municipal contra incêndios florestais.", ["forest_fire"]),
        ("Combate a incêndios em vegetação nas margens da rodovia.", ["forest_fire"]),
        ("Plano municipal de adaptação às mudanças climáticas.", ["climate"]),
        ("Reduzir as emissões de carbono da frota municipal.", ["climate"]),
        ("Gestão pública com sustentabilidade.", ["sustainability"]),
        ("Promover o desenvolvimento sustentável do turismo.", ["sustainability"]),
        ("Instalar energia solar nos prédios públicos.", ["energy"]),
        ("Usinas fotovoltaicas e energias renováveis.", ["energy"]),
        ("Arborização urbana e novas áreas verdes.", ["urban_green"]),
        ("Construir um parque linear ao longo do córrego.", ["urban_green"]),
        ("Parques lineares e parque ambiental no centro.", ["environment", "urban_green"]),
        ("Fiscalizar a queimada ilegal e as queimadas irregulares.", ["forest_fire"]),
        (
            "Criar a brigada ambiental e apoiar brigadistas florestais.",
            ["environment", "forest_fire"],
        ),
        ("Ampliar a coleta seletiva e apoiar a reciclagem.", ["recycling"]),
        (
            "Política ambiental contra o desmatamento e as mudanças climáticas.",
            ["environment", "forest_fire", "climate"],
        ),
    ],
)
def test_green_themes(segment, found):
    assert gw.themes(segment) == found
    assert gw.is_green(segment)


@pytest.mark.parametrize(
    "segment",
    [
        # the town of Queimadas (PB and BA), and fire brigades in buildings
        "Queimadas merece uma saúde de qualidade para todos.",
        "O povo de Queimadas vai votar pela mudança.",
        "Apoiar o Corpo de Bombeiros no combate a incêndios.",
        "Formar brigadistas e brigada de incêndio nas escolas.",
        # health surveillance and sanitation, not environmental policy
        "Fortalecer a vigilância em saúde ambiental contra a dengue.",
        "Ampliar o saneamento ambiental nos bairros.",
        # whole words only, and words that are not the environment
        "Climatização das salas de aula.",
        "Um bom clima de trabalho entre os servidores.",
        "Melhorar o ambiente escolar e o ambiente de negócios.",
        "Finanças municipais equilibradas e responsáveis.",
        "Pavimentação e drenagem das ruas do centro.",
        "Rio Verde terá mais emprego.",
    ],
)
def test_not_green(segment):
    assert gw.themes(segment) == []
    assert not gw.is_green(segment)


def test_fold():
    assert gw.fold("  Meio-Ambiente: ÁREAS  verdes!  ") == "meio ambiente areas verdes"


def test_green_share():
    assert (
        gw.green_share(["Mais áreas verdes.", "Mais escolas.", "Mais postos.", "Reciclagem."])
        == 0.5
    )
    assert gw.green_share([]) is None


def test_cutoff_is_the_linear_quantile_of_2020_shares():
    shares = [0.0, 0.1, 0.2, 0.3, None]
    assert gw.cutoff(shares) == pytest.approx(0.225)
    assert gw.cutoff(shares, 0.5) == pytest.approx(0.15)
    with pytest.raises(ValueError, match="no 2020 platform share"):
        gw.cutoff([None])


@pytest.mark.parametrize("seed", range(5))
def test_cutoff_matches_numpy_on_random_shares(seed):
    shares = np.random.default_rng(seed).uniform(0, 0.3, size=200).tolist()
    assert gw.cutoff(shares) == pytest.approx(float(np.quantile(shares, 0.75)))
    green = [gw.is_green_platform(s, gw.cutoff(shares)) for s in shares]
    assert 45 <= sum(green) <= 55  # about a quarter of 200


def test_green_platform_rule():
    assert gw.is_green_platform(0.2, 0.2)  # at the cutoff counts
    assert not gw.is_green_platform(0.19, 0.2)
    assert not gw.is_green_platform(None, 0.0)  # no text: never green
    assert not gw.is_green_platform(0.0, 0.0)  # a zero cutoff does not make everyone green
    assert gw.is_green_platform(0.01, 0.0)
