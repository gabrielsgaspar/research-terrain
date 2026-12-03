"""Acquire one year of TCE-PR municipal commitments for artists (idea 0015).

Contract: `data/contracts/tcepr_shows.md`. One acquire target per year
(`pipeline/acquire/tcepr_shows_<year>.py`), all reading the catalog entry `tcepr_shows`.

The source is TCE-PR's yearly zip of every Paraná municipality's SIM-AM data, 1.3-2.2 GB.
It holds CPFs and names: creditors' documents and names, officials' fields and free-text
descriptions. This module reads them in memory only. What it writes is de-identified:

- per commitment: the municipality, entity, dates, values, budget codes, procedure, the
  verdict of the single-show rule (`terrain.showtext`), the artist key, the show date from
  the text and two creditor facts computed in memory, `creditor_is_firm` and
  `creditor_n_artists` (how many distinct artists the same creditor was paid for in the
  year, across all municipalities). No creditor document, hash or name is written.
- per municipality: current revenue for the year.

Every CPF, name, description and official field is dropped while the XML is read. Error
messages name files, fields and counts only, never a value of the source.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import re
import tempfile
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from terrain import showtext
from terrain.acquire import AcquireError, _download  # the shared resumable download
from terrain.catalog import dataset
from terrain.http import Fetcher, HTTPStatusError, UrllibFetcher
from terrain.manifest import build_manifest, latest_manifest, write_manifest
from terrain.profile import write_profile
from terrain.storage import GCSStore, Store

ENTRY = "tcepr_shows"
TOPICS = ("Despesa", "Licitacao", "Relacionamentos", "Receita")
MEMBER = re.compile(r"^(\d{4})_(\d{6})_(" + "|".join(TOPICS) + r")\.zip$")
SERVICE_ELEMENTS = frozenset({"36", "39"})
MIN_VALUE = 5000.0  # reais; the declared floor (idea 0015)
MAX_BAD_DATE_SHARE = 0.01  # of kept commitments
MAX_BAD_DESPESA_SHARE = 0.01  # of municipalities with a Despesa file, per year
CURRENT_REVENUE = "RECEITAS CORRENTES"
# A cell shaped like a CPF (11 digits) or a CNPJ (14) must never be written.
ID_SHAPE = re.compile(r"\d{11}")
ARTIST_VERDICTS = frozenset({showtext.ONE_SHOW, showtext.NO_SHOW_ITEM})

COMMITMENT_COLUMNS = (
    "cd_ibge6",
    "id_empenho",
    "entity_id",
    "year",
    "dt_empenho",
    "dt_liquidacao",
    "vl_empenho",
    "vl_estorno",
    "element",
    "item",
    "subfunction",
    "fonte_origem",
    "modality",
    "no_bid",
    "creditor_is_firm",
    "creditor_n_artists",
    "verdict",
    "artist",
    "show_date",
    "includes_travel",
    "tabular_text",
)
REVENUE_COLUMNS = ("cd_ibge6", "year", "current_revenue", "revenue_months")
# Text columns that come from the source's free text or labels: checked for ID shapes.
TEXT_COLUMNS = ("artist", "modality", "fonte_origem")


class TceprError(RuntimeError):
    """The year's data failed a check; nothing was uploaded."""


def target(year: int) -> str:
    """The acquire target (script name and manifest dataset) of one year."""
    return f"{ENTRY}_{year}"


def year_root(entry: dict[str, Any], year: int) -> str:
    return f"{entry['gcs']}{year}/"


def year_url(entry: dict[str, Any], year: int) -> str:
    years = [int(y) for y in entry["tcepr"]["years"]]
    if year not in years:
        raise TceprError(f"{year} is not one of the catalog's years for {ENTRY}")
    return str(entry["tcepr"]["url"]).replace("<year>", str(year))


def rule_sha256() -> str:
    """SHA-256 of the code that decides what is written: this module and the rule."""
    h = hashlib.sha256()
    for path in (Path(__file__), Path(showtext.__file__)):
        h.update(path.read_bytes())
    return h.hexdigest()


# --- reading one municipality ---------------------------------------------------------


class BadMember(Exception):
    """One XML member of a municipality's topic zip cannot be read; names the member only."""

    def __init__(self, member: str) -> None:
        super().__init__(member)
        self.member = member


