#!/usr/bin/env python3
"""Inspección editorial de un informe ya construido (**[EXPERIMENTAL]**, CER-QUALITY-01).

Mira la carpeta de salida (report.html, acceptance-report.json, report.pdf) y escribe quality-report.json: controles
deterministas por dimensión, puntuación técnica reproducible y cobertura real. No juzga belleza ni verdad: la valoración
estética llega aparte (`--assessment`), con evidencia y declarada no independiente si la hace quien construyó el informe.
Un exit 0 no significa informe aprobado.

Uso: python quality.py CARPETA [--assessment valoracion.json]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # con `-I` la carpeta del guion no entra sola

import chart_check
import integrity
import layout_probe
import pdf_inspect

DIMENSIONS = (("arquitectura", 8), ("composicion", 12), ("tipografia", 8), ("espacio", 8), ("fotografia", 8), ("color", 6),
              ("graficos", 12), ("tablas", 8), ("narrativa", 15), ("ritmo", 5), ("tecnica", 10))
MAX_CYCLES = 3
MIN_PT = 6.5
GAP_MM = 38.0
MEASURE_CHARS = 95      # hipótesis: más caracteres por línea cansan la lectura (referencia habitual 45–90)
MIN_LEADING = 1.15      # hipótesis: interlineado mínimo de un párrafo de varias líneas
POINTS = {"PASS": 100, "WARN": 50, "FAIL": 0}
# Controles de otras etapas de los que depende que el documento diga la verdad de sus datos: no se compensan con nada.
INTEGRITY = ("VALUES-CONSERVED", "NUMBERS-SOURCED", "NO-UNRESOLVED", "CLAIMS-TRACEABLE", "SEMANTIC-GATE",
             "DISK-CONSERVATION", "DISK-TABLE-ROWS", "PDF-CONSERVATION", "RECORDED-HASHES", "ANSWERS-TRACED")
REUSED = {"FIT-MEASURED": "composicion", "PAGE-UNDERFILLED": "espacio", "PLAN-VARIETY": "ritmo", "PHOTO-UNIQUE": "fotografia",
          "PHOTO-SURFACE": "fotografia", "DATA-SHOWN": "narrativa", "NARRATIVE-RULES": "narrativa"}
_NUMERIC = re.compile(r"^[(+\u2212-]?[\d.]+(?:,(\d+))?\)?\s*(.*)$")
_MARKERS = "\u2014\u25cf\u25cb\u25c7\u25c6\u2020\u2021*"

def summarize(page: dict) -> dict:
    """Lo que de una página interesa a los controles de geometría y color."""
    crossing = layout_probe.overlaps(page)
    low = [f"{e['text'][:18]} {layout_probe.low_contrast(e):.1f}" for e in page["els"] if layout_probe.low_contrast(e)]
    charts = [(a, b) for chart, a, b in crossing if chart]
    texts = [(a, b) for chart, a, b in crossing if not chart]
    return {"m": min((e["pt"] for e in page["els"]), default=None), "lc": len(low), "lx": low[:2],
            "u": sum(1 for e in page["els"] if not e["bg"]), "so": len(charts), "sx": [f"{a} / {b}" for a, b in charts[:2]],
            "ho": len(texts), "hx": [f"{a} / {b}" for a, b in texts[:2]], "o": len(layout_probe.outside(page)),
            "g": page["gap"], "a": page["align"][:2]}


def probe(doc: str):
    """[resumen de cada página] o None si no hay navegador o no se pudo medir."""
    model = layout_probe.measure(doc)
    return None if model is None else [summarize(page) for page in model]


# ------------------------------------------------------------------------------------------------ lectura del documento
def _text(node) -> str:
    out = []

    def walk(n):
        for kid in n.kids:
            if isinstance(kid, str):
                out.append(kid)
            elif kid.tag not in ("style", "script", "title", "desc"):
                walk(kid)
    walk(node)
    return re.sub(r"\s+", " ", "".join(out)).strip()


class Pages(list):
    """Las páginas de un documento, con sus hojas de estilo (`css`): una regla global también puede ocultar un gráfico."""
    css = ""


def pages_of(html_text: str) -> list:
    nodes = list(integrity.parse(html_text).walk())
    pages = Pages(n for n in nodes if n.tag == "section" and n.has_class("page"))
    pages.css = "\n".join(kid for n in nodes if n.tag == "style" for kid in n.kids if isinstance(kid, str))
    return pages


def _cls(node, name: str) -> list:
    return [n for n in node.walk() if n.has_class(name)]


def _tags(node, tag: str) -> list:
    return [n for n in node.walk() if n.tag == tag]


def _kind(page) -> str:
    return page.attrs.get("data-kind") or ""


def _statements(page) -> list:
    return [(n.attrs["data-statement"], n) for n in page.walk() if n.attrs.get("data-statement")]


def static_checks(pages: list) -> list:
    """Controles que solo necesitan el HTML. Cada uno: (id, dimensión, resultado, detalle)."""
    checks = []

    def add(ident, dimension, ok, good, bad, level="WARN"):
        checks.append({"id": ident, "dimension": dimension, "result": "PASS" if ok else level, "detail": good if ok else bad})

    def na(ident, dimension, why):
        checks.append({"id": ident, "dimension": dimension, "result": "N/A", "detail": why})

    content = [(n, p) for n, p in enumerate(pages, 1) if _kind(p) == "question"]
    entries = {}
    for page in pages:
        for listing in [x for x in page.walk() if x.tag == "ol" and (x.attrs.get("class") or "").startswith("toc")]:
            for item in _tags(listing, "li"):
                number, title = _cls(item, "pg"), _cls(item, "h")
                if number and title and _text(number[0]).isdigit():
                    entries[int(_text(number[0]))] = _text(title[0]).replace("\u25c7", "").strip()
    if not any(_kind(p) == "index" for p in pages):
        na("QE-INDEX", "arquitectura", "el informe no lleva índice")
    else:
        wrong = []
        for number, page in content:
            heads = _cls(page, "headline")
            title = _text(heads[0]).replace("\u25c7", "").strip() if heads else ""
            if number not in entries:
                wrong.append(f"p.{number} no está en el índice")
            elif title and entries[number] != title:
                wrong.append(f"p.{number}: el índice no repite su titular")
        add("QE-INDEX", "arquitectura", not wrong, "el índice enumera cada página de contenido con su número y titular",
            "; ".join(wrong[:6]), "FAIL")
    if content:
        closing = [k for k, _n in _statements(content[-1][1])]
        add("QE-CLOSING", "arquitectura", any(k in ("recommendation", "conclusion", "implication") for k in closing),
            "la última página de contenido cierra con decisión o conclusión", "la última página de contenido no recoge "
            "ninguna recomendación, conclusión ni implicación")
    recs = [(n, node) for n, page in content for kind, node in _statements(page) if kind == "recommendation"]
    if not recs:
        na("QE-RECOMMENDATIONS", "narrativa", "no hay recomendaciones")
    else:
        broken = []
        for number, node in recs:
            body = _cls(node, "do") or _tags(node, "p")[:1]
            text = _text(body[0]).rstrip("\u25c7\u00a0 ") if body else ""
            if not text.endswith((".", "!", "?")):
                broken.append(f"p.{number}: texto sin cierre")
            why = _cls(node, "why")
            if node.has_class("row") and not (why and _tags(why[0], "p")):
                broken.append(f"p.{number}: sin las cifras en que se apoya")
        add("QE-RECOMMENDATIONS", "narrativa", not broken, f"{len(recs)} recomendaciones completas y con su apoyo (no llevan "
            "responsable ni plazo: los datos no los dan)", "; ".join(broken[:6]))
    seen, repeated = {}, []
    for number, page in content:
        backing = {id(p) for why in _cls(page, "why") for p in _tags(why, "p")}     # la cifra de apoyo se repite adrede
        for node in [p for _k, st in _statements(page) for p in _tags(st, "p")]:
            if id(node) in backing or node.has_class("do") or len(_text(node)) < 40:
                continue
            first = seen.setdefault(_text(node).casefold(), number)
            if first != number:
                repeated.append(f"p.{first} y p.{number}: «{_text(node)[:50]}»")
    add("QE-REPEAT", "narrativa", not repeated, "ninguna frase repetida entre páginas de contenido", "; ".join(repeated[:4]))
    thin = [str(n) for n, page in content if len(_statements(page)) < 2]
    add("QE-DEPTH", "narrativa", not thin, "cada página de contenido ofrece al menos dos lecturas",
        f"una sola frase de análisis en p.{', p.'.join(thin)}: valore implicación, hipótesis o qué investigar")

    unexplained = []
    for number, page in enumerate(pages, 1):
        foot = " ".join(_text(n) for n in _cls(page, "foot") + _cls(page, "exnote") + _cls(page, "legend"))
        if "\u25c7" in _text(page) and "\u25c7" not in foot and _kind(page) != "back":
            unexplained.append(f"p.{number} \u25c7")
        for table in _tags(page, "table"):
            loose = {_text(c) for c in table.walk() if c.tag == "td" and _text(c) and all(ch in _MARKERS for ch in _text(c))}
            unexplained += [f"p.{number} «{m}» en tabla" for m in sorted(loose) if m not in foot]
    add("QE-SYMBOLS", "tablas", not unexplained, "cada signo usado se explica en su página",
        f"signos sin leyenda: {', '.join(unexplained[:8])}")
    residue = [f"p.{n}" for n, page in enumerate(pages, 1) if re.search(r"\b(None|NaN|null|undefined)\b|\{[A-Za-z0-9_.]+\}"
                                                                         r"|\ufffd|\*\*|&amp;|&[a-z]+;", _text(page))]
    add("QE-RESIDUE", "tecnica", not residue, "sin restos de plantilla ni códigos en el texto visible",
        f"restos en {', '.join(residue)}", "FAIL")

    mixed, tables = [], 0
    for number, page in enumerate(pages, 1):
        for table in _tags(page, "table"):
            tables += 1
            heads = _tags(table, "th")
            by_row = bool(heads) and "ndicador" in _text(heads[0])     # cada fila es un indicador con su propia precisión
            groups = {}
            for r, row in enumerate(_tags(table, "tr"), 1):
                for i, cell in enumerate(c for c in row.kids if not isinstance(c, str) and c.tag == "td"):
                    found = _NUMERIC.match(_text(cell))
                    if found and not (by_row and _text(cell).startswith(("+", "\u2212", "-"))):
                        groups.setdefault((r if by_row else i + 1, found.group(2)), set()).add(len(found.group(1) or ""))
            mixed += [f"p.{number} {'fila' if by_row else 'columna'} {k} ({unit or 'sin unidad'})"
                      for (k, unit), d in groups.items() if len(d) > 1]
    if tables:
        add("QE-DECIMALS", "tablas", not mixed, "mismos decimales en cada columna y unidad", "; ".join(mixed[:6]))
    else:
        na("QE-DECIMALS", "tablas", "no hay tablas")
    def bounded(s):                                   # posiciones y líneas cuyo eje no parte de cero
        return (s.tag == "svg" and s.has_class("chart") and s.attrs.get("data-chart") != "sparks"
                and s.attrs.get("data-zero") != "1" and _tags(s, "circle"))

    dots = [n for n, page in enumerate(pages, 1) if any(bounded(s) for s in page.walk())]
    silent = [f"p.{n}" for n in dots if "escala acotada" not in _text(pages[n - 1]).casefold()]
    if dots:
        add("QE-SCALE-NOTE", "graficos", not silent, "cada gráfico de posiciones o de líneas sin base cero avisa de que su escala es acotada",
            f"sin aviso de escala en {', '.join(silent)}", "FAIL")
    else:
        na("QE-SCALE-NOTE", "graficos", "no hay gráficos de posiciones")

    drawn = [(n, page, chart_check.charts_of(page)) for n, page in enumerate(pages, 1)]
    drawn = [(n, page, charts) for n, page, charts in drawn if charts]
    marked = [(n, c) for n, _p, charts in drawn for c in charts if c["marks"] or c["type"] in ("series", "sparks")]
    if drawn:           # estructural: cómo está escrito el dibujo; el control visual se hace en el navegador
        hidden = [f"p.{n}: {w}" for n, _p, charts in drawn for c in charts for w in chart_check.structure(c)]
        hidden += chart_check.css_hides(getattr(pages, "css", ""))
        add("QE-CHART-STRUCTURE", "graficos", not hidden, "el SVG y las hojas de estilo no usan mecanismos conocidos para "
            "ocultar o tapar marcas (lectura del código: no prueba lo que se ve)", "; ".join(hidden[:5]), "FAIL")
    if not drawn:
        for ident in ("QE-GEOMETRY", "QE-LEGEND", "QE-CHART-PARITY", "QE-CHART-STRUCTURE"):
            na(ident, "graficos", "no hay gráficos")
    elif not marked:
        for ident in ("QE-GEOMETRY", "QE-LEGEND", "QE-CHART-PARITY"):
            checks.append({"id": ident, "dimension": "graficos", "result": "NOT_TESTED",
                           "detail": "las marcas de este informe no llevan su cifra (versión anterior del motor)"})
    else:
        wrong = [f"p.{n}: {w}" for n, c in marked for w in chart_check.geometry(c)]
        add("QE-GEOMETRY", "graficos", not wrong, f"{sum(len(c['marks']) for _n, c in marked)} marcas en proporción a la "
            "cifra escrita y dentro del lienzo (coordenadas declaradas: no prueba que se vean)", "; ".join(wrong[:5]), "FAIL")
        unkeyed = [f"p.{n}: {w}" for n, c in marked for w in chart_check.legend(c)]
        add("QE-LEGEND", "graficos", not unkeyed, "los colores de las marcas están en su leyenda", "; ".join(unkeyed[:5]))
        uneven = [f"p.{n}: {w}" for n, page, charts in drawn for w in chart_check.parity(charts, _text(page))]
        add("QE-CHART-PARITY", "graficos", not uneven, "los gráficos vecinos del mismo tipo se leen igual",
            "; ".join(uneven[:5]))
    return checks


# ------------------------------------------------------------------------------------------------ tipografía y retícula
_RUNNING = ("body", "action", "lead", "support")
_EQUIVALENT = ("headline", "question", "body", "action", "lead", "kicker", "table-cell", "table-head", "table-label", "foot",
               "note", "extitle", "run", "figure-label")
_CONTENT = ("question", "summary")


def _mm(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def type_profile(model: list) -> dict:
    """Menor cuerpo de cada función en cada página de contenido, con una clave que sobrevive a cambios de orden."""
    out = {}
    for page in model:
        if page["kind"] not in _CONTENT:
            continue
        name = next((e["text"] for e in page["els"] if e["role"] == "question"), None) or page["kind"]
        for el in page["els"]:
            key = f"{name[:60]}|{el['role']}"
            out[key] = min(out.get(key, el["pt"]), el["pt"])
    return out


def shrunk(before: dict, after: dict) -> list:
    return [f"«{k.split('|')[0][:30]}» {k.split('|')[1]}: {_mm(before[k])} → {_mm(after[k])} pt"
            for k in sorted(set(before) & set(after)) if after[k] < before[k] - 0.25]


def layout_checks(model) -> list:
    """Tipografía y retícula sobre el modelo medido. Los umbrales marcados como hipótesis solo avisan."""
    wanted = (("QE-HIERARCHY", "tipografia"), ("QE-TYPE-CONSISTENCY", "tipografia"), ("QE-LEADING", "tipografia"),
              ("QE-MEASURE", "tipografia"), ("QE-BREAKS", "tipografia"), ("QE-MARGINS", "composicion"),
              ("QE-COLUMNS", "composicion"))
    if model is None:
        return [{"id": i, "dimension": d, "result": "NOT_TESTED",
                 "detail": "no se pudo medir la maquetación (sin navegador local o sin respuesta del navegador)"}
                for i, d in wanted]
    found = {ident: [] for ident, _d in wanted}
    sizes, lefts = {}, []
    for number, page in enumerate(model, 1):
        if page["kind"] not in _CONTENT:
            continue
        by = {}
        for el in page["els"]:
            by.setdefault(el["role"], []).append(el["pt"])
        head = max(by.get("headline", []), default=None)
        reading = [p for role in _RUNNING + ("table-cell", "note", "foot") for p in by.get(role, [])]
        small = [p for role in ("note", "foot") for p in by.get(role, [])]
        text = [p for role in ("body", "action", "lead", "table-cell") for p in by.get(role, [])]
        if head and reading and max(reading) >= head:
            found["QE-HIERARCHY"].append(f"p.{number}: texto de {_mm(max(reading))} pt iguala o supera al titular ({_mm(head)})")
        if text and small and min(text) <= max(small):
            found["QE-HIERARCHY"].append(f"p.{number}: cuerpo o tabla ({_mm(min(text))} pt) no se distingue de pie y notas")
        classes = page["cls"].split()
        scale = "grande" if "big" in classes else "normal"
        composition = next((c for c in classes if c.startswith("comp-")), "")
        for el in page["els"]:
            if el["role"] in _EQUIVALENT and page["kind"] == "question":
                photo = next((c[4:] for c in classes if c.startswith("has-")), "")    # la banda deja otro cuerpo al titular
                family = f"{composition} {photo}".strip() if el["role"] == "headline" else "densa" if el["dense"] else ""
                sizes.setdefault((el["role"], scale, family), {}).setdefault(el["pt"], set()).add(number)
        hosts = {h["h"]: h for h in page["hosts"]}
        roles = {e["h"]: e["role"] for e in page["els"] if e["h"] >= 0}
        for el in page["els"]:
            if el["role"] in _RUNNING and el["lead"] and el["lead"] < MIN_LEADING and hosts.get(el["h"], {}).get("lines", 0) > 1:
                found["QE-LEADING"].append(f"p.{number}: interlineado {el['lead']} en «{el['text'][:24]}»")
            if el["broken"]:
                found["QE-BREAKS"].append(f"p.{number}: cifra separada de su unidad en «{el['text'][:24]}»")
        for ident, host in hosts.items():
            if roles.get(ident) in _RUNNING and host["lines"] > 1 and host["chars"] / host["lines"] > MEASURE_CHARS:
                found["QE-MEASURE"].append(f"p.{number}: {host['chars'] // host['lines']} caracteres por línea")
            if roles.get(ident) in _RUNNING + ("headline",) and host["lines"] > 1 and len(host["tail"]) == 1:
                found["QE-BREAKS"].append(f"p.{number}: última línea de una sola palabra («{host['tail'][0]}»)")
        blocks = page["blocks"]
        edges = [b[0] for name in ("run", "headline", "foot", "cbody") for b in blocks[name]]
        if edges and max(edges) - min(edges) > 0.6:
            found["QE-MARGINS"].append(f"p.{number}: bordes izquierdos separados {_mm(max(edges) - min(edges))} mm")
        if blocks["headline"] and "has-side-left" not in classes:
            lefts.append((blocks["headline"][0][0], number))
        for name in ("st", "ex", "col"):
            beside = []                              # cada bloque con su vecino de la derecha en la misma franja
            for a in blocks[name]:
                right = [b for b in blocks[name] if b[0] >= a[0] + a[2] - 0.5 and b[1] < a[1] + a[3] - 0.5
                         and a[1] < b[1] + b[3] - 0.5]       # en una rejilla, la fila de abajo no es «al lado»
                if right:
                    beside.append((a, min(right, key=lambda b: b[0])))
            gutters = [b[0] - (a[0] + a[2]) for a, b in beside]
            if any(abs(a[1] - b[1]) > 0.6 for a, b in beside):
                found["QE-COLUMNS"].append(f"p.{number}: columnas «{name}» que no empiezan a la misma altura")
            if gutters and max(gutters) - min(gutters) > 1.0:
                found["QE-COLUMNS"].append(f"p.{number}: calles desiguales ({_mm(min(gutters))} y {_mm(max(gutters))} mm)")
    for (role, scale, family), seen in sorted(sizes.items()):
        if max(seen) - min(seen) > 0.6:
            shown = ", ".join(f"{_mm(pt)} pt en p.{'/'.join(map(str, sorted(pages)[:3]))}" for pt, pages in sorted(seen.items()))
            found["QE-TYPE-CONSISTENCY"].append(f"{role} ({scale}{', ' + family if family else ''}): {shown}")
    if lefts and max(x for x, _n in lefts) - min(x for x, _n in lefts) > 1.0:
        found["QE-MARGINS"].append("el titular no arranca en la misma posición en todas las páginas")
    good = {"QE-HIERARCHY": "titular por encima del cuerpo, y cuerpo y tablas por encima de pies y notas",
            "QE-TYPE-CONSISTENCY": "los componentes equivalentes usan el mismo cuerpo",
            "QE-LEADING": "párrafos con interlineado suficiente", "QE-MEASURE": "longitud de línea dentro de lo esperado",
            "QE-BREAKS": "sin cifras separadas de su unidad ni líneas finales de una palabra",
            "QE-MARGINS": "márgenes izquierdos alineados", "QE-COLUMNS": "columnas alineadas y con calles iguales"}
    return [{"id": i, "dimension": d, "result": "WARN" if found[i] else "PASS",
             "detail": "; ".join(found[i][:5]) if found[i] else good[i]} for i, d in wanted]


def visual_check(model, pages: list) -> dict:
    """Control visual de gráficos (QE-CHART-VISIBLE): lo que el navegador deja ver, no lo que dice el código."""
    def result(state, detail):
        return {"id": "QE-CHART-VISIBLE", "dimension": "graficos", "result": state, "detail": detail}

    if not any(chart_check.charts_of(page) for page in pages):
        return result("N/A", "no hay gráficos")
    if model is None:
        return result("NOT_TESTED", "sin medición en el navegador no se sabe qué se ve de cada gráfico")
    charts = [(n, c.get("seen")) for n, page in enumerate(model, 1) for c in page["charts"]]
    hidden = [f"p.{n}: {why}" for n, seen in charts if seen for why in seen["hidden"]]
    if hidden:
        return result("FAIL", f"{len(hidden)} elemento(s) no se ven: " + "; ".join(hidden[:5]))
    if not charts or any(not seen or not seen["n"] for _n, seen in charts):
        return result("NOT_TESTED", "algún gráfico no trae marcas que el navegador pueda comprobar")
    return result("PASS", f"{sum(seen['n'] for _n, seen in charts)} marcas, líneas, claves y rótulos visibles en pantalla y con las "
                  "reglas de impresión (estilos calculados, tamaño, posición y lo que hay encima; no compara píxeles)")


def browser_checks(model, pages: list) -> list:
    wanted = (("QE-OVERLAP-CHART", "graficos"), ("QE-OVERLAP-TEXT", "composicion"), ("QE-BOUNDS", "composicion"),
              ("QE-MIN-TYPE", "tipografia"), ("QE-CONTRAST", "color"), ("QE-VOID", "espacio"), ("QE-ALIGN", "tablas"))
    if model is None:
        return [{"id": i, "dimension": d, "result": "NOT_TESTED",
                 "detail": "no se pudo medir la maquetación (sin navegador local o sin respuesta del navegador)"}
                for i, d in wanted] + [visual_check(model, pages)]
    measured = [summarize(page) for page in model]
    per = list(enumerate(measured, 1))

    def make(ident, dimension, bad, good, level="WARN"):
        return {"id": ident, "dimension": dimension, "result": level if bad else "PASS",
                "detail": "; ".join(bad[:6]) if bad else good}

    hidden = sum(m["u"] for m in measured)
    tables = any(_tags(p, "table") for p in pages)
    out = [
        make("QE-OVERLAP-CHART", "graficos", [f"p.{n}: {m['so']} cruce(s), p. ej. «{m['sx'][0]}»" for n, m in per if m["so"]],
             "ningún rótulo de gráfico pisa a otro", "FAIL"),
        make("QE-OVERLAP-TEXT", "composicion", [f"p.{n}: {m['ho']} cruce(s), p. ej. «{m['hx'][0]}»" for n, m in per if m["ho"]],
             "ningún texto pisa a otro", "FAIL"),
        make("QE-BOUNDS", "composicion", [f"p.{n}: {m['o']} texto(s) fuera de la página" for n, m in per if m["o"]],
             "todo el texto queda dentro de su página", "FAIL"),
        make("QE-MIN-TYPE", "tipografia", [f"p.{n}: {m['m']} pt" for n, m in per if m["m"] is not None and m["m"] < MIN_PT],
             f"ningún texto por debajo de {MIN_PT} pt"),
        make("QE-CONTRAST", "color", [f"p.{n}: «{m['lx'][0]}»:1 ({m['lc']})" for n, m in per if m["lc"]],
             "texto sobre fondo liso con contraste suficiente (calculado de los colores declarados, no medido en imagen)"
             + (f"; {hidden} texto(s) sobre foto o degradado sin medir" if hidden else "")),
        make("QE-VOID", "espacio", [f"p.{n}: franja vacía de {m['g']} mm" for n, m in per
                                    if _kind(pages[n - 1]) in ("question", "summary") and m["g"] > GAP_MM],
             f"ninguna franja vacía de más de {GAP_MM:.0f} mm dentro del cuerpo"),
    ]
    if tables:
        out.append(make("QE-ALIGN", "tablas", [f"p.{n}: {', '.join(m['a'])}" for n, m in per if m["a"]],
                        "cifras de cada columna con la misma alineación"))
    else:
        out.append({"id": "QE-ALIGN", "dimension": "tablas", "result": "N/A", "detail": "no hay tablas"})
    return out + [visual_check(model, pages)]


def derived_checks(claims: list) -> list:
    """Indicadores derivados: la división está comprobada; que signifique algo lo decide una persona."""
    ratios = [c for c in claims if c.get("op") == "ratio" and c.get("status") == "verified"]
    if not ratios:
        return []
    notes = [f"{c['id']}: {c['caveats'][-1]}" for c in ratios if len(c.get("caveats") or []) > 2]
    return [{"id": "QE-DERIVED", "dimension": "narrativa", "result": "REVIEW",
             "detail": f"{len(ratios)} cociente(s) calculado(s): confirme definición, alcance, población y saldo o flujo"
             + (f". {'; '.join(notes)}" if notes else "")}]


def pdf_checks(data, html_pages: int) -> list:
    if data is None:
        return [{"id": "QE-PDF", "dimension": "tecnica", "result": "NOT_TESTED", "detail": "no hay PDF"}]
    info = pdf_inspect.inspect_pdf(data)
    problems = []
    if info["page_count"] != html_pages:
        problems.append(f"{info['page_count']} páginas en el PDF y {html_pages} en el HTML")
    if len({(p["width_pt"], p["height_pt"]) for p in info["pages"]}) != 1:
        problems.append("tamaños de página distintos")
    if not info.get("lang"):
        problems.append("sin idioma declarado")
    return [{"id": "QE-PDF", "dimension": "tecnica", "result": "FAIL" if problems else "PASS",
             "detail": "; ".join(problems) or f"{info['page_count']} páginas del mismo tamaño e idioma declarado; no se "
             "certifica accesibilidad ni norma de archivo"}]


# ------------------------------------------------------------------------------------------------ naturaleza de las reglas
PROVEN = "regla comprobada"
HYPOTHESIS = "hipótesis experimental"
HUMAN_BASIS = "criterio humano"
_PROVEN_IDS = ("QE-INDEX", "QE-OVERLAP-CHART", "QE-OVERLAP-TEXT", "QE-BOUNDS", "QE-CONTRAST", "QE-SYMBOLS", "QE-RESIDUE",
               "QE-SCALE-NOTE", "QE-PDF", "QE-GEOMETRY", "QE-LEGEND", "QE-HIERARCHY", "QE-RECOMMENDATIONS", "FIT-MEASURED",
               "PHOTO-UNIQUE", "PHOTO-SURFACE", "DATA-SHOWN", "QE-CHART-STRUCTURE", "QE-CHART-VISIBLE")
NOT_IMPLEMENTED = (
    ("arquitectura", "secuencia argumental y propósito de cada página", "persona"),
    ("composicion", "equilibrio visual", "persona"),
    ("composicion", "correspondencia con una retícula de columnas declarada", "sin implementar"),
    ("tipografia", "particiones de palabra y ríos de blanco", "sin implementar"),
    ("espacio", "distinguir aire intencional de espacio desaprovechado", "persona"),
    ("fotografia", "pertinencia, calidad y encuadre como juicio", "persona"),
    ("color", "consistencia del significado de cada color entre páginas", "sin implementar"),
    ("color", "contraste de texto sobre fotografía o degradado", "sin implementar"),
    ("graficos", "idoneidad del tipo de gráfico para la pregunta", "persona"),
    ("tablas", "jerarquía y agrupación de filas", "sin implementar"),
    ("narrativa", "profundidad y utilidad para decidir", "persona"),
    ("narrativa", "definición, alcance y población de los indicadores que se comparan o dividen", "persona"),
    ("ritmo", "continuidad y facilidad de lectura", "persona"),
    ("tecnica", "accesibilidad (PDF/UA) y norma de archivo", "sin implementar"),
)


def classify(checks: list) -> dict:
    """Separa lo ejecutado, lo confirmado, los indicios, lo no probado y lo que no existe."""
    for check in checks:
        check["basis"] = PROVEN if check["id"] in _PROVEN_IDS else HUMAN_BASIS if check["result"] == "REVIEW" else HYPOTHESIS
    by = {state: [c["id"] for c in checks if c["result"] == state] for state in ("PASS", "WARN", "FAIL", "NOT_TESTED", "N/A")}
    return {"executed": len(by["PASS"]) + len(by["WARN"]) + len(by["FAIL"]), "pass": len(by["PASS"]),
            "warn": len(by["WARN"]), "fail": len(by["FAIL"]), "not_tested": by["NOT_TESTED"], "not_applicable": by["N/A"],
            "not_implemented": [{"dimension": d, "name": n, "judge": j} for d, n, j in NOT_IMPLEMENTED],
            "human_review": [c["id"] for c in checks if c["result"] == "REVIEW"],
            "confirmed_defects": [c["id"] for c in checks if c["result"] == "FAIL" and c["basis"] == PROVEN],
            "to_review": [c["id"] for c in checks if c["result"] == "WARN"
                          or (c["result"] == "FAIL" and c["basis"] != PROVEN)]}


# ------------------------------------------------------------------------------------------------ puntuación
def weighted(scores: dict) -> dict:
    """scores: {dimensión: 0..100 | None}. Solo pesa lo inspeccionado; informa cuánto peso quedó sin mirar."""
    seen = [(w, scores[name]) for name, w in DIMENSIONS if scores.get(name) is not None]
    total = sum(w for w, _s in seen)
    return {"score": round(sum(w * s for w, s in seen) / total, 1) if total else None, "coverage_pct": total,
            "dimensions": {name: (round(scores[name], 1) if scores.get(name) is not None else "NOT_TESTED")
                           for name, _w in DIMENSIONS}}


def technical_score(checks: list) -> dict:
    by = {}
    for check in checks:
        if check["result"] in POINTS:
            by.setdefault(check["dimension"], []).append(POINTS[check["result"]])
    return weighted({name: sum(v) / len(v) for name, v in by.items()})


def assisted_score(assessment: dict) -> dict:
    """Valoración humana o de un agente. Sin evidencia no hay nota; lo no mirado no se inventa."""
    names = [n for n, _w in DIMENSIONS]
    assessor = assessment.get("assessor")
    if assessor not in ("persona", "agente"):
        raise ValueError("`assessor` debe ser «persona» o «agente»")
    scores = {}
    for name, item in (assessment.get("dimensions") or {}).items():
        if name not in names:
            raise ValueError(f"dimensión desconocida: {name}")
        value = item.get("score")
        if value in ("NOT_TESTED", "NOT_APPLICABLE", None):
            continue
        if not isinstance(value, (int, float)) or not 0 <= value <= 100:
            raise ValueError(f"{name}: la nota va de 0 a 100")
        if not str(item.get("evidence") or "").strip():
            raise ValueError(f"{name}: toda nota necesita evidencia")
        scores[name] = float(value)
    out = weighted(scores)
    out.update(assessor=assessor, independent=assessor == "persona" and not assessment.get("built_it", False),
               nature="valoración subjetiva; no sustituye la aprobación del propietario")
    return out


_DEFAULT_MEASURE = layout_probe.measure
# Controles que solo existen si el navegador dibujó el informe: con ellos se resume la medición visual.
_VISUAL = ("QE-OVERLAP-CHART", "QE-OVERLAP-TEXT", "QE-BOUNDS", "QE-CHART-VISIBLE")


def visual_state(checks: list, measured: bool, via, reason: str) -> dict:
    """`result`: PASS (medido y sin defectos visuales), FAIL (medido, con alguno) o NOT_TESTED (no medido, o algún gráfico
    sin comprobar). NOT_TESTED nunca vale como aprobación técnica completa."""
    states = {c["id"]: c["result"] for c in checks if c["id"] in _VISUAL}
    failed = [i for i, state in states.items() if state == "FAIL"]
    result = "FAIL" if failed else "NOT_TESTED" if not measured or "NOT_TESTED" in states.values() else "PASS"
    return {"result": result, "via": via, "reason": reason, "failed": failed, "complete": result == "PASS",
            "meaning": "medido en el navegador local; no incluye contraste sobre fotografía ni juicio humano"}


def inspect(out_dir: str, assessment: dict | None = None, measure=_DEFAULT_MEASURE) -> dict:
    with open(os.path.join(out_dir, "report.html"), encoding="utf-8") as fh:
        doc = fh.read()
    pages = pages_of(doc)
    via, reason = None, "medición no pedida"
    if measure is _DEFAULT_MEASURE:
        detail = layout_probe.measure_detail(doc)
        model, via, reason = detail["model"], detail["via"], detail["reason"]
    else:
        model = measure(doc) if measure else None
        if measure:
            reason = "" if model is not None else "la medición no devolvió modelo"
    if model is not None and len(model) != len(pages):
        model, reason = None, "el modelo medido no tiene las mismas páginas que el documento"
    checks = static_checks(pages) + browser_checks(model, pages) + layout_checks(model)
    pdf_path = os.path.join(out_dir, "report.pdf")
    pdf = None
    if os.path.isfile(pdf_path):
        with open(pdf_path, "rb") as fh:
            pdf = fh.read()
    checks += pdf_checks(pdf, len(pages))
    gate, earlier = [], os.path.join(out_dir, "acceptance-report.json")
    if os.path.isfile(earlier):
        with open(earlier, encoding="utf-8") as fh:
            record_of_run = json.load(fh)
        previous = record_of_run.get("checks") or []
        checks += derived_checks(record_of_run.get("claims") or [])
        gate = [c["id"] for c in previous if c["id"] in INTEGRITY and c["result"] == "FAIL"]
        checks += [{"id": c["id"], "dimension": REUSED[c["id"]], "result": c["result"], "detail": c["detail"]}
                   for c in previous if c["id"] in REUSED]
        integrity_state = "FAIL" if gate else "PASS"
    else:
        integrity_state = "NOT_TESTED"
    record = os.path.join(out_dir, "quality-report.json")
    history = []
    if os.path.isfile(record):
        with open(record, encoding="utf-8") as fh:
            history = json.load(fh).get("history") or []
    seen = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    if history and history[-1].get("report") == seen:           # volver a mirar el mismo documento no es un ciclo
        history.pop()
    profile = type_profile(model) if model is not None else None
    previous_profile = next((h["type"] for h in reversed(history) if h.get("type")), None)
    if profile is None or previous_profile is None:
        checks.append({"id": "QE-SHRINK", "dimension": "tipografia", "result": "N/A" if model is not None else "NOT_TESTED",
                       "detail": "no hay una versión anterior medida con la que comparar el cuerpo"})
    else:
        smaller = shrunk(previous_profile, profile)
        checks.append({"id": "QE-SHRINK", "dimension": "tipografia", "result": "WARN" if smaller else "PASS",
                       "detail": "; ".join(smaller[:5]) or "ningún texto quedó más pequeño que en el ciclo anterior"})
    controls = classify(checks)
    open_items = [c["id"] for c in checks if c["result"] in ("FAIL", "WARN")]
    history.append({"cycle": len(history) + 1, "report": seen, "open": open_items, "type": profile})
    report = {
        "status": "INTEGRITY_FAILED" if gate else "inspected",
        "integrity": {"result": integrity_state, "failed": gate},
        "technical": dict(technical_score(checks), nature="puntuación de los controles ejecutados; no mide estética y 100 "
                          "no significa calidad perfecta: solo que ninguno saltó"),
        "controls": controls,
        "assisted": assisted_score(assessment) if assessment else {"score": None, "note": "sin valoración"},
        "visual_measurement": visual_state(checks, model is not None, via, reason),
        "cycle": len(history), "cycle_limit_reached": len(history) >= MAX_CYCLES,
        "history": history, "checks": checks, "approved": False,
    }
    if gate:                       # la integridad es condición: sin ella no hay nota que mostrar
        report["technical"]["score"] = None
        report["assisted"]["score"] = None
    with open(record, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    return report


def summary(report: dict) -> str:
    tech, controls = report["technical"], report["controls"]
    lines = [f"ciclo {report['cycle']} de {MAX_CYCLES} · integridad {report['integrity']['result']} · no aprueba el informe",
             f"  controles ejecutados: {controls['executed']} ({controls['pass']} PASS, {controls['warn']} WARN, "
             f"{controls['fail']} FAIL) · puntuación de controles {tech['score']} · dimensiones con algún control "
             f"{tech['coverage_pct']} %",
             f"  defectos confirmados: {len(controls['confirmed_defects'])} · indicios por revisar: "
             f"{len(controls['to_review'])} · no probados: {len(controls['not_tested'])} · criterios sin control "
             f"automático: {len(controls['not_implemented'])} · para una persona: {len(controls['human_review'])} · "
             "valoración editorial: "
             f"{report['assisted'].get('score') if report['assisted'].get('score') is not None else 'sin valorar'}"]
    visual = report.get("visual_measurement") or {"result": "NOT_TESTED", "via": None, "reason": ""}
    lines.append(f"  medición visual: {visual['result']}" + (f" (vía {visual['via']})" if visual["via"] else "")
                 + (" · sin ella la revisión técnica está incompleta: " + (visual["reason"] or "hay gráficos sin comprobar")
                    if visual["result"] == "NOT_TESTED" else ""))
    lines += [f"  {c['result']:10} {c['id']:20} {c['detail'][:150]}" for c in report["checks"] if c["result"] != "PASS"]
    if report["cycle_limit_reached"]:
        lines.append("  Límite de ciclos automáticos: documente lo que quede y pida decisión a la persona.")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("out")
    parser.add_argument("--assessment")
    args = parser.parse_args(argv)
    try:
        assessment = None
        if args.assessment:
            with open(args.assessment, encoding="utf-8-sig") as fh:
                assessment = json.load(fh)
        report = inspect(args.out, assessment)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    print(summary(report))
    return 2 if report["status"] == "INTEGRITY_FAILED" else 0


if __name__ == "__main__":
    sys.exit(main())
