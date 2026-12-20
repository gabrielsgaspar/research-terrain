"""Make the matched reference for idea 0050. Run once, locally, by Gabriel. It costs money.

    export TERRAIN_BUCKET=...            # as for every local script
    export OPENROUTER_API_KEY=...        # never printed, never written
    uv run python scripts/aitext_matched_reference.py

What it does. It draws 300 mayoral platforms of 2020 from the exploration half (seed
20261220, platforms with text and at least 400 words), keeps the first 1,200 words of each,
and has each model write two versions:

- **polish**: the model rewrites the text ("improve the writing, keep every proposal");
- **expand**: the model first lists the proposals as short topics, then, in a new request
  that does not see the original, writes a platform from those topics.

So each model text has a human twin with the same content. The only difference is who
chose the words.

What leaves your machine. The 300 platform texts (public documents of the electoral court,
with the candidates' names in them) go to the model provider. Nothing else does.

What is written. `data/reference/ai_matched_reference.json`: word counts only. For a list
of marker words (words a model uses at least twice as often as the human twins, in at least
2% of its chunks and in at least 10 documents), the number of 100-word chunks with each
word, and for the held-out half of the towns, which marker words each chunk holds. No
text, no town, no candidacy number. The model texts stay in the git-ignored
`build/aitext_matched/` so a second run does not pay twice; delete that folder when the
reference is on main.

Models. Three models of 2024 from three providers, through one OpenAI-compatible address.
The defaults are names on OpenRouter. The script asks each model for one word first and
stops, before any platform is sent, if a model does not answer. Change them with
`--model name=id` (repeat) and `--base-url`, `--key-env`.

Cost. About 2,700 requests, near 4 million words in and out in total. With small models
this was a few US dollars at 2024 prices; check the provider's price list first.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import urllib.request
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import polars as pl

from terrain import aitext
from terrain.builds.polling_place_tenure import _fetch, _file
from terrain.catalog import REPO
from terrain.explore import exploration_municipalities, restrict
from terrain.storage import GCSStore

MANIFEST = REPO / "data" / "manifests" / "build" / "platform_docs.json"
OUT = REPO / "data" / "reference" / "ai_matched_reference.json"
CACHE = REPO / "build" / "aitext_matched"
SEED = 20261220
N_DOCS = 300
MIN_WORDS = 400
MAX_WORDS = 1200
MIN_DOCS_PER_WORD = 10
MAX_MARKERS = 300
KINDS = ("polish", "expand")
DEFAULT_MODELS = {
    "openai": "openai/gpt-4o-mini",
    "google": "google/gemini-flash-1.5",
    "meta": "meta-llama/llama-3.1-70b-instruct",
}
PROMPT_POLISH = (
    "Reescreva o texto abaixo, trecho de um plano de governo de candidato a prefeito, "
    "melhorando a redação. Mantenha todas as propostas e o tamanho aproximado. Responda "
    "apenas com o texto reescrito.\n\n"
)
PROMPT_TOPICS = (
    "Liste, em tópicos curtos, todas as propostas do texto abaixo, trecho de um plano de "
    "governo de candidato a prefeito. Responda apenas com os tópicos.\n\n"
)
PROMPT_EXPAND = (
    "Escreva um plano de governo de candidato a prefeito, com cerca de {words} palavras, a "
    "partir dos tópicos abaixo. Responda apenas com o texto do plano.\n\n"
)
BANNED = frozenset(aitext.tokens(PROMPT_POLISH + PROMPT_TOPICS + PROMPT_EXPAND))

Ask = Callable[[str, str], str]  # (model id, prompt) -> answer


def fold_a(town: str) -> bool:
    """The same half of the towns as `explore/0050_aitext_gate.py`."""
    return int(hashlib.sha256(town.encode("utf-8")).hexdigest(), 16) % 2 == 0


def draw(docs: pl.DataFrame, n: int = N_DOCS) -> pl.DataFrame:
    """`n` platforms, at most one per town, by a seeded hash of the candidacy number."""
    pool = docs.filter((pl.col("status") == "text") & (pl.col("words") >= MIN_WORDS))

    def key(sq: str) -> str:
        return hashlib.sha256(f"{SEED}:{sq}".encode()).hexdigest()

    pool = pool.with_columns(
        pl.col("sq_candidato").cast(pl.Utf8).map_elements(key, return_dtype=pl.Utf8).alias("_k")
    ).sort("_k")
    return pool.unique("cd_ibge", keep="first", maintain_order=True).head(n)


def head_words(text: str, n: int = MAX_WORDS) -> str:
    return " ".join(text.split()[:n])


def http_ask(base_url: str, key: str) -> Ask:
    def ask(model: str, prompt: str) -> str:
        body = json.dumps(
            {"model": model, "messages": [{"role": "user", "content": prompt}]}
        ).encode()
        request = urllib.request.Request(
            base_url.rstrip("/") + "/chat/completions",
            data=body,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        last: Exception | None = None
        for _ in range(4):
            try:
                with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310
                    answer = json.load(response)["choices"][0]["message"]["content"]
                if answer and answer.strip():
                    return str(answer)
                last = RuntimeError("empty answer")
            except Exception as exc:  # retried; the key is never in the message
                last = exc
        raise RuntimeError(f"model {model} did not answer: {type(last).__name__}")

    return ask


def cached(cache: Path, model: str, step: str, key: str, make: Callable[[], str]) -> str:
    path = cache / model / step / f"{key}.txt"
    if path.exists():
        return path.read_text(encoding="utf-8")
    text = make()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text


def versions(ask: Ask, cache: Path, name: str, model: str, key: str, text: str) -> dict[str, str]:
    """The two model versions of one platform (see the module text)."""
    polish = cached(cache, name, "polish", key, lambda: ask(model, PROMPT_POLISH + text))
    topics = cached(cache, name, "topics", key, lambda: ask(model, PROMPT_TOPICS + text))
    prompt = PROMPT_EXPAND.format(words=len(text.split())) + topics
    expand = cached(cache, name, "expand", key, lambda: ask(model, prompt))
    return {"polish": polish, "expand": expand}


def assemble(
    originals: list[str], fit: list[bool], written: dict[str, dict[str, list[str]]]
) -> dict:
    """The reference: counts only. `written[model][kind][i]` is the model version of
    `originals[i]`; `fit[i]` says whether document i is in the fit half of the towns."""
    human = [aitext.chunk_sets(aitext.tokens(t)) for t in originals]
    model_sets = {
        m: {k: [aitext.chunk_sets(aitext.tokens(t)) for t in texts] for k, texts in kinds.items()}
        for m, kinds in written.items()
    }

    def counts(docs: list[list[frozenset[str]]]) -> tuple[Counter[str], int]:
        return aitext.chunk_counts(c for d, f in zip(docs, fit, strict=True) if f for c in d)

    def doc_counts(docs: list[list[frozenset[str]]]) -> Counter[str]:
        seen: Counter[str] = Counter()
        for d in docs:
            seen.update(set().union(*d) if d else set())
        return seen

    h_counts, h_n = counts(human)
    markers: dict[str, list[str]] = {}
    for m, kinds in model_sets.items():
        pooled = [a + b for a, b in zip(*(kinds[k] for k in KINDS), strict=True)]
        q_counts, q_n = counts(pooled)
        in_docs = doc_counts(pooled)
        found = [
            w
            for w in aitext.markers(h_counts, h_n, q_counts, q_n, banned=BANNED)
            if in_docs[w] >= MIN_DOCS_PER_WORD
        ]
        found.sort(key=lambda w: -aitext.freq(q_counts, q_n, w) / aitext.freq(h_counts, h_n, w))
        markers[m] = sorted(found[:MAX_MARKERS])
    vocab = sorted(set().union(*markers.values())) if markers else []
    index = {w: i for i, w in enumerate(vocab)}

    def block(docs: list[list[frozenset[str]]]) -> dict:
        c, n = counts(docs)
        test = [
            [sorted(index[w] for w in chunk if w in index) for chunk in d]
            for d, f in zip(docs, fit, strict=True)
            if not f
        ]
        return {"fit": {"n_chunks": n, "counts": [c.get(w, 0) for w in vocab]}, "test": test}

    return {
        "vocab": vocab,
        "markers": {m: [index[w] for w in ws] for m, ws in markers.items()},
        "originals_fit": {"n_chunks": h_n, "counts": [h_counts.get(w, 0) for w in vocab]},
        "rewrites": {m: {k: block(kinds[k]) for k in KINDS} for m, kinds in model_sets.items()},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--model", action="append", default=[], metavar="NAME=ID")
    parser.add_argument("--base-url", default="https://openrouter.ai/api/v1")
    parser.add_argument("--key-env", default="OPENROUTER_API_KEY")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args(argv)
    models = dict(m.split("=", 1) for m in args.model) or DEFAULT_MODELS
    if len(models) < 2:
        print("at least two models are needed", file=sys.stderr)
        return 2
    ask = http_ask(args.base_url, os.environ[args.key_env])
    for name, model in models.items():  # before any platform is sent
        ask(model, "Responda com uma palavra: pronto?")
        print(f"model {name}: answers")

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        path = _fetch(store, _file(manifest, "/docs_2020.parquet"), Path(tmp))
        docs = pl.read_parquet(path, columns=["cd_ibge", "sq_candidato", "status", "words", "text"])
    docs = restrict(docs, half)
    picked = draw(docs)
    keys = [hashlib.sha256(str(s).encode()).hexdigest()[:16] for s in picked["sq_candidato"]]
    originals = [head_words(t) for t in picked["text"]]
    fit = [fold_a(t) for t in picked["cd_ibge"]]
    print(f"platforms={docs.height}, drawn={picked.height}, fit_half={sum(fit)}")

    written: dict[str, dict[str, list[str]]] = {}
    for name, model in models.items():
        with ThreadPoolExecutor(args.workers) as pool:
            done = list(
                pool.map(
                    lambda kt, name=name, model=model: versions(ask, CACHE, name, model, *kt),
                    zip(keys, originals, strict=True),
                )
            )
        written[name] = {k: [d[k] for d in done] for k in KINDS}
        print(f"model {name}: {len(done)} platforms written twice")

    reference = {
        "made": date.today().isoformat(),
        "seed": SEED,
        "n_docs": picked.height,
        "max_words": MAX_WORDS,
        "models": models,
        "prompts": {"polish": PROMPT_POLISH, "topics": PROMPT_TOPICS, "expand": PROMPT_EXPAND},
        **assemble(originals, fit, written),
    }
    OUT.write_text(json.dumps(reference, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"marker words={len(reference['vocab'])}; wrote {OUT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
