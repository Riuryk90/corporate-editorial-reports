"""Contrapruebas matemáticas y estadísticas (CER-RELEASE-CLOSURE-01: IA-03…IA-08, IA-10…IA-12, IA-16, H-1 y H-1b).

Datos ficticios. Las referencias esperadas se calculan a mano o por fuerza bruta en la propia prueba, no con el motor."""

import contextlib
import copy
import importlib.util
import io
import json
import os
import re
import statistics
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

import layout_probe  # noqa: E402
import pdf_build  # noqa: E402
import pdf_inspect  # noqa: E402
import planned  # noqa: E402
import question_report  # noqa: E402
import request_brief  # noqa: E402
import stats_core  # noqa: E402
from test_planned import FORMS, INCOME, build as build_plan, build_income, income_plan  # noqa: E402

FIXED = {"tight": [], "gaps": {}, "boxes": {}, "fitted": {}}
BRIEF = {"content_pages": 1, "organization": "Uno", "synthetic": True}


def data(*rows, periods=None):
    """rows: (indicador, unidad, [cifras])."""
    periods = periods or [str(2000 + i) for i in range(len(rows[0][2]))]
    lines = ["Entidad foco: Uno", "Fuente: Prueba ficticia",
             "Indicador | Unidad | Mejor | Entidad | " + " | ".join(periods)]
    lines += [f"{n} | {u} | mayor | Uno | " + " | ".join(str(v).replace(".", ",") for v in values) for n, u, values in rows]
    return [("datos.txt", "\n".join(lines).encode())]


def build(files, claim, statement="{A1}.", kind="fact", approvals=None, indicators=("I01",), chart="table"):
    plan = {"version": "0.2", "claims": [dict(claim, id="A1")],
            "pages": [{"role": "analysis", "topic": "Cifras", "question": "¿Qué ocurrió?",
                       "headline": "Comparación de resultados", "basis": ["A1"],
                       "statements": [{"kind": kind, "text": statement, "evidence": [], "basis": ["A1"]}],
                       "exhibits": [{"chart": chart, "indicators": list(indicators)}]}]}
    result = build_plan(copy.deepcopy(plan), files=files, brief=BRIEF, approvals=approvals,
                        measure=lambda _doc: copy.deepcopy(FIXED))
    result["by_id"] = {c["id"]: c for c in result.get("claims") or []}
    return result


def visible(result):
    return " ".join(re.sub(r"<[^>]+>", " ", result["html"]).split())


def codes(result, severity="ERROR"):
    return [f["code"] for f in result["findings"] if f["severity"] == severity]


RELATION = {"op": "relation", "indicator": "I01", "per": "I02"}


def pair(x, y, units=("casos", "casos")):
    return data(("Carga", units[0], x), ("Demora", units[1], y))


class EveryCalculationIsVisible(unittest.TestCase):                                             # IA-03
    X, Y = [3, 4, 9, 5, 4, 1, 7, 4], [1, 3, 5, 7, 9, 10, 14, 17]

    def test_premise_only_relation_without_enough_changes_keeps_coefficient_and_caution(self):
        result = build(pair(self.X, self.Y), RELATION, "Conviene revisar la relación entre carga y demora.", "reading")
        item = result["by_id"]["A1"]
        self.assertEqual(item["result"], "unclear")
        self.assertIn("Pearson", item["stat"]["note"])
        self.assertIn("sin coeficiente de los cambios", item["stat"]["note"])
        self.assertIn("Cálculo de carga y demora: Pearson", visible(result))
        self.assertIn("METHOD-NOTE", [c["id"] for c in result["checks"] if c["result"] == "PASS"])

    def test_premise_only_calculation_without_a_note_is_printed(self):
        result = build(data(("Carga", "casos", [10, 14, 11, 17, 15, 20])), {"op": "series", "indicator": "I01", "what": "peak"},
                       "Conviene revisar el máximo.", "reading")
        self.assertIn("Cálculo usado como premisa", visible(result))

    def test_a_premise_of_the_summary_headline_alone_is_printed(self):
        claims_ = [{"id": "A1", "op": "series", "indicator": "I01", "what": "peak"},
                   {"id": "A2", "op": "series", "indicator": "I01", "what": "trend"}]
        plan = {"version": "0.2", "claims": claims_,
                "summary": {"headline": "La carga es el foco que conviene revisar", "layout": "own_page", "basis": ["A2"],
                            "statements": [{"kind": "fact", "text": "{A1}.", "evidence": []}]},
                "pages": [{"role": "analysis", "topic": "Cifras", "question": "¿Qué ocurrió?", "headline": "Comparación de resultados",
                           "basis": ["A1"], "statements": [{"kind": "fact", "text": "{A1}.", "evidence": []}],
                           "exhibits": [{"chart": "table", "indicators": ["I01"]}]}]}
        result = build_plan(plan, files=data(("Carga", "casos", [10, 14, 11, 17, 15, 20])), brief=BRIEF,
                            measure=lambda _doc: copy.deepcopy(FIXED))
        self.assertEqual(codes(result), [])
        self.assertIn("Cálculo usado como premisa: carga: en 6 períodos la pendiente", visible(result))

    def test_a_calculation_missing_from_the_document_is_detected(self):
        facts = {"A1": {"text": "coeficiente 0,50", "stat": {"note": "Cálculo de x: Pearson 0,50."}}}
        plan = {"pages": [{"statements": [{"support": ["A1"], "text": "Lectura."}]}], "summary": None}
        self.assertEqual(planned.unseen_calculations("<p>Lectura.</p>", plan, facts), ["A1"])
        self.assertEqual(planned.unseen_calculations("<p>Cálculo de x: Pearson 0,50.</p>", plan, facts), [])


