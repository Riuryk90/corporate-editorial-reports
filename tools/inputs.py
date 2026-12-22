#!/usr/bin/env python3
"""Formatos de entrada tabulares → texto que entiende `txt_intake` (**[EXPERIMENTAL]**, CER-MACRO-05). Solo biblioteca estándar.

TXT se entrega tal cual. CSV, XLSX, DOCX (tablas y párrafos) y JSON de registros se convierten a líneas `a | b | c`
sin interpretar cifras ni unidades: de eso se ocupa el mismo lector, con las mismas reglas. PDF no se lee aquí: el agente
transcribe a un TXT tabular **anclado** (columnas «Archivo» y «Línea») y la persona lo confirma.
"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree

MAX_EXPANDED = 8 * 1024 * 1024
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


class InputError(ValueError):
    pass


def _cell(value) -> str:
    return re.sub(r"[|\r\n\t]+", " ", str(value)).strip()


def _line(cells) -> str:
    return " | ".join(_cell(c) for c in cells)


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _table_lines(rows) -> list:
    """Filas → líneas. Las filas «Clave: valor» de una sola celda (contexto) se conservan como texto."""
    out = []
    for row in rows:
        cells = [_cell(c) for c in row]
        while cells and not cells[-1]:
            cells.pop()
        if not cells:
            out.append("")
        elif len(cells) == 1:
            out.append(cells[0])
        else:
            out.append(_line([c for c in row][:max(len(cells), len(row))]))
    return out


def _csv(raw: bytes) -> list:
    text = _decode(raw)
    head = "\n".join(text.splitlines()[:40])
    delimiter = max((";", "\t", ",", "|"), key=head.count)
    return _table_lines(list(csv.reader(io.StringIO(text), delimiter=delimiter)))


def _zip(raw: bytes) -> zipfile.ZipFile:
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise InputError("no es un archivo XLSX/DOCX válido") from exc
    if sum(i.file_size for i in archive.infolist()) > MAX_EXPANDED:
        raise InputError("el contenido descomprimido es demasiado grande")
    return archive


def _xml(archive, name):
    try:
        data = archive.read(name)
    except KeyError:
        return None
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise InputError("XML con declaraciones no admitidas")
    return ElementTree.fromstring(data)


def _number(text: str, percent: bool) -> str:
    """Valor de celda numérica: se escribe con coma decimal (sin ambigüedad de miles) y sin ruido binario."""
    try:
        value = Decimal(text)
    except InvalidOperation:
        return text
    if percent:
        value *= 100
    value = Decimal(format(value, ".12g"))
    plain = format(value, "f")
    if "." in plain:
        plain = plain.rstrip("0").rstrip(".")
    return plain.replace(".", ",") if "." in plain else plain


def _xlsx(raw: bytes) -> list:
    archive = _zip(raw)
    shared = []
    table = _xml(archive, "xl/sharedStrings.xml")
    if table is not None:
        shared = ["".join(t.text or "" for t in si.iter(f"{_S}t")) for si in table.findall(f"{_S}si")]
    percent_styles = set()
    styles = _xml(archive, "xl/styles.xml")
    if styles is not None:
        custom = {n.get("numFmtId"): n.get("formatCode", "") for n in styles.iter(f"{_S}numFmt")}
        xfs = styles.find(f"{_S}cellXfs")
        for i, xf in enumerate(xfs if xfs is not None else []):
            fmt = xf.get("numFmtId", "0")
            if fmt in ("9", "10") or "%" in custom.get(fmt, ""):
                percent_styles.add(str(i))
    sheets = sorted((n for n in archive.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
                    key=lambda n: int(re.search(r"\d+", n.rsplit("/", 1)[1])[0]))
    lines = []
    for name in sheets:
        root = _xml(archive, name)
        for row in root.iter(f"{_S}row"):
            cells = []
            for c in row.findall(f"{_S}c"):
                ref = re.match(r"[A-Z]+", c.get("r") or "")
                column = 0
                for ch in ref[0] if ref else "":
                    column = column * 26 + ord(ch) - 64
                while ref and len(cells) < column - 1:
                    cells.append("")
                kind, v = c.get("t"), c.find(f"{_S}v")
                if kind == "s" and v is not None:
                    value = shared[int(v.text)]
                elif kind == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter(f"{_S}t"))
                elif kind in ("str", "e", "b") or v is None:
                    value = "" if v is None else v.text or ""
                else:
                    value = _number(v.text or "", c.get("s", "0") in percent_styles)
                cells.append(value)
            lines += _table_lines([cells])
        lines.append("")
    return lines


def _docx(raw: bytes) -> list:
    archive = _zip(raw)
    root = _xml(archive, "word/document.xml")
    if root is None:
        raise InputError("el DOCX no tiene documento principal")
    body = root.find(f"{_W}body")

    def text(node):
        return "".join((t.text or "") if t.tag == f"{_W}t" else " " for t in node.iter() if t.tag in (f"{_W}t", f"{_W}tab"))

    lines = []
    for child in body if body is not None else []:
        if child.tag == f"{_W}p":
            lines.append(_cell(text(child)))
        elif child.tag == f"{_W}tbl":
            rows = [[text(tc) for tc in tr.findall(f"{_W}tc")] for tr in child.findall(f"{_W}tr")]
            lines += _table_lines(rows)
    return lines


def _json(raw: bytes) -> list:
    """{"records": [{entidad, indicador, unidad, periodo, valor, mejor?}], "fuente": "…", "entidad_foco": "…"}"""
    try:
        doc = json.loads(_decode(raw), parse_float=Decimal, parse_int=Decimal)
    except json.JSONDecodeError as exc:
        raise InputError("JSON no válido") from exc
    records = doc.get("records") if isinstance(doc, dict) else doc
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise InputError("el JSON debe ser una lista de registros o {\"records\": […]}")
    lines = []
    if isinstance(doc, dict):
        for key, label in (("fuente", "Fuente"), ("entidad_foco", "Entidad foco")):
            if doc.get(key):
                lines.append(f"{label}: {_cell(doc[key])}")
    lines.append("Entidad | Indicador | Unidad | Período | Valor | Mejor")
    for r in records:
        value = r.get("valor")
        if isinstance(value, Decimal):
            value = _number(str(value), False)
        lines.append(_line([r.get("entidad") or "", r.get("indicador") or "", r.get("unidad") or "", r.get("periodo") or "",
                            "" if value is None else value, r.get("mejor") or ""]))
    return lines


_READERS = {".csv": _csv, ".xlsx": _xlsx, ".docx": _docx, ".json": _json}


def as_text(name: str, raw: bytes) -> tuple:
    """(nombre, bytes en la disposición de texto). TXT y desconocidos pasan sin cambios; PDF se rechaza."""
    suffix = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if suffix in (".pdf", ".doc", ".xls", ".png", ".jpg", ".jpeg"):
        raise InputError(f"{name}: este formato no lo lee el motor; transcríbalo a un TXT tabular anclado (columnas "
                         "«Archivo» y «Línea») y confírmelo")
    reader = _READERS.get(suffix)
    if reader is None:
        return name, raw
    try:
        lines = reader(raw)
    except InputError:
        raise
    except Exception as exc:  # archivo dañado: mensaje sin contenido
        raise InputError(f"{name}: no se pudo leer") from exc
    return name, ("\n".join(lines) + "\n").encode("utf-8")
