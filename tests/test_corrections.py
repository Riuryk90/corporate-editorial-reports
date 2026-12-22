# -*- coding: utf-8 -*-
"""Pruebas de las correcciones objetivas D-02 (modo lector y SEM-09), D-03 (valores exactos), D-04 (polaridad) y D-05
(casos numéricos y símbolos). Solo biblioteca estándar; escenarios sintéticos y ficticios.

Ejecución: python -I -B -X utf8 -m unittest discover -s tests -p "test_corrections.py"
"""
from __future__ import annotations

import copy
import html as htmllib
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(ROOT, "tools")
sys.dont_write_bytecode = True
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import editorial_composer as ec  # noqa: E402
import layout_html as lh  # noqa: E402
import layout_plan as lp  # noqa: E402
import number_policy as npol  # noqa: E402

EX = os.path.join(ROOT, "examples")
AUDIT = npol.parse_presentation({"mode": "audit"})


def load(name):
    with open(os.path.join(EX, name), "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))


def compose(input_name, directives_name=None):
    directives = None
    if directives_name:
        with open(os.path.join(EX, directives_name), "rb") as fh:
            directives = fh.read()
    with open(os.path.join(EX, input_name), "rb") as fh:
        out = ec.compose_bytes(fh.read(), directives)
    return out if isinstance(out, dict) else json.loads(out)


def render(sem, presentation=None):
    plan = lp.build_plan(sem)
    return lh.render_html(sem, plan, presentation), plan


def visible_text(html):
    body = html[html.index("<body"):]
    body = re.sub(r"<style.*?</style>|<svg.*?</svg>", " ", body, flags=re.S)
    body = re.sub(r"<[^>]+>", " ", body)
    return " ".join(htmllib.unescape(body).split())


EXT_DIR = "synthetic-editorial-extended-directives.json"
EXT01 = compose("synthetic-editorial-extended-input.json", EXT_DIR)
EXT02 = compose("synthetic-editorial-extended-input-v02.json", EXT_DIR)
NUM = compose("synthetic-numeric-cases-input.json", "synthetic-numeric-cases-directives.json")
R01, _ = render(EXT01)
A01, _ = render(EXT01, AUDIT)
R02, _ = render(EXT02)
A02, _ = render(EXT02, AUDIT)
RNUM, _ = render(NUM)
ANUM, _ = render(NUM, AUDIT)

INTERNAL = re.compile(r"FUNC-0\d|report-input|report-semantic|`|\b(?:CHT|LMT|CMP|EVL|SEM|DAT|LNK|STR|REF|TBL)-[A-Z0-9-]+|Ref\.:")


def ids_of(doc):
    out = set()
    for key in ("sources", "data", "derivations", "claims", "references"):
        out.update(i["id"] for i in doc.get(key, []) if isinstance(i, dict) and "id" in i)
    return out


class ReaderMode(unittest.TestCase):
    """D-02: el cuerpo del informe no lleva nombres de herramientas, de campos ni códigos; el modo auditoría los conserva."""

    def test_the_reader_text_has_no_tool_names_field_names_or_technical_codes(self):
        for name, h in (("v0.1", R01), ("v0.2", R02), ("numérico", RNUM)):
            self.assertIsNone(INTERNAL.search(visible_text(h)), (name, INTERNAL.search(visible_text(h))))

    def test_no_identifier_of_the_input_appears_in_the_reader_text(self):
        for doc, h in ((load("synthetic-editorial-extended-input.json"), R01), (load("synthetic-editorial-extended-input-v02.json"), R02),
                       (load("synthetic-numeric-cases-input.json"), RNUM)):
            text = visible_text(h)
            leaked = [i for i in sorted(ids_of(doc)) if re.search(r"(?<![\w-])" + re.escape(i) + r"(?![\w-])", text)]
            self.assertEqual(leaked, [])

    def test_the_audit_mode_keeps_the_references_so_no_evidence_is_lost(self):
        for h in (A01, A02):
            text = visible_text(h)
            for token in ("FUNC-02", "FUNC-03", "report-input", "Ref.:", "S-01"):
                self.assertIn(token, text, token)

    def test_the_methodology_uses_plain_steps_and_plain_operand_order_in_reader_mode(self):
        text = visible_text(R02)
        self.assertIn("El contenido recibido se valida antes de componer el informe", text)
        self.assertIn("Operaciones sensibles al orden: variación absoluta", text)
        self.assertNotIn("inputs", text)
        self.assertIn("report-input v0.2 (FUNC-02)", visible_text(A02))  # la versión del contrato declarada, no una fija
        self.assertIn("report-input v0.1 (FUNC-02)", visible_text(A01))

    def test_the_model_keeps_both_step_texts(self):
        steps = [b for s in EXT02["sections"] for b in s["blocks"] if b["type"] == "methodology"][0]["content"]["steps"]
        self.assertIn("FUNC-02", steps[0]["text"])
        self.assertNotIn("FUNC-02", steps[0]["reader_text"])

    def test_source_kind_and_sensitivity_are_shown_in_spanish_to_the_reader(self):
        text = visible_text(RNUM)
        self.assertIn("(Conjunto de datos)", text)
        self.assertIn("Sensibilidad: sintética", text)
        self.assertIn("Sensibilidad: synthetic", visible_text(ANUM))

    def test_readiness_states_have_a_reader_wording(self):
        text = visible_text(RNUM)
        self.assertIn("Trazabilidad: trazable, no verificada", text)
        self.assertNotIn("traceable_not_verified", text)


class FigureNotes(unittest.TestCase):
    """SEM-09: los motivos por los que no se propuso una figura se muestran como texto comprensible."""

    def notes(self, sem):
        return [b for s in sem["sections"] for b in s["blocks"] if b["type"] == "note" and b["content"].get("kind") == "figures_not_proposed"]

    def test_the_reasons_are_a_model_block_with_codes_only_in_entries(self):
        blocks = self.notes(EXT01)
        self.assertEqual(sorted(b["id"] for b in blocks), ["SEC-07.note.figures"])  # la de SEC-01 es de detalle (nivel «detailed»)
        b = blocks[0]
        self.assertEqual(b["content"]["entries"][0]["code"], "CHT-CONFLICTING-DATA")
        self.assertNotIn("CHT-", " ".join(b["content"]["items"]))
        self.assertEqual(b["evidence"], [])  # la nota no hereda el estado de los datos que menciona

    def test_the_reader_sees_the_reason_and_the_affected_data_by_label(self):
        text = visible_text(R01)
        self.assertIn("Figuras no incluidas", text)
        self.assertIn("un gráfico sería engañoso. Datos afectados: Capacidad de almacenamiento 2026, Capacidad de almacenamiento 2026", text)
        self.assertNotIn("CHT-CONFLICTING-DATA", text)

    def test_the_audit_mode_adds_the_code_and_the_ids(self):
        text = visible_text(A01)
        self.assertIn("CHT-CONFLICTING-DATA", text)
        self.assertIn("Datos afectados: K-A, K-B", text)

    def test_benign_reasons_are_detail_level_and_serious_ones_are_not(self):
        self.assertEqual({b["id"]: b["priority"] for b in self.notes(EXT01)}, {"SEC-07.note.figures": "important"})
        d = json.dumps({"directives_version": "0.1", "synthesis_level": "detailed"}).encode("utf-8")
        with open(os.path.join(EX, "synthetic-editorial-extended-input.json"), "rb") as fh:
            out = ec.compose_bytes(fh.read(), d)
        out = out if isinstance(out, dict) else json.loads(out)
        self.assertEqual({b["id"]: b["priority"] for b in self.notes(out)},
                         {"SEC-01.note.figures": "supporting", "SEC-07.note.figures": "important"})

    def test_every_block_of_the_plan_is_still_placed(self):
        for sem in (EXT01, EXT02, NUM):
            plan = lp.build_plan(sem)
            self.assertEqual(plan["unplaced"], [])


class ExactValues(unittest.TestCase):
    """D-03: ninguna tabla se llama «exacta» y se avisa cuando la presentación redondea; el modelo conserva el valor íntegro."""

    def table_sem(self, value):
        sem = copy.deepcopy(EXT01)
        table = [b for s in sem["sections"] for b in s["blocks"] if b["type"] == "table"][0]
        row = next(r for r in table["content"]["rows"] if r["unit"] == "MUSD")
        row["value"] = value
        return sem

    def test_no_caption_claims_exactness(self):
        for h in (R01, A01, R02, RNUM):
            self.assertNotIn("Valores exactos", visible_text(h))
            self.assertNotIn("valores exactos", visible_text(h).lower())

    def test_a_note_appears_when_the_presentation_rounds_and_the_model_keeps_the_full_value(self):
        sem = self.table_sem("92.456")
        h, _ = render(sem)
        self.assertIn("Cifras redondeadas para su presentación", visible_text(h))
        self.assertIn("92,5", visible_text(h))
        row = [r for s in sem["sections"] for b in s["blocks"] if b["type"] == "table" for r in b["content"]["rows"] if r["value"] == "92.456"]
        self.assertEqual(len(row), 1)  # el modelo no se tocó

    def test_no_note_when_nothing_is_rounded(self):
        self.assertNotIn("Cifras redondeadas", visible_text(RNUM))
        self.assertNotIn("data-gen=\"round-note\"", R01)

    def test_the_composer_describes_its_tables_without_claiming_exactness(self):
        for text in ec.TABLE_RULES.values():
            self.assertNotIn("exact", text.lower())


class Polarity(unittest.TestCase):
    """D-04: favorable, desfavorable, neutralidad declarada, polaridad no declarada y significado no determinado son distintos."""

    def status(self, sem):
        return {i["id"]: i for i in sem["indicators"]}

    def members(self, sem):
        out = {}
        for s in sem["sections"]:
            for b in s["blocks"]:
                if b["type"] == "metric_group":
                    out.update({m["id"]: m for m in b["content"]["members"]})
                elif b["type"] == "metric":
                    out[b["content"]["id"]] = b["content"]
        return out

    def test_each_situation_has_its_own_status(self):
        m = self.members(NUM)
        got = {k: (m[k]["polarity_status"], m[k]["meaning_status"]) for k in ("V-A", "V-B", "V-C", "V-D", "V-E", "V-F", "V-G", "V-H", "V-I")}
        self.assertEqual(got["V-A"], ("higher_is_better", "favorable"))
        self.assertEqual(got["V-B"], ("lower_is_better", "favorable"))  # bajó y menos es mejor
        self.assertEqual(got["V-C"], ("neutral", "neutral_declared"))
        self.assertEqual(got["V-D"], ("not_declared", "polarity_not_declared"))
        self.assertEqual(got["V-E"], ("not_declared", "polarity_not_declared"))
        self.assertEqual(got["V-G"], ("lower_is_better", "favorable"))

    def test_unfavorable_is_distinct(self):
        d = {"directives_version": "0.1", "indicator_polarity": {"V-A": "lower_is_better"}}
        with open(os.path.join(EX, "synthetic-numeric-cases-input.json"), "rb") as fh:
            sem = ec.compose_bytes(fh.read(), json.dumps(d).encode("utf-8"))
        sem = sem if isinstance(sem, dict) else json.loads(sem)
        self.assertEqual(self.members(sem)["V-A"]["meaning_status"], "unfavorable")

    def test_no_change_with_a_declared_polarity_is_not_neutrality(self):
        d = {"directives_version": "0.1", "indicator_polarity": {"V-C": "higher_is_better"}}
        with open(os.path.join(EX, "synthetic-numeric-cases-input.json"), "rb") as fh:
            sem = ec.compose_bytes(fh.read(), json.dumps(d).encode("utf-8"))
        sem = sem if isinstance(sem, dict) else json.loads(sem)
        self.assertEqual(self.members(sem)["V-C"]["meaning_status"], "no_change")

    def test_a_declared_polarity_without_a_confirmed_figure_is_not_determined(self):
        sem = compose("synthetic-editorial-extended-input.json", EXT_DIR)
        members = self.members(sem)
        for k, m in members.items():
            if m.get("polarity") and m.get("meaning_basis") == "withheld":
                self.assertEqual(m["meaning_status"], "not_determined", k)

    def test_the_absence_of_polarity_is_never_read_as_neutrality(self):
        for sem in (EXT01, NUM):
            for m in self.members(sem).values():
                if m.get("kind") == "change" and m.get("polarity") is None:
                    self.assertEqual(m["meaning_status"], "polarity_not_declared")
                    self.assertNotEqual(m["contextual_meaning"], "neutral")

    def test_the_reader_sees_five_different_wordings(self):
        text = visible_text(RNUM)
        for phrase in ("Lectura favorable (polaridad declarada)", "Neutralidad declarada: no se califica como favorable ni desfavorable",
                       "Polaridad no declarada: no se califica como favorable ni desfavorable"):
            self.assertIn(phrase, text)
        self.assertNotIn("Lectura neutra", text)
        self.assertNotIn("sin polaridad declarada", text)

    def test_a_trend_chart_exposes_its_polarity_status(self):
        sem = compose("synthetic-editorial-extended-input.json", EXT_DIR)
        trend = [b["content"] for s in sem["sections"] for b in s["blocks"] if b["type"] == "chart_spec" and b["content"]["communicative_goal"] == "trend"]
        self.assertTrue(trend)
        for c in trend:
            self.assertIn(c["meaning_status"], ("polarity_not_declared", "not_determined", "favorable", "unfavorable", "neutral_declared", "no_change"))
            self.assertEqual(c["polarity_status"], "not_declared") if c["contextual_meaning"] == "unknown" and c["meaning_basis"] == "none" else None


class NumericCases(unittest.TestCase):
    """D-05: cifras cercanas a cero, cero exacto, negativos de nivel, precisiones y símbolos, en HTML."""

    text = visible_text(RNUM)

    def test_near_zero_variations_keep_their_sign(self):
        for token in ("+<0,1 %", "−<0,1 %", "−<0,1 pp", "+<0,1 pp"):
            self.assertIn(token, self.text, token)

    def test_exact_zero_is_shown_as_zero_and_as_no_change(self):
        self.assertIn("0 sucursales", self.text)
        card = re.search(r"Sucursales 2026.*?Coincide con el recálculo", self.text)
        self.assertIsNotNone(card)
        self.assertIn("Sin cambio", card.group(0))
        self.assertNotIn("+0 sucursales", self.text)
        self.assertNotIn("−0 sucursales", self.text)

    def test_negative_levels_are_in_parentheses_and_the_variation_has_a_sign(self):
        self.assertIn("(3,2) MUSD", self.text)
        self.assertIn("(1,1) MUSD", self.text)
        self.assertIn("+2,1 MUSD", self.text)
        self.assertNotIn("−3,2 MUSD", self.text)
        self.assertNotIn("((", self.text)  # un nivel negativo no se envuelve en un segundo par de paréntesis
        self.assertIn("Base: Resultado neto 2025 (3,2) MUSD · Actual: Resultado neto 2026 (1,1) MUSD", self.text)

    def test_signed_variations_of_both_directions(self):
        self.assertIn("−10,0 %", self.text)
        self.assertIn("+15,5 %", self.text)

    def test_different_precisions_do_not_hide_a_real_difference(self):
        self.assertIn("1,085 USD por EUR", self.text)
        self.assertIn("1,092 USD por EUR", self.text)
        self.assertNotIn("(1,09 USD por EUR) · Actual: Cotización 2026 (≈ promedio anual) (1,09 USD", self.text)

    def test_mathematical_and_financial_symbols_survive_in_the_html(self):
        for sym in ("≥", "≤", "≈", "∑", "→", "↑", "÷", "±", "€", "£", "¥"):
            self.assertIn(sym, self.text, sym)

    def test_the_model_keeps_the_full_values(self):
        ind = {i["id"]: i for i in NUM["indicators"]}
        self.assertEqual(ind["V-A"]["value"], "0.04")
        self.assertEqual(ind["V-I"]["value"], "0.007")
        self.assertEqual(ind["V-C"]["value"], "0")

    def test_the_scenario_renders_the_same_bytes_twice(self):
        again, _ = render(compose("synthetic-numeric-cases-input.json", "synthetic-numeric-cases-directives.json"))
        self.assertEqual(again, RNUM)

    def test_the_new_distinguishing_rule_only_adds_decimals_when_needed(self):
        self.assertEqual(npol.distinguishing_decimals("1.085", "1.092", 2), 3)
        self.assertEqual(npol.distinguishing_decimals("1.10", "1.20", 2), 2)
        self.assertEqual(npol.distinguishing_decimals("5", "5", 0), 0)
        self.assertEqual(npol.distinguishing_decimals("1.0001", "1.0002", 2), 4)  # tope: decimales declarados
        self.assertEqual(npol.distinguishing_decimals("x", "1", 1), 1)


if __name__ == "__main__":
    unittest.main()
