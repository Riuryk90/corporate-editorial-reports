#!/usr/bin/env python3
"""Coherencia del encargo (CER-MACRO-04, **[EXPERIMENTAL]**).

Compara título, propósito, entidad, período, figuras citadas en el texto e índice de secciones del modelo semántico.
Solo **avisa y pregunta**: no corrige, no reescribe y no oculta contenido. Cada hallazgo dice si es una comprobación
determinista o una señal heurística (coincidencia de vocabulario), que puede equivocarse y necesita juicio humano.
No evalúa audiencia, veracidad ni calidad argumental.
"""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

import selector

_STOP = frozenset("""para sobre entre desde hasta como este esta estos estas cada según segun con del las los una uno unos unas
que por informe reporte analisis evaluar evaluacion revision resumen ejecutivo gestion periodo ficticio ficticia sintetico
organizacion empresa ano anos anual datos estado general principales resultados resultado comite directorio equipo
calidad presentar evidencia trazable seguimiento objetivo informar""".split())
_PLACEHOLDER = re.compile(r"^\s*(secci[oó]n\s*\d*$|t[ií]tulo\b|sin t[ií]tulo|untitled|lorem|todo\b|x{3,}|prueba\s*\d*$)", re.I)
_YEAR = re.compile(r"(?<![\d.,])(19\d\d|20\d\d)(?![\d.,]*\d)")


def _stems(text) -> set:
    plain = "".join(c for c in unicodedata.normalize("NFKD", str(text).lower()) if not unicodedata.combining(c))
    return {w[:5] for w in re.findall(r"[a-zñ]{4,}", plain) if w not in _STOP}


def _finding(code, kind, message, question, severity="WARNING"):
    return {"code": code, "severity": severity, "check": kind, "message": message, "question": question}


def _content_text(sem):
    parts = []
    for section in sem.get("sections") or []:
        for block in section["blocks"]:
            c = block.get("content") or {}
            if block["type"] == "heading" and section.get("role") in ("findings", "analysis", "implications", "recommendations"):
                parts.append(str(c.get("text") or ""))
            elif block["type"] in ("finding", "paragraph", "callout", "recommendation"):
                parts.append(str(c.get("text") or ""))
            elif block["type"] in ("metric", "metric_group"):
                members = c.get("members") if block["type"] == "metric_group" else [c]
                for m in members or []:
                    parts.append(str(m.get("label") or ""))
                    for side in (m.get("compares") or {}).values():
                        parts.append(str((side or {}).get("label") or ""))
            elif block["type"] in ("chart_spec", "table"):
                rows = c.get("rows") or (c.get("tabular_alternative") or {}).get("rows") or []
                parts += [str(r.get("label") or "") for r in rows]
    return " ".join(parts)


def _numbers(sem):
    out = set()
    for _bid, items in selector._groups(sem):
        for value, _unit, _m in items:
            try:
                out.add(abs(Decimal(value)))
            except InvalidOperation:
                pass
    return out


