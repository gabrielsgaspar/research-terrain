"""Tests for the platform text rules (terrain.platformtext). Every text is made up."""

from __future__ import annotations

import random
import re
from collections import Counter

import pytest

from terrain import platformtext as pt

PLATFORM = "\n".join(
    [
        "PLANO DE GOVERNO",
        "EIXO 1 - INFRAESTRUTURA",
        "• Construir galerias de drenagem nos bairros que alagam todo ano e",
        "limpar os canais antes do período de chuvas.",
        "• Criar um sistema de alerta por SMS para áreas de risco de desliza-",
        "mento de encostas.",
        "1. Fortalecer a Defesa Civil municipal. Contratar técnicos e comprar equipamentos.",
        "2) Reconstruir as pontes destruídas pela enchente de 2023;",
        "a) Ampliar o abastecimento de água.",
        "",
        "Saúde",
        "Contato: CPF 123.456.789-09, e-mail candidato@exemplo.com.br, título 1234 5678 9012.",
    ]
)


def test_units_join_wrapped_lines_and_drop_markers_and_headings():
    counts = Counter()
    got = pt.units(PLATFORM, counts)
    assert got[0] == (
        "Construir galerias de drenagem nos bairros que alagam todo ano e limpar os canais "
        "antes do período de chuvas."
    )
    assert (
        got[1]
        == "Criar um sistema de alerta por SMS para áreas de risco de deslizamento de encostas."
    )
    assert got[2].startswith("Fortalecer a Defesa Civil")
    assert got[3] == "Reconstruir as pontes destruídas pela enchente de 2023;"
    assert got[4] == "Ampliar o abastecimento de água."
    assert counts["headings"] == 3  # PLANO DE GOVERNO, EIXO 1 - INFRAESTRUTURA, Saúde


def test_segments_mask_split_and_drop_short():
    counts = Counter()
    segs = pt.segments(PLATFORM, counts)
    assert "Fortalecer a Defesa Civil municipal. Contratar técnicos e comprar equipamentos." in segs
    assert not any(s.startswith("Saúde") for s in segs) and counts["headings"] == 3
    contact = [s for s in segs if s.startswith("Contato")][0]
    assert "123" not in contact and "exemplo" not in contact and "9012" not in contact
    assert contact.count(pt.ID_TOKEN) == 2 and pt.EMAIL_TOKEN in contact
    assert not any(pt.ID_SHAPE.search(s) for s in segs)


@pytest.mark.parametrize(
    "gap",
    [" - \n", "  -  ", "\t\t-", "\u00a0 - ", "-\r\n", " -\n "],
)
def test_ids_split_by_spaces_or_line_breaks_are_masked(gap):
    text = f"Contato do candidato a prefeito CPF 123.456.789{gap}01 para falar com ele."
    segs = pt.segments(text)
    assert segs and not any(pt.ID_SHAPE.search(s) for s in segs)
    assert not any("789" in s for s in segs)


def test_short_sentence_joins_the_next_one_only():
    segs = pt.segments(
        "Meta para a saúde. Construir três postos de saúde na zona rural. "
        "Outra frase com muitas palavras para ficar sozinha aqui."
    )
    assert segs == [
        "Meta para a saúde. Construir três postos de saúde na zona rural.",
        "Outra frase com muitas palavras para ficar sozinha aqui.",
    ]


def test_long_segments_are_cut_at_a_space():
    text = " ".join(["drenagem"] * 200) + "."
    counts = Counter()
    segs = pt.segments(text, counts)
    assert counts["cut_long"] == 1 and len(segs) > 1
    assert all(len(s) <= pt.MAX_CHARS for s in segs)
    assert all(not s.startswith(" ") and not s.endswith(" ") for s in segs)


def test_text_in_capitals_keeps_its_lines():
    text = (
        "CONSTRUIR GALERIAS DE DRENAGEM NOS BAIRROS\nQUE ALAGAM TODO ANO.\nAMPLIAR A DEFESA CIVIL."
    )
    counts = Counter()
    segs = pt.segments(text, counts)
    assert segs == [
        "CONSTRUIR GALERIAS DE DRENAGEM NOS BAIRROS QUE ALAGAM TODO ANO. AMPLIAR A DEFESA CIVIL."
    ] or segs == [
        "CONSTRUIR GALERIAS DE DRENAGEM NOS BAIRROS QUE ALAGAM TODO ANO.",
        "AMPLIAR A DEFESA CIVIL.",
    ]
    assert counts["texts_in_capitals"] == 1 and counts["headings"] == 0


def test_page_break_ends_a_unit():
    segs = pt.segments(
        "Construir galerias de drenagem no centro\fAmpliar a coleta de lixo nos bairros"
    )
    assert segs == [
        "Construir galerias de drenagem no centro",
        "Ampliar a coleta de lixo nos bairros",
    ]


def test_key_matches_the_pix_rule():
    assert pt.text_key("  Construir   galerias ") == pt.text_key("CONSTRUIR GALERIAS")
    assert re.fullmatch(r"[0-9a-f]{64}", pt.text_key("x"))


def test_has_text():
    assert pt.has_text(150 * 3, 3) and not pt.has_text(150 * 3 - 1, 3) and not pt.has_text(0, 0)


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_random_texts_give_bounded_masked_segments(seed):
    rng = random.Random(seed)
    words = [
        "drenagem",
        "Defesa",
        "Civil",
        "água",
        "escola",
        "123.456.789-00",
        "123.456.789 -",
        "  - 00",
        "98765432100",
        "•",
        "1.",
        "—",
    ]
    lines = []
    for _ in range(200):
        line = " ".join(rng.choice(words) for _ in range(rng.randint(0, 15)))
        lines.append(line + rng.choice(["", ".", ";", ":"]))
    text = "\n".join(lines)
    segs = pt.segments(text)
    for s in segs:
        assert 0 < len(s) <= pt.MAX_CHARS
        assert not pt.ID_SHAPE.search(s)
        assert len(s.split()) >= pt.MIN_WORDS
    assert pt.segments(text) == segs  # deterministic
