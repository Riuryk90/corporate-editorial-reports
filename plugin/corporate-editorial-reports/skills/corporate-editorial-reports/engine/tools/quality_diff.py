#!/usr/bin/env python3
"""Auditoría editorial diferencial entre dos versiones de un informe (**[EXPERIMENTAL]**, CER-QUALITY-01-R1).

Compara lo que se lee y dónde está, no píxeles: cuerpos y jerarquía, márgenes, superposiciones, contraste, huecos, cifras,
fuentes, avisos, gráficos, tablas y encuadres. Cada diferencia se clasifica como regresión, mejora, intencional (solo si se
declara), revisión humana o informativa. No decide si la versión nueva es buena: señala qué cambió y qué puede haber empeorado.

Uso: python quality_diff.py CARPETA_ANTES CARPETA_DESPUES [--expected cambios.json] [--out diferencial.json]
Salida: 0 sin regresiones · 1 hay regresiones · 3 no se pudo comparar.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # con `-I` la carpeta del guion no entra sola

import chart_check
import integrity
import layout_probe

REGRESSION, BETTER, INTENDED, HUMAN, INFO = "regresion", "mejora", "intencional", "revision_humana", "informativo"
TYPE_STEP = 0.25            # pt: por debajo es redondeo
EDGE_MM = 1.0
VOID_MM = 5.0
VOID_LIMIT_MM = 38.0
AREA_SHARE = 0.15           # hipótesis: perder más de esta parte de un gráfico merece una mirada
SUBJECT_SHARE = 0.05
_FIGURE = re.compile(r"(?<![\w.,])[(+\u2212-]?\d[\d.]*(?:,\d+)?\)?(?:[\u00a0\u202f][^\s.,;:)\u00a0\u202f]+)?")
_WARNINGS = ("BORRADOR", "Cifras no verificadas", "por revisar", "pendiente de revisión", "escala acotada",
             "no atribuye", "uso privado", "datos sintéticos")


def _raw(node) -> str:
    """Texto visible conservando los espacios duros que unen cifra y unidad."""
    out = []

    def walk(n):
        for kid in n.kids:
            if isinstance(kid, str):
                out.append(kid)
            elif kid.tag not in ("style", "script", "title", "desc", "img"):
                walk(kid)
                if kid.tag in ("p", "li", "tr", "td", "th", "h1", "h2", "h3", "div", "text", "span"):
                    out.append(" ")
    walk(node)
    return re.sub(r"[ \t\r\n]+", " ", "".join(out)).strip()


def _cls(node, name: str) -> list:
    return [n for n in node.walk() if n.has_class(name)]


def read(folder: str, measure=layout_probe.measure) -> dict:
    """Lo que se necesita de una versión: documento, páginas leídas y modelo medido (o None)."""
    with open(os.path.join(folder, "report.html"), encoding="utf-8") as fh:
        doc = fh.read()
    nodes = [n for n in integrity.parse(doc).walk() if n.tag == "section" and n.has_class("page")]
    if not nodes:
        raise ValueError(f"{folder}: report.html no tiene páginas")
    model = measure(doc) if measure else None
    if model is not None and len(model) != len(nodes):
        model = None
    subjects, record = {}, os.path.join(folder, "photo-selection.json")
    if os.path.isfile(record):
        with open(record, encoding="utf-8") as fh:
            for item in (json.load(fh).get("assigned") or {}).values():
                if item.get("subject_kept") is not None:
                    subjects[(item.get("photo"), item.get("slot"))] = item["subject_kept"]
    pages = []
    for number, node in enumerate(nodes, 1):
        head = _cls(node, "headline") + _cls(node, "sumh")
        question = _cls(node, "question")
        measured = model[number - 1] if model else None
        pages.append({
            "n": number, "kind": node.attrs.get("data-kind") or "", "question": _raw(question[0]) if question else "",
            "headline": re.sub(r"\s*\u25c7.*$", "", _raw(head[0])) if head else "",
            "text": _raw(node), "body": " ".join(_raw(n) for n in _cls(node, "cbody") + _cls(node, "panel-text")),
            "notes": [_raw(n) for n in _cls(node, "exnote") + _cls(node, "foot") + _cls(node, "legend")],
            "statements": [_raw(n) for n in node.walk() if n.attrs.get("data-statement")],
            "rows": sum(1 for n in node.walk() if n.tag == "tr"),
            "cells": [_raw(n) for n in node.walk() if n.tag == "td"],
            "charts": chart_check.charts_of(node),
            "photos": [n.attrs.get("data-photo") or "" for n in node.walk() if n.tag == "figure" and n.has_class("ph")],
            "slots": {n.attrs.get("data-photo") or "": next((c for c in (n.attrs.get("class") or "").split() if c != "ph"), "")
                      for n in node.walk() if n.tag == "figure" and n.has_class("ph")},
            "model": measured})
    sources = set()
    for page in pages:
        for note in page["notes"]:
            found = re.search(r"Fuente: (.*?)\. (?:Cifras|$)", note)
            if found:
                sources.update(s.strip() for s in found.group(1).split(";"))
    css = chart_check.css_hides("\n".join(k for n in integrity.parse(doc).walk() if n.tag == "style"
                                          for k in n.kids if isinstance(k, str))) if any(p["charts"] for p in pages) else []
    return {"folder": folder, "pages": pages, "sources": sources, "subjects": subjects, "measured": model is not None,
            "css_hides": css}


def match(before: list, after: list) -> list:
    """[(antes | None, después | None)]: por pregunta, luego titular, luego tipo de página."""
    pairs, free = [], list(after)
    for page in before:
        found = None
        for test in (lambda q: page["question"] and q["question"] == page["question"],
                     lambda q: page["headline"] and q["headline"] == page["headline"],
                     lambda q: not page["question"] and q["kind"] == page["kind"]):
            found = next((q for q in free if test(q)), None)
            if found:
                free.remove(found)
                break
        pairs.append((page, found))
    return pairs + [(None, q) for q in free]


def _mm(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def _by_role(model) -> dict:
    out = {}
    for el in model["els"]:
        out.setdefault(el["role"], []).append(el)
    return out


def _layout(a, b, add) -> None:
    before, after = a["model"], b["model"]
    old, new = _by_role(before), _by_role(after)
    for role in sorted(set(old) & set(new)):
        if role in ("mark",):
            continue
        # un mismo texto puede salir varias veces con cuerpos distintos (una leyenda y un rótulo): se emparejan por tamaño
        sizes = [{}, {}]
        for side, roles in zip(sizes, (old, new)):
            for el in roles[role]:
                side.setdefault(el["text"], []).append(el["pt"])
        same = []
        for t in sizes[0]:
            if t not in sizes[1]:
                continue
            was, now = sorted(sizes[0][t]), sorted(sizes[1][t])
            # si el texto sale más o menos veces que antes, no se sabe cuál es cuál: solo cuenta que baje el menor
            same += [(p, q, t) for p, q in (zip(was, now) if len(was) == len(now) else [(was[0], now[0])])]
        down = [(p, q, t) for p, q, t in same if q < p - TYPE_STEP]
        up = [(p, q, t) for p, q, t in same if q > p + TYPE_STEP]
        low_old, low_new = min(el["pt"] for el in old[role]), min(el["pt"] for el in new[role])
        if down:
            add("D-TYPE", REGRESSION, f"{role}: {_mm(down[0][0])} → {_mm(down[0][1])} pt en {len(down)} texto(s) iguales, "
                                      f"p. ej. «{down[0][2][:28]}»")
        elif low_new < low_old - TYPE_STEP:
            add("D-TYPE", REGRESSION, f"{role}: el menor cuerpo baja de {_mm(low_old)} a {_mm(low_new)} pt")
        elif up:
            add("D-TYPE", INFO, f"{role}: {_mm(up[0][0])} → {_mm(up[0][1])} pt")

    def lead(roles):
        head = max((e["pt"] for e in roles.get("headline", [])), default=None)
        rest = max((e["pt"] for r in ("body", "action", "lead", "table-cell") for e in roles.get(r, [])), default=None)
        return head / rest if head and rest else None
    was, now = lead(old), lead(new)
    if was and now:
        if was > 1 >= now:
            add("D-HIERARCHY", REGRESSION, "el titular deja de ser mayor que el texto de la página")
        elif now < was * 0.85:
            add("D-HIERARCHY", HUMAN, f"el titular pasa de {_mm(was)} a {_mm(now)} veces el texto")

    for name in ("run", "headline", "foot", "cbody"):
        p, q = before["blocks"].get(name) or [], after["blocks"].get(name) or []
        if p and q and abs(p[0][0] - q[0][0]) > EDGE_MM:
            add("D-MARGINS", HUMAN, f"«{name}» se mueve de {_mm(p[0][0])} a {_mm(q[0][0])} mm del borde izquierdo")
        if name == "cbody" and p and q and abs(p[0][2] - q[0][2]) > 3:
            add("D-MARGINS", HUMAN, f"la caja de texto pasa de {_mm(p[0][2])} a {_mm(q[0][2])} mm de ancho")

    for code, found, label in (("D-OVERLAP", layout_probe.overlaps, "textos superpuestos"),
                               ("D-OVERFLOW", layout_probe.outside, "textos fuera de la página")):
        x, y = len(found(before)), len(found(after))
        if y != x:
            add(code, REGRESSION if y > x else BETTER, f"{label}: {x} → {y}")
    weak = lambda model: {e["text"] for e in model["els"] if layout_probe.low_contrast(e)}
    for text in sorted(weak(after) - weak(before))[:3]:
        add("D-CONTRAST", REGRESSION, f"«{text[:30]}» deja de tener contraste suficiente")
    fixed = weak(before) - weak(after)
    if fixed:
        add("D-CONTRAST", BETTER, f"{len(fixed)} texto(s) recuperan contraste")

    x, y = before["gap"], after["gap"]
    if y - x > VOID_MM:
        add("D-VOID", REGRESSION if x <= VOID_LIMIT_MM < y else HUMAN, f"la mayor franja vacía crece de {x} a {y} mm")
    elif x - y > VOID_MM:
        add("D-VOID", BETTER, f"la mayor franja vacía baja de {x} a {y} mm")

    boxes = lambda model: [c["box"][2] * c["box"][3] for c in model["charts"]]
    p, q = sum(boxes(before)), sum(boxes(after))
    if p and q and len(boxes(before)) == len(boxes(after)):
        if q < p * (1 - AREA_SHARE):
            add("D-CHART", HUMAN, f"los gráficos pierden {round(100 * (1 - q / p))} % de superficie")
        elif q > p * (1 + AREA_SHARE):
            add("D-CHART", INFO, f"los gráficos ganan {round(100 * (q / p - 1))} % de superficie")

    shots = lambda model: {f["id"]: f["box"] for f in model["photos"]}
    for ident, box in shots(before).items():
        other = shots(after).get(ident)
        if other and box[3] and other[3] and abs((other[2] / other[3]) / (box[2] / box[3]) - 1) > 0.1:
            add("D-PHOTO", HUMAN, f"{ident}: cambia la proporción del recorte; revise el sujeto")


def _content(a, b, add) -> None:
    for note in a["notes"]:
        for warning in _WARNINGS:
            if warning.lower() in note.lower() and warning.lower() not in b["text"].lower():
                add("D-CONTENT", REGRESSION, f"desaparece el aviso «{warning}»")
    for note in a["notes"]:
        if not note.startswith("Fuente") and note not in b["text"]:
            add("D-CONTENT", HUMAN, f"cambia o desaparece la nota «{note[:60]}»")
    for text in a["statements"]:
        if text not in b["statements"]:
            add("D-CONTENT", HUMAN, f"frase retirada o cambiada: «{text[:60]}»")
    for text in b["statements"]:
        if text not in a["statements"]:
            add("D-CONTENT", INFO, f"frase nueva o cambiada: «{text[:60]}»")

    if b["rows"] < a["rows"] or len(b["cells"]) < len(a["cells"]):
        add("D-TABLE", REGRESSION, f"la tabla pasa de {a['rows']} filas y {len(a['cells'])} celdas a {b['rows']} y "
                                   f"{len(b['cells'])}")

    kinds = lambda page: sorted(c["type"] for c in page["charts"])
    marks = lambda page: sum(len(c["marks"]) for c in page["charts"])
    if len(b["charts"]) < len(a["charts"]):
        add("D-CHART", REGRESSION, f"de {len(a['charts'])} gráfico(s) a {len(b['charts'])}")
    elif all(kinds(a)) and kinds(a) != kinds(b):
        add("D-CHART", HUMAN, f"cambia la forma del gráfico: {', '.join(kinds(a))} → {', '.join(kinds(b))}")
    if marks(a) and marks(b) < marks(a):
        add("D-CHART", REGRESSION, f"el gráfico pasa de {marks(a)} a {marks(b)} marcas de datos")
    wrong = lambda page: {w for c in page["charts"] if c["marks"] for w in chart_check.geometry(c)}
    for problem in sorted(wrong(b) - wrong(a))[:3]:
        add("D-GEOMETRY", REGRESSION, problem)
    masked = lambda page: {w for c in page["charts"] for w in chart_check.structure(c)}
    unseen = lambda page: {w for c in (page["model"] or {}).get("charts", []) for w in c.get("seen", {}).get("hidden", [])}
    for problem in sorted((masked(b) - masked(a)) | (unseen(b) - unseen(a)))[:3]:
        add("D-VISIBILITY", REGRESSION, problem)

    for ident in a["photos"]:
        if ident not in b["photos"]:
            add("D-PHOTO", HUMAN, f"se retira la fotografía {ident}")
    for ident in b["photos"]:
        if ident not in a["photos"]:
            add("D-PHOTO", HUMAN, f"entra la fotografía {ident}")


def compare(before: dict, after: dict, expected: list | None = None) -> dict:
    """Diferencias clasificadas entre dos versiones ya leídas con `read`."""
    findings = []

    def adder(a, b):
        def add(code, kind, detail):
            item = {"code": code, "class": kind, "page_before": a and a["n"], "page_after": b and b["n"], "detail": detail}
            if item not in findings:
                findings.append(item)
        return add

    measured = before["measured"] and after["measured"]
    for a, b in match(before["pages"], after["pages"]):
        add = adder(a, b)
        if b is None:
            add("D-PAGE", REGRESSION, f"desaparece la página «{a['headline'] or a['kind']}»")
        elif a is None:
            add("D-PAGE", HUMAN, f"página nueva «{b['headline'] or b['kind']}»")
        else:
            _content(a, b, add)
            if measured:
                _layout(a, b, add)

    # pérdidas de todo el documento: una cifra que cambia de página no se ha perdido
    figures = lambda doc: {m.group(0) for page in doc["pages"] for m in _FIGURE.finditer(page["body"])} \
        | {c["marks"][i]["t"] for page in doc["pages"] for c in page["charts"] for i in range(len(c["marks"]))}
    shown = " ".join(page["text"] for page in after["pages"])
    add = adder(None, None)
    for figure in sorted(figures(before) - figures(after)):
        if figure not in shown:
            add("D-DATA", REGRESSION, f"la cifra «{figure}» ya no está en el informe")
    for source in sorted(before["sources"] - after["sources"]):
        add("D-SOURCE", REGRESSION, f"se pierde la fuente «{source}»")
    for rule in sorted(set(after.get("css_hides") or []) - set(before.get("css_hides") or []))[:3]:
        add("D-VISIBILITY", REGRESSION, rule)
    for key, kept in before["subjects"].items():
        now = after["subjects"].get(key)
        if now is not None and now < kept - SUBJECT_SHARE:
            add("D-PHOTO", REGRESSION, f"{key[0]} ({key[1]}): el sujeto visible baja de {kept:.0%} a {now:.0%}")

    unused = []
    flat = lambda text: re.sub(r"[\u00a0\u202f]", " ", text)          # quien declara escribe espacios corrientes
    for wanted in expected or []:
        if not str(wanted.get("reason") or "").strip() or not wanted.get("code"):
            raise ValueError("cada cambio esperado necesita `code` y `reason`")
        hit = False
        for item in findings:
            if item["code"] == wanted["code"] and wanted.get("page", item["page_after"]) == item["page_after"] \
                    and flat(wanted.get("contains", "")) in flat(item["detail"]):
                hit = True
                item["reason"] = wanted["reason"]
                # perder datos, fuentes o avisos no se da por bueno con declararlo: lo mira una persona
                lost = item["code"] in ("D-DATA", "D-SOURCE") or "desaparece el aviso" in item["detail"]
                item["class"] = HUMAN if lost and item["class"] == REGRESSION else \
                    INTENDED if item["class"] in (REGRESSION, HUMAN) else item["class"]
        if not hit:
            unused.append(wanted)
    totals = {kind: sum(1 for f in findings if f["class"] == kind) for kind in (REGRESSION, BETTER, INTENDED, HUMAN, INFO)}
    not_tested = [] if measured else ["D-TYPE", "D-HIERARCHY", "D-MARGINS", "D-OVERLAP", "D-OVERFLOW", "D-CONTRAST", "D-VOID"]
    if not measured and any(page["charts"] for page in before["pages"] + after["pages"]):
        not_tested.append("D-VISIBILITY (visual)")
    return {"before": os.path.basename(os.path.normpath(before["folder"])),
            "after": os.path.basename(os.path.normpath(after["folder"])), "totals": totals, "not_tested": not_tested,
            "unused_expected": unused, "findings": findings,
            "note": "compara contenido y geometría; no juzga si la versión nueva es mejor como informe"}


def summary(report: dict) -> str:
    totals = report["totals"]
    lines = [f"regresiones {totals[REGRESSION]} · mejoras {totals[BETTER]} · intencionales {totals[INTENDED]} · "
             f"revisión humana {totals[HUMAN]} · informativas {totals[INFO]}"]
    if report["not_tested"]:
        lines.append(f"  NOT_TESTED (sin medición de maquetación; no significa que no haya cambios): "
                     f"{', '.join(report['not_tested'])}")
    for kind in (REGRESSION, HUMAN):
        lines += [f"  {kind:16} {f['code']:12} p.{f['page_after'] or f['page_before'] or '—'}  {f['detail'][:140]}"
                  for f in report["findings"] if f["class"] == kind]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--expected")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    try:
        expected = None
        if args.expected:
            with open(args.expected, encoding="utf-8-sig") as fh:
                expected = json.load(fh)
        report = compare(read(args.before), read(args.after), expected)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(summary(report))
    return 1 if report["totals"][REGRESSION] else 0


if __name__ == "__main__":
    sys.exit(main())
