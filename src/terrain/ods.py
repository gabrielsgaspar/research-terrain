"""Read one sheet of an ODS spreadsheet into rows of text, and write simple ODS files, with the
standard library only.

An ODS file is a zip whose `content.xml` holds the sheets. ODS stores runs of
identical cells and rows as one element with a `number-*-repeated` count, and
exports often end every row with thousands of empty repeated cells. Empty
repeats are expanded up to `max_repeat`; a non-empty repeat above the cap
raises, because cutting it would lose data.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
}
_TABLE = f"{{{NS['table']}}}table"
_ROW = f"{{{NS['table']}}}table-row"
_CELLS = {f"{{{NS['table']}}}table-cell", f"{{{NS['table']}}}covered-table-cell"}
_NAME = f"{{{NS['table']}}}name"
_COLS_REPEATED = f"{{{NS['table']}}}number-columns-repeated"
_ROWS_REPEATED = f"{{{NS['table']}}}number-rows-repeated"
_PARAGRAPH = f"{{{NS['text']}}}p"

DEFAULT_MAX_REPEAT = 1000


class OdsError(ValueError):
    """Raised when a file is not a readable ODS or a repeat exceeds the cap."""


def _cell_text(cell: ET.Element) -> str:
    return "\n".join("".join(p.itertext()) for p in cell.iter(_PARAGRAPH))


def _repeat(element: ET.Element, attribute: str) -> int:
    try:
        return max(1, int(element.get(attribute, "1")))
    except ValueError as err:
        raise OdsError(f"bad {attribute} value: {element.get(attribute)!r}") from err


def _row_cells(row: ET.Element, max_repeat: int) -> list[str]:
    cells: list[str] = []
    for cell in row:
        if cell.tag not in _CELLS:
            continue
        text = _cell_text(cell)
        n = _repeat(cell, _COLS_REPEATED)
        if text and n > max_repeat:
            raise OdsError(f"a non-empty cell is repeated {n} times (cap {max_repeat})")
        cells.extend([text] * min(n, max_repeat))
    while cells and cells[-1] == "":
        cells.pop()
    return cells


def read_sheet(
    source: str | Path | bytes, sheet: str | None = None, max_repeat: int = DEFAULT_MAX_REPEAT
) -> list[list[str]]:
    """Rows of the sheet called `sheet` (the first sheet if None), every cell as text.

    Trailing empty cells and trailing empty rows are dropped. A run of empty
    rows or cells inside the sheet is cut to `max_repeat`.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(source) if isinstance(source, bytes) else source) as zf:
            root = ET.fromstring(zf.read("content.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as err:
        raise OdsError(f"not a readable ODS file: {err}") from err

    tables = list(root.iter(_TABLE))
    if sheet is None:
        chosen = tables[0] if tables else None
    else:
        chosen = next((t for t in tables if t.get(_NAME) == sheet), None)
    if chosen is None:
        raise OdsError(f"sheet not found: {sheet!r}")

    rows: list[list[str]] = []
    for row in chosen.iter(_ROW):
        cells = _row_cells(row, max_repeat)
        n = _repeat(row, _ROWS_REPEATED)
        if cells and n > max_repeat:
            raise OdsError(f"a non-empty row is repeated {n} times (cap {max_repeat})")
        rows.extend([list(cells) for _ in range(min(n, max_repeat))])
    while rows and not rows[-1]:
        rows.pop()
    return rows


# --- Writing


_MIMETYPE = "application/vnd.oasis.opendocument.spreadsheet"
_FIXED_TIME = (2026, 1, 1, 0, 0, 0)  # every member gets this timestamp: same input, same bytes
_STYLE = "urn:oasis:names:tc:opendocument:xmlns:style:1.0"
_FO = "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
_MANIFEST = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" '
    'manifest:version="1.2">\n'
    f' <manifest:file-entry manifest:full-path="/" manifest:media-type="{_MIMETYPE}"/>\n'
    ' <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>\n'
    "</manifest:manifest>\n"
)


def _q(ns: str, name: str) -> str:
    return f"{{{NS[ns] if ns in NS else ns}}}{name}"


def write_ods(
    path: Path,
    sheets: dict[str, list[list[str]]],
    widths_cm: dict[str, list[float]] | None = None,
) -> Path:
    """Write `sheets` (name -> rows of text cells) as an ODS file, every cell a string.

    `widths_cm` gives a sheet's column widths in centimetres (cells wrap their text). The
    bytes depend only on the input: members are written in a fixed order with a fixed time.
    """
    ET.register_namespace("office", NS["office"])
    ET.register_namespace("table", NS["table"])
    ET.register_namespace("text", NS["text"])
    ET.register_namespace("style", _STYLE)
    ET.register_namespace("fo", _FO)
    root = ET.Element(_q("office", "document-content"), {_q("office", "version"): "1.2"})
    styles = ET.SubElement(root, _q("office", "automatic-styles"))
    cell_style = ET.SubElement(
        styles,
        _q(_STYLE, "style"),
        {_q(_STYLE, "name"): "wrap", _q(_STYLE, "family"): "table-cell"},
    )
    ET.SubElement(
        cell_style,
        _q(_STYLE, "table-cell-properties"),
        {_q(_FO, "wrap-option"): "wrap", _q(_STYLE, "vertical-align"): "top"},
    )
    widths = sorted({w for ws in (widths_cm or {}).values() for w in ws})
    column_style = {}
    for i, w in enumerate(widths):
        name = f"co{i + 1}"
        column_style[w] = name
        style = ET.SubElement(
            styles,
            _q(_STYLE, "style"),
            {_q(_STYLE, "name"): name, _q(_STYLE, "family"): "table-column"},
        )
        ET.SubElement(
            style, _q(_STYLE, "table-column-properties"), {_q(_STYLE, "column-width"): f"{w}cm"}
        )
    body = ET.SubElement(ET.SubElement(root, _q("office", "body")), _q("office", "spreadsheet"))
    for name, rows in sheets.items():
        table = ET.SubElement(body, _q("table", "table"), {_q("table", "name"): name})
        for w in (widths_cm or {}).get(name, []):
            ET.SubElement(
                table,
                _q("table", "table-column"),
                {
                    _q("table", "style-name"): column_style[w],
                    _q("table", "default-cell-style-name"): "wrap",
                },
            )
        for row in rows:
            tr = ET.SubElement(table, _q("table", "table-row"))
            for value in row:
                attrs = {_q("table", "style-name"): "wrap"}
                if value != "":
                    attrs[_q("office", "value-type")] = "string"
                cell = ET.SubElement(tr, _q("table", "table-cell"), attrs)
                for line in value.split("\n") if value != "" else []:
                    ET.SubElement(cell, _q("text", "p")).text = line
    content = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(
        root, encoding="utf-8", xml_declaration=False
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        members = (
            ("mimetype", _MIMETYPE.encode("ascii"), zipfile.ZIP_STORED),
            ("META-INF/manifest.xml", _MANIFEST.encode("utf-8"), zipfile.ZIP_DEFLATED),
            ("content.xml", content, zipfile.ZIP_DEFLATED),
        )
        for member, data, method in members:
            info = zipfile.ZipInfo(member, date_time=_FIXED_TIME)
            info.compress_type = method
            zf.writestr(info, data)
    return path
