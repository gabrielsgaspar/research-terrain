"""A made-up world for the idea 0050 tests: human platforms, model-written text, towns.

Human text draws words from a fixed common vocabulary; model-written text draws from the
same vocabulary plus a set of style words humans almost never use. Nothing here is real.
"""

from __future__ import annotations

import io
import json

import numpy as np
import polars as pl

from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON

LETTERS = "abcdefghijklmnopqrstuvwxyz"


def word(prefix: str, i: int) -> str:
    return prefix + LETTERS[i // 26 % 26] + LETTERS[i % 26]


COMMON = [word("pal", i) for i in range(300)]
STYLE = [word("est", i) for i in range(25)]  # the model's style words
DRIFT = [word("nov", i) for i in range(10)]  # human words that appear only from 2020 on
TOWNS = [f"29{i:05d}" for i in range(1, 121)]  # exploration towns
OUTSIDE = "9900001"  # in neither list


def human_text(rng: np.random.Generator, n_tokens: int, drift: float = 0.0) -> str:
    words = list(rng.choice(COMMON, n_tokens))
    if drift:
        for i in range(n_tokens):
            if rng.random() < drift:
                words[i] = str(rng.choice(DRIFT))
    return " ".join(words) + "."


def model_text(rng: np.random.Generator, n_tokens: int, style: float = 0.15) -> str:
    words = [
        str(rng.choice(STYLE)) if rng.random() < style else str(rng.choice(COMMON))
        for _ in range(n_tokens)
    ]
    return " ".join(words) + "."


def docs_frame(
    rng: np.random.Generator,
    year: int,
    *,
    ai_share: float = 0.0,
    low_boost: float = 0.0,
    drift: float = 0.0,
    towns: list[str] | None = None,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Two candidacies per town: the platforms (`platform_docs` columns) and the candidate
    rows (`tse_candidates` columns the scripts read). A no-college candidate writes shorter
    text (by 0.5 log points, less `low_boost`). A share `ai_share` is model-written."""
    docs, cands = [], []
    for t, town in enumerate([*(towns or TOWNS), OUTSIDE]):
        for k in range(2):
            sq = f"{year}{t:04d}{k}"
            low = bool(rng.random() < 0.5)
            ai = bool(rng.random() < ai_share)
            length = 600 * np.exp(rng.normal(0, 0.3) - (0.5 - low_boost) * low)
            n = max(320, int(length))
            text = model_text(rng, n) if ai else human_text(rng, n, drift)
            docs.append(
                {
                    "year": year,
                    "cd_ibge": town,
                    "sg_uf": "BA",
                    "sg_ue": f"{t:05d}",
                    "sq_candidato": sq,
                    "cd_situacao_candidatura": "12",
                    "n_pdfs": 1,
                    "pages": 2,
                    "chars": len(text),
                    "status": "text",
                    "segments": 10,
                    "words": n,
                    "headings": 3 + 4 * ai,
                    "bullets": 5 + 10 * ai,
                    "text": text,
                    "_ai": ai,
                }
            )
            cands.append(
                {
                    "ano_eleicao": year,
                    "cd_tipo_eleicao": 2,
                    "cd_cargo": "11",
                    "sg_ue": f"{t:05d}",
                    "sq_candidato": sq,
                    "cd_grau_instrucao": "6" if low else "8",
                    "cd_genero": "2" if k == 0 else "4",
                    "dt_nascimento": __import__("datetime").date(1960 + 15 * k, 5, 1),
                    "sg_partido": "PAA" if (t + k) % 3 else "PBB",
                    "st_reeleicao": "S" if k == 0 else "N",
                    "nm_candidato": "NEVER READ",
                    "nr_cpf_candidato": "00000000000",
                }
            )
    return pl.DataFrame(docs), pl.DataFrame(cands)


def reference_lines(rng: np.random.Generator, n: int = 60) -> str:
    rows = [
        {
            "id": f"r{i:03d}",
            "model": ("alpha", "beta")[i % 2],
            "kind": "full",
            "prompt": f"escreva um plano de governo {COMMON[0]} {STYLE[0]}",
            "text": model_text(rng, 400),
        }
        for i in range(n)
    ]
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"


def parquet(frame: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def stage_lists(store) -> None:
    amazon, rest = TOWNS[:20], TOWNS[20:]
    store.create(EXPLORE_LIST, ("code_ibge\n" + "\n".join(amazon) + "\n").encode())
    store.create(EXPLORE_LIST_NON_AMAZON, ("code_ibge\n" + "\n".join(rest) + "\n").encode())


def votes_frame(
    rng: np.random.Generator, docs: pl.DataFrame, ai_bonus: float = 0.0
) -> pl.DataFrame:
    """`tse_results` candidate_votes rows for the candidacies of `docs`: two zones each, one
    round-2 row and one annulled row that must not count."""
    rows = []
    for d in docs.iter_rows(named=True):
        votes = int(1000 * (1 + ai_bonus * d["_ai"]) * rng.uniform(0.6, 1.4))
        for zone, v in (("1", votes // 2), ("2", votes - votes // 2)):
            rows.append(_vote(d, 1, zone, v, "Válido"))
        rows.append(_vote(d, 2, "1", 99999, "Válido"))
        rows.append(_vote(d, 1, "3", 99999, "Anulado"))
    return pl.DataFrame(rows)


def _vote(d: dict, turno: int, zone: str, votes: int, destination: str) -> dict:
    return {
        "cd_ibge": d["cd_ibge"],
        "sg_ue": d["sg_ue"],
        "sq_candidato": d["sq_candidato"],
        "cd_cargo": "11",
        "cd_tipo_eleicao": 2,
        "nr_turno": turno,
        "nr_zona": zone,
        "nm_tipo_destinacao_votos": destination,
        "qt_votos_nominais": votes,
        "qt_votos_nominais_validos": votes,
    }


def municipalities_frame() -> pl.DataFrame:
    rows = [(t, f"Vila {COMMON[i]}", f"{i:05d}") for i, t in enumerate(TOWNS)]
    rows.append((OUTSIDE, "Fora", f"{len(TOWNS):05d}"))
    return pl.DataFrame(rows, schema=["cd_ibge", "name_ibge", "cd_tse"], orient="row")
