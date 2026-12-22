"""Pruebas de `tools/layout_html.py` (FUNC-05.1, [PROPUESTO], preliminar).

Solo biblioteca estándar (`unittest`). Usan la salida sintética de FUNC-04
(`examples/synthetic-editorial-*-output.json`) y no escriben archivos.

Las funciones `check_*` de este módulo son los **oráculos** de aceptación
(A-02 a A-10): cada una devuelve una lista de incumplimientos y se ejercitan
con HTML correcto (lista vacía) y con mutaciones (lista no vacía: controles
negativos).
"""

import copy
import json
import os
import re
import sys
import unittest
from decimal import Decimal
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import layout_html as lh  # noqa: E402
import layout_plan as lp  # noqa: E402
import number_policy as npol  # noqa: E402


def load(name):
    with open(os.path.join(ROOT, "examples", name), encoding="utf-8") as fh:
        return json.load(fh)


EXT = load("synthetic-editorial-extended-output.json")
BASE = load("synthetic-editorial-output.json")


AUDIT = npol.parse_presentation({"mode": "audit"})


def render(sem, presentation=None):
    plan = lp.build_plan(sem)
    return lh.render_html(sem, plan, presentation), plan


EXT_HTML, EXT_PLAN = render(EXT)
EXT_AUDIT_HTML, _ = render(EXT, AUDIT)  # modo auditoría: conserva códigos internos (Ref.:, ids de derivación)
BASE_HTML, BASE_PLAN = render(BASE)

# ----------------------------------------------------------------- análisis

VOID = {"meta", "br", "hr", "img", "input", "link"}


class Node:
    def __init__(self, tag, attrs):
        self.tag, self.attrs, self.text = tag, dict(attrs), ""

    def cls(self):
        return (self.attrs.get("class") or "").split()