def _records(zf: zipfile.ZipFile, suffix: str) -> Iterator[dict[str, str]]:
    """Attributes of every record of the member ending in `suffix` (none if absent).

    A member that is not well-formed XML raises `BadMember` with its name (never a value).
    """
    names = [n for n in zf.namelist() if n.endswith(suffix)]
    for name in names:
        try:
            with zf.open(name) as f:
                for _, elem in ElementTree.iterparse(f, events=("end",)):
                    if elem.attrib:
                        yield dict(elem.attrib)
                    elem.clear()
        except (ElementTree.ParseError, zipfile.BadZipFile, EOFError) as err:
            raise BadMember(name) from err


def _float(text: str | None) -> float | None:
    if text is None or not text.strip():
        return None
    try:
        return float(text.strip())
    except ValueError:
        return None


def _day(text: str | None) -> date | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.strip()).date()
    except ValueError:
        return None


def _digits(text: str | None) -> str:
    return re.sub(r"\D", "", text or "")


def _revenue(receita: zipfile.ZipFile | None) -> tuple[float | None, int]:
    """Realised current revenue summed over the months reported, and the month count."""
    if receita is None:
        return None, 0
    by_month: dict[str, float] = {}
    for r in _records(receita, "_ReceitasConsolidado.xml"):
        if showtext.normalise(r.get("dsItem", "")) != CURRENT_REVENUE:
            continue
        value = _float(r.get("vlRealizadoDoMes"))
        month = r.get("nrMes", "")
        if value is not None and month:
            by_month[month] = by_month.get(month, 0.0) + value
    if not by_month:
        return None, 0
    return sum(by_month.values()), len(by_month)


def read_municipality(
    code6: str,
    year: int,
    topics: dict[str, zipfile.ZipFile],
    counts: Counter[str],
    failed: list[tuple[str, str]] | None = None,
) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    """Commitment rows, their creditor documents (memory only) and the revenue row.

    The creditor list is parallel to the rows and never leaves the caller's memory.

    A topic whose XML cannot be read is skipped, and (topic, member name) is appended to
    `failed`: a bad `Despesa` member gives the municipality no commitment rows (and none of
    its counts); a bad `Licitacao` or `Relacionamentos` member leaves `modality` empty; a
    bad `Receita` member leaves the revenue empty. The caller decides when to stop.
    """
    failed = [] if failed is None else failed
    modality: dict[str, str] = {}
    if "Licitacao" in topics:
        try:
            for r in _records(topics["Licitacao"], "_Licitacao.xml"):
                modality[r.get("idLicitacao", "")] = r.get("dsModalidadeLicitacao", "")
        except BadMember as err:
            failed.append(("Licitacao", err.member))
            modality = {}
    link: dict[str, str] = {}
    if "Relacionamentos" in topics:
        try:
            for r in _records(topics["Relacionamentos"], "_LicitacaoXEmpenho.xml"):
                link.setdefault(r.get("idEmpenho", ""), r.get("idLicitacao", ""))
        except BadMember as err:
            failed.append(("Relacionamentos", err.member))
            link = {}
    local: Counter[str] = Counter()
    try:
        rows, creditors = _commitments(code6, year, topics["Despesa"], modality, link, local)
        counts.update(local)
    except BadMember as err:
        failed.append(("Despesa", err.member))
        rows, creditors = [], []
    try:
        total, months = _revenue(topics.get("Receita"))
    except BadMember as err:
        failed.append(("Receita", err.member))
        total, months = None, 0
    if total is None:
        counts["no_revenue"] += 1
    revenue = {
        "cd_ibge6": code6,
        "year": year,
        "current_revenue": "" if total is None else round(total, 2),
        "revenue_months": months,
    }
    return rows, creditors, revenue