class FragileAssociations(unittest.TestCase):
    def test_a_single_jump_is_not_an_association(self):                                        # IA-04
        x, y = [100] * 5 + [120] * 6, [22] * 5 + [29] * 6
        item = build(pair(x, y), RELATION)["by_id"]["A1"]
        self.assertEqual(item["result"], "unclear")
        self.assertIn("un solo paso, de 2004 a 2005", item["text"])
        self.assertNotIn("mismo sentido", item["text"])
        self.assertNotIn("Spearman", item["stat"]["note"])

    def test_two_jumps_in_flat_series_are_not_an_association(self):
        x, y = [100] * 4 + [120] * 4 + [140] * 4, [20] * 4 + [25] * 4 + [30] * 4
        item = build(pair(x, y), RELATION)["by_id"]["A1"]
        self.assertEqual(item["result"], "unclear")
        self.assertIn("se apartan", item["text"])

    def test_two_joint_influential_steps_are_reported(self):
        def cumulate(steps):
            out = [200]
            for step in steps:
                out.append(out[-1] + step)
            return out

        dx, dy = [1, -1, 2, -2, 30, 1, -1, 2, 30, -2, 1], [-1, 2, 1, -2, 25, -2, 2, -1, 25, 1, -1]
        item = build(pair(cumulate(dx), cumulate(dy)), RELATION)["by_id"]["A1"]
        self.assertEqual(item["result"], "none")
        self.assertIn("dos pasos", item["text"])
        keep = [i for i in range(len(dx)) if i not in (4, 8)]                  # referencia independiente
        self.assertLess(abs(statistics.correlation([dx[i] for i in keep], [dy[i] for i in keep])), 0.3)

    def test_a_steady_association_is_still_reported(self):          # no se apaga la estadística válida
        dx = [3, -2, 4, -3, 5, -4, 2, -1, 6, -5, 3, -2]
        dy = [6, -3, 9, -6, 9, -9, 3, -3, 12, -9, 6, -3]
        x, y = [500], [900]
        for a, b in zip(dx, dy):
            x.append(x[-1] + a)
            y.append(y[-1] + b)
        item = build(pair(x, y), RELATION)["by_id"]["A1"]
        self.assertEqual(item["result"], "associated")
        self.assertIn("no una causa", item["text"])
        self.assertNotIn("p_cambios", item["stat"]["params"])


def declaration(item, **extra):
    """Lo que exportaría la hoja si alguien declarara exactamente lo que se le muestra (archivo de PRUEBA)."""
    return {"review_version": "2", "data_digest": "", "decisions": {}, "declarations": {"A1": {
        "digest": item["assumption"]["digest"], "population": "proceso ficticio", "trial": "una observación",
        "source": "prueba", "confirmed": True, **extra}}}


