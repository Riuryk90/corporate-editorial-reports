#!/usr/bin/env python3
"""Integridad de extremo a extremo: entrada → modelo semántico → plan → HTML → PDF.

**[EXPERIMENTAL] · CER-MACRO-02.** Dos comprobaciones distintas, que no se sustituyen entre sí:

1. **Conservación semántica** (`conservation`): lee el **texto visible** del HTML (no los atributos `data-*`, salvo como
   ancla para localizar cada bloque) y lo compara con el modelo semántico y con la entrada: cifras (con su redondeo
   autorizado), signo, unidad, período, etiquetas, estados de evidencia, limitaciones, textos, totales, fuentes y
   páginas. Detecta un error de composición o una sustitución visible.
2. **Re-derivación** (`verify`): vuelve a construir el informe desde las mismas entradas y exige que el HTML y el plan
   del directorio sean idénticos byte a byte; si hay PDF, que su informe cite ese HTML, que su huella coincida y que las
   comprobaciones HTML↔PDF vuelvan a pasar. Detecta manipulación o intercambio de archivos entre etapas.

Límites: no verifica la veracidad de las fuentes; la conservación no mide geometría (alturas de barras, posiciones); no
protege frente a quien pueda alterar a la vez el código, las entradas y este verificador; no aprueba informes.

Uso: integrity.py verify DIR ENTRADA [--directives F] [--presentation F] [--identity F] [--editorial E] [--photos F]
     [--benchmark F] [--pdf-dir DIR]
Salida: JSON. Código 0 sin diferencias; 1 con diferencias; 3 error de lectura o uso; 4 error interno.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from html.parser import HTMLParser

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:  # con `python -I` el directorio del script no entra en sys.path
    sys.path.insert(0, _HERE)

import layout_html as lh  # noqa: E402
import number_policy  # noqa: E402

VERIFIER = {"name": "integrity", "version": "0.1.0", "status": "experimental"}
_VOID = {"meta", "br", "hr", "img", "input", "link", "line", "circle", "rect", "polyline"}
_HIDDEN = {"style", "script", "title", "desc"}
_NUM = r"(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)"
_QTY = re.compile(r"(\()?([+\u2212-])?(<)?(" + _NUM + r")(\))?(?:\s*(.*))?$")


# ------------------------------------------------------------------ árbol de texto visible
class Node:
    __slots__ = ("tag", "attrs", "kids")

    def __init__(self, tag, attrs):
        self.tag, self.attrs, self.kids = tag, attrs, []

    def has_class(self, name):
        return name in (self.attrs.get("class") or "").split()

    def walk(self):
        yield self
        for k in self.kids:
            if isinstance(k, Node):
                yield from k.walk()

    def find(self, tag=None, cls=None, **attrs):
        for n in self.walk():
            if (tag is None or n.tag == tag) and (cls is None or n.has_class(cls)) \
                    and all(n.attrs.get(k.replace("_", "-")) == v for k, v in attrs.items()):
                yield n

    def first(self, *a, **k):
        return next(self.find(*a, **k), None)

    def raw(self, skip=()):
        if self.tag in _HIDDEN or any(self.has_class(c) for c in skip):
            return ""
        return " ".join(k if isinstance(k, str) else k.raw(skip) for k in self.kids)

    def text(self, skip=()):
        return norm(self.raw(skip))


class _Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: (v or "") for k, v in attrs})
        self.stack[-1].kids.append(node)
        if tag not in _VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].kids.append(Node(tag, {k: (v or "") for k, v in attrs}))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].kids.append(data)


def parse(html: str) -> Node:
    p = _Tree()
    p.feed(html)
    p.close()
    return p.root


def norm(text) -> str:
    """Espacios no separables y saltos → un espacio; guion no separable → guion."""
    return " ".join(str(text).replace("\u2011", "-").split())


def squash(text) -> str:
    return "".join(norm(text).split())


# ------------------------------------------------------------------ cifras
def _decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def parse_quantity(text):
    """(signo_negativo, menor_que, número, decimales, unidad) de una cifra presentada en es-CL, o None."""
    m = _QTY.match(norm(text))
    if not m:
        return None
    paren, sign, lt, num, close, unit = m.groups()
    if bool(paren) != bool(close):
        return None
    plain = num.replace(".", "").replace(",", ".")
    decimals = len(plain.split(".")[1]) if "." in plain else 0
    return (bool(paren) or sign in ("\u2212", "-"), bool(lt), Decimal(plain), decimals, norm(unit or ""))


class _Check:
    def __init__(self, presentation):
        self.pres, self.findings = presentation, []

    def fail(self, code, where, expected=None, found=None):
        self.findings.append({"code": code, "severity": "ERROR", "where": where,
                              "expected": None if expected is None else str(expected)[:160],
                              "found": None if found is None else str(found)[:160]})

    def quantity(self, shown, value, unit, where, code="INT-VALUE", *, with_unit=True):
        """La cifra visible representa `value` (redondeo de mitad hacia arriba a los decimales mostrados, nunca menos que
        los de la política), con el mismo signo y la misma unidad."""
        q, v = parse_quantity(shown), _decimal(value)
        if q is None or v is None:
            self.fail(code, where, f"{value} {unit or ''}".strip(), shown)
            return False
        negative, lt, number, decimals, shown_unit = q
        floor = 0
        if isinstance(unit, str) and unit.strip():
            floor = min(self.pres.decimals_for([(str(value), unit, None)]), 12)
        step = Decimal(1).scaleb(-decimals)
        rounded = number_policy.quantized(v.copy_abs(), step)
        ok = (v != 0 and rounded == 0 and number == step) if lt else rounded == number
        ok = ok and decimals >= floor and negative == (v < 0)
        if ok and with_unit and unit:
            ok = shown_unit == norm(unit)
        if ok and not with_unit:
            ok = shown_unit == ""
        if not ok:
            self.fail(code, where, f"{value} {unit or ''}".strip(), shown)
        return ok

    def contains(self, haystack, needle, where, code):
        if needle is None or squash(needle) == "":
            return True
        if squash(needle) not in squash(haystack):
            self.fail(code, where, needle, haystack)
            return False
        return True


def _value_strings(text):
    """Cifras con unidad entre paréntesis de una línea «Base: X (v u) · Actual: Y (v u)», en orden."""
    return re.findall(r"\((?:[^()]|\([^()]*\))*\)", text)


# ------------------------------------------------------------------ bloques
def _expected_label(m, audit):
    if m.get("kind") == "change":
        return ((m.get("compares") or {}).get("current") or {}).get("label") or m.get("id")
    if m.get("label"):
        return m["label"]
    if m.get("kind") == "aggregate" and not audit:
        return None  # «Suma de n datos»: rótulo genérico del motor, sin identificador
    return m.get("id")


def _check_member(ck, card, m, audit):
    where = f"cifra {m.get('id')}"
    unit = m.get("unit")
    label = _expected_label(m, audit)
    lbl = card.first(cls="lbl")
    if label is not None and (lbl is None or lbl.text() != norm(label)):
        ck.fail("INT-LABEL", where, label, lbl.text() if lbl else None)
    val = card.first(cls="val")
    if val is None:
        ck.fail("INT-VALUE", where, m.get("value"), None)
        return
    if m.get("value") is None:
        head = lh.LABELS["disputed"] if m.get("value_status") == "contested" else lh.LABELS["unconfirmed"]
        ck.contains(val.text(), head, where, "INT-STATE")
        if m.get("declared") is not None:
            prefix = norm(lh.LABELS["declared"]) + ":"
            line = next((s.text() for s in card.find(cls="sub") if s.text().startswith(prefix)), None)
            if line is None:
                ck.fail("INT-VALUE", where, m["declared"], None)
            else:
                ck.quantity(line[len(prefix):], m["declared"], unit, where)
    else:
        ck.quantity(val.text(), m["value"], unit, where)
    if m.get("kind") == "change":
        cmp = m.get("compares") or {}
        ref, cur = cmp.get("reference") or {}, cmp.get("current") or {}
        if ref.get("value") is not None and cur.get("value") is not None:
            lead = f'{norm(lh.LABELS["base"])}:'  # el motor clásico no marca la línea con clase propia
            text = next((t for t in (n.text() for n in card.find(cls="sub")) if t.startswith(lead)), "")
            ck.contains(text, ref.get("label"), where, "INT-LABEL")
            ck.contains(text, cur.get("label"), where, "INT-LABEL")
            prefix = f'{norm(lh.LABELS["base"])}:'
            mid = f'· {norm(lh.LABELS["current"])}:'
            if not text.startswith(prefix) or mid not in text:
                ck.fail("INT-COMPARISON", where, "Base · Actual", text)
            else:
                left, right = text[len(prefix):].split(mid, 1)
                for part, side in ((left, ref), (right, cur)):
                    rest = part.strip()
                    name = norm(side.get("label"))
                    rest = rest[len(name):].strip() if rest.startswith(name) else rest
                    if rest.startswith("(") and rest.endswith(")") and not re.match(r"^\(" + _NUM + r"\)\s", rest):
                        rest = rest[1:-1]  # «(3,1 %)»; un negativo ya viene como «(3,1) %»
                    ck.quantity(rest, side["value"], side.get("unit"), where, "INT-COMPARISON")
    elif m.get("period"):
        ck.contains(card.text(), f'{lh.LABELS["col_period"]}: {m["period"]}', where, "INT-PERIOD")
    status = m.get("calculation_status")
    if status in lh.CALC_LABELS:
        calc = card.first(data_calc=status) or next((n for n in card.find(cls="sub") if "data-calc" in n.attrs), None)
        word = lh.LABELS["discrepancy"] if status == "MISMATCH" else lh.CALC_LABELS[status]
        ck.contains(calc.text() if calc else "", word, where, "INT-CALC-STATE")
    state = m.get("traceability_status")
    if state:
        ck.contains(card.text(), lh.STATE_LABELS.get(state, state), where, "INT-STATE")


def _rows_of(nodes):
    """Filas de datos (no totales) de una o varias partes de tabla, con sus celdas visibles."""
    rows = []
    for t in nodes:
        for tr in t.find("tr"):
            if "data-data-id" in tr.attrs:
                rows.append([td for td in tr.kids if isinstance(td, Node) and td.tag == "td"])
    return rows


def _check_table(ck, nodes, columns, rows, where):
    keys = [c["key"] for c in columns]
    for t in nodes:
        heads = [th.text() for th in t.find("th")]
        if heads != [norm(c["title"]) for c in columns]:
            ck.fail("INT-LABEL", where + " encabezado", [c["title"] for c in columns], heads)
    shown = _rows_of(nodes)
    if len(shown) != len(rows):
        ck.fail("INT-ROWS", where, f"{len(rows)} filas", f"{len(shown)} filas")
        return
    for cells, row in zip(shown, rows):
        at = f"{where} fila {row.get('data_id')}"
        if len(cells) != len(keys):
            ck.fail("INT-ROWS", at, keys, [c.text() for c in cells])
            continue
        for key, cell in zip(keys, cells):
            text = cell.text()
            if key == "value":
                ck.quantity(text, row["value"], row.get("unit"), at, with_unit="unit" not in keys)
            elif key == "unit":
                if text != norm(row.get("unit") or ""):
                    ck.fail("INT-UNIT", at, row.get("unit"), text)
            elif key == "nature":
                if text != norm(lh.NATURES.get(row.get(key), row.get(key))):
                    ck.fail("INT-LABEL", at, row.get(key), text)
            elif key == "label":
                plain = cell.text(skip=("badge", "meta"))
                if plain != norm(row.get(key)):
                    ck.fail("INT-LABEL", at, row.get(key), plain)
                state = row.get("evidence_state")
                if state not in (None, "TRACEABLE"):
                    ck.contains(text, lh.STATE_LABELS.get(state, state), at, "INT-STATE")
            elif row.get(key) is not None:
                if text != norm(row[key]):
                    ck.fail("INT-PERIOD" if key == "period" else "INT-LABEL", at, row[key], text)


def _check_chart(ck, node, table_nodes, block, title, audit):
    c = block.get("content") or {}
    where = block["id"]
    unit, pts = c.get("unit"), c.get("points") or []
    cap = node.first("figcaption")
    ck.contains(cap.text() if cap else "", title, where, "INT-TITLE")
    svg = node.first("svg")
    if svg is None:
        ck.fail("INT-FIGURE", where, "gráfico", None)
        return
    values = [t.text() for t in svg.find("text", cls="val")]
    if len(values) != len(pts):
        ck.fail("INT-FIGURE", where, f"{len(pts)} cifras", f"{len(values)} cifras")
    else:
        short = isinstance(unit, str) and len(unit) <= 4
        for shown, p in zip(values, pts):
            ck.quantity(shown, p["value"], unit, f"{where} punto {p.get('data_id')}", with_unit=short or c.get("suggested_type") == "proportional")
    units = [t.text() for t in svg.find("text", cls="unit")]
    if units != [norm(unit)]:
        ck.fail("INT-UNIT", where, unit, units)
    words = squash("".join(t.raw() for t in svg.find("text") if "data-gen" not in t.attrs))
    if c.get("suggested_type") == "line":
        for p in pts:
            if p.get("period") and squash(p["period"]) not in words:
                ck.fail("INT-PERIOD", where, p["period"], None)
    else:
        for p in pts:
            if p.get("label") and squash(p["label"]) not in words:
                ck.fail("INT-LABEL", where, p["label"], None)
    for w in c.get("warnings") or []:
        ck.contains(node.text(), w.get("message"), where, "INT-WARNING")
    total = c.get("total")
    if total and total.get("value") is not None and total.get("unit"):
        key = node.first(data_key="calc")
        m = re.search(re.escape(norm(lh.LABELS["total_declared"])) + r": (.*?)(?: \([A-Za-z][\w.\-]*\))?\. ", (key.text() + " ") if key else "")
        if m is None:
            ck.fail("INT-TOTAL", where, total["value"], key.text() if key else None)
        else:
            ck.quantity(m.group(1), total["value"], total["unit"], where, "INT-TOTAL")
    tab = c.get("tabular_alternative") or {}
    if (total or c.get("excluded_data")) and tab.get("rows"):
        if not table_nodes:
            ck.fail("INT-ROWS", where, "tabla de la figura", None)
            return
        _check_table(ck, table_nodes, tab["columns"], tab["rows"], where)
        if total and total.get("value") is not None and total.get("unit"):
            totals = [t for n in table_nodes for t in n.find("tr") if "data-total-status" in t.attrs]
            if len(totals) > 1:
                ck.fail("INT-TOTAL", where + " filas de total", 1, len(totals))
            tr = totals[0] if totals else None
            cell = tr.first("td", cls="num") if tr else None
            if cell is None:
                ck.fail("INT-TOTAL", where, total["value"], None)
            else:
                ck.quantity(cell.text(), total["value"], total["unit"], where + " total", "INT-TOTAL", with_unit=False)


def _check_block(ck, ctx, block, nodes, table_nodes, page_nodes, audit):
    bid, btype = block["id"], block["type"]
    c = block.get("content") or {}
    node = nodes[0]
    text = " ".join(n.text() for n in nodes)
    page_text = " ".join(p.text() for p in page_nodes)
    if btype == "heading":
        if node.text() != norm(c.get("text")):
            ck.fail("INT-TEXT", bid, c.get("text"), node.text())
    elif btype in ("finding", "paragraph", "callout", "recommendation"):
        ck.contains(text, c.get("text"), bid, "INT-TEXT")
        state = block.get("evidence_state")
        if state:
            ck.contains(text, lh.STATE_LABELS.get(state, state), bid, "INT-STATE")
        kind = lh.CLAIM_TYPES.get(c.get("claim_type"), "")
        if btype == "finding" and kind:
            ck.contains(text, kind, bid, "INT-STATE")
    elif btype in ("metric", "metric_group"):
        members = c.get("members") if btype == "metric_group" else [c]
        cards = [n for n in node.find() if "data-member-id" in n.attrs]
        if [n.attrs["data-member-id"] for n in cards] != [m.get("id") for m in members or []]:
            ck.fail("INT-ROWS", bid, [m.get("id") for m in members or []], [n.attrs["data-member-id"] for n in cards])
            return
        for card, m in zip(cards, members):
            _check_member(ck, card, m, audit)
            if m.get("calculation_status") == "MISMATCH" and m.get("declared") is not None and m.get("computed") is not None:
                note = next((n for p in page_nodes for n in p.find(cls="dnote") if n.attrs.get("data-note-for") == m.get("id")), None)
                t = note.text() if note else ""
                got = re.search(re.escape(norm(lh.LABELS["declared_lc"])) + r" (.*?); " + re.escape(norm(lh.LABELS["recalc_lc"]))
                                + r" (.*?); " + re.escape(norm(lh.LABELS["diff_rule"])) + r" (.*)\.$", t)
                if not got:
                    ck.fail("INT-DISCREPANCY", f"cifra {m.get('id')}", "nota de discrepancia", t or None)
                else:
                    diff = Decimal(str(m["declared"])) - Decimal(str(m["computed"]))
                    for shown, value in zip(got.groups(), (m["declared"], m["computed"], format(diff, "f"))):
                        ck.quantity(shown, value, m.get("unit"), f"cifra {m.get('id')} nota", "INT-DISCREPANCY")
    elif btype == "table":
        _check_table(ck, nodes, c.get("columns") or [], c.get("rows") or [], bid)
    elif btype == "chart_spec":
        title_id = ctx["title_of"].get(bid)
        title = (ctx["blocks"][title_id].get("content") or {}).get("text") if title_id in ctx["blocks"] \
            else lh.GOALS.get(c.get("communicative_goal"), "Figura")
        _check_chart(ck, node, table_nodes, block, title, audit)
    elif btype == "methodology":
        for s in c.get("steps") or []:
            ck.contains(text, s.get("text") if audit else (s.get("reader_text") or s.get("text")), bid, "INT-TEXT")
    elif btype == "bullet_list":
        for it in c.get("items") or []:
            ck.contains(text, it.get("text"), bid, "INT-WARNING")
    elif btype == "note":
        if not (c.get("kind") == "figures_not_proposed" and audit and c.get("entries")):
            for item in c.get("items") or []:
                ck.contains(text, item, bid, "INT-WARNING")
        else:
            for e in c["entries"]:
                ck.contains(text, e.get("message"), bid, "INT-WARNING")
    elif btype == "source_reference":
        ck.contains(text, c.get("title") or c.get("id"), bid, "INT-REFERENCE")
        state = c.get("traceability_status")
        if state:
            ck.contains(text, lh.STATE_LABELS.get(state, state), bid, "INT-STATE")
        if audit:
            ck.contains(text, c.get("id"), bid, "INT-REFERENCE")
    elif btype == "benchmark":
        metric = c.get("metric") or {}
        shown = {tr.attrs["data-bm-entry"]: [td.text() for td in tr.kids if isinstance(td, Node)]
                 for n in nodes for tr in n.find("tr") if "data-bm-entry" in tr.attrs}
        for e in c.get("entries") or []:
            cells = shown.get(e["id"])
            if cells is None or len(cells) < 3:
                ck.fail("INT-ROWS", bid, e["id"], None)
                continue
            if cells[1] != norm(e["name"]):
                ck.fail("INT-LABEL", f"{bid} {e['id']}", e["name"], cells[1])
            if e.get("status") == "comparable":
                ck.quantity(cells[2], e["value"], metric.get("unit"), f"{bid} {e['id']}")
                if cells[0].rstrip("=") != str(e.get("rank")):
                    ck.fail("INT-RANK", f"{bid} {e['id']}", e.get("rank"), cells[0])
    # limitaciones: el texto de cada una está en la misma página (las de cálculo se redactan con cifras propias)
    if btype not in ("bullet_list",):
        for lim in block.get("limitations") or []:
            code = lim.get("code")
            if code == "LMT-NOT-VERIFIED" or (code in ("LMT-CALC-ROUNDED", "LMT-CALC-MISMATCH") and btype in ("metric", "metric_group", "chart_spec")):
                continue
            if not any(n.attrs.get("data-code") == code and n.text() for p in page_nodes for n in p.find("li")):
                ck.fail("INT-WARNING", bid, code, None)
            elif code not in ("LMT-CALC-ROUNDED", "LMT-CALC-MISMATCH"):
                ck.contains(page_text, lh._perm_text(str(lim.get("message", ""))), bid, "INT-WARNING")


def selection(semantic: dict, layout_sem: dict) -> list:
    """CER-MACRO-04: el selector puede cambiar el componente, nunca perder. Cada cifra de las tarjetas del modelo sigue en
    una tarjeta o en una fila de tabla con el mismo identificador, valor, unidad, período y etiqueta; los demás bloques
    siguen presentes con las mismas filas o puntos."""
    findings = []

    def fail(where, expected, found=None):
        findings.append({"code": "INT-SELECTION", "severity": "ERROR", "where": where, "expected": str(expected)[:160],
                         "found": None if found is None else str(found)[:160]})

    def members(block):
        c = block.get("content") or {}
        return (c.get("members") or []) if block["type"] == "metric_group" else [c]

    def key(ident, value, unit, period, label):
        return (ident, _decimal(value), str(unit or ""), str(period or ""), str(label or ""))

    cards, rows, blocks = {}, set(), {}
    for section in layout_sem.get("sections") or []:
        for block in section["blocks"]:
            blocks[block["id"].split("~")[0]] = block
            c = block.get("content") or {}
            if block["type"] in ("metric", "metric_group"):
                for m in members(block):
                    cards[m.get("id")] = m
            for row in (c.get("rows") or []) + ((c.get("tabular_alternative") or {}).get("rows") or []):
                rows.add(key(row.get("data_id"), row.get("value"), row.get("unit") or c.get("unit"), row.get("period"), row.get("label")))
    for section in semantic.get("sections") or []:
        for block in section["blocks"]:
            c = block.get("content") or {}
            if block["type"] in ("metric", "metric_group"):
                for m in members(block):
                    if m.get("id") in cards:
                        if cards[m.get("id")] != m:
                            fail(f"cifra {m.get('id')}", "la cifra del modelo sin cambios", "tarjeta alterada")
                    elif key(m.get("id"), m.get("value"), m.get("unit"), m.get("period"), m.get("label") or m.get("id")) not in rows:
                        fail(f"cifra {m.get('id')}", "tarjeta o fila de tabla equivalente")
                continue
            got = blocks.get(block["id"])
            if got is None:
                fail(block["id"], "bloque presente")
                continue
            source = c.get("rows") or (c.get("tabular_alternative") or {}).get("rows") or []
            for row in source:
                if key(row.get("data_id"), row.get("value"), row.get("unit") or c.get("unit"), row.get("period"), row.get("label")) not in rows:
                    fail(f"{block['id']} fila {row.get('data_id')}", "fila conservada")
    return findings


# ------------------------------------------------------------------ entrada ↔ modelo
def _input_findings(ck, raw, sem):
    """Los datos, textos y resultados declarados de la entrada llegan sin cambios al modelo semántico; las sumas,
    diferencias y variaciones simples se recalculan aquí de forma independiente."""
    data = {d.get("id"): d for d in raw.get("data") or [] if isinstance(d, dict)}
    claims = {c.get("id"): c for c in raw.get("claims") or [] if isinstance(c, dict)}
    derivs = {d.get("id"): d for d in raw.get("derivations") or [] if isinstance(d, dict)}

    def same(entry, ident, where):
        src = data.get(ident)
        if src is None:
            return
        for key in ("value", "unit", "period", "label"):
            if key not in entry or entry[key] is None or src.get(key) is None:
                continue
            a, b = entry[key], src[key]
            equal = _decimal(a) == _decimal(b) if key == "value" else str(a) == str(b)
            if not equal:
                ck.fail("INT-INPUT", f"{where} {ident}.{key}", b, a)

    for sec in sem.get("sections") or []:
        for blk in sec["blocks"]:
            c = blk.get("content") or {}
            if blk["type"] == "table":
                for row in c.get("rows") or []:
                    same(row, row.get("data_id"), blk["id"])
            elif blk["type"] == "chart_spec":
                for p in c.get("points") or []:
                    same(dict(p, unit=c.get("unit")), p.get("data_id"), blk["id"])
            elif blk["type"] in ("finding", "paragraph", "callout", "recommendation"):
                claim = claims.get(c.get("claim_id"))
                if claim is not None and claim.get("text") != c.get("text"):
                    ck.fail("INT-INPUT", f"{blk['id']} texto", claim.get("text"), c.get("text"))
            elif blk["type"] in ("metric", "metric_group"):
                for m in (c.get("members") if blk["type"] == "metric_group" else [c]) or []:
                    cmp = m.get("compares") or {}
                    for side in ("reference", "current"):
                        e = cmp.get(side) or {}
                        same(e, e.get("id"), blk["id"])
                    der = derivs.get(m.get("id"))
                    if der is None:
                        continue
                    declared = der.get("declared_result")
                    if declared is not None and m.get("declared") is not None and _decimal(declared) != _decimal(m["declared"]):
                        ck.fail("INT-INPUT", f"{blk['id']} {m.get('id')} declarado", declared, m["declared"])
                    vals = [_decimal((data.get(i) or {}).get("value")) for i in der.get("inputs") or []]
                    if m.get("computed") is None or not vals or any(v is None for v in vals):
                        continue
                    op, got, want = der.get("op"), _decimal(m["computed"]), None
                    if op == "sum":
                        want = sum(vals)
                    elif op in ("delta_pp", "difference", "delta_abs") and len(vals) == 2:
                        want = vals[1] - vals[0]
                    elif op == "pct_change" and len(vals) == 2 and vals[0] > 0:
                        want = (vals[1] - vals[0]) / vals[0] * 100
                    if want is not None and abs(want - got) > Decimal("0.000001"):
                        ck.fail("INT-CALC", f"{blk['id']} {m.get('id')}", want, got)


# ------------------------------------------------------------------ documento
def conservation(sem: dict, plan: dict, html: str, presentation=None, input_bytes: bytes | None = None) -> list:
    """Lista de diferencias (vacía = el texto visible conserva el modelo). `sem` es el modelo que se maquetó."""
    pres = presentation if presentation is not None else number_policy.default_presentation()
    previous = lh._PRES
    ck = _Check(pres)
    expected_labels = {"TRACEABLE": "Trazable, no verificado", "INSUFFICIENT": "Respaldo insuficiente",
                       "CONFLICTING": "Evidencia contradictoria", "PENDING": "Pendiente de revisión humana",
                       "DECLARED": "Declarada, sin contrastar"}
    if lh.STATE_LABELS != expected_labels:
        ck.fail("INT-STATE", "STATE_LABELS", expected_labels, lh.STATE_LABELS)
    audit = pres.mode == "audit"
    try:
        lh._PRES = pres
        root = parse(html)
        pages = [n for n in root.find("section") if n.has_class("page")]
        if len(pages) != len(plan["pages"]):
            ck.fail("INT-PAGES", "documento", len(plan["pages"]), len(pages))
        blocks = {b["id"]: b for s in sem["sections"] for b in s["blocks"]}
        ctx = {"blocks": blocks, "title_of": plan.get("title_of") or {}}
        absorbed = {a["block_id"] for a in plan.get("absorbed") or []}
        placed, where = {}, {}
        for page in pages:
            for n in page.walk():
                bid = n.attrs.get("data-block-id")
                if bid:
                    placed.setdefault(bid, []).append(n)
                    where.setdefault(bid, []).append(page)
        expected = [bid.split("@")[0] for p in plan["pages"] for bid in p.get("block_ids") or []]
        for bid in dict.fromkeys(expected):
            if bid in absorbed or bid not in blocks:
                continue
            if bid not in placed:
                ck.fail("INT-MISSING-BLOCK", bid, "bloque del plan", None)
                continue
            _check_block(ck, ctx, blocks[bid], placed[bid], placed.get(bid + ".table", []), where[bid], audit)
        for bid in placed:
            base = bid[:-6] if bid.endswith(".table") else bid
            if base not in blocks:
                ck.fail("INT-UNKNOWN-BLOCK", bid, None, "bloque que no está en el modelo")
        _frame(ck, sem, pages)
        _loose_text(ck, pages)
        if input_bytes is not None:
            _input_findings(ck, json.loads(input_bytes.decode("utf-8-sig"), parse_float=Decimal), sem)
    finally:
        lh._PRES = previous
    return ck.findings


def _frame(ck, sem, pages):
    """Portada, rótulo de no aprobación y folios."""
    rep = sem["report"]
    approved = lh._approved(sem)
    if not pages:
        return
    cover = pages[0].text()
    h1 = pages[0].first("h1")
    if h1 is None or h1.text() != norm(rep.get("title")):
        ck.fail("INT-TEXT", "portada título", rep.get("title"), h1.text() if h1 else None)
    ck.contains(cover, rep.get("organization"), "portada", "INT-TEXT")
    ck.contains(cover, (rep.get("period") or {}).get("label"), "portada", "INT-PERIOD")
    if not approved:
        ck.contains(cover, lh.LABELS["badge_not_approved_long"], "portada", "INT-APPROVAL")
    total = len(pages)
    for i, page in enumerate(pages[1:], 2):
        foot = page.first(cls="foot")
        text = foot.text() if foot else ""
        if not approved:
            ck.contains(text, lh.LABELS["foot_not_approved"], f"pie p. {i}", "INT-APPROVAL")
        ck.contains(text, f'{lh.LABELS["page"]} {i} {lh.LABELS["folio_of"]} {total}', f"pie p. {i}", "INT-PAGES")


_KNOWN_LOOSE = ("dnote", "lims", "fnote", "colophon", "cont-flag", "phband", "run", "foot", "ph-side")
_INDEX_LOOSE = ("toc", "panel")  # índice: entradas con folio y paneles de estado (cubiertos por la re-derivación)


def _loose_text(ck, pages):
    """En las páginas interiores no puede haber cifras fuera de un bloque del modelo (texto añadido)."""
    def scan(node, page_no, known):
        if node.tag in _HIDDEN or "data-block-id" in node.attrs or "data-gen" in node.attrs \
                or any(node.has_class(c) for c in known):
            return
        for k in node.kids:
            if isinstance(k, str):
                if re.search(r"\d", k):
                    ck.fail("INT-EXTRA-TEXT", f"página {page_no}", "sin cifras fuera de los bloques", norm(k))
            else:
                scan(k, page_no, known)

    for i, page in enumerate(pages, 1):
        kind = page.attrs.get("data-kind")
        if kind in ("cover", "backcover"):
            continue
        scan(page, i, _KNOWN_LOOSE + (_INDEX_LOOSE if kind == "index" else ()))


# ------------------------------------------------------------------ verificación de un directorio
def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read(path):
    with open(path, "rb") as fh:
        return fh.read()


def verify(build_dir: str, input_bytes: bytes, *, directives_path=None, presentation_path=None, identity_path=None,
           editorial="classic", photos_path=None, benchmark_path=None, pdf_dir=None, selection_path=None) -> dict:
    """Re-deriva el informe desde las entradas y compara los artefactos del directorio."""
    import report_build

    directives = _read(directives_path) if directives_path else None
    presentation = _read(presentation_path) if presentation_path else None
    art = report_build.build(input_bytes, directives, os.path.abspath(directives_path) if directives_path else None,
                             presentation, os.path.abspath(identity_path) if identity_path else None, editorial,
                             os.path.abspath(photos_path) if photos_path else None,
                             os.path.abspath(benchmark_path) if benchmark_path else None,
                             _read(selection_path) if selection_path else None)
    findings = []

    def fail(code, where, expected=None, found=None):
        findings.append({"code": code, "severity": "ERROR", "where": where, "expected": expected, "found": found})

    record = report_build._build_report(art, input_bytes, directives, presentation,
                                        *(_read(p) if p else None for p in (identity_path, photos_path, benchmark_path, selection_path)))
    record_text = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    disk = {}
    for name, text in (("report.html", art["html"]), ("layout-plan.json", art["plan_json"]), ("build-report.json", record_text)):
        path = os.path.join(build_dir, name)
        if not os.path.isfile(path):
            fail("INT-ARTIFACT-MISSING", name)
            continue
        disk[name] = _read(path)
        if _sha(disk[name]) != _sha(text.encode("utf-8")):
            fail("INT-REDERIVE", name, _sha(text.encode("utf-8")), _sha(disk[name]))
    # la conservación se evalúa sobre el HTML del disco (lo que se entrega), no sobre el recién construido
    if "report.html" in disk:
        pres = number_policy.parse_presentation(json.loads(presentation.decode("utf-8"))) if presentation \
            else number_policy.default_presentation()
        findings += conservation(art.get("layout_semantic") or art["semantic"], art["plan"],
                                 disk["report.html"].decode("utf-8", "replace"), pres, input_bytes)
        if art.get("selection") is not None:
            findings += selection(art["semantic"], art["layout_semantic"])
    pdf_checked = False
    if pdf_dir is not None:
        import pdf_build
        import pdf_inspect
        pdf_path, rep_path = os.path.join(pdf_dir, "report.pdf"), os.path.join(pdf_dir, "pdf-report.json")
        if not os.path.isfile(pdf_path) or not os.path.isfile(rep_path):
            fail("INT-ARTIFACT-MISSING", "report.pdf / pdf-report.json")
        elif "report.html" in disk:
            pdf_bytes = _read(pdf_path)
            rep = json.loads(_read(rep_path).decode("utf-8"))
            if (rep.get("pdf") or {}).get("sha256") != _sha(pdf_bytes):
                fail("INT-PDF-SWAPPED", "report.pdf", (rep.get("pdf") or {}).get("sha256"), _sha(pdf_bytes))
            if (rep.get("inputs") or {}).get("html_sha256") != _sha(disk["report.html"]):
                fail("INT-PDF-STALE", "pdf-report.json", _sha(disk["report.html"]), (rep.get("inputs") or {}).get("html_sha256"))
            doc = pdf_build.parse_html(art["html"])  # el PDF se contrasta con el HTML re-derivado, no con el del disco
            checks = pdf_build.run_checks(doc, pdf_inspect.inspect_pdf(pdf_bytes), len(art["plan"]["pages"]), None)
            for r in checks:
                if r["blocking"]:
                    fail("INT-PDF-CONTENT", r["id"], None, r["detail"][:160])
            pdf_checked = True
    return {"verifier": VERIFIER, "status": "consistent" if not findings else "inconsistent", "approved": False,
            "pdf_checked": pdf_checked, "html_sha256": _sha(disk["report.html"]) if "report.html" in disk else None,
            "findings": findings,
            "note": "«consistent» significa sin diferencias detectadas con estas entradas; no es una aprobación del informe."}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="integrity.py", description="Verifica la integridad de un informe construido (CER-MACRO-02).")
    ap.add_argument("command", choices=("verify",))
    ap.add_argument("build_dir")
    ap.add_argument("input")
    for flag in ("--directives", "--presentation", "--identity", "--photos", "--benchmark", "--pdf-dir", "--selection"):
        ap.add_argument(flag)
    ap.add_argument("--editorial", default="classic")
    try:
        args = ap.parse_args(argv)
    except SystemExit:
        return 3
    import report_build
    try:
        result = verify(args.build_dir, _read(args.input), directives_path=args.directives, presentation_path=args.presentation,
                        identity_path=args.identity, editorial=args.editorial, photos_path=args.photos,
                        benchmark_path=args.benchmark, pdf_dir=args.pdf_dir, selection_path=args.selection)
    except OSError:
        sys.stderr.write("No se puede leer un archivo indicado.\n")
        return 3
    except report_build._Exit as exc:
        sys.stderr.write((exc.message or "Las entradas no permiten re-derivar el informe.") + "\n")
        return 3
    except Exception:  # defecto interno: sin trazas ni datos de entrada
        sys.stderr.write("Error interno de integrity: es un defecto.\n")
        return 4
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return 0 if result["status"] == "consistent" else 1


if __name__ == "__main__":
    sys.exit(main())
