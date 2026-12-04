"""The culture-war keyword rule (idea 0024, stage 1): what it finds and what it must not."""

from __future__ import annotations

import pytest

from terrain import culturewar as cw


@pytest.mark.parametrize(
    ("segment", "theme"),
    [
        ("Combater a ideologia de gênero nas escolas municipais.", "gender"),
        ("Não permitiremos a IDEOLOGIA DE GÊNERO no currículo.", "gender"),
        ("Somos contra o kit gay e a erotização precoce das crianças.", "gender"),
        ("Apoiar o programa Escola sem Partido na rede municipal.", "school"),
        ("Fim da doutrinação ideológica nas salas de aula.", "school"),
        ("Defesa da família tradicional e dos bons costumes.", "family_religion"),
        ("Governar com valores cristãos e princípios judaico-cristãos.", "family_religion"),
        ("Deus, pátria e família acima de tudo.", "family_religion"),
        ("Somos contra o aborto em todas as suas formas.", "abortion"),
        ("Defesa da vida desde a concepção.", "abortion"),
        ("Apoio ao porte de armas para o cidadão de bem.", "arms"),
        ("O armamento da população é um direito de legítima defesa.", "arms"),
        ("Uma gestão anticomunista e contra o comunismo.", "anticommunism"),
        ("Combater o marxismo cultural nas escolas.", "anticommunism"),
        ("Um prefeito conservador nos costumes e liberal na economia.", "conservative"),
    ],
)
def test_finds_each_theme(segment: str, theme: str) -> None:
    assert theme in cw.themes(segment)
    assert cw.is_culture_war(segment)


@pytest.mark.parametrize(
    "segment",
    [
        # "família" programmes
        "Ampliar a cobertura da Estratégia Saúde da Família em todos os bairros.",
        "Cadastrar as famílias no Bolsa Família e no CadÚnico.",
        "Apoiar a agricultura familiar e o fortalecimento de vínculos familiares.",
        # arms: disarmament, the municipal guard, the police
        "Campanhas de desarmamento e de cultura de paz nas escolas.",
        "Aquisição de armamento e coletes para a Guarda Municipal.",
        "Porte de arma para os guardas civis municipais.",
        "Parceria com a Polícia Militar para viaturas e armamento.",
        # communism: the party's name, community words
        "Coligação com o Partido Comunista do Brasil (PCdoB).",
        "Fortalecer as associações comunitárias e a comunicação com a comunidade.",
        # conservative: medicine, heritage, conservation
        "Tratamento conservador e cirurgias eletivas no hospital municipal.",
        "Contratar conservador-restaurador para o patrimônio histórico.",
        "Conservação das estradas vicinais e das áreas de preservação.",
        # abortion: the legal health service; prenatal care
        "Garantir o atendimento ao aborto legal na rede de saúde.",
        "Atenção à saúde da gestante e da criança desde a concepção.",
        "Humanizar o atendimento ao abortamento e reduzir a mortalidade materna.",
        # gender equality and schools without the culture-war phrases
        "Promover a igualdade de gênero e combater a violência contra a mulher.",
        "Escola em tempo integral com doutores e mestres na rede.",
        # plain platform text
        "Pavimentação e drenagem das ruas do centro.",
    ],
)
def test_leaves_out_false_matches(segment: str) -> None:
    assert cw.themes(segment) == []
    assert not cw.is_culture_war(segment)


def test_fold_removes_accents_case_and_punctuation() -> None:
    assert cw.fold("  Ideologia de GÊNERO!\n— Pró-vida; ") == "ideologia de genero pro vida"


def test_whole_words_only() -> None:
    assert cw.themes("abortou-se o projeto de doutrinal") == []
    assert cw.themes("conservadores e conservadoras") == ["conservative"]


def test_themes_are_ordered_and_distinct() -> None:
    seg = "Contra o aborto, a ideologia de gênero e o comunismo; um governo conservador."
    assert cw.themes(seg) == ["gender", "abortion", "anticommunism", "conservative"]


def test_arms_kept_when_the_segment_names_no_security_force() -> None:
    assert cw.themes("Posse de arma para o produtor rural se defender.") == ["arms"]
    assert cw.themes("Posse de arma e mais guardas municipais.") == []


def test_a_masked_identifier_or_empty_text_is_not_culture_war() -> None:
    assert cw.themes("[ID] [EMAIL]") == []
    assert cw.themes("") == []