class Independence(unittest.TestCase):
    TREND = {"op": "series", "indicator": "I01", "what": "trend"}
    # ruido independiente sembrado sobre una recta (n = 60): el control que sí puede recibir un valor p
    LONG = [108, 111, 104, 101, 101, 110, 106, 105, 117, 119, 123, 117, 124, 126, 119, 133, 134, 148, 137, 137, 147, 143,
            149, 144, 149, 156, 156, 155, 150, 161, 160, 166, 165, 173, 168, 171, 176, 167, 174, 175, 192, 181, 188, 190,
            186, 181, 198, 192, 200, 190, 197, 210, 213, 198, 200, 210, 216, 215, 218, 212]

    def test_a_total_of_units_is_not_a_declared_sample(self):                                   # IA-05
        files = data(("Lotes", "unidades", [50, 50]), ("Pedidos", "unidades", [4, 6]))
        item = build(files, {"op": "rate", "success": "I02", "total": "I01", "sample": "independent"})["by_id"]["A1"]
        self.assertNotIn("intervalo del", item["text"])
        self.assertIsNone(item["assumption"]["declared"])

    def test_dependence_at_higher_lags_or_with_negative_sign_blocks_the_p_value(self):           # IA-06
        for pattern in ([8, -8], [8, 8, -8, -8], [1, 2, 3, 4, 5, 6, 6, 5, 4, 3, 2, 1]):
            x = [100 + 4 * i + pattern[i % len(pattern)] for i in range(16)]
            item = build(data(("Carga", "casos", x)), self.TREND)["by_id"]["A1"]
            self.assertNotIn("p =", item["text"], pattern)
            self.assertNotIn("p <", item["text"], pattern)
            self.assertNotIn("assumption", item, pattern)        # con dependencia no se ofrece declarar independencia
            self.assertIn("depende de los anteriores", item["text"], pattern)

    def test_a_trend_test_needs_a_declaration_and_then_is_reported(self):
        # RA-05: antes usaba 12 períodos con un ciclo de 3, que el diagnóstico ampliado (Ljung–Box) sí ve; con menos de 50
        # no hay diagnóstico informativo, así que el control pasa a una serie de 60 sin estructura
        files = data(("Carga", "casos", self.LONG))
        first = build(files, self.TREND)["by_id"]["A1"]
        self.assertIn("pendiente media", first["text"])
        self.assertNotIn("p <", first["text"])
        self.assertNotIn("p =", first["text"])
        result = build(files, self.TREND, approvals=declaration(first))
        self.assertRegex(result["by_id"]["A1"]["text"], r"Mann–Kendall[^,]*, p [<=]")     # con empates no es «exacta»
        self.assertIn('data-assumption', result["review_sheet"])

    def test_cycles_of_three_four_six_or_twelve_never_get_a_p_value(self):                       # RA-05
        for period in (3, 4, 6, 12):
            x = [100 + 5 * i + ([11] + [0] * (period - 1))[i % period] for i in range(36)]
            result = build(data(("Carga", "casos", x)), self.TREND)
            item = result["by_id"]["A1"]
            self.assertIn("depende de los anteriores", item["text"], period)
            self.assertNotIn("assumption", item, period)
            forced = build(data(("Carga", "casos", x)), self.TREND, approvals={
                "review_version": "2", "data_digest": "", "decisions": {}, "declarations": {"A1": {
                    "digest": "d2-0000000000000000", "population": "x", "trial": "x", "source": "x", "confirmed": True}}})
            self.assertNotRegex(forced["by_id"]["A1"]["text"], r"p [<=]", period)
            self.assertIn("REVIEW-DECLARATION", codes(forced, "WARNING"), period)

    def test_short_or_gappy_series_explain_why_there_is_no_test(self):                           # RA-05
        for files, why in ((data(("Carga", "casos", self.LONG[:12])), "con menos de 50 períodos"),
                           (data(("Carga", "casos", self.LONG[:36])), "con menos de 50 períodos"),
                           (data(("Carga", "casos", self.LONG[:55]),
                                 periods=[str(1900 + i + (i > 20)) for i in range(55)]), "faltan períodos")):
            item = build(files, self.TREND)["by_id"]["A1"]
            self.assertIn(why, item["text"])
            self.assertNotIn("assumption", item)
            self.assertNotRegex(item["text"], r"p [<=]")


