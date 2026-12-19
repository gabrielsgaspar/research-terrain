"""Main run for idea 0050: did language models write the 2024 mayoral platforms?

Campaign 0048, step s3. Exploration half only. It runs only after the gate
(`explore/0050_aitext_gate.py`) has validated the measure on 2016, 2020 and the
model-written reference. The measure is refitted here exactly as the gate fitted it (same
code, loaded from the gate script), and only then are the 2024 platforms read.

What it reports (every rule fixed in idea 0050 before any run):

- **A. The share.** The mixture share alpha of 2024 (2020 as the human reference) with a
  town-bootstrap 95% interval, read against the bar of 0.10; the flagged share of
  platforms, corrected for the placebo's false positive rate and the recall; the excess
  vocabulary of 2024 against the 2016-2020 trend. The 2016-to-2020 placebo is printed
  beside each.
- **B. Who.** Flagged shares by schooling, sex, age, party size and town size, and one
  linear probability model. Descriptive.
- **C. Levelling.** ln(words) on no-college x 2024 over 2020 and 2024 with town and year
  effects, read against a quarter of the 2020 gap; untested if the gate found it not
  powered.
- **D. Sameness and local content.** Each platform's mean similarity to the platforms of
  other towns in its year, and its mentions of its own town's name, against the 2016-2020
  trend. Descriptive.
- **E. Votes.** The within-race association of a flag with the round-1 vote share
  (descriptive), and the reduced form no-college x 2024 on vote share with race effects,
  scaled by the first stage, with its placebo and its MDE. Untested unless powered.

Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pyfixest as pf
from sklearn.feature_extraction.text import TfidfVectorizer

from terrain import aitext
from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import mde_from_se
from terrain.storage import GCSStore, Store

_SPEC = importlib.util.spec_from_file_location(
    "aitext_gate_0050", Path(__file__).resolve().parent / "0050_aitext_gate.py"
)
gate = importlib.util.module_from_spec(_SPEC)  # type: ignore[arg-type]
sys.modules["aitext_gate_0050"] = gate
_SPEC.loader.exec_module(gate)  # type: ignore[union-attr]

YEARS = (2016, 2020, 2024)
PRE, BASE, TARGET = YEARS
Z95 = 1.959964
TRAITS = ("cd_grau_instrucao", "cd_genero", "dt_nascimento", "sg_partido")
FEMALE = "4"  # cd_genero: FEMININO
BIG_PARTIES = 5  # the parties with the most mayoral candidacies in the year
VOTE_SMALLEST = 0.02  # smallest vote-share effect worth knowing (idea 0050)
MIN_FIRST_STAGE = 0.05
TFIDF_MIN_DF = 20
TFIDF_MAX_WORDS = 5000
VALID = "Válido"
VOTE_COLUMNS = [
    "cd_ibge",
    "sg_ue",
    "sq_candidato",
    "cd_cargo",
    "cd_tipo_eleicao",
    "nr_turno",
    "nm_tipo_destinacao_votos",
    "qt_votos_nominais",
    "qt_votos_nominais_validos",
]


class MainError(RuntimeError):
    """A stop whose message names no value of the data."""


# --- Reading


def read_votes(store: Store, path: str, half: frozenset[str], year: int) -> pl.DataFrame:
    """Round-1 mayoral votes per candidacy of the ordinary election, with the candidacy's
    share of the town's votes for candidates and the town's total (`town_votes`)."""
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "votes.parquet"
        store.download(path, local)
        df = pl.read_parquet(local, columns=VOTE_COLUMNS)
    df = restrict(df, half)
    destination = pl.col("nm_tipo_destinacao_votos")
    votes = pl.coalesce(
        pl.col("qt_votos_nominais_validos").cast(pl.Float64),
        pl.col("qt_votos_nominais").cast(pl.Float64),
    )
    out = (
        df.filter(
            (pl.col("cd_cargo").cast(pl.Int64, strict=False) == 11)
            & (pl.col("cd_tipo_eleicao").cast(pl.Int64, strict=False) == 2)
            & (pl.col("nr_turno").cast(pl.Int64, strict=False) == 1)
            & (destination.is_null() | (destination == VALID))
        )
        .group_by("cd_ibge", "sg_ue", "sq_candidato")
        .agg(votes.sum().alias("votes"))
        .filter(pl.col("votes") > 0)
    )
    return out.with_columns(
        pl.col("votes").sum().over("cd_ibge").alias("town_votes"),
        pl.lit(year, dtype=pl.Int32).alias("year"),
        pl.col("sg_ue").cast(pl.Utf8).str.zfill(5),
        pl.col("sq_candidato").cast(pl.Utf8),
    ).with_columns((pl.col("votes") / pl.col("town_votes")).alias("vote_share"))


def half_tse(store: Store, path: str, half: frozenset[str]) -> frozenset[str]:
    """The electoral-court codes (five digits, as `sg_ue`) of the exploration-half towns."""
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "municipalities.parquet"
        store.download(path, local)
        df = restrict(pl.read_parquet(local, columns=["cd_ibge", "cd_tse"]), half)
    codes = df.filter(pl.col("cd_tse").is_not_null())["cd_tse"].cast(pl.Utf8).str.zfill(5)
    return frozenset(codes.to_list())


def read_names(store: Store, path: str, half: frozenset[str]) -> dict[str, str]:
    """Each exploration town's name as a string of tokens (`terrain.aitext.tokens`)."""
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "municipalities.parquet"
        store.download(path, local)
        df = restrict(pl.read_parquet(local, columns=["cd_ibge", "name_ibge"]), half)
    return {
        code: " ".join(aitext.tokens(name or ""))
        for code, name in zip(df["cd_ibge"], df["name_ibge"], strict=True)
    }