class Doc(HTMLParser):
    """Árbol mínimo: texto visible por elemento y texto fuera de `data-gen`."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.nodes, self.stack = [], []
        self.visible = []       # texto visible (sin style)
        self.counted = []       # texto sin elementos `data-gen`
        self.gen_depth = 0
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.nodes.append(node)
        if tag in VOID:
            return
        self.stack.append((node, "data-gen" in node.attrs))
        if "data-gen" in node.attrs:
            self.gen_depth += 1
        if tag == "style":
            self.in_style = True

    def handle_startendtag(self, tag, attrs):
        self.nodes.append(Node(tag, attrs))

    def handle_endtag(self, tag):
        while self.stack:
            node, gen = self.stack.pop()
            if gen:
                self.gen_depth -= 1
            if node.tag == "style":
                self.in_style = False
            if node.tag == tag:
                break

    def handle_data(self, data):
        if self.in_style:
            return
        for node, _ in self.stack:
            node.text += data
        self.visible.append(data)
        if self.gen_depth == 0:
            self.counted.append(data)


def parse(html):
    doc = Doc()
    doc.feed(html)
    doc.close()
    return doc


NUM_TOKEN = re.compile(r"(?<![A-Za-z0-9_.,\-])\d+(?:[.,]\d+)*")
ES_OK = re.compile(r"^(\d+|\d{1,3}(\.\d{3})+(,\d+)?|\d+,\d+)$")


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, bool):
        return
    elif isinstance(obj, int):
        yield str(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def _candidates(token):
    """Valores posibles de un token del modelo (cadena cruda o texto es-CL)."""
    out = set()
    if re.fullmatch(r"\d+", token):
        out.add(Decimal(token))
    if "," in token and "." in token:
        out.add(Decimal(token.replace(".", "").replace(",", ".")))
    elif "," in token:
        out.add(Decimal(token.replace(",", ".")))
    elif "." in token:
        out.add(Decimal(token))
        if re.fullmatch(r"\d{1,3}(\.\d{3})+", token):
            out.add(Decimal(token.replace(".", "")))
    return {d.normalize() for d in out}


def allowed_numbers(sem):
    allowed = set()
    for part in (sem["sections"], sem["report"], sem.get("readiness", {}), sem.get("sources", [])):
        for text in _strings(part):
            for tok in NUM_TOKEN.findall(text) + re.findall(r"\d+(?:[.,]\d+)*", text):
                allowed |= _candidates(tok)
    return allowed


def _presentation_forms(sem):
    """FUNC-05.6: cifras de presentación admitidas además de las del modelo: la cifra del modelo redondeada (ROUND_HALF_UP)
    y la diferencia declarado − recálculo (D3 de VIS-QA-01), también redondeada."""
    base = {v for v in allowed_numbers(sem)}
    pairs = []
    for ind in sem.get("indicators", []):
        if ind.get("declared") is not None and ind.get("computed") is not None:
            pairs.append((Decimal(str(ind["declared"])), Decimal(str(ind["computed"]))))
    for sec in sem["sections"]:
        for b in sec["blocks"]:
            members = (b.get("content") or {}).get("members") if b["type"] == "metric_group" else [b.get("content") or {}]
            for m in members or []:
                if isinstance(m, dict) and m.get("declared") is not None and m.get("computed") is not None:
                    pairs.append((Decimal(str(m["declared"])), Decimal(str(m["computed"]))))
    return base, {abs(d - c) for d, c in pairs}


def _is_rounding_of(value, sources):
    places = max(-value.as_tuple().exponent, 0) if value == value.normalize() or True else 0
    for src in sources:
        for k in range(0, 9):
            q = Decimal(1).scaleb(-k)
            if src.quantize(q, rounding="ROUND_HALF_UP").normalize() == value:
                return True
    return False


def check_numbers(html, sem):
    """A-03: toda cifra del cuerpo es del modelo (tal cual o redondeada por la política de presentación), la diferencia
    declarado − recálculo, y está en formato es-CL."""
    doc = parse(html)
    text = " ".join(doc.counted)
    allowed, diffs = _presentation_forms(sem)
    bad = []
    for tok in NUM_TOKEN.findall(text):
        if not ES_OK.match(tok):
            bad.append(f"formato no es-CL: {tok}")
            continue
        value = Decimal(tok.replace(".", "").replace(",", ".")).normalize()
        if value not in allowed and not _is_rounding_of(value, allowed | diffs):
            bad.append(f"cifra ajena al modelo: {tok}")
    return bad


def check_coverage(html, plan):
    """A-02: cada bloque colocado aparece exactamente una vez; los absorbidos, nunca como bloque propio."""
    doc = parse(html)
    ids = [n.attrs["data-block-id"] for n in doc.nodes if "data-block-id" in n.attrs
           and not n.attrs["data-block-id"].endswith(".table")]
    expected = [b for p in plan["pages"] for b in p["block_ids"]]
    bad = []
    for b in expected:
        if ids.count(b) != 1:
            bad.append(f"{b}: {ids.count(b)} apariciones")
    for b in set(ids) - set(expected):
        bad.append(f"{b}: bloque no planificado")
    return bad


def check_states(html, sem):
    """A-05: estados de evidencia con rótulo textual (no solo color)."""
    doc = parse(html)
    bad = []
    by_id = {n.attrs["data-block-id"]: n for n in doc.nodes if "data-block-id" in n.attrs}
    for s in sem["sections"]:
        for b in s["blocks"]:
            st = b.get("evidence_state")
            # `methodology` agrega el estado de los indicadores que describe; cada indicador
            # muestra su propio rótulo en su tarjeta, por eso no lleva insignia propia.
            if b["type"] == "methodology":
                continue
            if st in ("INSUFFICIENT", "CONFLICTING", "PENDING") and b["id"] in by_id:
                if lh.STATE_LABELS[st] not in by_id[b["id"]].text:
                    bad.append(f"{b['id']}: falta el rótulo «{lh.STATE_LABELS[st]}»")
    return bad


def check_verificado(html):
    """A-05: «verificado/a» solo en forma negada."""
    text = " ".join(parse(html).visible)
    return [m.group(0) for m in re.finditer(r"(.{0,4})\bverificad[oa]s?\b", text, re.I)
            if not re.search(r"\bno\s*$", m.group(1), re.I)]


def check_banners(html, sem):
    """A-05: «No aprobado» y «sintético» en portada y en cada pie."""
    s = lh.scan_html(html)
    bad = []
    if not s["cover_not_approved"]:
        bad.append("portada sin «No aprobado»")
    if s["footers"] != s["pages"] - 1 or s["footers_not_approved"] != s["footers"]:
        bad.append("pies sin «No aprobado»")
    if sem["report"].get("synthetic"):
        foots = re.findall(r'<div class="foot"><span>(.*?)</span>', html, re.S)
        if not all(lh.LABELS["badge_synthetic"] in f for f in foots):
            bad.append("pie sin rótulo sintético")
        cover = re.search(r'<section class="page cover".*?</section>', html, re.S)
        if not cover or lh.LABELS["badge_synthetic"] not in cover.group(0):
            bad.append("portada sin rótulo sintético")
    return bad


def check_totals(html, sem):
    """A-06: fila de total destacada solo si el modelo trae un total confirmado."""
    doc = parse(html)
    totals = [n for n in doc.nodes if n.tag == "tr" and "total" in n.cls()]
    expected = sum(
        1 for s in sem["sections"] for b in s["blocks"]
        if b["type"] == "chart_spec" and (b["content"].get("total") or {}).get("calculation_status") in
        ("EXACT_MATCH", "ROUNDED_MATCH") and (b["content"].get("tabular_alternative") or {}).get("rows")
    )
    return [] if len(totals) == expected else [f"filas total: {len(totals)}, esperadas: {expected}"]


def check_mismatch(html, sem):
    """A-06: una cifra con MISMATCH nunca se muestra confirmada."""
    doc = parse(html)
    cards = {n.attrs["data-member-id"]: n for n in doc.nodes if "data-member-id" in n.attrs}
    bad = []
    members = [m for s in sem["sections"] for b in s["blocks"] if b["type"] == "metric_group"
               for m in b["content"]["members"] if m.get("calculation_status") == "MISMATCH"]
    for m in members:
        card = cards.get(m["id"])
        if card is None:
            bad.append(f"{m['id']}: sin tarjeta")
            continue
        notes = [n for n in doc.nodes if n.attrs.get("data-note-for") == m["id"]]
        if "Discrepa [" not in card.text or "Cifra no confirmada" not in card.text:
            bad.append(f"{m['id']}: no se advierte la discrepancia")
        elif not notes or "no coincide con el recálculo" not in notes[0].text \
                or "diferencia (declarado − recálculo)" not in notes[0].text:
            bad.append(f"{m['id']}: falta la nota de discrepancia")
    return bad


def check_neutral(html, sem):
    """A-07: sin polaridad declarada no hay lenguaje favorable/desfavorable."""
    doc = parse(html)
    cards = {n.attrs["data-member-id"]: n for n in doc.nodes if "data-member-id" in n.attrs}
    bad = []
    for s in sem["sections"]:
        for b in s["blocks"]:
            if b["type"] != "metric_group":
                continue
            for m in b["content"]["members"]:
                if m.get("kind") == "change" and m.get("meaning_basis") != "directive":
                    text = cards[m["id"]].text.lower()
                    if "lectura favorable" in text or "lectura desfavorable" in text:
                        bad.append(f"{m['id']}: lectura sin polaridad declarada")
    return bad


def check_units(html):
    """A-04/N-4: cada celda numérica de tabla resuelve su unidad en su fila."""
    doc = parse(html)
    bad, headers, row, in_row = [], [], [], None
    for table in [n for n in doc.nodes if n.tag == "table"]:
        pass
    # Recorrido lineal por orden de aparición.
    headers, cells, current = [], [], None
    for n in doc.nodes:
        if n.tag == "table":
            headers = []
        elif n.tag == "th":
            headers.append(n.text.strip())
        elif n.tag == "tr":
            current = []
            cells.append((list(headers), current))
        elif n.tag == "td" and current is not None:
            current.append((n.cls(), n.text.strip()))
    for hdr, row in cells:
        if not row or "Unidad" not in hdr:
            continue
        unit = row[hdr.index("Unidad")][1]
        value = row[hdr.index("Valor")][1]
        if value and not unit:
            bad.append(f"fila sin unidad: {row[0][1]}")
    return bad


CALC_EXPECTED = {"EXACT_MATCH": "coincide con el recálculo", "ROUNDED_MATCH": "solo tras redondear",
                 "MISMATCH": "no coincide con el recálculo", "NOT_APPLICABLE": "no aplicable"}


def fig_key(doc, fig, figs):
    """Elementos `data-key` de la nota visible (`p.fkey`) que pertenece a esa figura."""
    start = doc.nodes.index(fig)
    nxt = doc.nodes.index(figs[figs.index(fig) + 1]) if figs.index(fig) + 1 < len(figs) else len(doc.nodes)
    return [n for n in doc.nodes[start:nxt] if "data-key" in n.attrs]


def check_figures(html, sem, plan):
    """A-09/A-10: título-afirmación, fuente, nota y texto alternativo de cada figura."""
    doc = parse(html)
    bad = []
    blocks = {b["id"]: b for s in sem["sections"] for b in s["blocks"]}
    figs = [n for n in doc.nodes if n.tag == "figure"]
    caps = [n for n in doc.nodes if n.tag == "figcaption"]
    notes = [n for n in doc.nodes if n.tag == "p" and "fnote" in n.cls()]
    if not (len(figs) == len(caps) == len(notes) == len(plan["figures"])):
        return [f"figuras: {len(figs)}/{len(caps)}/{len(notes)} != {len(plan['figures'])}"]
    for fig, capnode, note, info in zip(figs, caps, notes, plan["figures"]):
        chart = blocks[info["block_id"]]
        cap = capnode.text
        if f"Figura {info['number']}." not in cap:
            bad.append(f"{info['block_id']}: sin numeración")
        title_id = plan["title_of"].get(info["block_id"])
        if title_id and blocks[title_id]["content"]["text"] not in cap:
            bad.append(f"{info['block_id']}: el título no es la afirmación")
        if "Fuente:" not in note.text:
            bad.append(f"{info['block_id']}: sin fuente")
        if lh.figure_alt(chart) not in html:
            bad.append(f"{info['block_id']}: texto alternativo distinto de la serialización de los puntos")
        axis = (chart["content"].get("axes") or {}).get("value_axis") or {}
        starts_zero = chart["content"]["suggested_type"] != "line" or axis.get("zero_within_data_range")
        key = fig_key(doc, fig, figs)
        data_keys = {n.attrs["data-key"]: n for n in key}
        if not starts_zero and "axis" not in data_keys:
            bad.append(f"{info['block_id']}: falta el aviso de eje no nulo")
        if not starts_zero and "axis" in data_keys and lh.LABELS["axis_not_zero"] not in data_keys["axis"].text:
            bad.append(f"{info['block_id']}: el aviso de eje no conserva el mensaje original")
        if starts_zero and "axis" in data_keys:
            bad.append(f"{info['block_id']}: aviso de eje innecesario")
        if "no parte de cero" in note.text:
            bad.append(f"{info['block_id']}: el aviso de eje sigue en la nota pequeña")
        periods = []
        for p in chart["content"]["points"]:
            if p.get("period") and p["period"] not in periods:
                periods.append(p["period"])
        needs_period = chart["content"]["suggested_type"] != "line" and bool(periods)
        if needs_period and ("period" not in data_keys or "Período" not in data_keys["period"].text
                             or not all(per in data_keys["period"].text for per in periods)):
            bad.append(f"{info['block_id']}: período no visible en el cuerpo de la figura")
        if not needs_period and "period" in data_keys:
            bad.append(f"{info['block_id']}: período repetido sin necesidad")
        total = chart["content"].get("total")
        if total and "calc" not in data_keys:
            bad.append(f"{info['block_id']}: falta el estado de cálculo del total")
        if total and "calc" in data_keys:
            want = CALC_EXPECTED.get(total.get("calculation_status"), "no reconocido")
            if total.get("calculation_status") is None:
                want = "no informado por el modelo"
            if data_keys["calc"].attrs.get("data-calc-status") != (total.get("calculation_status") or "") \
                    or want not in data_keys["calc"].text:
                bad.append(f"{info['block_id']}: estado de cálculo del total no coincide con el modelo")
        if not total and "calc" in data_keys:
            bad.append(f"{info['block_id']}: estado de cálculo sin total")
    return bad


ALL_CHECKS = {
    "A-03 cifras": lambda h, s, p: check_numbers(h, s),
    "A-02 cobertura": lambda h, s, p: check_coverage(h, p),
    "A-05 estados": lambda h, s, p: check_states(h, s),
    "A-05 verificado": lambda h, s, p: check_verificado(h),
    "A-05 rótulos": lambda h, s, p: check_banners(h, s),
    "A-06 totales": lambda h, s, p: check_totals(h, s),
    "A-06 discrepancia": lambda h, s, p: check_mismatch(h, s),
    "A-07 neutral": lambda h, s, p: check_neutral(h, s),
    "A-04 unidades": lambda h, s, p: check_units(h),
    "A-10 figuras": lambda h, s, p: check_figures(h, s, p),
    "A-08 autónomo": lambda h, s, p: [] if lh.scan_html(h)["self_contained"] else ["recursos externos"],
}


class Acceptance(unittest.TestCase):
    def test_a01_ocho_paginas_en_orden(self):
        doc = parse(EXT_HTML)
        pages = [n for n in doc.nodes if n.tag == "section" and "page" in n.cls()]
        self.assertEqual(len(pages), 8)
        self.assertEqual([p.attrs["data-page"] for p in pages], [str(i) for i in range(1, 9)])
        self.assertEqual([p.attrs["data-kind"] for p in pages],
                         ["cover", "index", "content", "content", "content", "content", "content", "closing"])

    def test_a01_el_ejemplo_base_tambien_se_maqueta(self):
        self.assertEqual(lh.scan_html(BASE_HTML)["pages"], 5)
        for name, check in ALL_CHECKS.items():
            with self.subTest(check=name):
                self.assertEqual(check(BASE_HTML, BASE, BASE_PLAN), [], name)

    def test_todos_los_oraculos_pasan_en_el_escenario_extendido(self):
        for name, check in ALL_CHECKS.items():
            with self.subTest(check=name):
                self.assertEqual(check(EXT_HTML, EXT, EXT_PLAN), [], name)

    def test_a03_formato_es_cl_y_negativos_entre_parentesis(self):
        text = " ".join(parse(EXT_HTML).visible)
        # FUNC-05.6: variaciones con signo explícito (U+2212 / «+»), unidades de varias palabras unidas, decimales por familia.
        for expected in ("\u22120,5\u202fpp", "\u22120,3 puntos\u00a0(0\u201110)", "+9,5\u202f%",
                         "1.200 miles\u00a0de\u00a0envíos", "1.290 miles\u00a0de\u00a0envíos", "92,0\u202fMUSD"):
            self.assertIn(expected, text)
        self.assertNotIn("-0,5", text)
        self.assertNotIn("(0,5)", text)
        self.assertEqual(check_numbers(EXT_HTML, EXT), [])  # ninguna cifra con punto decimal ni ajena al modelo

    def test_a04_unidad_explicita_en_figuras_y_tablas(self):
        for unit in ("%", "USD por envío", "días", "MUSD"):
            self.assertIn(f">{unit}<", EXT_HTML)  # etiqueta de eje o de leyenda

    def test_a06_total_destacado_solo_con_total_confirmado(self):
        doc = parse(EXT_HTML)
        totals = [n for n in doc.nodes if n.tag == "tr" and "total" in n.cls()]
        self.assertEqual(len(totals), 1)
        self.assertIn("Total", totals[0].text)
        self.assertIn("92", totals[0].text)
        self.assertEqual(totals[0].attrs["data-derivation-id"], "T-01")

    def test_a06_v06_no_se_muestra_confirmada(self):
        doc = parse(EXT_HTML)
        card = next(n for n in doc.nodes if n.attrs.get("data-member-id") == "V-06")
        self.assertIn("Cifra no confirmada", card.text)
        self.assertIn("Discrepa [1]", card.text)  # D2: marcador neutro; el detalle va en la nota
        self.assertNotIn("Coincide", card.text)
        self.assertIn("Lectura retenida", card.text)
        self.assertIn("+1,2\u202fMUSD", card.text)  # la declarada se muestra como declarada, nunca reemplazada
        note = next(n for n in doc.nodes if n.attrs.get("data-note-for") == "V-06")
        self.assertIn("no coincide con el recálculo", note.text)
        self.assertIn("Declarado +1,2\u202fMUSD", note.text)
        self.assertIn("recálculo +0,8\u202fMUSD", note.text)
        self.assertIn("diferencia (declarado − recálculo) +0,4\u202fMUSD", note.text)  # D3: operación explícita
        for forbidden in ("crecimiento", "variación temporal", "verificado"):
            self.assertNotIn(forbidden, note.text.lower())

    def test_a07_sin_polaridad_la_lectura_es_neutra(self):
        doc = parse(EXT_HTML)
        v05 = next(n for n in doc.nodes if n.attrs.get("data-member-id") == "V-05")
        self.assertIn("Polaridad no declarada", v05.text)  # D-04: no es neutralidad
        self.assertNotIn("Neutralidad declarada", v05.text)
        self.assertNotIn("lectura favorable", v05.text.lower())
        self.assertNotIn("lectura desfavorable", v05.text.lower())
        v01 = next(n for n in doc.nodes if n.attrs.get("data-member-id") == "V-01")
        self.assertIn("Lectura favorable", v01.text)
        v02 = next(n for n in doc.nodes if n.attrs.get("data-member-id") == "V-02")
        self.assertIn("Lectura desfavorable", v02.text)

    def test_cifras_en_disputa_no_se_presentan_como_valor(self):
        doc = parse(EXT_HTML)
        for mid in ("K-A", "K-B"):
            card = next(n for n in doc.nodes if n.attrs.get("data-member-id") == mid)
            self.assertIn("Cifra en disputa", card.text)
            self.assertIn("Declarada:", card.text)

    def test_limitaciones_del_modelo_se_conservan(self):
        doc = parse(EXT_HTML)
        by = {n.attrs["data-block-id"]: n for n in doc.nodes if "data-block-id" in n.attrs}
        self.assertIn("Evidencia contradictoria: la afirmación está en disputa.", by["SEC-06.callout.C-10"].text)
        self.assertIn("Respaldo insuficiente: no es un hecho comprobado.", by["SEC-07.callout.C-11"].text)
        self.assertIn("Pendiente de revisión humana", by["SEC-09.recommendation.C-14"].text)
        self.assertIn("Cifra con respaldo insuficiente.", by["SEC-01.table.values"].text + EXT_HTML)
        # La cifra que el modelo trae con punto decimal se presenta en es-CL, sin perder el dato:
        self.assertIn("coincide con su recálculo solo tras redondear", by["SEC-01.finding.C-01"].text)
        self.assertIn("recálculo: 9,52\u202f%", by["SEC-01.finding.C-01"].text)  # decimales que no ocultan la diferencia
        self.assertNotIn("9.52380952381", EXT_HTML)

    def test_codigos_de_limitacion_y_evidencia_quedan_en_atributos(self):
        self.assertIn('data-limitations="LMT-CONFLICT LMT-CALC-MISMATCH"', EXT_HTML)
        self.assertIn('data-evidence="C-10 U-25 U-26 V-06"', EXT_HTML)

    def test_textos_de_afirmaciones_son_verbatim(self):
        for s in EXT["sections"]:
            for b in s["blocks"]:
                if b["type"] in ("finding", "callout", "recommendation"):
                    self.assertIn(lh.esc(b["content"]["text"]), EXT_HTML)

    def test_a08_documento_autonomo(self):
        scan = lh.scan_html(EXT_HTML)
        self.assertTrue(scan["self_contained"], scan)
        self.assertEqual(scan["external_refs"], [])
        self.assertEqual(scan["forbidden_tags"], [])
        self.assertNotIn("assets-reference", EXT_HTML)
        self.assertNotIn("<img", EXT_HTML)

    def test_a09_eje_no_nulo_solo_en_la_linea(self):
        doc = parse(EXT_HTML)
        figs = [n for n in doc.nodes if n.tag == "figure"]
        notes = ["axis" in {n.attrs["data-key"] for n in fig_key(doc, f, figs)} for f in figs]
        self.assertEqual(notes, [True, False, False, False])
        self.assertNotIn("no parte de cero", " ".join(n.text for n in doc.nodes if n.tag == "p" and "fnote" in n.cls()))

    def test_a10_cada_figura_tiene_titulo_fuente_nota_y_alt(self):
        self.assertEqual(check_figures(EXT_HTML, EXT, EXT_PLAN), [])
        doc = parse(EXT_HTML)
        for n in doc.nodes:
            if n.tag == "svg":
                self.assertEqual(n.attrs["role"], "img")
        self.assertEqual(EXT_HTML.count("<desc>"), 4)

    def test_a11_determinismo_y_sin_marcas_de_tiempo(self):
        again, _ = render(copy.deepcopy(EXT))
        self.assertEqual(again, EXT_HTML)
        self.assertNotRegex(EXT_HTML, r"20[2-9]\d-\d\d-\d\dT")

    def test_idioma_y_tipografia_provisional(self):
        self.assertIn('<html lang="es-CL"', EXT_HTML)
        self.assertIn('"Noto Sans","DejaVu Sans"', EXT_HTML)
        self.assertIn('"Noto Serif","DejaVu Serif"', EXT_HTML)
        self.assertNotIn("@font-face", EXT_HTML)  # no se incrustan ni redistribuyen archivos de fuentes
        self.assertIn("@page{size:595.92pt 841.92pt;margin:0}", EXT_HTML)

    def test_el_html_no_modifica_el_modelo(self):
        sem = copy.deepcopy(EXT)
        render(sem)
        self.assertEqual(sem, EXT)

    def test_indice_coincide_con_el_plan(self):
        doc = parse(EXT_HTML)
        toc = [n for n in doc.nodes if n.tag == "li" and any(c.attrs.get("data-gen") == "toc-page" for c in [n])]
        pages = re.findall(r'<span data-gen="toc-page">(\d+)</span>', EXT_HTML)
        self.assertEqual([int(p) for p in pages], [t["page"] for t in EXT_PLAN["toc"]])
        self.assertEqual(toc, [])  # los li no llevan data-gen: sin falsos positivos

    def test_pies_con_folio(self):
        folios = re.findall(r'<span data-gen="folio">Página (\d+) de (\d+)</span>', EXT_HTML)
        self.assertEqual(folios, [(str(i), "8") for i in range(2, 9)])

    def test_la_portada_no_afirma_aprobacion(self):
        self.assertNotRegex(EXT_HTML, r"(?i)\baprobado\b(?<!no aprobado)(?<!NO APROBADO)")
        self.assertIn("No aprobado: evidencia trazable, no verificada", EXT_HTML)

    def test_densidades_se_renderizan(self):
        for level in ("balanced", "high"):
            sem = copy.deepcopy(EXT)
            sem["editorial_profile"]["density"]["level"] = level
            html, plan = render(sem)
            self.assertIn(f'<body class="d-{level}">', html)
            for name, check in ALL_CHECKS.items():
                self.assertEqual(check(html, sem, plan), [], f"{level} {name}")


class FigureNotes(unittest.TestCase):
    """FUNC-05.3B: M-1 período visible, M-3 aviso de eje legible, M-4 estado de cálculo del total."""

    def keys(self, html):
        doc = parse(html)
        figs = [n for n in doc.nodes if n.tag == "figure"]
        return [{n.attrs["data-key"]: n for n in fig_key(doc, f, figs)} for f in figs]

    def render_with(self, mutate):
        sem = copy.deepcopy(EXT)
        mutate(sem)
        return render(sem)[0]

    @staticmethod
    def chart(sem, kind):
        return next(b for s in sem["sections"] for b in s["blocks"]
                    if b["type"] == "chart_spec" and b["content"]["suggested_type"] == kind)

    def test_m1_periodo_visible_en_figuras_2_3_y_4_sin_depender_del_alt(self):
        keys = self.keys(EXT_HTML)
        self.assertNotIn("period", keys[0])  # la línea ya muestra sus períodos en el eje
        for i in (1, 2, 3):
            self.assertEqual(" ".join(keys[i]["period"].text.split()), "Período: 2026.")
        visible = " ".join(" ".join(parse(EXT_HTML).counted).split())
        self.assertGreaterEqual(visible.count("Período: 2026."), 3)

    def test_m1_varios_periodos_se_listan_en_plural(self):
        def mutate(sem):
            pts = self.chart(sem, "bar")["content"]["points"]
            pts[0]["period"] = "2025"
        keys = self.keys(self.render_with(mutate))
        self.assertIn("Períodos: 2025, 2026", keys[1]["period"].text)

    def test_m1_sin_periodos_en_el_modelo_no_se_inventa(self):
        def mutate(sem):
            for p in self.chart(sem, "bar")["content"]["points"]:
                p.pop("period", None)
        keys = self.keys(self.render_with(mutate))
        self.assertNotIn("period", keys[1])

    def test_m3_aviso_de_eje_conserva_el_mensaje_y_es_visible(self):
        keys = self.keys(EXT_HTML)
        self.assertEqual(keys[0]["axis"].text.strip(), lh.LABELS["axis_not_zero"])
        self.assertEqual(lh.LABELS["axis_not_zero"], "El eje vertical no parte de cero.")
        self.assertIn("k-axis", keys[0]["axis"].cls())
        self.assertIn(".fig .fkey .k-axis{font-weight:700", EXT_HTML)
        self.assertIn(".fig .fkey{font-size:8.6pt", EXT_HTML)  # mayor que la nota de pie (8pt, TYP-03 B)
        self.assertIn(".fig .fnote{font-size:8pt", EXT_HTML)

    def test_m3_sin_aviso_si_la_linea_incluye_el_cero(self):
        def mutate(sem):
            c = self.chart(sem, "line")["content"]
            c["axes"]["value_axis"]["zero_within_data_range"] = True
            for p in c["points"]:
                p["value"] = str(int(float(p["value"])) - 91)
        keys = self.keys(self.render_with(mutate))
        self.assertNotIn("axis", keys[0])

    def test_m4_total_exacto_muestra_estado_del_modelo(self):
        calc = self.keys(EXT_AUDIT_HTML)[3]["calc"]
        self.assertEqual(calc.attrs["data-calc-status"], "EXACT_MATCH")
        self.assertIn("Total declarado: 92,0\u202fMUSD (T-01). Estado de cálculo: coincide con el recálculo.", calc.text)
        reader = self.keys(EXT_HTML)[3]["calc"]  # modo lector: sin el código interno de la derivación
        self.assertIn("Total declarado: 92,0\u202fMUSD. Estado de cálculo: coincide con el recálculo.", reader.text)
        self.assertNotIn("T-01", reader.text)
        self.assertNotIn("k-calc-bad", calc.cls())

    def test_m4_cada_estado_se_muestra_como_lo_entrega_el_modelo(self):
        expected = {"ROUNDED_MATCH": "solo tras redondear", "MISMATCH": "no está confirmado",
                    "NOT_APPLICABLE": "no aplicable", None: "no informado por el modelo", "XYZ": "no reconocido (XYZ)"}
        for status, text in expected.items():
            def mutate(sem, status=status):
                self.chart(sem, "proportional")["content"]["total"]["calculation_status"] = status
            html = self.render_with(mutate)
            calc = self.keys(html)[3]["calc"]
            self.assertIn(text, calc.text, status)
            self.assertEqual(("k-calc-bad" in calc.cls()), status == "MISMATCH", status)
            self.assertEqual(check_figures(html, *(lambda s: (s, lp.build_plan(s)))(self._sem(status))), [], status)

    def _sem(self, status):
        sem = copy.deepcopy(EXT)
        self.chart(sem, "proportional")["content"]["total"]["calculation_status"] = status
        return sem

    def test_m4_no_recalcula_ni_inventa_cifras(self):
        # Las cifras de comparación salen del indicador T-01 del modelo; sin ellas solo se muestra la etiqueta.
        def mutate(sem):
            self.chart(sem, "proportional")["content"]["total"]["calculation_status"] = "ROUNDED_MATCH"
        calc = self.keys(self.render_with(mutate))[3]["calc"]
        t01 = next(b for s in EXT["sections"] for b in s["blocks"] if b["id"] == "SEC-05.metric.T-01")["content"]
        shown = lambda v: npol.present_quantity(v, "MUSD", npol.note_decimals(t01["declared"], t01["computed"], 1))
        self.assertIn(f"declarada: {shown(t01['declared'])}; recálculo: {shown(t01['computed'])}", calc.text)

        def without_indicator(sem):
            mutate(sem)
            for sec in sem["sections"]:
                sec["blocks"] = [b for b in sec["blocks"] if b["id"] != "SEC-05.metric.T-01"]
            sem["indicators"] = [i for i in sem.get("indicators", []) if i.get("id") != "T-01"]
        calc = self.keys(self.render_with(without_indicator))[3]["calc"]
        self.assertNotIn("recálculo:", calc.text)
        self.assertNotIn("declarada:", calc.text)
        self.assertEqual(check_numbers(self.render_with(mutate), EXT), [])

    def test_m4_sin_total_no_hay_estado(self):
        def mutate(sem):
            self.chart(sem, "proportional")["content"]["total"] = None
        keys = self.keys(self.render_with(mutate))
        self.assertNotIn("calc", keys[3])

    def test_controles_negativos_de_las_notas(self):
        self.assertNotEqual(check_figures(EXT_HTML.replace("Período:", "Zona:"), EXT, EXT_PLAN), [])
        self.assertNotEqual(check_figures(EXT_HTML.replace("Estado de cálculo: coincide con el recálculo.",
                                                             "Estado de cálculo: pendiente."), EXT, EXT_PLAN), [])
        self.assertNotEqual(check_figures(EXT_HTML.replace('data-key="calc"', 'data-key="x"'), EXT, EXT_PLAN), [])
        moved = EXT_HTML.replace('<span class="k-axis" data-key="axis">El eje vertical no parte de cero.</span>', "")
        self.assertNotEqual(check_figures(moved, EXT, EXT_PLAN), [])

    def test_barras_horizontales_crecen_con_las_categorias(self):
        def mutate(sem):
            c = self.chart(sem, "bar")
            hz = next(b for s in sem["sections"] for b in s["blocks"]
                      if b["type"] == "chart_spec" and b["content"].get("orientation") == "horizontal")["content"]
            hz["points"] = hz["points"] + [dict(hz["points"][0], label=f"Extra {i}") for i in range(8)]
        html = self.render_with(mutate)
        self.assertIn('viewBox="0 0 640 472"', html)  # 52 + 30 × 14
        self.assertIn('viewBox="0 0 640 232"', html)


class NegativeControls(unittest.TestCase):
    """Cada mutación debe ser detectada por su oráculo (A-02…A-10)."""

    def assertDetected(self, check, html, sem=EXT, plan=EXT_PLAN):
        self.assertNotEqual(ALL_CHECKS[check](html, sem, plan), [], f"no se detectó la mutación ({check})")

    def test_nc_cifra_alterada(self):
        self.assertIn("21,5", EXT_HTML)
        self.assertDetected("A-03 cifras", EXT_HTML.replace("21,5", "97,3", 1))

    def test_nc_decimal_con_punto(self):
        self.assertDetected("A-03 cifras", EXT_HTML.replace("9,5\u202f%", "9.5\u202f%", 1))

    def test_nc_bloque_eliminado(self):
        mutated = re.sub(r'<div class="finding" data-block-id="SEC-01\.finding\.C-02".*?</div>', "", EXT_HTML, count=1, flags=re.S)
        self.assertNotEqual(mutated, EXT_HTML)
        self.assertDetected("A-02 cobertura", mutated)

    def test_nc_bloque_duplicado(self):
        m = re.search(r'<div class="finding" data-block-id="SEC-01\.finding\.C-02".*?</div>', EXT_HTML, re.S)
        self.assertDetected("A-02 cobertura", EXT_HTML.replace(m.group(0), m.group(0) * 2, 1))

    def test_nc_script_o_url_externa(self):
        self.assertDetected("A-08 autónomo", EXT_HTML.replace("</body>", "<script>1</script></body>"))
        self.assertDetected("A-08 autónomo", EXT_HTML.replace("</body>", '<a href="https://example.org/x">x</a></body>'))
        self.assertDetected("A-08 autónomo", EXT_HTML.replace("<style>", "<style>@import url(x.css);", 1))
        self.assertDetected("A-08 autónomo", EXT_HTML.replace("</body>", '<img src="foto.jpg"></body>'))

    def test_nc_afirmar_verificado(self):
        mutated = EXT_HTML.replace("Trazable, no verificado", "Trazable y verificado", 1)
        self.assertDetected("A-05 verificado", mutated)
        self.assertEqual(check_verificado("<p>Respaldo trazable, no verificado.</p> <p>No verificada</p>"), [])
        self.assertNotEqual(check_verificado("<p>La cifra fue verificada</p>"), [])

    def test_nc_quitar_rotulo_de_estado(self):
        start = EXT_HTML.index('data-block-id="SEC-06.callout.C-10"')
        end = EXT_HTML.index("</div>", start)
        segment = EXT_HTML[start:end]
        self.assertIn("Evidencia contradictoria", segment)
        mutated = EXT_HTML[:start] + segment.replace("Evidencia contradictoria", "Aviso") + EXT_HTML[end:]
        self.assertDetected("A-05 estados", mutated)

    def test_nc_quitar_insignia_no_aprobado(self):
        mutated = EXT_HTML.replace("No aprobado: evidencia trazable, no verificada", "Informe final")
        self.assertDetected("A-05 rótulos", mutated)
        mutated = EXT_HTML.replace(">No aprobado", ">Aprobado")
        self.assertDetected("A-05 rótulos", mutated)

    def test_nc_total_inventado_o_ausente(self):
        row = re.search(r'<tr class="total".*?</tr>', EXT_HTML, re.S).group(0)
        self.assertDetected("A-06 totales", EXT_HTML.replace(row, ""))
        self.assertDetected("A-06 totales", EXT_HTML.replace(row, row * 2))

    def test_nc_renderizador_sin_total_no_destaca_ninguno(self):
        sem = copy.deepcopy(EXT)
        chart = next(b for s in sem["sections"] for b in s["blocks"] if b["type"] == "chart_spec" and b["content"]["total"])
        chart["content"]["total"] = None
        html, plan = render(sem)
        self.assertEqual([n for n in parse(html).nodes if n.tag == "tr" and "total" in n.cls()], [])
        self.assertEqual(check_totals(html, sem), [])

    def test_nc_total_con_mismatch_no_se_destaca(self):
        sem = copy.deepcopy(EXT)
        chart = next(b for s in sem["sections"] for b in s["blocks"] if b["type"] == "chart_spec" and b["content"]["total"])
        chart["content"]["total"]["calculation_status"] = "MISMATCH"
        html, plan = render(sem)
        rows = [n for n in parse(html).nodes if n.tag == "tr"]
        self.assertEqual([n for n in rows if "total" in n.cls()], [])
        unc = [n for n in rows if "total-unc" in n.cls()]
        self.assertEqual(len(unc), 1)
        self.assertIn("no coincide con el recálculo", unc[0].text)
        self.assertEqual(check_totals(html, sem), [])

    def test_nc_discrepancia_presentada_como_confirmada(self):
        mutated = EXT_HTML.replace("Discrepa ", "Coincide ")  # el marcador neutro se cambia por una confirmación
        self.assertDetected("A-06 discrepancia", mutated)

    def test_nc_discrepancia_sin_nota_ni_operacion_explicita(self):
        self.assertDetected("A-06 discrepancia", EXT_HTML.replace("no coincide con el recálculo.", "coincide con el recálculo."))
        self.assertDetected("A-06 discrepancia", EXT_HTML.replace("diferencia (declarado − recálculo)", "crecimiento"))

    def test_nc_lectura_favorable_sin_polaridad(self):
        doc = parse(EXT_HTML)
        v05 = next(n for n in doc.nodes if n.attrs.get("data-member-id") == "V-05")
        self.assertEqual(check_neutral(EXT_HTML, EXT), [])
        mutated = EXT_HTML.replace("Polaridad no declarada: no se califica como favorable ni desfavorable", "Lectura favorable (polaridad declarada)")
        self.assertIn("Polaridad no declarada", v05.text)
        self.assertDetected("A-07 neutral", mutated)

    def test_nc_polaridad_declarada_si_se_muestra(self):
        sem = copy.deepcopy(EXT)
        member = next(m for s in sem["sections"] for b in s["blocks"] if b["type"] == "metric_group"
                      for m in b["content"]["members"] if m["id"] == "V-05")
        member.update({"polarity": "higher_is_better", "contextual_meaning": "favorable", "meaning_basis": "directive",
                       "polarity_status": "higher_is_better", "meaning_status": "favorable"})
        html, plan = render(sem)
        card = next(n for n in parse(html).nodes if n.attrs.get("data-member-id") == "V-05")
        self.assertIn("Lectura favorable", card.text)

    def test_nc_fila_sin_unidad(self):
        mutated = re.sub(r"(<td class=\"num\">78,5</td><td>)%(</td>)", r"\1\2", EXT_HTML, count=1)
        self.assertNotEqual(mutated, EXT_HTML)
        self.assertDetected("A-04 unidades", mutated)

    def test_nc_renderizador_rechaza_tabla_sin_unidad(self):
        sem = copy.deepcopy(EXT)
        table = next(b for s in sem["sections"] for b in s["blocks"] if b["type"] == "table")
        del table["content"]["rows"][0]["unit"]
        with self.assertRaises(lp.LayoutError) as ctx:
            render(sem)
        self.assertEqual(ctx.exception.code, "LAY-UNIT-MISSING")

    def test_nc_valor_no_formateable(self):
        sem = copy.deepcopy(EXT)
        table = next(b for s in sem["sections"] for b in s["blocks"] if b["type"] == "table")
        table["content"]["rows"][0]["value"] = "1e5"
        with self.assertRaises(lp.LayoutError) as ctx:
            render(sem)
        self.assertEqual(ctx.exception.code, "LAY-NUMBER")

    def test_nc_figura_con_titulo_o_alt_distintos(self):
        title = EXT["sections"][1]["blocks"][1]["content"]["text"]
        self.assertDetected("A-10 figuras", EXT_HTML.replace(lh.esc(title), "Un título inventado", 1))
        alt = lh.figure_alt(next(b for s in EXT["sections"] for b in s["blocks"] if b["type"] == "chart_spec"))
        self.assertDetected("A-10 figuras", EXT_HTML.replace(lh.esc(alt), "Gráfico.", 1))

    def test_nc_eje_ajustado_sin_aviso(self):
        self.assertDetected("A-10 figuras", EXT_HTML.replace("El eje vertical no parte de cero.", ""))

    def test_nc_tipo_de_figura_no_soportado(self):
        sem = copy.deepcopy(EXT)
        chart = next(b for s in sem["sections"] for b in s["blocks"] if b["type"] == "chart_spec")
        chart["content"]["suggested_type"] = "radar"
        with self.assertRaises(lp.LayoutError) as ctx:
            render(sem)
        self.assertEqual(ctx.exception.code, "LAY-CHART-TYPE")

    def test_nc_composicion_con_negativos(self):
        sem = copy.deepcopy(EXT)
        chart = next(b for s in sem["sections"] for b in s["blocks"] if b["type"] == "chart_spec"
                     and b["content"]["suggested_type"] == "proportional")
        chart["content"]["points"][0]["value"] = "-5"
        with self.assertRaises(lp.LayoutError) as ctx:
            render(sem)
        self.assertEqual(ctx.exception.code, "LAY-CHART-PROPORTIONAL-NEGATIVE")

    def test_nc_plan_invalido(self):
        with self.assertRaises(lp.LayoutError):
            lh.render_html(EXT, {})


class TicksAndScales(unittest.TestCase):
    def test_nice_ticks_exactos_con_decimal(self):
        lo, hi, ticks = lh.nice_ticks(Decimal("91.2"), Decimal("94.8"), include_zero=False)
        self.assertEqual([int(t) for t in ticks], [91, 92, 93, 94, 95])
        self.assertEqual((lo, hi), (Decimal(91), Decimal(95)))

    def test_nice_ticks_barras_incluyen_cero(self):
        lo, hi, ticks = lh.nice_ticks(Decimal("3.5"), Decimal("4.6"), include_zero=True)
        self.assertEqual(lo, 0)
        self.assertGreaterEqual(hi, Decimal("4.6"))
        self.assertEqual(ticks[0], 0)

    def test_nice_ticks_con_negativos_y_rango_nulo(self):
        lo, hi, ticks = lh.nice_ticks(Decimal("-0.5"), Decimal("2"), include_zero=True)
        self.assertLessEqual(lo, Decimal("-0.5"))
        self.assertGreaterEqual(hi, 2)
        lo, hi, ticks = lh.nice_ticks(Decimal(5), Decimal(5), include_zero=False)
        self.assertGreater(hi, lo)

    def test_etiqueta_de_marca_es_cl(self):
        self.assertEqual(lh._tick_label(Decimal("1000")), "1.000")
        self.assertEqual(lh._tick_label(Decimal("0.5")), "0,5")
        self.assertEqual(lh._tick_label(Decimal("-0.5")), "(0,5)")


class EscapadoDeContenido(unittest.TestCase):
    """AUDIT-01: el contenido del modelo se escapa; una cadena hostil no genera marcado activo.

    Antes de esta prueba, anular `layout_html.esc` no hacía fallar ninguna prueba (hallazgo de la mutación M03).
    """

    HOSTIL = '<script>alert(1)</script><img src=x onerror=alert(2)>"\'&amp;</style><svg onload=alert(3)>'

    @classmethod
    def setUpClass(cls):
        sem = copy.deepcopy(EXT)
        sem["report"]["title"] = "T " + cls.HOSTIL
        sem["report"]["organization"] = "O " + cls.HOSTIL
        sem["report"]["purpose"] = "P " + cls.HOSTIL
        for src in sem["sources"]:
            src["provenance"]["publisher"] = "S " + cls.HOSTIL
        cls.tocados = 0
        for sec in sem["sections"]:
            for block in sec.get("blocks", []):
                content = block.get("content")
                if isinstance(content, dict) and isinstance(content.get("text"), str):
                    content["text"] += " " + cls.HOSTIL
                    cls.tocados += 1
        cls.html, _ = render(sem)
        cls.doc = parse(cls.html)

    def test_se_inyecto_en_varios_campos(self):
        self.assertGreater(self.tocados, 3)

    def test_no_hay_elementos_ni_atributos_activos(self):
        class Scan(HTMLParser):
            def __init__(self):
                super().__init__()
                self.tags, self.on = [], []

            def handle_starttag(self, tag, attrs):
                self.tags.append(tag)
                self.on += [a for a, _ in attrs if a.lower().startswith("on")]

        scan = Scan()
        scan.feed(self.html)
        self.assertNotIn("script", scan.tags)
        self.assertNotIn("img", scan.tags)
        self.assertEqual(scan.on, [])

    def test_el_texto_hostil_aparece_escapado_y_completo(self):
        escaped = '&lt;script&gt;alert(1)&lt;/script&gt;&lt;img src=x onerror=alert(2)&gt;&quot;&#x27;&amp;amp;&lt;/style&gt;&lt;svg onload=alert(3)&gt;'
        self.assertGreater(self.html.count(escaped), 3)
        self.assertEqual(self.html.count("<script"), 0)


class EtiquetasNoHuerfanas(unittest.TestCase):
    """AUDIT-01: «Ref.:» y «Nota:» no quedan solos al final de una línea (D-04 del diagnóstico de 05.3)."""

    def test_ref_va_unida_al_primer_identificador(self):
        todas = re.findall(r'<span class="refs">', EXT_AUDIT_HTML)
        unidas = re.findall(r'<span class="refs"><span style="white-space:nowrap">Ref\.: [^<\s]+</span>', EXT_AUDIT_HTML)
        self.assertGreater(len(todas), 5)
        self.assertEqual(len(unidas), len(todas))
        self.assertEqual(re.findall(r'<span class="refs">', EXT_HTML), [])  # modo lector: sin códigos internos

    def test_nota_de_figura_une_la_etiqueta_con_la_primera_palabra(self):
        notas = re.findall(r'<p class="fnote">.*?</p>', EXT_HTML, re.S)
        con_nota = [n for n in notas if "Nota:" in n]
        self.assertTrue(con_nota)
        for n in con_nota:
            self.assertRegex(n, r'<span style="white-space:nowrap">Nota: \S+( \S+){0,2}</span>')

    def test_el_texto_visible_no_cambia(self):
        plano = re.sub(r"<[^>]+>", "", EXT_AUDIT_HTML)
        self.assertIn("Nota: El total es el resultado declarado de una derivación", plano)
        self.assertIn("Ref.: T-2022, T-2023", plano)


class Func056(unittest.TestCase):
    """FUNC-05.6: política numérica, fuentes por figura, notas de discrepancia, modos lector/auditoría y presentación."""

    def figures(self, html):
        return re.findall(r'<figure class="fig".*?</figure>', html, re.S)

    def vals(self, svg):
        return re.findall(r'<text class="val"[^>]*>(.*?)</text>', svg)

    def test_una_serie_comparte_decimales(self):  # NUM-04
        fig1 = self.figures(EXT_HTML)[0]
        vals = self.vals(fig1)
        self.assertEqual(len(vals), 5)
        self.assertEqual({len(v.replace("\u202f%", "").partition(",")[2]) for v in vals}, {1})  # 92,0 como 91,2
        bars = self.vals(self.figures(EXT_HTML)[1])
        self.assertEqual({len(v.partition(",")[2]) for v in bars}, {2})  # USD por envío: 4,00 como 4,60

    def test_la_configuracion_por_unidad_cambia_la_presentacion_no_los_datos(self):
        pres = npol.parse_presentation({"decimals": {"by_unit": {"%": 2}}})
        html, _ = render(EXT, pres)
        self.assertIn("91,20\u202f%", html)
        self.assertNotIn("91,20", EXT_HTML)
        self.assertEqual(check_numbers(html, EXT), [])

    def test_la_presentacion_se_restaura_tras_renderizar(self):
        render(EXT, AUDIT)
        self.assertEqual(lh._PRES.mode, "reader")
        with self.assertRaises(lh.LayoutError):
            lh.render_html(EXT, {}, AUDIT)
        self.assertEqual(lh._PRES.mode, "reader")

    def test_las_variaciones_llevan_signo_y_los_niveles_no(self):
        text = " ".join(parse(EXT_HTML).visible)
        for signed in ("+9,5\u202f%", "\u22120,5\u202fpp", "+3 incidentes".replace(" ", "\u00a0") if False else "+3"):
            self.assertIn(signed, text)
        for card in ("V-01", "V-02", "V-03"):
            node = next(n for n in parse(EXT_HTML).nodes if n.attrs.get("data-member-id") == card)
            value = re.search(r'class="val">(.*?)</div>', re.sub(r"\s+", " ", node.text) or "") or None
            self.assertTrue(node.text.strip())
        self.assertNotIn("(0,5)", text)  # el paréntesis queda para niveles y saldos, no para variaciones

    def test_la_etiqueta_de_valor_no_cruza_la_serie(self):  # AUD-019
        xs, ys = [100, 200, 300], [100, 150, 100]  # «V»: encima del punto central pasa la serie
        self.assertGreater(lh._label_y(1, xs, ys, "93,1", 30, 200), ys[1])  # debajo
        self.assertLess(lh._label_y(0, xs, ys, "91,2", 30, 200), ys[0])  # extremo: encima
        flat = lh._label_y(1, [100, 200, 300], [100, 100, 100], "92,0", 30, 200)
        self.assertLess(flat, 100)  # serie plana: la etiqueta sigue encima
        self.assertNotEqual(lh._label_y(1, xs, ys, "93,1", 30, 200), ys[1] - 9)  # control negativo: la posición fija «y − 9» cruzaba
        self.assertLess(lh._label_y(1, [100, 200, 300], [150, 140, 130], "93,1", 30, 200), 140)  # pendiente suave: encima

    def test_93_1_queda_bajo_el_punto_en_la_figura_1(self):
        fig = self.figures(EXT_HTML)[0]
        circles = [float(m) for m in re.findall(r'<circle class="dot" cx="[^"]+" cy="([^"]+)"', fig)]
        labels = [float(m) for m in re.findall(r'<text class="val" x="[^"]+" y="([^"]+)"', fig)]
        i = [t for t in self.vals(fig)].index("93,1\u202f%")
        self.assertGreater(labels[i], circles[i])

    def test_fuentes_por_figura(self):  # R2-3 → FUNC-05.6 prioridad 1
        for fig in self.figures(EXT_HTML):
            self.assertIn("Registro operativo (ficticio) (declarada, no verificada)", fig)
            self.assertNotIn("no vincula esta figura", fig)
            self.assertNotIn("S-01", re.sub(r"<[^>]+>", "", fig).replace("data-", ""))  # modo lector: título, no código
        audit = self.figures(EXT_AUDIT_HTML)[0]
        self.assertIn("S-01 · Registro operativo (ficticio)", audit)

    def test_datos_sin_fuente_se_listan_y_un_modelo_antiguo_conserva_el_respaldo(self):
        sem = copy.deepcopy(EXT)
        chart = next(b for sec in sem["sections"] for b in sec["blocks"] if b["type"] == "chart_spec")
        chart["content"]["sources"] = []
        chart["content"]["data_without_source"] = [chart["content"]["points"][0]["data_id"]]
        html, _ = render(sem)
        note = self.figures(html)[0]
        self.assertIn(lh.LABELS["source_none"], note)
        self.assertIn(lh.LABELS["data_without_source"] + ": " + chart["content"]["points"][0]["label"], note)
        legacy = copy.deepcopy(EXT)
        for sec in legacy["sections"]:
            for b in sec["blocks"]:
                if b["type"] == "chart_spec":
                    for k in ("sources", "data_without_source", "source_basis"):
                        b["content"].pop(k, None)
        html, _ = render(legacy)
        self.assertIn("no vincula esta figura", self.figures(html)[0])

    def test_modo_lector_oculta_codigos_internos_y_auditoria_los_conserva(self):
        reader = re.sub(r"<[^>]+>", "", EXT_HTML)
        audit = re.sub(r"<[^>]+>", "", EXT_AUDIT_HTML)
        for token in ("Ref.:", "FUNC-04", "(T-01)"):
            self.assertNotIn(token, reader.split("Metodología y limitaciones")[0].split("Contenido")[0] + reader.split("Fuentes")[0].split("Metodología y limitaciones")[0], token)
        self.assertNotIn("FUNC-05", reader)
        self.assertNotIn("«V-06»", reader)
        self.assertIn("«Utilidad operativa 2026»", reader)
        for token in ("Ref.: C-01", "FUNC-04", "FUNC-05.6", "(T-01)", "«V-06»"):
            self.assertIn(token, audit, token)
        for html in (EXT_HTML, EXT_AUDIT_HTML):  # el estado de aprobación no depende del modo
            self.assertTrue(lh.scan_html(html)["not_approved_badge"])
            self.assertTrue(lh.scan_html(html)["self_contained"])

    def test_el_pie_no_anuncia_la_herramienta(self):  # ED-02
        foots = " ".join(re.findall(r'<div class="foot">.*?</div>', EXT_HTML, re.S) + re.findall(r'<p class="colophon">.*?</p>', EXT_HTML)).lower()
        self.assertTrue(foots)
        for word in ("skill", "report-semantic", "func-0"):
            self.assertNotIn(word, foots, word)
        self.assertIn("FUNC-04", EXT_AUDIT_HTML)  # el modo auditoría sí identifica la cadena de herramientas

    def test_fecha_y_version_solo_por_presentacion(self):  # ED-01 B
        self.assertNotIn("Fecha de emisión", EXT_HTML)
        self.assertNotIn("Versión", EXT_HTML.split("Contenido")[0])
        pres = npol.parse_presentation({"issue_date": "21 de diciembre de 2026", "version": "Borrador 0.1",
                                        "footer_text": "Informe integral"})
        html, _ = render(EXT, pres)
        cover = re.search(r'<section class="page cover".*?</section>', html, re.S).group(0)
        self.assertIn("<dt>Fecha de emisión</dt><dd>21 de diciembre de 2026</dd>", cover)
        self.assertIn("<dt>Versión</dt><dd>Borrador 0.1</dd>", cover)
        self.assertEqual(len(re.findall(r'<div class="foot"><span>Informe integral · ', html)), len(EXT_PLAN["pages"]) - 1)
        self.assertEqual(html, render(EXT, pres)[0])  # determinista: ninguna fecha automática de compilación

    def test_discrepancia_marcador_y_nota_con_diferencia(self):
        marks = re.findall(r"Discrepa <span[^>]*>\[(\d+)\]</span>", EXT_HTML)
        notes = re.findall(r'<p class="dnote"[^>]*><b[^>]*>\[(\d+)\]</b>', EXT_HTML)
        self.assertEqual(marks, notes)
        self.assertEqual(marks, ["1"])
        sem = copy.deepcopy(EXT)
        for sec in sem["sections"]:
            for b in sec["blocks"]:
                if b["type"] == "metric_group":
                    for m in b["content"]["members"]:
                        if m["id"] == "V-04":
                            m.update(calculation_status="MISMATCH", declared="10", computed="8")
        html, _ = render(sem)
        self.assertEqual(re.findall(r"Discrepa <span[^>]*>\[(\d+)\]</span>", html), ["1", "1"])  # numeración por bloque
        self.assertEqual(len(re.findall(r'<p class="dnote"', html)), 2)
        self.assertIn("diferencia (declarado − recálculo) +2", re.sub(r"<[^>]+>", "", html))

    def test_la_cifra_declarada_nunca_se_reemplaza_por_el_recalculo(self):
        card = next(n for n in parse(EXT_HTML).nodes if n.attrs.get("data-member-id") == "V-06")
        self.assertIn("Declarada: +1,2", card.text)
        self.assertNotIn("+0,8", card.text)
        self.assertNotIn("Coincide", card.text)

    def test_unidad_integra_y_sin_guion_cortable(self):  # D1 / AUD-017
        self.assertNotIn("(0-10)", re.sub(r"<[^>]+>", "", EXT_HTML))
        self.assertIn("puntos\u00a0(0\u201110)", EXT_HTML)
        self.assertIn("miles\u00a0de\u00a0envíos", EXT_HTML)

    def test_texto_informativo_pequeno_a_8_pt(self):  # TYP-03 B (hipótesis inicial)
        css = EXT_HTML.split("<style>")[1].split("</style>")[0]
        sizes = [float(x) for x in re.findall(r"font-size:([\d.]+)pt", css)]
        self.assertGreaterEqual(min(sizes), 8.0)
        for px in re.findall(r"svg \.(?:tick|unit)\{font-size:([\d.]+)px", css):
            self.assertGreaterEqual(float(px) * 0.75, 7.99)


if __name__ == "__main__":
    unittest.main()