class DeclarationsIdentifyWhatIsDeclared(unittest.TestCase):                                     # RA-01
    RATE = {"op": "rate", "success": "I02", "total": "I01", "sample": "independent"}

    @staticmethod
    def files(names=("Pedidos", "A tiempo"), source="Ficha A", values=([50, 50], [4, 6])):
        lines = ["Entidad foco: Uno", f"Fuente: {source}", "Indicador | Unidad | Mejor | Entidad | 2000 | 2001"]
        lines += [f"{n} | casos | mayor | Uno | {v[0]} | {v[1]}" for n, v in zip(names, values)]
        return [("datos.txt", "\n".join(lines).encode())]

    def test_equal_figures_from_another_concept_or_source_need_a_new_declaration(self):
        first = build(self.files(), self.RATE)["by_id"]["A1"]
        given = declaration(first)
        self.assertIn("intervalo del", build(self.files(), self.RATE, approvals=given)["by_id"]["A1"]["text"])
        for other in (self.files(source="Otra ficha"), self.files(names=("Pacientes", "Reingresos")),
                      self.files(names=("Pacientes", "Reingresos"), source="Otra ficha")):
            result = build(other, self.RATE, approvals=given)
            item = result["by_id"]["A1"]
            self.assertNotEqual(item["assumption"]["digest"], first["assumption"]["digest"])
            self.assertNotIn("intervalo del", item["text"])
            self.assertIn("REVIEW-DECLARATION", codes(result, "WARNING"))

    def test_the_review_sheet_shows_what_is_being_declared(self):
        result = build(self.files(), self.RATE)
        shown = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', result["review_sheet"],
                                     re.S)[1])["assumptions"][0]["scope"]
        shown = {label: value for label, value in shown}
        self.assertIn("A tiempo", shown["Éxito (numerador)"])
        self.assertIn("Pedidos", shown["Total (denominador y universo)"])
        self.assertEqual(shown["Entidad"], "Uno")
        self.assertEqual(shown["Períodos"], "2000, 2001")
        self.assertIn("Ficha A", shown["Fuente"])
        self.assertIn("datos.txt", shown["Fuente"])

    def test_a_declaration_in_the_old_format_is_not_carried_over_silently(self):
        given = declaration(build(self.files(), self.RATE)["by_id"]["A1"], digest="f8956be5a3579a6e")
        result = build(self.files(), self.RATE, approvals=given)
        self.assertNotIn("intervalo del", result["by_id"]["A1"]["text"])
        message = [f["message"] for f in result["findings"] if f["code"] == "REVIEW-DECLARATION"]
        self.assertTrue(message and "formato anterior" in message[0], result["findings"])


class UnitsDecideTheScale(unittest.TestCase):                                                    # RA-02
    OP = {"op": "decompose", "total": "I01", "volume": "I02", "price": "I03"}

    def run_case(self, units, total, volume=(1000, 2000), price=(1000, 1000), names=("Ingresos", "Unidades", "Precio")):
        result = build(data((names[0], units[0], total), (names[1], units[1], list(volume)), (names[2], units[2], list(price))),
                       self.OP)
        item = result["by_id"]["A1"]
        return result, item

    def test_an_ambiguous_or_undeclared_scale_is_never_taken_from_the_figures(self):
        for unit in ("MUSD", "M$", "MMUS", "$", "billones de USD"):
            result, item = self.run_case((unit, "unidades", "USD"), [1, 2])
            self.assertEqual(item["status"], "insufficient", unit)
            self.assertIn("escala o moneda desconocida" if unit != "MMUS" else "no es un importe", item["reason"], unit)
            self.assertIn("CLAIM-INSUFFICIENT", codes(result), unit)

    def test_declared_units_must_reproduce_the_figures(self):
        _result, item = self.run_case(("USD", "unidades", "USD"), [1, 2])
        self.assertEqual(item["status"], "insufficient")
        self.assertIn("según las unidades declaradas", item["reason"])
        for units, total, factor in ((("millones de USD", "unidades", "USD"), [1, 2], "0.000001"),
                                     (("miles de USD", "miles", "USD"), [1000000, 2000000], "1"),
                                     (("millones de USD", "miles de unidades", "USD"), [1000, 2000], "0.001"),
                                     (("USD", "envíos", "USD por envío"), [1000000, 2000000], "1")):
            names = ("Ingresos", "Envíos", "Precio") if units[1] == "envíos" else ("Ingresos", "Unidades", "Precio")
            _result, item = self.run_case(units, total, names=names)
            self.assertEqual(item["status"], "verified", (units, item.get("reason")))
            self.assertEqual(item["stat"]["params"]["escala"], factor, units)
            self.assertIn("según las unidades declaradas", item["stat"]["assumptions"][0])

    def test_other_currency_percent_price_or_foreign_denominator_abstain(self):
        for units, why in ((("USD", "unidades", "EUR"), "misma moneda"), (("USD", "unidades", "%"), "no es un precio"),
                           (("casos", "unidades", "USD"), "no es un importe"), (("USD", "%", "USD"), "no es un recuento"),
                           (("USD", "unidades", "USD por hora"), "misma unidad"), (("USD", "toneladas", "USD"), "por qué unidad")):
            _result, item = self.run_case(units, [1000000, 2000000])
            self.assertEqual(item["status"], "insufficient", units)
            self.assertIn(why, item["reason"], units)

    def test_zero_or_negative_volume_or_price_abstain(self):
        for volume, price in (((0, 2000), (1000, 1000)), ((1000, 2000), (1000, 0)), ((1000, -2000), (1000, 1000))):
            _result, item = self.run_case(("USD", "unidades", "USD"), [1000000, 2000000], volume, price)
            self.assertEqual(item["status"], "insufficient", (volume, price))

    def test_basis_points_change_in_points_and_never_as_a_percentage(self):
        for values, claim in (([200, 250], {"op": "change", "indicator": "I01"}),
                              ([180, 200, 250], {"op": "series", "indicator": "I01", "what": "cumulative"})):
            item = build(data(("Margen", "pb", values)), claim)["by_id"]["A1"]
            self.assertNotIn("\u202f%", item["text"], claim)
            self.assertIn("pb", item["text"], claim)