# --- The document table


def name_mentions(text_tokens: list[str], name: str) -> int:
    """Times the town's name (as tokens) appears in the platform's tokens."""
    if not name:
        return 0
    return f" {' '.join(text_tokens)} ".count(f" {name} ")


def fit_tfidf(texts: list[str]) -> TfidfVectorizer:
    """The word list and weights of the similarity measure, fitted on one year's texts (the
    base year) and used for every year, so the years are compared in one space."""
    min_df = TFIDF_MIN_DF if len(texts) >= 10 * TFIDF_MIN_DF else 1
    return TfidfVectorizer(
        tokenizer=aitext.tokens,
        lowercase=False,
        token_pattern=None,
        min_df=min_df,
        max_features=TFIDF_MAX_WORDS,
    ).fit(texts)


def similarity_to_other_towns(
    texts: list[str], towns: list[str], tfidf: TfidfVectorizer | None = None
) -> np.ndarray:
    """Each document's mean cosine similarity (TF-IDF of words) to every document of the
    other towns given: x_i . (S - S_town(i)) / (N - N_town(i)), with rows of unit length."""
    n = len(texts)
    if n < 2:
        return np.full(n, np.nan)
    matrix = (tfidf or fit_tfidf(texts)).transform(texts)
    codes, inv = np.unique(np.array(towns, dtype=object), return_inverse=True)
    total = np.asarray(matrix.sum(axis=0)).ravel()
    by_town = np.zeros((codes.size, matrix.shape[1]))
    for i in range(n):
        row = matrix.getrow(i)
        by_town[inv[i], row.indices] += row.data
    n_town = np.bincount(inv, minlength=codes.size)
    out = np.full(n, np.nan)
    for i in range(n):
        others = n - n_town[inv[i]]
        if others > 0:
            row = matrix.getrow(i)
            rest = total[row.indices] - by_town[inv[i], row.indices]
            out[i] = float(row.data @ rest) / others
    return out