def _commitments(
    code6: str,
    year: int,
    despesa: zipfile.ZipFile,
    modality: dict[str, str],
    link: dict[str, str],
    counts: Counter[str],
) -> tuple[list[dict[str, Any]], list[str]]:
    first_liq: dict[str, date] = {}
    for r in _records(despesa, "_EmpenhoLiquidacao.xml"):
        d = _day(r.get("dtLiquidacao"))
        key = r.get("idEmpenho", "")
        if d is not None and (key not in first_liq or d < first_liq[key]):
            first_liq[key] = d

    rows: list[dict[str, Any]] = []
    creditors: list[str] = []
    for r in _records(despesa, "_Empenho.xml"):
        counts["empenhos_read"] += 1
        if r.get("cdElemento", "").strip() not in SERVICE_ELEMENTS:
            continue
        value = _float(r.get("vlEmpenho"))
        if value is None or value < MIN_VALUE:
            continue
        if r.get("nrAnoEmpenho", "").strip() != str(year):
            counts["other_year"] += 1
            continue
        id_empenho = r.get("idEmpenho", "").strip()
        mod = modality.get(link.get(id_empenho, ""), "")
        no_bid = "INEXIGIBILIDADE" in showtext.normalise(mod)
        verdict = showtext.classify(
            r.get("dsHistorico", ""),
            element=r.get("cdElemento", "").strip(),
            item=r.get("cdDesdobramento", "").strip(),
            subfunction=r.get("cdSubFuncao", "").strip(),
            no_bid=no_bid,
            commitment_year=year,
        )
        counts[f"verdict_{verdict.verdict}"] += 1
        if verdict.verdict == showtext.NOT_SHOW:
            continue
        dt = _day(r.get("dtEmpenho"))
        if dt is None:
            counts["bad_dt_empenho"] += 1
            continue
        doc_type = r.get("sgDocCredor", "").strip().upper()
        rows.append(
            {
                "cd_ibge6": code6,
                "id_empenho": id_empenho,
                "entity_id": r.get("idPessoa", "").strip(),
                "year": year,
                "dt_empenho": dt.isoformat(),
                "dt_liquidacao": first_liq[id_empenho].isoformat()
                if id_empenho in first_liq
                else "",
                "vl_empenho": value,
                "vl_estorno": _float(r.get("vlEstornoEmpenho")) or 0.0,
                "element": r.get("cdElemento", "").strip(),
                "item": r.get("cdDesdobramento", "").strip(),
                "subfunction": r.get("cdSubFuncao", "").strip(),
                "fonte_origem": r.get("dsOrigemFonte", "").strip(),
                "modality": mod.strip(),
                "no_bid": no_bid,
                "creditor_is_firm": doc_type == "CNPJ",
                "creditor_n_artists": 0,
                "verdict": verdict.verdict,
                "artist": verdict.artist or "",
                "show_date": verdict.show_date.isoformat() if verdict.show_date else "",
                "includes_travel": verdict.includes_travel,
                "tabular_text": verdict.tabular_text,
            }
        )
        creditors.append(_digits(r.get("nrDocCredor")))
    return rows, creditors


def add_creditor_counts(rows: list[dict[str, Any]], creditors: list[str]) -> None:
    """Set `creditor_n_artists`: distinct artist keys paid to the row's creditor in the year.

    Counted over the rows that name an artist (`one_show`, `no_show_item`), in all
    municipalities. A row without a creditor document gets 0. The documents stay here.
    """
    if len(rows) != len(creditors):
        raise TceprError("rows and creditors differ in length")
    artists: dict[str, set[str]] = defaultdict(set)
    for row, doc in zip(rows, creditors, strict=True):
        if doc and row["verdict"] in ARTIST_VERDICTS and row["artist"]:
            artists[doc].add(row["artist"])
    for row, doc in zip(rows, creditors, strict=True):
        row["creditor_n_artists"] = len(artists.get(doc, ())) if doc else 0


# --- the year -------------------------------------------------------------------------


def municipality_members(outer: zipfile.ZipFile, year: int) -> dict[str, dict[str, str]]:
    """IBGE-6 code -> topic -> member name, for the year's members."""
    found: dict[str, dict[str, str]] = defaultdict(dict)
    for name in outer.namelist():
        m = MEMBER.match(name.rsplit("/", 1)[-1])
        if m and int(m.group(1)) == year:
            found[m.group(2)][m.group(3)] = name
    return dict(found)


def _nested(outer: zipfile.ZipFile, name: str) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BytesIO(outer.read(name)))


def _empty_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w"):
        pass
    return buf.getvalue()


_EMPTY_ZIP = _empty_zip()  # stands in for a Despesa zip that could not be opened