class IdentitiesAndProportions(unittest.TestCase):
    def test_a_near_constant_ratio_without_units_is_not_an_identity(self):                       # IA-07
        x = [10001, 10002, 10003, 10001, 10001, 10003, 10004, 10005, 10002]
        y = [400, 402, 404, 405, 405, 405, 404, 402, 402]
        files = data(("Carga", "casos", x), ("Demora", "casos", y), ("Personal", "casos", [10] * 9))
        item = build(files, RELATION)["by_id"]["A1"]
        self.assertNotEqual(item["result"], "mechanical")
        self.assertNotIn("equivale a", item["text"])
        self.assertIn("no documentan esa identidad", item["stat"]["note"])

    def test_impossible_proportions_never_become_facts(self):                                    # IA-08
        for total, done in (([50, 60], [55, 68]), ([50, 60], [45, -1])):
            files = data(("Atendidos", "casos", total), ("Pedidos", "casos", done))
            result = build(files, {"op": "rate", "success": "I02", "total": "I01"})
            self.assertIn("CLAIM-INSUFFICIENT", codes(result))
            self.assertIsNone(result["html"])

    def test_zero_base_abstains_with_a_reason(self):                                             # IA-10 y H-1
        for total, done in (([0, 60], [0, 45]), ([0, 0], [0, 0])):
            files = data(("Atendidos", "casos", total), ("Pedidos", "casos", done))
            result = build(files, {"op": "rate", "success": "I02", "total": "I01"})
            message = [f["message"] for f in result["findings"] if f["code"] == "CLAIM-INSUFFICIENT"]
            self.assertTrue(message and "no está definida" in message[0], result["findings"])

    def test_small_shares_are_rounded_once(self):                                                # IA-11
        files = data(("Atendidos", "casos", [2000, 2000]), ("Pedidos", "casos", [1, 3]))
        text = build(files, {"op": "rate", "success": "I02", "total": "I01"})["by_id"]["A1"]["text"]
        self.assertIn("0,1\u202f% en 2000 y 0,2\u202f% en 2001", text)

    def test_an_unexplained_residual_is_not_called_rounding(self):                               # IA-12
        files = data(("Ingresos", "USD", [1000, 1004]), ("Volumen", "casos", [10, 10]), ("Precio", "USD", [100, 100]))
        item = build(files, {"op": "decompose", "total": "I01", "volume": "I02", "price": "I03"})["by_id"]["A1"]
        self.assertIn("sin explicar", item["text"])
        self.assertNotIn("redondeo de las cifras", item["text"])
        self.assertNotIn("(comprobado)", " ".join(item["stat"]["assumptions"]))
        self.assertEqual(item["result"], "none")

    def test_an_exact_decomposition_is_still_verified(self):
        files = data(("Ingresos", "USD", [1000, 1320]), ("Volumen", "casos", [10, 12]), ("Precio", "USD", [100, 110]))
        item = build(files, {"op": "decompose", "total": "I01", "volume": "I02", "price": "I03"})["by_id"]["A1"]
        self.assertNotIn("sin explicar", item["text"])
        self.assertIn("(comprobado)", item["stat"]["assumptions"][0])