def document_table(
    docs: dict[int, pl.DataFrame],
    corpora: dict[int, Any],
    flags: dict[int, np.ndarray],
    names: dict[str, str],
) -> pl.DataFrame:
    """One row per platform with text, all years: ln(words), structure, the flag (null if
    the platform is too short to score), similarity to other towns' platforms of its year
    and mentions of its own town's name per 1,000 words."""
    frames = []
    tfidf = fit_tfidf(docs[BASE]["text"].to_list()) if docs[BASE].height >= 2 else None
    for y in YEARS:
        d = docs[y]
        flag: list[bool | None] = [None] * d.height
        for row, value in zip(corpora[y].rows, flags[y], strict=True):
            flag[row] = bool(value)
        texts, towns = d["text"].to_list(), d["cd_ibge"].to_list()
        mentions = [
            name_mentions(aitext.tokens(t), names.get(town, ""))
            for t, town in zip(texts, towns, strict=True)
        ]
        frames.append(
            d.select("year", "cd_ibge", "sg_ue", "sq_candidato", "words", "headings", "bullets")
            .with_columns(
                pl.Series("flag", flag, dtype=pl.Boolean),
                pl.Series("sim", similarity_to_other_towns(texts, towns, tfidf)),
                pl.Series("mentions", mentions, dtype=pl.Int64),
            )
            .filter(pl.col("words") > 0)
        )
    return pl.concat(frames).with_columns(
        pl.col("words").cast(pl.Float64).log().alias("lnwords"),
        (pl.col("headings") + pl.col("bullets") + 1).cast(pl.Float64).log().alias("structure"),
        (1000.0 * pl.col("mentions") / pl.col("words")).alias("local"),
    )


def with_traits(table: pl.DataFrame, traits: pl.DataFrame, votes: pl.DataFrame) -> pl.DataFrame:
    """The document table with predetermined traits and round-1 votes (null where a
    candidacy has none)."""
    t = traits.with_columns(
        (pl.col("cd_grau_instrucao").cast(pl.Utf8).str.strip_chars() != gate.COLLEGE)
        .cast(pl.Float64)
        .alias("low"),
        (pl.col("cd_genero").cast(pl.Utf8).str.strip_chars() == FEMALE)
        .cast(pl.Float64)
        .alias("female"),
        (pl.col("year") - pl.col("dt_nascimento").dt.year()).cast(pl.Float64).alias("age"),
    )
    size = (
        t.filter(pl.col("sg_partido").is_not_null())
        .group_by("year", "sg_partido")
        .len()
        .with_columns(
            (pl.col("len").rank("ordinal", descending=True).over("year") <= BIG_PARTIES)
            .cast(pl.Float64)
            .alias("big_party")
        )
        .select("year", "sg_partido", "big_party")
    )
    t = t.join(size, on=["year", "sg_partido"], how="left").select(
        "year", "sg_ue", "sq_candidato", "low", "female", "age", "big_party"
    )
    out = table.join(t, on=["year", "sg_ue", "sq_candidato"], how="left").join(
        votes.select("year", "sg_ue", "sq_candidato", "vote_share", "town_votes"),
        on=["year", "sg_ue", "sq_candidato"],
        how="left",
    )
    median = pl.col("town_votes").median().over("year")
    return out.with_columns(
        (pl.col("town_votes") < median).cast(pl.Float64).alias("small_town"),
        (pl.col("cd_ibge") + "_" + pl.col("year").cast(pl.Utf8)).alias("race"),
    )


# --- Fits


def _fit(formula: str, data: pl.DataFrame, term: str) -> dict[str, float]:
    """One coefficient of a pyfixest fit with errors clustered by town: b, SE, the 95%
    interval, a two-sided normal p and the MDE."""
    try:
        fit = pf.feols(formula, data=data.to_pandas(), vcov={"CRV1": "cd_ibge"})
        b, se = float(fit.coef()[term]), float(fit.se()[term])
        n = int(fit._N)
    except Exception as exc:  # an empty cell or a dropped term: reported as not finite
        return {"b": math.nan, "se": math.nan, "lo": math.nan, "hi": math.nan, "p": math.nan,
                "mde": math.nan, "n_fit": 0, "error": type(exc).__name__}  # fmt: skip
    if not (math.isfinite(b) and math.isfinite(se) and se > 0):
        b = se = math.nan
    return {
        "b": b,
        "se": se,
        "lo": b - Z95 * se,
        "hi": b + Z95 * se,
        "p": gate.normal_p(b, se),
        "mde": mde_from_se(se) if math.isfinite(se) else math.nan,
        "n_fit": n,
    }


