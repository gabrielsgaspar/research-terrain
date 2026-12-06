"""Build the Pix plans table: one row per Transferegov plan of action, with the official budget
functions and subfunctions the town chose, current and capital reais, the ADPF 854 flag and
the recipient's IBGE code, split by half (decision 0022, idea 0028).

Contract of the output: data/contracts/transferegov_pix_plans.md. Decisions 0003 and 0011.

Input: the `transferegov_pix_plans` acquire (`terrain.transferegov`): the five API tables,
with texts already replaced by keys, and the Siconfi `entes` list.

- **Recipient.** A beneficiary's CNPJ is looked up in `entes`: esfera M gives a
  municipality and its IBGE code; E a state, D the Federal District, U the Union; no match
  is `unmatched`. Only municipalities have a `cd_ibge`.
- **Functions.** `codigo_descricao_areas_politicas_publicas_plano_acao` lists the pairs
  "FF-Function / SSS-Subfunction" the town chose, comma-separated. `functions` holds the
  distinct two-digit codes, `subfunctions` the three-digit ones, `function_pairs` "FF.SSS".
  The plan's value is not split over its functions (the source does not split it).
- **Executors.** Each plan's executors give their current and capital reais (summed), their
  object-text keys and, through `finalidade-especiais`, their own function codes.
- **Work plan.** The plan's work plan (the highest `id_plano_trabalho` if there are
  several) gives its status; `adpf_legacy` is true when the status is the "Legado ADPF 854"
  one, null when the plan has no work plan.

Checks, each stopping the build after a profile (counts only):
- a plan id twice, an amendment number that is not 12 digits, or a value that is not a
  number of at least 0;
- more than 1% of the plans with a function field whose pairs cannot be read;
- more than 1% of the plan value going to a beneficiary that is not in `entes` (or to an
  id not among the beneficiaries);
- in a plan year, fewer than 80% of the plans with at least one function code.

Rows of exploration-half municipalities (both exploration lists) go to the derived folder;
every other row (the other half, states, the Federal District, unmatched recipients) goes
to a sealed folder this build only creates in and never reads.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import polars as pl

import terrain.transferegov as acquire_module
from terrain.builds.cell_outcomes import _upload
from terrain.builds.culture_spending_panel import read_jsonl_gz
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "transferegov_pix_plans"
OUTPUTS = ("plans.parquet",)
RECIPIENTS = {"M": "municipality", "E": "state", "D": "federal_district", "U": "union"}
LEGACY_STATUS = "LEGADO ADPF 854"  # start of the work-plan status, compared upper-case
# One "FF-Function / SSS-Subfunction" pair; subfunction names may hold commas ("Patrimônio
# Histórico, Artístico e Arqueológico"), so pairs are split only at a comma that starts one.
PAIR = re.compile(r"(\d{1,2})\s*-[^/,]*/\s*(\d{1,3})\s*-.*", re.DOTALL)
SEPARATOR = re.compile(r"\s*,\s*(?=\d{1,2}\s*-[^/,]*/\s*\d{1,3}\s*-)")
MAX_UNREAD_AREAS = 0.01  # of plans with a function field
MAX_UNMATCHED_VALUE = 0.01  # of all plan value
MIN_FUNCTION_SHARE = 0.80  # of a plan year's plans

LIST = pl.List(pl.Utf8)
PLAN_SCHEMA: dict[str, Any] = {
    "id_plano_acao": pl.Int64,
    "plan_code": pl.Utf8,
    "plan_year": pl.Int64,
    "amendment": pl.Utf8,
    "amendment_year": pl.Int64,
    "author_code": pl.Utf8,
    "plan_status": pl.Utf8,
    "accepted_on": pl.Utf8,
    "recipient": pl.Utf8,
    "cnpj": pl.Utf8,
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "value_current": pl.Float64,
    "value_capital": pl.Float64,
    "value": pl.Float64,
    "category": pl.Utf8,
    "functions": LIST,
    "subfunctions": LIST,
    "function_pairs": LIST,
    "n_functions": pl.Int64,
    "object_id": pl.Int64,
    "object_name": pl.Utf8,
    "detail_key": pl.Utf8,
    "n_executors": pl.Int64,
    "exec_value_current": pl.Float64,
    "exec_value_capital": pl.Float64,
    "exec_functions": LIST,
    "exec_function_pairs": LIST,
    "object_keys": LIST,
    "work_plan_status": pl.Utf8,
    "adpf_legacy": pl.Boolean,
    "work_plan_status_at": pl.Utf8,
    "work_plan_approved_at": pl.Utf8,
}

# Every module whose code decides what this build writes: this file and the acquire that
# chose the fields and computed the text keys it reads.
CODE_MODULES = (Path(__file__), Path(acquire_module.__file__))


# --- Reading ---------------------------------------------------------------------------------


def parse_areas(text: Any) -> list[tuple[str, str]] | None:
    """The (function, subfunction) pairs of an areas field, sorted and distinct.

    [] for an empty field; None when a non-empty field has a part that is not a pair or a
    code outside 01-28 (functions) or 001-999 (subfunctions).
    """
    if text is None or not str(text).strip():
        return []
    found = []
    for part in SEPARATOR.split(str(text).strip()):
        hit = PAIR.fullmatch(part.strip())
        if hit is None:
            return None
        found.append(hit.groups())
    pairs = {(f"{int(f):02d}", f"{int(s):03d}") for f, s in found}
    if not all(1 <= int(f) <= 28 and int(s) >= 1 for f, s in pairs):
        return None
    return sorted(pairs)


def recipients(
    beneficiaries: list[dict[str, Any]], entes: list[dict[str, Any]]
) -> dict[int, dict[str, Any]]:
    """Beneficiary id -> recipient kind, CNPJ, IBGE code (municipalities only) and state."""
    by_cnpj = {str(e["cnpj"]): e for e in entes}
    out: dict[int, dict[str, Any]] = {}
    for b in beneficiaries:
        cnpj = str(b.get("cnpj_beneficiario") or "")
        ente = by_cnpj.get(cnpj)
        kind = RECIPIENTS.get(str(ente.get("esfera")), "unmatched") if ente else "unmatched"
        out[int(b["id_beneficiario"])] = {
            "recipient": kind,
            "cnpj": cnpj or None,
            "cd_ibge": f"{int(ente['cod_ibge']):07d}" if kind == "municipality" and ente else None,
            "uf": str(b.get("uf_beneficiario") or "") or None,
        }
    return out


def is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and value >= 0


# --- Checks ----------------------------------------------------------------------------------


def check_plans(plans: list[dict[str, Any]]) -> None:
    """Keys and values that would make the table wrong stop the build (after a profile)."""
    ids = Counter(int(p["id_plano_acao"]) for p in plans)
    twice = sum(n - 1 for n in ids.values() if n > 1)
    bad_amendment = sum(
        1
        for p in plans
        if not re.fullmatch(r"\d{12}", str(p["numero_emenda_parlamentar_plano_acao"]))
    )
    bad_value = sum(
        1
        for p in plans
        if not (
            is_number(p["valor_custeio_plano_acao"])
            and is_number(p["valor_investimento_plano_acao"])
        )
    )
    if twice or bad_amendment or bad_value:
        write_profile(
            "transferegov_plan_keys",
            [
                ("all", "ok", len(plans) - twice - bad_amendment - bad_value),
                ("all", "duplicate", twice),
                ("all", "unparseable", bad_amendment),
                ("all", "out_of_range", bad_value),
            ],
        )
        raise BuildError(
            f"plans: {twice} repeated ids, {bad_amendment} amendment numbers that are not 12 "
            f"digits, {bad_value} values that are not a number of at least 0"
        )


def check_areas(rows: list[dict[str, Any]]) -> int:
    """Stop when more than MAX_UNREAD_AREAS of the plans with a function field cannot be read;
    return the number that cannot."""
    with_field = [r for r in rows if r["areas_given"]]
    unread = sum(1 for r in with_field if r["pairs"] is None)
    if with_field and unread / len(with_field) > MAX_UNREAD_AREAS:
        write_profile(
            "transferegov_plan_functions",
            [("all", "ok", len(with_field) - unread), ("all", "unparseable", unread)],
        )
        raise BuildError(
            f"plans: {unread} of {len(with_field)} function fields cannot be read "
            f"(more than {MAX_UNREAD_AREAS:.0%})"
        )
    return unread


def check_recipients(rows: list[dict[str, Any]]) -> float:
    """Stop when more than MAX_UNMATCHED_VALUE of the plan value has no known recipient; return
    the matched share of the value."""
    total = sum(r["value"] for r in rows)
    unmatched = [r for r in rows if r["recipient"] == "unmatched"]
    lost = sum(r["value"] for r in unmatched)
    share = lost / total if total > 0 else 0.0
    if share > MAX_UNMATCHED_VALUE:
        write_profile(
            "transferegov_recipient",
            [
                ("all", "ok", len(rows) - len(unmatched)),
                ("all", "not_in_reference", len(unmatched)),
            ],
        )
        raise BuildError(
            f"plans: {len(unmatched)} plans, {share:.3%} of the value, go to a beneficiary "
            f"not in the entes list (more than {MAX_UNMATCHED_VALUE:.0%})"
        )
    return 1.0 - share


def check_function_coverage(rows: list[dict[str, Any]]) -> dict[int, tuple[int, int]]:
    """Plans and plans with a function code, per plan year; stop when a year falls below
    MIN_FUNCTION_SHARE."""
    by_year: dict[int, tuple[int, int]] = {}
    for year in sorted({r["plan_year"] for r in rows}):
        of_year = [r for r in rows if r["plan_year"] == year]
        have = sum(1 for r in of_year if r["functions"])
        by_year[year] = (len(of_year), have)
    short = [y for y, (n, have) in by_year.items() if n and have / n < MIN_FUNCTION_SHARE]
    if short:
        write_profile(
            "transferegov_function_coverage",
            [(str(y), "ok", have) for y, (_, have) in by_year.items()]
            + [(str(y), "empty", n - have) for y, (n, have) in by_year.items()],
        )
        y = short[0]
        raise BuildError(
            f"plans {y}: only {by_year[y][1]} of {by_year[y][0]} have a function code "
            f"(at least {MIN_FUNCTION_SHARE:.0%} expected)"
        )
    return by_year


# --- Table -----------------------------------------------------------------------------------


def plan_rows(
    tables: dict[str, list[dict[str, Any]]], entes: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """One dict per plan (the PLAN_SCHEMA columns, plus `pairs` and `areas_given` for the
    checks) and the counts the notes report."""
    who = recipients(tables["beneficiarios"], entes)
    counts: Counter[str] = Counter()

    work: dict[int, dict[str, Any]] = {}
    for w in sorted(tables["planos_trabalho"], key=lambda w: int(w["id_plano_trabalho"])):
        plan = w.get("id_plano_acao")
        if plan is None:
            counts["work_plans_without_plan"] += 1
            continue
        if int(plan) in work:
            counts["plans_with_several_work_plans"] += 1
        work[int(plan)] = w  # the highest id wins

    by_executor: dict[int, list[tuple[str, str]]] = {}
    for f in tables["finalidades"]:
        pair = (f"{int(f['cd_area_politica_publica_tipo_pt']):02d}",
                f"{int(f['cd_area_politica_publica_pt']):03d}")  # fmt: skip
        by_executor.setdefault(int(f["id_executor"]), []).append(pair)
    executors: dict[int, list[dict[str, Any]]] = {}
    seen_executors: set[int] = set()
    for e in tables["executores"]:
        eid = int(e["id_executor"])
        if eid in seen_executors:
            counts["executor_key_conflicts"] += 1
            continue
        seen_executors.add(eid)
        executors.setdefault(int(e["id_plano_acao"]), []).append(e)

    rows: list[dict[str, Any]] = []
    for p in tables["planos_acao"]:
        pid = int(p["id_plano_acao"])
        areas = p["codigo_descricao_areas_politicas_publicas_plano_acao"]
        pairs = parse_areas(areas)
        good = pairs or []
        rec = who.get(int(p["id_beneficiario"])) if p["id_beneficiario"] is not None else None
        if rec is None:
            counts["plans_with_unknown_beneficiary"] += 1
            rec = {"recipient": "unmatched", "cnpj": None, "cd_ibge": None, "uf": None}
        execs = executors.pop(pid, [])
        exec_pairs = sorted({x for e in execs for x in by_executor.get(int(e["id_executor"]), [])})
        w = work.get(pid)
        status = str(w["situacao_plano_trabalho"]) if w and w["situacao_plano_trabalho"] else None
        current, capital = (
            float(p["valor_custeio_plano_acao"]),
            float(p["valor_investimento_plano_acao"]),
        )
        amendment = str(p["numero_emenda_parlamentar_plano_acao"])
        rows.append(
            {
                "id_plano_acao": pid,
                "plan_code": str(p["codigo_plano_acao"]),
                "plan_year": int(p["ano_plano_acao"]),
                "amendment": amendment,
                "amendment_year": int(amendment[:4]),
                "author_code": str(p["codigo_parlamentar_emenda_plano_acao"]),
                "plan_status": p["situacao_plano_acao"],
                "accepted_on": p["data_aceite_plano_acao"],
                **rec,
                "value_current": current,
                "value_capital": capital,
                "value": current + capital,
                "category": p["categoria_despesa_plano_acao"],
                "functions": sorted({f for f, _ in good}),
                "subfunctions": sorted({s for _, s in good}),
                "function_pairs": [f"{f}.{s}" for f, s in good],
                "n_functions": len({f for f, _ in good}),
                "object_id": p["id_objeto"],
                "object_name": p["nome_objeto"],
                "detail_key": p["detalhamento_objeto_key"],
                "n_executors": len(execs),
                "exec_value_current": sum(float(e["vl_custeio_executor"] or 0) for e in execs),
                "exec_value_capital": sum(float(e["vl_investimento_executor"] or 0) for e in execs),
                "exec_functions": sorted({f for f, _ in exec_pairs}),
                "exec_function_pairs": [f"{f}.{s}" for f, s in exec_pairs],
                "object_keys": sorted(
                    {e["objeto_executor_key"] for e in execs if e["objeto_executor_key"]}
                ),
                "work_plan_status": status,
                "adpf_legacy": status.upper().startswith(LEGACY_STATUS) if status else None,
                "work_plan_status_at": w["dt_hora_situacao_plano_trabalho"] if w else None,
                "work_plan_approved_at": w["dt_hora_pt_aprovado"] if w else None,
                "pairs": pairs,
                "areas_given": bool(areas and str(areas).strip()),
            }
        )
    counts["executors_of_unknown_plans"] = sum(len(v) for v in executors.values())
    counts["plans_without_work_plan"] = sum(1 for r in rows if r["work_plan_status"] is None)
    counts["plans_without_executor"] = sum(1 for r in rows if r["n_executors"] == 0)
    return rows, dict(counts)


def plans_frame(rows: list[dict[str, Any]]) -> pl.DataFrame:
    records = [{k: r[k] for k in PLAN_SCHEMA} for r in rows]
    return pl.DataFrame(records, schema=PLAN_SCHEMA).sort("id_plano_acao")


# --- Build -----------------------------------------------------------------------------------


def code_sources(modules: tuple[Path, ...] = CODE_MODULES) -> list[str]:
    return [m.read_text(encoding="utf-8") for m in sorted(modules)]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    return content_hash(shas, ",".join(split_shas), *(code_sources() if code is None else code))


def build(
    store: Store,
    acquire_manifest: dict[str, Any],
    *,
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the table, per half; return the manifest. The caller writes it when `status` is
    `created`. The sealed folder is never listed or read. Nothing is uploaded unless every
    check has passed."""
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    entries = {t.name: _file(acquire_manifest, "/" + acquire_module.table_file(t))
               for t in acquire_module.TABLES}  # fmt: skip
    entes_entry = _file(acquire_manifest, "/entes.json")
    hashed = input_hash([*entries.values(), entes_entry], split_shas)
    derived_prefix, sealed_prefix = f"{derived_root}{hashed}/", f"{sealed_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    tmp_dir.mkdir(parents=True, exist_ok=True)
    tables: dict[str, list[dict[str, Any]]] = {}
    for name, entry in entries.items():
        path = _fetch(store, entry, tmp_dir)
        try:
            tables[name] = read_jsonl_gz(path)
        finally:
            path.unlink(missing_ok=True)
    path = _fetch(store, entes_entry, tmp_dir)
    entes = json.loads(path.read_text(encoding="utf-8"))
    path.unlink(missing_ok=True)

    check_plans(tables["planos_acao"])
    rows, counts = plan_rows(tables, entes)
    unread = check_areas(rows)
    matched_value = check_recipients(rows)
    coverage = check_function_coverage(rows)

    kinds = Counter(r["recipient"] for r in rows)
    ben = recipients(tables["beneficiarios"], entes)
    ben_kinds = Counter(b["recipient"] for b in ben.values())
    notes = [
        f"plans={len(rows)}; beneficiaries={len(ben)} ("
        + ", ".join(f"{k}={n}" for k, n in sorted(ben_kinds.items()))
        + "); plans by recipient ("
        + ", ".join(f"{k}={n}" for k, n in sorted(kinds.items()))
        + f"); value_matched_share={matched_value:.4f}; unread_function_fields={unread}",
        ", ".join(f"{k}={n}" for k, n in sorted(counts.items())),
        "with_function_by_plan_year: "
        + ", ".join(f"{y}={have}/{n}" for y, (n, have) in sorted(coverage.items())),
        "adpf_legacy_plans=" + str(sum(1 for r in rows if r["adpf_legacy"])),
    ]

    table = plans_frame(rows)
    is_explore = table["cd_ibge"].is_in(explore_ids).fill_null(False)
    half = table.filter(is_explore)
    notes.append(f"exploration_half: plans={half.height}, towns={half['cd_ibge'].n_unique()}")

    derived_dir, sealed_dir = tmp_dir / "derived", tmp_dir / "sealed"
    derived_dir.mkdir(exist_ok=True)
    sealed_dir.mkdir(exist_ok=True)
    local: list[tuple[Path, Path]] = []
    for name in OUTPUTS:
        sealed_file, derived_file = sealed_dir / name, derived_dir / name
        table.filter(~is_explore).write_parquet(sealed_file, compression="zstd", statistics=False)
        half.write_parquet(derived_file, compression="zstd", statistics=False)
        local.append((sealed_file, derived_file))

    # Every check has passed. Sealed first; the manifest is the caller's last step.
    sealed_files = [_upload(store, sealed_prefix + p.name, p) for p, _ in local]
    files = [_upload(store, derived_prefix + p.name, p) for _, p in local]
    manifest = build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[acquire_manifest["gcs_prefix"] + MANIFEST_NAME],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