class Precision(unittest.TestCase):
    def test_outlier_flags_do_not_change_with_a_constant_offset(self):                           # IA-16
        base = list(range(11)) + [22]
        for offset in (0, 10 ** 6, 10 ** 17, -10 ** 17):
            values = [v + offset for v in base]
            self.assertEqual(stats_core.modified_z_outliers(values)["flagged"], [11], offset)
            self.assertEqual(stats_core.iqr_outliers(values)["flagged"], [11], offset)
            self.assertEqual(stats_core.mad(values), 3.0, offset)

    def test_leave_one_out_records_the_point_that_holds_everything(self):
        out = stats_core.correlation([0] * 9 + [1], [5] * 9 + [9])
        self.assertEqual(out["degenerate"], [9])
        self.assertTrue(out["influential"])


class ZeroEverywhere(unittest.TestCase):                                                        # H-1b
    REQUEST = ("Informe A4 horizontal con portada, resumen ejecutivo, índice, dos páginas de contenido y contraportada, "
               "comparando enero y febrero. Datos sintéticos.\n1. ¿Qué cambió?\n2. ¿Qué conceptos cambiaron?")
    HEAD = ("Entidad foco: Uno\nFuente: Cuadro ficticio\n"
            "Indicador | Unidad | Mejor | Entidad | Enero 2025 | Febrero 2025\n")

    def built(self, rows):
        files = [("datos.txt", (self.HEAD + rows).encode())]
        return question_report.build(request_brief.interpret(self.REQUEST), files, measure=lambda _doc: [])

    def test_all_zero_composition_and_zero_bases_build(self):
        for rows in ("Total | CLP | mayor | Uno | 0 | 0\nUno | CLP | mayor | Uno | 0 | 0\nDos | CLP | mayor | Uno | 0 | 0\n"
                     "Composición: Total = Uno + Dos\n",
                     "Total | CLP | mayor | Uno | 0 | 30\nUno | CLP | mayor | Uno | 0 | 10\nDos | CLP | mayor | Uno | 0 | 20\n"
                     "Composición: Total = Uno + Dos\n",
                     "Abiertos | casos | menor | Uno | 0 | 4\nCerrados | casos | mayor | Uno | 0 | 0\n"):
            result = self.built(rows)
            self.assertEqual(result["status"], "ready_for_review", json.dumps(result.get("checks"), ensure_ascii=False))
            self.assertNotRegex(result["html"], r"(?<![\w/+])(NaN|Infinity)(?![\w/+])")