def reading(est: dict[str, float], bar: float, powered: bool = True) -> str:
    """The interval against the bar: `supports` (above 0), `opposite` (below 0), `against`
    (inside -bar to bar), else `undecided`; `untested` when the design is not powered."""
    if not powered:
        return "untested"
    lo, hi = est["lo"], est["hi"]
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return "undecided"
    if lo > 0:
        return "supports"
    if hi < 0:
        return "opposite"
    if -bar < lo and hi < bar:
        return "against"
    return "undecided"


def share_reading(lo: float, hi: float, bar: float) -> str:
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return "undecided"
    return "supports" if lo > bar else "against" if hi < bar else "undecided"


def trend_break(table: pl.DataFrame, outcome: str) -> dict[str, Any]:
    """`outcome ~ t + y2024` over the three years, t the election count from 2020: the
    coefficient on y2024 is the 2024 mean minus the linear 2016-2020 trend. With the yearly
    means."""
    data = table.filter(pl.col(outcome).is_not_null() & pl.col(outcome).is_finite()).with_columns(
        ((pl.col("year") - BASE) / 4.0).alias("t"),
        (pl.col("year") == TARGET).cast(pl.Float64).alias("y2024"),
        pl.col(outcome).alias("y"),
    )
    out: dict[str, Any] = _fit("y ~ t + y2024", data, "y2024")
    out["means"] = {
        str(y): (lambda s: float(s.mean()) if s.len() else math.nan)(
            data.filter(pl.col("year") == y)["y"]
        )
        for y in YEARS
    }
    return out


def by_flag(table: pl.DataFrame, outcome: str) -> dict[str, Any]:
    """2024 platforms: flagged minus unflagged mean of the outcome. Descriptive."""
    data = table.filter(
        (pl.col("year") == TARGET) & pl.col("flag").is_not_null() & pl.col(outcome).is_finite()
    ).with_columns(pl.col("flag").cast(pl.Float64).alias("f"), pl.col(outcome).alias("y"))
    return _fit("y ~ f", data, "f")


def who_block(table: pl.DataFrame) -> dict[str, Any]:
    """2024 scored platforms: the flagged share by group, and one linear probability
    model. Descriptive."""
    d = table.filter((pl.col("year") == TARGET) & pl.col("flag").is_not_null()).with_columns(
        pl.col("flag").cast(pl.Float64).alias("f"),
        (pl.col("age") >= 50).cast(pl.Float64).alias("older"),
    )
    groups: dict[str, Any] = {}
    for g in ("low", "female", "older", "big_party", "small_town"):
        cell = {}
        for value in (1.0, 0.0):
            rows = d.filter(pl.col(g) == value)
            cell[str(int(value))] = {
                "n": rows.height,
                "share": float(rows["f"].mean()) if rows.height else math.nan,
            }
        diff = _fit(f"f ~ {g}", d.filter(pl.col(g).is_not_null()), g)
        groups[g] = {**cell, "difference": diff}
    full = d.drop_nulls(["low", "female", "older", "big_party", "small_town"])
    model = {
        g: _fit("f ~ low + female + older + big_party + small_town", full, g)
        for g in ("low", "female", "older", "big_party", "small_town")
    }
    return {"n": d.height, "groups": groups, "model": model}


def levelling_block(table: pl.DataFrame, gate_level: dict[str, Any]) -> dict[str, Any]:
    rows = table.filter(pl.col("low").is_not_null()).with_columns(
        (pl.col("low") * (pl.col("year") == TARGET).cast(pl.Float64)).alias("low_post")
    )
    main = _fit(
        "lnwords ~ low + low_post | cd_ibge + year",
        rows.filter(pl.col("year").is_in([BASE, TARGET])),
        "low_post",
    )
    structure = _fit(
        "structure ~ low + low_post | cd_ibge + year",
        rows.filter(pl.col("year").is_in([BASE, TARGET])),
        "low_post",
    )
    smallest = gate_level["smallest_effect"]
    powered = bool(gate_level["powered"])
    return {
        "gap_2020": gate_level["gap_base"],
        "smallest_effect": smallest,
        "gate_mde": gate_level["mde"],
        "gate_powered": gate_level["powered"],
        "placebo": gate_level["placebo"],
        "lnwords": main,
        "structure": structure,
        "share_of_gap_closed": (
            main["b"] / abs(gate_level["gap_base"]) if gate_level["gap_base"] else math.nan
        ),
        "reading": reading(main, smallest, powered),
    }