def check_failures(year: int, failures: dict[str, list[str]], n_despesa: int) -> None:
    """Stop if more than MAX_BAD_DESPESA_SHARE of the municipalities' Despesa files are bad.

    Bad members of the other topics only leave fields empty; they are counted in the notes.
    The message names the share and up to five members (municipality code and file name).
    """
    bad = len(failures.get("Despesa", []))
    if n_despesa and bad / n_despesa > MAX_BAD_DESPESA_SHARE:
        write_profile(
            "tcepr_despesa_parse",
            [(str(year), "ok", n_despesa - bad), (str(year), "unparseable", bad)],
        )
        first = ", ".join(sorted(failures["Despesa"])[:5])
        raise TceprError(
            f"{year}: {bad} of {n_despesa} municipalities' Despesa files cannot be read "
            f"(more than {MAX_BAD_DESPESA_SHARE:.0%}); first: {first}"
        )


def read_year(
    path: Path, year: int, min_municipalities: int, unreadable: list[str] | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], Counter[str]]:
    """Commitment rows and revenue rows of the yearly zip at `path`, with counts.

    The names of members that could not be read (topic zip, and XML file inside it) are
    appended to `unreadable`, sorted, when it is given.
    """
    counts: Counter[str] = Counter()
    rows: list[dict[str, Any]] = []
    creditors: list[str] = []
    revenue: list[dict[str, Any]] = []
    failures: dict[str, list[str]] = {t: [] for t in TOPICS}
    with_despesa: list[str] = []
    try:
        with zipfile.ZipFile(path) as outer:
            members = municipality_members(outer, year)
            with_despesa = sorted(c for c, t in members.items() if "Despesa" in t)
            if len(with_despesa) < min_municipalities:
                write_profile(
                    "tcepr_municipalities",
                    [(str(year), "ok", len(with_despesa)), (str(year), "other", len(members))],
                )
                raise TceprError(
                    f"{year}: {len(with_despesa)} municipalities have a Despesa file, "
                    f"expected at least {min_municipalities}"
                )
            for code6 in with_despesa:
                topics: dict[str, zipfile.ZipFile] = {}
                municipality_failed: list[tuple[str, str]] = []
                for t, n in members[code6].items():
                    try:
                        topics[t] = _nested(outer, n)
                    except (zipfile.BadZipFile, EOFError):
                        municipality_failed.append((t, n))
                # a Despesa zip that cannot be opened reads as an empty one (no rows)
                topics.setdefault("Despesa", zipfile.ZipFile(io.BytesIO(_EMPTY_ZIP)))
                r, c, rev = read_municipality(code6, year, topics, counts, municipality_failed)
                rows.extend(r)
                creditors.extend(c)
                revenue.append(rev)
                for topic, member in municipality_failed:
                    outer_name = members[code6][topic]
                    label = outer_name if member == outer_name else f"{outer_name}/{member}"
                    failures[topic].append(label)
            counts["municipalities"] = len(with_despesa)
    except zipfile.BadZipFile as err:
        raise TceprError(f"{path.name}: {type(err).__name__}") from None
    for topic in TOPICS:
        if failures[topic]:
            counts[f"unreadable_{topic.lower()}"] = len(failures[topic])
    if unreadable is not None:
        unreadable.extend(sorted(m for t in TOPICS for m in failures[t]))
    check_failures(year, failures, len(with_despesa))
    add_creditor_counts(rows, creditors)
    del creditors
    kept = len(rows) + counts["bad_dt_empenho"]
    if kept and counts["bad_dt_empenho"] / kept > MAX_BAD_DATE_SHARE:
        write_profile(
            "tcepr_dt_empenho",
            [(str(year), "ok", len(rows)), (str(year), "unparseable", counts["bad_dt_empenho"])],
        )
        raise TceprError(
            f"{year}: {counts['bad_dt_empenho']} of {kept} show-like commitments have no "
            f"readable dtEmpenho (more than {MAX_BAD_DATE_SHARE:.0%})"
        )
    rows.sort(key=lambda r: (r["cd_ibge6"], r["id_empenho"]))
    return rows, revenue, counts


def check_no_identifiers(rows: list[dict[str, Any]], columns: tuple[str, ...], what: str) -> None:
    """Stop if any text cell is shaped like a CPF or CNPJ (11 or more digits in a row)."""
    for col in columns:
        bad = sum(1 for r in rows if isinstance(r[col], str) and ID_SHAPE.search(r[col]))
        if bad:
            raise TceprError(f"{what}: {bad} cells of {col} hold 11 or more digits in a row")


