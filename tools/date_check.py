# -*- coding: utf-8 -*-
"""Comprobación cronológica de las fechas de las fuentes frente a la fecha de emisión (D-01, CONTRACT-02).

Estado: [EXPERIMENTAL]. Solo biblioteca estándar; no modifica nada ni abre ningún localizador.

Se ejecuta únicamente cuando existe una fecha de emisión explícita (la declara el archivo de presentación; nunca se
usa la fecha de compilación). Distingue el significado de la fecha de una fuente:

* `retrieved_at` (acceso): no puede ser posterior a la emisión.
* `date` con `date_kind` (report-input v0.2): `publication` posterior a la emisión es una inconsistencia;
  `coverage_end` posterior es solo informativo (el período cubierto no había terminado); `projection` posterior es
  lo esperable y no genera hallazgo; `other` posterior se trata como ambiguo.
* `date` sin `date_kind` (v0.1 o sin declarar) posterior a la emisión: fecha **ambigua**; no se asume nada.

Las fechas de las fuentes NUNCA se modifican; solo se emiten hallazgos.
"""
from __future__ import annotations

import re
from datetime import date



_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")

CATALOG = {
    "DAT-ACCESS-AFTER-ISSUE": ("WARNING", "La fuente «{id}» declara una fecha de acceso ({value}) posterior a la emisión del informe ({issue})."),
    "DAT-PUBLICATION-AFTER-ISSUE": ("WARNING", "La fuente «{id}» declara una fecha de publicación ({value}) posterior a la emisión del informe ({issue}): "
                                                "una fuente no puede haberse publicado después de ser citada."),
    "DAT-DATE-AMBIGUOUS": ("WARNING", "La fecha de la fuente «{id}» ({value}) es posterior a la emisión del informe ({issue}) y no se declara su significado "
                                      "(publicación, cobertura o proyección): no puede evaluarse."),
    "DAT-COVERAGE-AFTER-ISSUE": ("INFO", "La cobertura de la fuente «{id}» termina el {value}, después de la emisión ({issue}): el último tramo no estaba cerrado."),
    "DAT-PERIOD-AFTER-ISSUE": ("INFO", "El período del informe termina el {value}, después de su emisión ({issue}): las cifras del último tramo podrían ser parciales o previstas."),
}


def _iso(value):
    if not isinstance(value, str):
        return None
    m = _ISO.match(value)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _finding(code, element_id, value, issue, path):
    severity, template = CATALOG[code]
    return {"code": code, "severity": severity, "element_id": element_id, "path": path,
            "message": template.format(id=element_id, value=value, issue=issue)}


def check_dates(doc, issue_date):
    """Devuelve `{"status", "issue_date", "findings"}`. `status`: N/A sin fecha de emisión válida; PASS sin hallazgos;
    WARNINGS si hay alguna advertencia; INFO si solo hay informativos."""
    issue = _iso(issue_date)
    if issue is None or not isinstance(doc, dict):
        return {"status": "N/A", "issue_date": issue_date if isinstance(issue_date, str) else None, "findings": []}
    findings = []
    sources = doc.get("sources") if isinstance(doc.get("sources"), list) else []
    for i, src in enumerate(sources):
        if not isinstance(src, dict) or not isinstance(src.get("id"), str):
            continue
        sid = src["id"]
        retrieved = _iso(src.get("retrieved_at"))
        if retrieved and retrieved > issue:
            findings.append(_finding("DAT-ACCESS-AFTER-ISSUE", sid, src["retrieved_at"], issue_date, "$.sources[%d].retrieved_at" % i))
        when = _iso(src.get("date"))
        if when and when > issue:
            kind = src.get("date_kind") if isinstance(src.get("date_kind"), str) else None
            path = "$.sources[%d].date" % i
            if kind == "publication":
                findings.append(_finding("DAT-PUBLICATION-AFTER-ISSUE", sid, src["date"], issue_date, path))
            elif kind == "coverage_end":
                findings.append(_finding("DAT-COVERAGE-AFTER-ISSUE", sid, src["date"], issue_date, path))
            elif kind == "projection":
                pass  # una proyección fechada en el futuro es lo esperable
            else:  # sin significado declarado (v0.1, o `other`): ambigua, no se asume
                findings.append(_finding("DAT-DATE-AMBIGUOUS", sid, src["date"], issue_date, path))
    period = ((doc.get("report") or {}).get("period") or {}) if isinstance(doc.get("report"), dict) else {}
    end = _iso(period.get("end")) if isinstance(period, dict) else None
    if end and end > issue:
        findings.append(_finding("DAT-PERIOD-AFTER-ISSUE", "report.period", period["end"], issue_date, "$.report.period.end"))
    order = {"WARNING": 0, "INFO": 1}
    findings.sort(key=lambda f: (order[f["severity"]], f["path"], f["code"]))
    status = "WARNINGS" if any(f["severity"] == "WARNING" for f in findings) else ("INFO" if findings else "PASS")
    return {"status": status, "issue_date": issue_date, "findings": findings}