def votes_block(table: pl.DataFrame) -> dict[str, Any]:
    v = table.filter(pl.col("vote_share").is_not_null())
    assoc = _fit(
        "vote_share ~ f | race",
        v.filter((pl.col("year") == TARGET) & pl.col("flag").is_not_null()).with_columns(
            pl.col("flag").cast(pl.Float64).alias("f")
        ),
        "f",
    )
    rows = v.filter(pl.col("low").is_not_null())

    def rf(years: tuple[int, int]) -> dict[str, float]:
        d = rows.filter(pl.col("year").is_in(list(years))).with_columns(
            (pl.col("low") * (pl.col("year") == years[1]).cast(pl.Float64)).alias("low_post")
        )
        return _fit("vote_share ~ low + low_post | race", d, "low_post")

    reduced, placebo = rf((BASE, TARGET)), rf((PRE, BASE))
    # The first stage has the reduced form's shape: the change, 2020 to 2024, in the gap in
    # flagged platforms between candidates with and without a degree, within the race.
    first = _fit(
        "f ~ low + low_post | race",
        rows.filter(
            pl.col("year").is_in([BASE, TARGET]) & pl.col("flag").is_not_null()
        ).with_columns(
            pl.col("flag").cast(pl.Float64).alias("f"),
            (pl.col("low") * (pl.col("year") == TARGET).cast(pl.Float64)).alias("low_post"),
        ),
        "low_post",
    )
    fs = first["b"]
    usable = math.isfinite(fs) and abs(fs) >= MIN_FIRST_STAGE
    implied = reduced["b"] / fs if usable else math.nan
    implied_mde = reduced["mde"] / abs(fs) if usable else math.nan
    powered = (
        usable
        and math.isfinite(implied_mde)
        and implied_mde <= gate.LEVEL_MARGIN * VOTE_SMALLEST
        and not (math.isfinite(placebo["p"]) and placebo["p"] < 0.05)
    )
    scaled = {
        "lo": min(reduced["lo"] / fs, reduced["hi"] / fs) if usable else math.nan,
        "hi": max(reduced["lo"] / fs, reduced["hi"] / fs) if usable else math.nan,
    }
    return {
        "association_within_race": assoc,
        "reduced_form": reduced,
        "placebo": placebo,
        "first_stage": first,
        "implied_effect": implied,
        "implied_mde": implied_mde,
        "smallest_effect": VOTE_SMALLEST,
        "powered": int(bool(powered)),
        "reading": reading(scaled, VOTE_SMALLEST, bool(powered)),
    }


# --- Results