class NothingIsDroppedForSpace(unittest.TestCase):                                                # B3.2
    def test_more_series_than_fit_are_refused_not_omitted(self):
        rows = [(f"Medida {k}", "MUSD", [10 + k, 12 + k, 15 + k, 13 + k]) for k in range(9)]
        result = build(data(*rows), {"op": "change", "indicator": "I01"}, chart="sparks",
                       indicators=tuple(f"I{k:02d}" for k in range(1, 10)))
        self.assertIn("no se omite ninguno", " ".join(result.get("plan_errors") or []))
        self.assertNotEqual(result["status"], "ready_for_review")

    def test_a_time_chart_does_not_keep_only_the_first_entity(self):
        lines = ["Entidad foco: Uno", "Fuente: Prueba ficticia",
                 "Indicador | Unidad | Mejor | Entidad | " + " | ".join(str(2000 + i) for i in range(10))]
        lines += [f"Carga | casos | mayor | {who} | " + " | ".join(str(base + i) for i in range(10))
                  for who, base in (("Uno", 10), ("Dos", 20))]
        plan = {"version": "0.2", "claims": [{"id": "A1", "op": "series", "indicator": "I01", "what": "peak"}],
                "pages": [{"role": "analysis", "topic": "Cifras", "question": "¿Qué ocurrió?", "headline": "Proyección de carga",
                           "basis": ["A1"], "statements": [{"kind": "fact", "text": "{A1}.", "evidence": []}],
                           "exhibits": [{"chart": "forecast", "indicators": ["I01"], "entities": ["E0", "E1"]}]}]}
        result = build_plan(plan, files=[("datos.txt", "\n".join(lines).encode())], brief=BRIEF,
                            measure=lambda _doc: copy.deepcopy(FIXED))
        self.assertIn("dibuja una sola entidad", " ".join(result.get("plan_errors") or []))

    def test_a_small_bridge_keeps_the_note_about_subtracting_accounts(self):
        values = {2025: dict(i="40000", m="30000", c="10000", g="20000", a="9000", p="6000", r="14000"),
                  2026: dict(i="40100", m="30060", c="10040", g="20050", a="9010", p="6020", r="14030")}
        files = [(f"r{y}.txt", INCOME.format(year=y, relation=FORMS, **v).encode()) for y, v in values.items()]
        text = visible(build_income(income_plan(), files=files))
        self.assertIn("Cambios pequeños frente al total", text)
        self.assertIn("en las cuentas que restan, un alza lo reduce", text)


class LocalPaths(unittest.TestCase):                                                             # IA-14
    @unittest.skipUnless(pdf_build.find_edge(), "NOT TESTED: no hay navegador local")
    def test_printing_from_folders_with_url_delimiters(self):
        doc = ('<!DOCTYPE html><html><head><title>ruta</title><style>@page{size:100mm 60mm;margin:0}body{margin:0}'
               'p{margin:0}</style></head><body><p>CERTEST</p></body></html>')
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            for name in ("caso#almohadilla", "con espacio y tílde", "100% real"):
                folder = os.path.join(tmp, name)
                os.mkdir(folder)
                source, target = os.path.join(folder, "x.html"), os.path.join(folder, "x.pdf")
                with open(source, "w", encoding="utf-8") as fh:
                    fh.write(doc)
                pdf_build.print_to_pdf(pdf_build.find_edge(), source, target, timeout=60)
                with open(target, "rb") as fh:
                    info = pdf_inspect.inspect_pdf(fh.read())
                self.assertIn("CERTEST", "".join(r["text"] for r in info["pages"][0]["runs"]), name)


class SilentBrowser(unittest.TestCase):                                                          # IA-17
    def run_probe(self, outputs):
        calls = []
        original_run, original_find = layout_probe.subprocess.run, layout_probe.pdf_build.find_edge

        def fake(_command, **_kw):
            calls.append(1)
            return types.SimpleNamespace(stdout=outputs[min(len(calls), len(outputs)) - 1])

        layout_probe.subprocess.run, layout_probe.pdf_build.find_edge = fake, lambda: "navegador-ficticio"
        try:
            return layout_probe.measure("<html><body></body></html>"), len(calls)
        finally:
            layout_probe.subprocess.run, layout_probe.pdf_build.find_edge = original_run, original_find

    def test_an_empty_answer_is_retried_and_then_reported_as_unmeasured(self):
        self.assertEqual(self.run_probe([b"", b'<pre id="cer-layout">[]</pre>']), ([], 2))
        self.assertEqual(self.run_probe([b""]), (None, layout_probe.ATTEMPTS))


class CleanDistribution(unittest.TestCase):                                                      # IA-15
    def test_selftest_without_tests_says_not_tested(self):
        found = [p for p in (os.path.join(HERE, "..", "skill", "scripts", "cer.py"),
                             os.path.join(HERE, "..", "..", "scripts", "cer.py")) if os.path.isfile(p)]
        spec = importlib.util.spec_from_file_location("cer_under_test", found[0])
        cer = importlib.util.module_from_spec(spec)
        streams = sys.stdout, sys.stderr
        previous = sys.dont_write_bytecode
        spec.loader.exec_module(cer)
        sys.stdout, sys.stderr = streams
        sys.dont_write_bytecode = previous
        with tempfile.TemporaryDirectory() as tmp:
            cer.ENGINE, out = tmp, io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cer.main(["selftest"])
        self.assertEqual(code, 1)
        self.assertIn("NOT TESTED", out.getvalue())

if __name__ == "__main__":
    unittest.main()