def check(sem: dict) -> dict:
    rep = sem.get("report") or {}
    findings = []
    content = _stems(_content_text(sem))
    for field, code, label in (("purpose", "COH-PURPOSE-UNRELATED", "propósito"), ("title", "COH-TITLE-UNRELATED", "título")):
        words = _stems(rep.get(field) or "")
        if len(words) >= 3 and content:
            shared = words & content
            share = len(shared) / len(words)
            # en el propósito una sola palabra común no basta (un homónimo como «cartera de proyectos» disimulaba un propósito
            # bancario); en el título, más corto, esa regla daba falsos positivos
            if share < 0.2 or (field == "purpose" and len(shared) <= 1 and share <= 0.34):
                findings.append(_finding(
                    code, "heurística",
                    f"El {label} comparte muy poco vocabulario con el contenido (coincidencia {round(share * 100)} %): "
                    f"«{rep.get(field)}». Puede venir de otra plantilla.",
                    f"¿El {label} corresponde a este informe? Si no, indique el correcto; el texto no se cambia solo."))
    period = rep.get("period") or {}
    years = [int(y) for y in _YEAR.findall(f"{period.get('start', '')} {period.get('end', '')} {period.get('label', '')}")]
    if years:
        low, high = min(years), max(years)
        data_years = set()
        for section in sem.get("sections") or []:
            for block in section["blocks"]:
                c = block.get("content") or {}
                for row in (c.get("rows") or []) + (c.get("points") or []) + (c.get("members") or []):
                    data_years.update(int(y) for y in _YEAR.findall(str(row.get("period") or "")))
        for where, text, ahead in [("título", rep.get("title"), False), ("propósito", rep.get("purpose"), False)] + [
                (b["id"], (b.get("content") or {}).get("text"),
                 b["type"] == "recommendation" or s.get("role") in ("recommendations", "implications", "next_steps"))
                for s in sem.get("sections") or [] for b in s["blocks"]
                if b["type"] in ("heading", "finding", "recommendation", "paragraph", "callout")]:
            outside = sorted({int(y) for y in _YEAR.findall(str(text or ""))} - set(range(low, high + 1)) - data_years)
            if ahead:  # una recomendación o implicación puede hablar de años posteriores al período analizado
                outside = [y for y in outside if y < low]
            if outside:
                findings.append(_finding(
                    "COH-PERIOD-MISMATCH", "determinista",
                    f"{where}: menciona {', '.join(map(str, outside))}, fuera del período declarado ({low}–{high}) y sin datos de ese año.",
                    "¿El período declarado o el texto están equivocados?"))
    if not str(rep.get("organization") or "").strip():
        findings.append(_finding("COH-NO-ENTITY", "determinista", "No se declara la organización.", "¿De qué entidad es el informe?"))
    known = _numbers(sem)
    for section in sem.get("sections") or []:
        heading = next((str((b.get("content") or {}).get("text") or "") for b in section["blocks"] if b["type"] == "heading"), "")
        if _PLACEHOLDER.match(heading):
            findings.append(_finding("COH-PLACEHOLDER", "determinista", f"Sección con título provisional: «{heading}».",
                                     "¿Cuál es el título definitivo?"))
        if all(b["type"] == "heading" for b in section["blocks"]):
            findings.append(_finding("COH-SECTION-EMPTY", "determinista", f"La sección «{heading}» no tiene contenido.",
                                     "¿Falta información o sobra la sección?"))
        for block in section["blocks"]:
            if block["type"] not in ("finding", "recommendation", "paragraph", "callout"):
                continue
            text = str((block.get("content") or {}).get("text") or "")
            for number, unit in selector._TEXT_FIGURE.findall(text):
                plain = Decimal(number.replace(".", "").replace(",", "."))
                places = max(0, -plain.as_tuple().exponent)
                if unit and not any(v.quantize(Decimal(1).scaleb(-places)) == plain for v in known if v.adjusted() < 20):
                    findings.append(_finding(
                        "COH-FIGURE-WITHOUT-DATA", "determinista",
                        f"{block['id']}: la cifra «{number} {unit}» del texto no corresponde a ningún dato ni cálculo del informe.",
                        "¿Qué dato la respalda?"))
    titles = [str((b.get("content") or {}).get("text") or "") for s in sem.get("sections") or [] for b in s["blocks"]
              if b["type"] == "heading"]
    for title in sorted({t for t in titles if titles.count(t) > 1}):
        findings.append(_finding("COH-SECTION-DUPLICATE", "determinista", f"El índice repite la sección «{title}».",
                                 "¿Son dos apartados distintos?"))
    return {"version": "0.1", "status": "WARNINGS" if findings else "OK", "findings": findings,
            "not_covered": ["audiencia", "veracidad de las fuentes", "calidad de las conclusiones"]}