def build_results(
    docs: dict[int, pl.DataFrame],
    traits: pl.DataFrame,
    votes: pl.DataFrame,
    names: dict[str, str],
    reference: list[dict[str, Any]],
    banned: frozenset[str],
) -> dict[str, Any]:
    corpora = {y: gate.corpus_of(docs[y]) for y in YEARS}
    ref_train, ref_test = gate.reference_corpora(reference)
    if min(c.n_docs for c in corpora.values()) == 0:
        raise MainError("a year has no platform long enough to score")
    forward = gate.Fit(corpora[PRE], ref_train, banned)  # the placebo's fit
    main = gate.Fit(corpora[BASE], ref_train, banned)  # the fit that reads 2024
    placebo = forward.read(corpora[BASE])
    target = main.read(corpora[TARGET])
    recall = float(main.flags(ref_test).mean())
    fpr = placebo["flag_share"]
    adoption = {
        **target,
        "placebo_alpha": placebo["alpha"],
        "placebo_flag_share": fpr,
        "alpha_minus_placebo": target["alpha"] - placebo["alpha"],
        "recall": recall,
        "corrected_share": aitext.rogan_gladen(target["flag_share"], fpr, recall),
        "bar": gate.BAR,
        "reading": share_reading(target["alpha_lo"], target["alpha_hi"], gate.BAR),
        "markers": len(main.markers),
    }
    excess = {
        "trend": gate.excess_block(corpora[TARGET], corpora[BASE], corpora[PRE]),
        "flat": gate.excess_block(corpora[TARGET], corpora[BASE], None),
        "placebo_flat": gate.excess_block(corpora[BASE], corpora[PRE], None),
    }
    flags = {
        PRE: main.flags(corpora[PRE]),
        BASE: main.flags(corpora[BASE]),
        TARGET: main.flags(corpora[TARGET]),
    }
    table = with_traits(document_table(docs, corpora, flags, names), traits, votes)
    gate_level = gate.levelling_block(
        gate.levelling_rows(pl.concat([docs[PRE], docs[BASE]]), traits), PRE, BASE
    )
    results: dict[str, Any] = {
        "design": {
            "years_read": list(YEARS),
            "human_reference": BASE,
            "bar": gate.BAR,
            "chunk_tokens": aitext.CHUNK,
            "seed": gate.SEED,
        },
        "coverage": {
            "docs_text": {str(y): docs[y].height for y in YEARS},
            "docs_scored": {str(y): corpora[y].n_docs for y in YEARS},
            "chunks": {str(y): corpora[y].n_chunks for y in YEARS},
            "with_traits": table.filter(pl.col("low").is_not_null()).height,
            "with_votes": table.filter(pl.col("vote_share").is_not_null()).height,
        },
        "adoption": adoption,
        "excess": excess,
        "who": who_block(table),
        "levelling": levelling_block(table, gate_level),
        "sameness": {
            "sim": {**trend_break(table, "sim"), "by_flag": by_flag(table, "sim")},
            "local": {**trend_break(table, "local"), "by_flag": by_flag(table, "local")},
            "lnwords": {**trend_break(table, "lnwords"), "by_flag": by_flag(table, "lnwords")},
            "structure": {
                **trend_break(table, "structure"),
                "by_flag": by_flag(table, "structure"),
            },
        },
        "votes": votes_block(table),
    }
    checked = {k: adoption[k] for k in ("alpha", "alpha_lo", "alpha_hi", "flag_share")}
    results["estimates"] = {"finite": gate.all_finite(checked)}
    return gate.clean(results)


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    half = exploration_municipalities(store, national=True)
    docs = {y: gate.read_docs(store, paths[f"docs_{y}"], half, y) for y in YEARS}
    # exploration-half candidacies only, before any count (the party-size rank counts them)
    traits = gate.read_traits(store, paths["candidates"], YEARS, TRAITS).filter(
        pl.col("sg_ue").is_in(sorted(half_tse(store, paths["municipalities"], half)))
    )
    votes = pl.concat([read_votes(store, paths[f"votes_{y}"], half, y) for y in YEARS])
    names = read_names(store, paths["municipalities"], half)
    reference, banned = gate.load_reference()
    results = build_results(docs, traits, votes, names, reference, banned)
    return summarize(results), results