def write_csv_gz(rows: list[dict[str, Any]], columns: tuple[str, ...], dest: Path) -> None:
    """A deterministic gzip CSV (mtime 0), UTF-8."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(columns), lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow({c: r[c] for c in columns})
    with open(dest, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        gz.write(buf.getvalue().encode("utf-8"))


def _notes(
    year: int,
    counts: Counter[str],
    rows: list[dict[str, Any]],
    unreadable: list[str] | None = None,
) -> str:
    parts = [f"year={year}", f"municipalities={counts['municipalities']}", f"rows={len(rows)}"]
    parts += [f"{k}={counts[k]}" for k in sorted(counts) if k != "municipalities"]
    one = [r for r in rows if r["verdict"] == showtext.ONE_SHOW]
    parts.append(f"one_show_artists={len({r['artist'] for r in one})}")
    parts.append(f"one_show_with_show_date={sum(1 for r in one if r['show_date'])}")
    parts.append(f"one_show_no_bid={sum(1 for r in one if r['no_bid'])}")
    if unreadable:
        parts.append(f"unreadable_members={','.join(unreadable)}")
    return "; ".join(parts)


def acquire_year(
    store: Store,
    fetcher: Fetcher,
    entry: dict[str, Any],
    year: int,
    today: date,
    tmp_dir: Path,
    code_commit: str,
) -> dict[str, Any]:
    """Run one year's acquire. Returns the manifest; uploads only when `created`."""
    url = year_url(entry, year)
    root = year_root(entry, year)
    head = fetcher.head(url)
    if head.content_length is None:
        raise TceprError(f"{url}: no Content-Length")
    source = {
        "url": url,
        "last_modified": head.last_modified,
        "etag": head.etag,
        "bytes": head.content_length,
        "rule_sha256": rule_sha256(),
    }
    old = latest_manifest(store, root)
    if old is not None and old.get("sources") == [source]:
        return build_manifest(
            dataset=target(year),
            stage="acquire",
            status="unchanged",
            gcs_prefix=old["gcs_prefix"],
            files=old["files"],
            sources=old["sources"],
            notes=old.get("notes", ""),
            code_commit=code_commit,
        )

    tmp_dir.mkdir(parents=True, exist_ok=True)
    zpath = tmp_dir / f"{year}.zip"
    _download(fetcher, url, head, zpath, head.content_length)
    if zpath.stat().st_size != head.content_length:
        raise TceprError(f"{zpath.name}: size differs from Content-Length")
    unreadable: list[str] = []
    try:
        rows, revenue, counts = read_year(
            zpath, year, int(entry["tcepr"]["min_municipalities"]), unreadable
        )
    finally:
        zpath.unlink()  # the source zip, with its identifiers, is never stored
    check_no_identifiers(rows, TEXT_COLUMNS, f"commitments_{year}")

    outputs = {
        f"commitments_{year}.csv.gz": (rows, COMMITMENT_COLUMNS),
        f"revenue_{year}.csv.gz": (revenue, REVENUE_COLUMNS),
    }
    local: list[tuple[str, Path]] = []
    for name, (data, columns) in outputs.items():
        dest = tmp_dir / name
        write_csv_gz(data, columns, dest)
        local.append((name, dest))

    prefix = f"{root}{today.isoformat()}/"
    n = 2
    while store.list(prefix):
        prefix = f"{root}{today.isoformat()}-{n}/"
        n += 1
    files = []
    for name, dest in local:
        store.create(prefix + name, dest)
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        files.append({"path": prefix + name, "sha256": digest, "bytes": dest.stat().st_size})
    return build_manifest(
        dataset=target(year),
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=files,
        sources=[source],
        notes=_notes(year, counts, rows, unreadable),
        code_commit=code_commit,
    )


def run(year: int) -> None:
    """Entry point for `pipeline/acquire/tcepr_shows_<year>.py`. Contract: pipeline/README.md."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = acquire_year(
                store,
                UrllibFetcher(),
                dataset(ENTRY),
                year,
                datetime.now(UTC).date(),
                Path(tmp),
                os.environ.get("CODE_COMMIT", ""),
            )
            if manifest["status"] == "created":
                write_manifest(manifest, store, args.manifest_out)
            else:
                args.manifest_out.write_text(
                    json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
                )
    except (TceprError, AcquireError, HTTPStatusError) as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