def _f(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def _est(e: dict[str, Any], digits: int = 3) -> str:
    return (
        f"{_f(e['b'], digits)} (SE {_f(e['se'], digits)}; 95% interval "
        f"{_f(e['lo'], digits)} to {_f(e['hi'], digits)})"
    )


def summarize(r: dict[str, Any]) -> str:
    run_id = os.environ.get("EXPLORE_RUN_ID", "local")
    a, x, w, lv, s, v = (
        r["adoption"], r["excess"], r["who"], r["levelling"], r["sameness"], r["votes"],
    )  # fmt: skip
    labels = {
        "low": "No college degree",
        "female": "Women",
        "older": "Aged 50 or more",
        "big_party": "Five largest parties",
        "small_town": "Smaller half of towns",
    }
    lines = [
        f"# 0050_aitext_main, run {run_id}",
        "",
        "Main run of campaign 0048 (idea 0050). Exploration half only. Nothing on the "
        "exploration half is a finding. Sections B, D and the within-race line of E are "
        "descriptive: they compare candidates who chose differently.",
        "",
        "## A. The share of model-written text in the 2024 platforms",
        "",
        f"- Mixture share alpha, 2024: **{_f(a['alpha'])}** (95% interval {_f(a['alpha_lo'])} "
        f"to {_f(a['alpha_hi'])}). Placebo (2016 fit, 2020 read): {_f(a['placebo_alpha'])}. "
        f"Reading against the bar of {a['bar']}: **{a['reading']}**.",
        f"- Flagged platforms, 2024: {_f(a['flag_share'])} of {a['docs']}; placebo "
        f"{_f(a['placebo_flag_share'])}; recall on the held-out reference {_f(a['recall'])}; "
        f"corrected share {_f(a['corrected_share'])}.",
        f"- Excess words, 2024 against the 2016-2020 trend: {x['trend']['n_excess']}; against "
        f"2020 flat: {x['flat']['n_excess']}; placebo, 2020 against 2016 flat: "
        f"{x['placebo_flat']['n_excess']}.",
        f"- Excess of a word set chosen on half the towns, measured on the other half: "
        f"{_f(x['trend']['set_excess'])} of chunks (trend), {_f(x['flat']['set_excess'])} "
        f"(flat); placebo {_f(x['placebo_flat']['set_excess'])}.",
        "",
        "## B. Who (2024, descriptive)",
        "",
        "| Group | Share flagged, in group | n | Share flagged, others | n | Difference |",
        "| --- | --- | --- | --- | --- | --- |",
        *[
            f"| {labels[g]} | {_f(c['1']['share'])} | {c['1']['n']} | {_f(c['0']['share'])} | "
            f"{c['0']['n']} | {_est(c['difference'])} |"
            for g, c in w["groups"].items()
        ],
        "",
        "## C. Levelling (ln words, no college x 2024, 2020 and 2024)",
        "",
        f"- 2020 gap: {_f(lv['gap_2020'])} log points; smallest effect worth knowing "
        f"{_f(lv['smallest_effect'])}; gate MDE {_f(lv['gate_mde'])} "
        f"({'powered' if lv['gate_powered'] else 'not powered'}).",
        f"- Term: {_est(lv['lnwords'])}; share of the gap closed "
        f"{_f(lv['share_of_gap_closed'], 2)}. Placebo (2016-2020): "
        f"{_f(lv['placebo']['b'])} (SE {_f(lv['placebo']['se'])}). Reading: **{lv['reading']}**.",
        f"- Structure (ln of 1 + headings + bullets): {_est(lv['structure'])}.",
        "",
        "## D. Sameness and local content (2024 minus the 2016-2020 trend, descriptive)",
        "",
        "| Outcome | 2016 | 2020 | 2024 | Break in 2024 | Flagged minus unflagged, 2024 |",
        "| --- | --- | --- | --- | --- | --- |",
        *[
            f"| {label} | {_f(s[k]['means']['2016'], 4)} | {_f(s[k]['means']['2020'], 4)} | "
            f"{_f(s[k]['means']['2024'], 4)} | {_est(s[k], 4)} | {_est(s[k]['by_flag'], 4)} |"
            for k, label in (
                ("sim", "Similarity to other towns' platforms"),
                ("local", "Own town's name per 1,000 words"),
                ("lnwords", "ln words"),
                ("structure", "Structure"),
            )
        ],
        "",
        "## E. Votes",
        "",
        f"- Within race, 2024, flagged against unflagged (descriptive): "
        f"{_est(v['association_within_race'])}.",
        f"- Reduced form (no college x 2024, race effects): {_est(v['reduced_form'], 4)}; "
        f"placebo (x 2020): {_est(v['placebo'], 4)}; first stage {_f(v['first_stage']['b'])}.",
        f"- Implied effect of a model-written platform on the vote share: "
        f"{_f(v['implied_effect'])}; its MDE {_f(v['implied_mde'])} against "
        f"{gate.LEVEL_MARGIN} x {v['smallest_effect']}. Reading: **{v['reading']}**.",
        "",
        f"All share numbers finite: {r['estimates']['finite']}.",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    paths = {f"docs_{y}": gate._paths("platform_docs", rf"(^|/)docs_{y}\.parquet$") for y in YEARS}
    for y in YEARS:
        paths[f"votes_{y}"] = gate._paths("tse_results", rf"(^|/)candidate_votes_{y}\.parquet$")
    paths["candidates"] = gate._paths("tse_candidates", r"(^|/)candidates\.parquet$")
    paths["municipalities"] = gate._paths("municipalities", r"(^|/)municipalities\.parquet$")
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
