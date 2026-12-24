"""Series de tres períodos o más: cronología, análisis, afirmaciones calculadas y gráficos (CER-FINAL-VALIDATION).

Las cifras de referencia se calculan aquí a mano o con la biblioteca estándar, no con las funciones bajo prueba."""

import json
import os
import random
import sys
import unittest
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

import chart_check  # noqa: E402
import charts_series  # noqa: E402
import premium  # noqa: E402
import narrative  # noqa: E402
import quality  # noqa: E402
import series  # noqa: E402
import stats_core as stats  # noqa: E402
import txt_intake  # noqa: E402
from test_planned import BRIEF, build  # noqa: E402

QUARTERS = [f"T{q} {y}" for y in (2023, 2024, 2025) for q in (1, 2, 3, 4)]


def points(values, periods=QUARTERS, unit="MUSD"):
    out = []
    for period, value in zip(periods, values):
        out.append({"period": txt_intake.parse_period(period), "value": Decimal(str(value)), "unit": unit, "id": f"D-{period}"})
    return out


def bank(rows, periods=QUARTERS, entities=("Uno", "Dos")):
    """rows: [(indicador, unidad, mejor, {entidad: [cifras]})] → [(archivo, bytes)]."""
    lines = [f"Entidad foco: {entities[0]}", "Fuente: Cuadro ficticio de prueba"]
    lines += ["", f"Indicador | Unidad | Mejor | Entidad | {' | '.join(periods)}"]
    for name, unit, better, values in rows:
        for entity in entities:
            if entity in values:
                lines.append(f"{name} | {unit} | {better} | {entity} | "
                             + " | ".join(str(v).replace(".", ",") for v in values[entity]))
    return [("datos.txt", "\n".join(lines).encode())]


SALES = [100, 104, 109, 115, 118, 124, 131, 139, 142, 150, 158, 170]
RATE = [3.0, 3.1, 3.0, 3.1, 3.0, 3.1, 4.0, 4.1, 4.0, 4.1, 4.0, 4.1]
VOLUME = [800, 820, 850, 900, 880, 910, 960, 1000, 990, 1040, 1090, 1150]
FEE = [0.60, 0.60, 0.59, 0.59, 0.58, 0.58, 0.57, 0.57, 0.56, 0.56, 0.55, 0.55]
REVENUE = [round(v * f * 1000) for v, f in zip(VOLUME, FEE)]
DATA = bank([("Ventas", "MUSD", "mayor", {"Uno": SALES, "Dos": [v + 20 for v in SALES]}),
             ("Morosidad", "%", "menor", {"Uno": RATE, "Dos": [2.0] * 12}),
             ("Operaciones", "miles", "mayor", {"Uno": VOLUME}),
             ("Comisión media", "USD", "mayor", {"Uno": FEE}),
             ("Ingresos por comisiones", "USD", "mayor", {"Uno": REVENUE})])


class Chronology(unittest.TestCase):
    def test_missing_period_is_named_not_bridged(self):
        periods = [p for p in QUARTERS if p != "T2 2024"]
        chrono = series.chronology([txt_intake.parse_period(p) for p in periods])
        self.assertEqual(chrono["missing"], ["T2 2024"])
        self.assertFalse(chrono["regular"])
        data = series.analyze(points([v for p, v in zip(QUARTERS, SALES) if p != "T2 2024"], periods), "MUSD")
        self.assertNotIn("T1 2024", [s["from"] for s in data["steps"]])        # no hay paso que salte el hueco
        self.assertEqual(len(data["steps"]), 9)

    def test_one_point_is_not_a_series(self):
        with self.assertRaises(stats.NotApplicable):
            series.analyze(points([1]), "MUSD")


class Analysis(unittest.TestCase):
    def test_cumulative_cagr_and_yoy_match_hand_calculation(self):
        data = series.analyze(points(SALES), "MUSD")
        self.assertEqual(data["cumulative"]["delta"], Decimal(70))
        self.assertAlmostEqual(float(data["cagr"]["value"]), ((170 / 100) ** (1 / 2.75) - 1) * 100, places=9)   # 11 trimestres
        self.assertEqual(data["yoy"][-1]["delta"], Decimal(170 - 139))

    def test_percentages_get_no_growth_rate(self):
        data = series.analyze(points(RATE, unit="%"), "%")
        self.assertNotIn("cagr", data)
        self.assertIn("cagr", data["abstentions"])

    def test_constant_series_has_no_trend_or_anomaly(self):
        data = series.analyze(points([5] * 12), "MUSD")
        self.assertEqual(data.get("anomalies", []), [])
        self.assertNotEqual((data.get("trend") or {}).get("direction"), "up")
        self.assertFalse(data["seasonality"] and data["seasonality"]["recurrent"])

    def test_one_level_shift_is_flagged_once(self):
        rates = ["3.00", "3.07", "3.05", "3.14", "3.15", "3.22", "4.15", "4.18", "4.27", "4.28", "4.36", "4.39"]
        data = series.analyze(points(rates, unit="%"), "%")
        self.assertEqual([(a["from"], a["to"]) for a in data["anomalies"]], [("T2 2024", "T3 2024")])

    def test_changes_the_size_of_the_rounding_are_not_called_unusual(self):
        data = series.analyze(points(RATE, unit="%"), "%")
        self.assertNotIn("anomalies", data)
        self.assertIn("anomaly", data["abstentions"])

    def test_seasonality_needs_three_full_years(self):
        pattern = [100, 100, 80, 140] * 3
        self.assertTrue(series.analyze(points(pattern), "MUSD")["seasonality"]["recurrent"])
        short = series.analyze(points(pattern[:8]), "MUSD")
        self.assertFalse(short["seasonality"] and short["seasonality"]["recurrent"])

    def test_seasonal_series_gets_no_quarter_on_quarter_acceleration(self):
        data = series.analyze(points([100, 101, 80, 140, 110, 111, 90, 150, 120, 121, 100, 160]), "MUSD")
        self.assertNotIn("acceleration", data)

    def test_forecast_refuses_short_history_and_long_horizon(self):
        with self.assertRaises(stats.NotApplicable):
            series.forecast(points(SALES[:6]))
        with self.assertRaises(stats.NotApplicable):
            series.forecast(points(SALES), 8)

    def test_forecast_does_not_look_ahead(self):
        """El error fuera de muestra de cada origen usa solo su pasado: cambiar el último dato no altera los anteriores."""
        first = series.forecast(points(SALES))
        other = series.forecast(points(SALES[:-1] + [999]))
        self.assertEqual(first["tests"], other["tests"])

    def test_arithmetic_identity_is_recognised(self):
        names = {"Operaciones": points(VOLUME, unit="miles"), "Comisión": points(FEE, unit="USD"),
                 "Ingresos": points(REVENUE, unit="USD")}
        self.assertEqual(series.product_factor(names), "Ingresos")
        self.assertIsNone(series.product_factor({"a": points(SALES), "b": points(VOLUME), "c": points(REVENUE)}))
        same = {"Operaciones": points(VOLUME), "Comisión": points(FEE), "Ingresos": points(REVENUE)}   # todo en «MUSD»
        self.assertIsNone(series.product_factor(same))          # las unidades no documentan la identidad (IA-07)
        self.assertEqual(series.product_hint(same), "Ingresos")


def facts_for(claim):
    plan = {"version": "0.2", "claims": [dict(claim, id="A1")],
            "pages": [{"role": "analysis", "topic": "Serie", "question": "¿Qué pasó?", "headline": "{A1}",
                       "exhibits": [{"chart": "series", "indicators": ["I01"]}]}]}
    result = build(plan, files=DATA, brief={**BRIEF, "organization": "Uno", "content_pages": 1})
    return result, {c["id"]: c for c in result.get("claims") or []}


class Claims(unittest.TestCase):
    def claim(self, **spec):
        result, claims = facts_for(spec)
        self.assertIn("A1", claims, result["findings"])
        return claims["A1"]

    def test_cumulative_sentence_and_trace(self):
        item = self.claim(op="series", indicator="I01", what="cumulative")
        self.assertEqual(item["status"], "verified")
        self.assertIn("+70,0\u202f%", item["text"])
        self.assertEqual(item["stat"]["observations"], ["100", "170"])
        self.assertEqual(len(item["data"]), 2)

    def test_forecast_is_labelled_as_projection_with_its_error(self):
        item = self.claim(op="forecast", indicator="I01")
        self.assertIn("proyección", item["text"])
        self.assertEqual(item["operation"], "proyección")
        self.assertIn("error medio fuera de muestra", item["text"])

    def test_mechanical_relation_is_not_a_finding(self):
        item = self.claim(op="relation", indicator="I05", per="I03")
        self.assertEqual(item["result"], "mechanical")
        self.assertIn("no es un hallazgo", item["text"])

    def test_decomposition_adds_up(self):
        item = self.claim(op="decompose", total="I05", volume="I03", price="I04")
        self.assertEqual(item["status"], "verified", item.get("reason"))
        old, new = (Decimal(str(VOLUME[i])) * Decimal(str(FEE[i])) * 1000 for i in (7, 11))
        self.assertEqual(new - old, Decimal(REVENUE[11] - REVENUE[7]))

    def test_expectation_that_fails_is_not_verified(self):
        item = self.claim(op="relation", indicator="I01", per="I02", expect="associated")
        self.assertNotEqual(item["status"], "verified")


class Words(unittest.TestCase):
    def codes(self, headline):
        plan = {"version": "0.2", "pages": [{"role": "analysis", "topic": "Serie", "question": "¿Qué pasó?",
                                             "headline": headline,
                                             "exhibits": [{"chart": "series", "indicators": ["I01"]}]}]}
        result = build(plan, files=DATA, brief={**BRIEF, "organization": "Uno", "content_pages": 1})
        return [f["code"] for f in result["findings"] if f["severity"] == "ERROR"]

    def test_trend_word_needs_a_verified_trend_claim(self):
        self.assertTrue(self.codes("Las ventas muestran una tendencia al alza"))

    def test_future_is_never_stated_as_fact(self):
        self.assertTrue(self.codes("Las ventas seguirán creciendo"))


class Charts(unittest.TestCase):
    def marks(self, values, start=0):
        return [{"x": start + i, "value": float(v), "text": f"{v} MUSD"} for i, v in enumerate(values)]

    def draw(self, **extra):
        drawn = [{"label": "Uno", "focus": True, "points": self.marks(SALES)}]
        axis = [(i, QUARTERS[i]) for i in range(12)] + ([(12, "T1 2026")] if extra else [])
        return charts_series.lines(drawn, 240, 90, premium.palette(None), axis, **extra)

    def problems(self, svg):
        page = chart_check.charts_of(premium_page(svg))
        return [w for chart in page for w in chart_check.geometry(chart)]

    def test_faithful_chart_passes(self):
        self.assertEqual(self.problems(self.draw()), [])

    def test_projection_is_dashed_hollow_and_checked(self):
        svg = self.draw(projections=[{"label": "proyección", "points": [{"x": 12, "value": 175.0, "text": "175 MUSD"}]}])
        self.assertIn("stroke-dasharray", svg)
        self.assertEqual(self.problems(svg), [])
        solid = svg.replace('stroke-dasharray="1.6 1.1"', "")
        self.assertTrue(self.problems(solid))

    def test_a_moved_point_is_caught(self):
        svg = self.draw()
        start = svg.index("<circle") + len('<circle cx="')
        start = svg.index('cy="', start) + 4
        end = svg.index('"', start)
        self.assertTrue(self.problems(svg[:start] + f"{float(svg[start:end]) - 20:.2f}" + svg[end:]))

    def test_gap_breaks_the_line(self):
        pts = self.marks(SALES)
        del pts[5]
        svg = charts_series.lines([{"label": "Uno", "focus": True, "points": pts}], 240, 90, premium.palette(None),
                                  [(i, QUARTERS[i]) for i in range(12)])
        self.assertEqual(svg.count("<polyline"), 2)
        self.assertEqual(self.problems(svg), [])


# ---- dos períodos concretos, proporciones, dependencia temporal y referencias de escala -----------------------------------
SENT = [200, 204, 210, 216, 220, 226, 240, 244, 250, 256, 262, 270]
ON_TIME = [193, 197, 203, 208, 212, 218, 214, 218, 224, 229, 234, 241]      # la puntualidad cae en T3 2024
CASES = [420, 430, 445, 455, 465, 478, 760, 772, 790, 805, 822, 850]
QUERIES = [400, 420, 445, 470, 495, 520, 525, 530, 535, 540, 545, 550]      # se frena: cada valor depende del anterior
OPERATION = bank([("Envíos", "miles", "mayor", {"Uno": SENT}), ("Entregas a tiempo", "miles", "mayor", {"Uno": ON_TIME}),
                  ("Reclamos", "casos", "menor", {"Uno": CASES}), ("Consultas", "casos", "menor", {"Uno": QUERIES})],
                 entities=("Uno",))


def operation(*claims, exhibit=None):
    plan = {"version": "0.2", "claims": [dict(c, id=f"A{i}") for i, c in enumerate(claims, 1)],
            "pages": [{"role": "analysis", "topic": "Serie", "question": "¿Qué pasó?", "headline": "{A1}",
                       "statements": [{"kind": "fact", "text": "{A%d}." % i, "evidence": []}
                                      for i in range(2, len(claims) + 1)],
                       "exhibits": [exhibit or {"chart": "series", "indicators": ["I01"]}]}]}
    result = build(plan, files=OPERATION, brief={**BRIEF, "organization": "Uno", "content_pages": 1})
    return result, {c["id"]: c for c in result.get("claims") or []}


def number(text):
    return Decimal(text.replace(",", "."))


class TwoPeriods(unittest.TestCase):
    PAIR = {"from": "T2 2024", "to": "T3 2024"}

    def test_values_rates_and_per_thousand_use_unrounded_operands(self):
        _result, got = operation({"op": "between", "indicator": "I03", **self.PAIR},
                                 {"op": "between", "indicator": "I03", "per": "I01", **self.PAIR},
                                 {"op": "between", "indicator": "I02", "per": "I01", **self.PAIR})
        self.assertIn("478\u202fcasos en T2 2024 y 760\u202fcasos en T3 2024", got["A1"]["text"])
        old, new = Decimal(478) / 226, Decimal(760) / 240
        self.assertEqual(number(got["A2"]["stat"]["params"]["cambio %"]).quantize(Decimal("0.001")),
                         ((new / old - 1) * 100).quantize(Decimal("0.001")))
        self.assertIn("por cada mil envíos", got["A2"]["text"])
        self.assertEqual(got["A2"]["stat"]["observations"], ["478 / 226", "760 / 240"])
        before, after = Decimal(218) / 226 * 100, Decimal(214) / 240 * 100
        self.assertEqual(number(got["A3"]["stat"]["params"]["ahora"]), after.quantize(Decimal("0.000001")))
        shown = str((after - before).quantize(Decimal("0.1"))).replace(".", ",").replace("-", "\u2212")
        self.assertIn(f"{shown}\u202fpp", got["A3"]["text"])

    def test_rate_series_flags_the_fall_that_the_count_hides(self):
        _result, got = operation({"op": "series", "indicator": "I02", "total": "I01", "what": "anomaly"},
                                 {"op": "relation", "indicator": "I03", "per": "I02"},
                                 {"op": "relation", "indicator": "I03", "per": "I02", "total": "I01"})
        self.assertIn("entre T2 2024 y T3 2024", got["A1"]["text"])
        self.assertIn("no su proporción sobre envíos", got["A2"]["text"])
        self.assertIn("proporción de entregas a tiempo sobre envíos", got["A3"]["text"])
        self.assertIn("\u2212", got["A3"]["text"])                                 # sube una cuando baja la otra

    def test_dependent_series_gets_no_p_value(self):
        _result, got = operation({"op": "series", "indicator": "I04", "what": "trend"})
        self.assertIn("no permite darle un valor p fiable", got["A1"]["text"])
        self.assertNotIn("p <", got["A1"]["text"])
        self.assertIn("independientes", got["A1"]["stat"]["assumptions"][0])

    def test_highlight_is_drawn_and_audited(self):
        exhibit = {"chart": "series", "indicators": ["I02"], "total": "I01", "highlight": ["T2 2024", "T3 2024"]}
        result, _got = operation({"op": "between", "indicator": "I02", "per": "I01", **self.PAIR}, exhibit=exhibit)
        self.assertEqual([f for f in result["findings"] if f["severity"] == "ERROR"], [])
        html = result["html"]
        self.assertNotIn("data-tick=", html)              # cada cifra ya está escrita bajo su punto: no hace falta eje
        self.assertIn("data-hl-diff=", html)
        charts = [c for page in quality.pages_of(html) for c in chart_check.charts_of(page) if c["type"] == "series"]
        self.assertEqual(chart_check.geometry(charts[0]), [])
        charts[0]["diffs"][0]["value"] = (-1.0, "pp", 0.05)                      # diferencia falsa
        self.assertTrue(chart_check.geometry(charts[0]))

    def test_axis_references_appear_when_values_are_not_all_written(self):
        drawn = [{"label": "Uno", "focus": True, "points": Charts().marks(SALES)}]
        ticks = [(v, str(v)) for v in charts_series.tick_values([Decimal(v) for v in SALES])]
        self.assertTrue(3 <= len(ticks) <= 6)
        svg = charts_series.lines(drawn, 240, 90, premium.palette(None), [(i, QUARTERS[i]) for i in range(12)], row=False,
                                  ticks=ticks)
        chart = chart_check.charts_of(premium_page(svg))[0]
        self.assertEqual(len(chart["ticks"]), len(ticks))
        self.assertEqual(chart_check.geometry(chart), [])
        chart["ticks"][0]["y"] += 8                                               # referencia mal situada
        self.assertTrue(chart_check.geometry(chart))


def premium_page(svg):
    return quality.pages_of(f'<section class="page">{svg}</section>')[0]


# ---- nada se pierde por falta de sitio, y ninguna cifra dice más de lo que sostiene ---------------------------------------
LONG = "Envíos entregados a tiempo en la red metropolitana y regional"
TOTAL = "Envíos totales despachados por la red metropolitana y regional"
CLAIMED = "Reclamos formales de clientes por cualquier canal de atención"
MONTHS = [f"{m} {y}" for y in (2024, 2025) for m in
          "Enero Febrero Marzo Abril Mayo Junio Julio Agosto Septiembre Octubre Noviembre Diciembre".split()]
BASE = [200, 208, 213, 220, 221, 224, 226, 231, 238, 241, 252, 263, 236, 243, 248, 255, 261, 259, 261, 265, 273, 281, 287, 298]
GOOD = [v - 7 for v in BASE[:15]] + [v - 28 for v in BASE[15:]]                  # la puntualidad cae de golpe una vez
GRIPES = [425, 433, 448, 467, 462, 470, 478, 488, 501, 511, 527, 552, 499, 506, 522, 540, 786, 784, 791, 792, 814, 835, 841, 866]


def monthly(*rows):
    head = "Entidad: Uno\nFuente: Tablero ficticio\n\nIndicador | Unidad | Mejor | " + " | ".join(MONTHS)
    text = "\n".join([head] + [" | ".join([n, u, m, *map(str, v)]) for n, u, m, v in rows]) + "\n"
    return [("datos.txt", text.encode())]


def report(files, claims, statements, **extra):
    plan = {"version": "0.2", "claims": claims,
            "pages": [{"role": "analysis", "topic": "Serie", "question": "¿Qué pasó?", "headline": "Lo que muestran los datos",
                       "basis": [claims[0]["id"]], "statements": statements,
                       "exhibits": [{"chart": "series", "indicators": ["I01"]}]}], **extra}
    result = build(plan, files=files, brief={**BRIEF, "organization": "Uno", "content_pages": 1})
    return result, {c["id"]: c for c in result.get("claims") or []}


def fact(ident):
    return {"kind": "fact", "text": "{%s}." % ident, "evidence": []}


class NothingIsLost(unittest.TestCase):
    FILES = monthly((TOTAL, "miles", "mayor", BASE), (LONG, "miles", "mayor", GOOD), (CLAIMED, "casos", "menor", GRIPES))
    RELATION = {"id": "A1", "op": "relation", "indicator": "I02", "per": "I03"}

    def errors(self, result):
        return [f for f in result["findings"] if f["severity"] == "ERROR"]

    def test_long_relation_keeps_every_figure_and_warning(self):
        result, got = report(self.FILES, [self.RELATION], [fact("A1")])
        self.assertEqual(self.errors(result), [])
        sentence, note = got["A1"]["text"], got["A1"]["stat"]["note"]
        self.assertLessEqual(len(sentence), narrative.CALCULATED)
        for figure in ("Pearson", "Spearman", "sin el paso", "no su proporción sobre", "Correlación no es causa"):
            self.assertIn(figure, note)
        self.assertIn('class="note method"', result["html"])
        self.assertIn("Spearman", result["html"])

    def test_free_wording_cannot_drop_the_coefficients(self):
        reading = {"kind": "reading", "text": "Las dos series se mueven juntas solo en conjunto.", "basis": ["A1"],
                   "evidence": []}
        result, got = report(self.FILES, [self.RELATION], [reading])
        self.assertEqual(self.errors(result), [])
        self.assertNotIn(got["A1"]["text"], result["html"])                        # la frase calculada no se usó…
        self.assertIn('class="note method"', result["html"])                     # …y aun así sus cifras están
        r = f"{got['A1']['stat']['params']['pearson_niveles']:.2f}".replace(".", ",")
        self.assertIn(r, result["html"])

    def test_an_unused_correlation_is_reported(self):
        other = {"id": "A2", "op": "series", "indicator": "I01", "what": "cumulative"}
        result, _got = report(self.FILES, [other, self.RELATION], [fact("A2")])
        self.assertIn("CLAIM-UNUSED", {f["code"] for f in result["findings"]})

    def test_a_coefficient_held_by_one_step_is_said_to_be_so(self):
        _result, got = report(self.FILES, [self.RELATION], [fact("A1")])
        stat = got["A1"]["stat"]["params"]
        self.assertEqual(stat["sin_el_paso"], "Abril 2025 a Mayo 2025")
        self.assertIn("sin el paso de Abril 2025 a Mayo 2025", got["A1"]["text"] + got["A1"]["stat"]["note"])
        self.assertNotIn("se mueven", got["A1"]["text"])

    def test_pure_calculated_sentence_has_its_own_limit_and_mixed_ones_get_a_hint(self):
        facts = {"A1": {"text": "x" * 327, "claim": True, "status": "verified", "operation": "correlación", "data": [],
                        "derivations": [], "indicator": None, "entity": None, "sign": None},
                 "old": {"text": "a"}, "new": {"text": "b"}}
        checker = narrative.Checker(facts, [], [], [])
        checker.text("frase", "{A1}.", "statement", "fact")
        self.assertEqual([f for f in checker.findings if f["code"] == "TEXT-LONG"], [])
        checker.text("frase", "{A1} y algo más que añade el redactor.", "statement", "reading")
        self.assertIn("no sustituya", [f for f in checker.findings if f["code"] == "TEXT-LONG"][0]["message"])


class HonestInference(unittest.TestCase):
    def shares(self, unit, sample=None, approvals=None, done=380):
        files = bank([("Recibidos", unit, "menor", {"Uno": [400, 420]}), ("Resueltos", unit, "mayor", {"Uno": [320, done]})],
                     periods=QUARTERS[:2], entities=("Uno",))
        claim = {"id": "A1", "op": "rate", "success": "I02", "total": "I01", **({"sample": sample} if sample else {})}
        self.result, got = report_two(files, claim, approvals=approvals)
        return got["A1"]

    def test_no_interval_without_a_declared_sample(self):
        got = self.shares("casos")
        self.assertNotIn("intervalo", got["text"])
        self.assertIn("pp", got["text"])
        self.assertNotIn("p", got["stat"]["params"])

    def test_no_interval_when_the_figure_is_not_the_sample_size(self):
        got = self.shares("miles", "independent")
        self.assertNotIn("intervalo", got["text"])
        self.assertIn("no es un recuento de casos individuales", got["stat"]["limits"][0])

    def test_interval_needs_a_person_to_declare_it(self):
        first = self.shares("casos", "independent")                       # lo que diga el plan no basta (IA-05)
        self.assertNotIn("intervalo del", first["text"])
        self.assertIn("declaración de una persona", first["stat"]["limits"][0])
        given = {"review_version": "2", "data_digest": "", "decisions": {}, "declarations": {"A1": {
            "digest": first["assumption"]["digest"], "population": "solicitudes ficticias", "trial": "una solicitud",
            "source": "diseño de la prueba", "confirmed": True}}}
        got = self.shares("casos", "independent", approvals=given)
        self.assertIn("si cada caso es independiente, intervalo del", got["text"])
        self.assertIn("declarada por una persona", got["stat"]["assumptions"][0])
        changed = self.shares("casos", "independent", approvals=given, done=381)        # otras cifras: ya no vale
        self.assertNotIn("intervalo del", changed["text"])
        self.assertIn("REVIEW-DECLARATION", [f["code"] for f in self.result["findings"]])
        partial = json.loads(json.dumps(given))
        partial["declarations"]["A1"]["source"] = " "
        self.assertNotIn("intervalo del", self.shares("casos", "independent", approvals=partial)["text"])

    def test_ratios_state_percentages_and_unrounded_values(self):
        files = bank([("Envíos", "miles", "mayor", {"Uno": [263, 298]}), ("Reclamos", "casos", "menor", {"Uno": [552, 866]}),
                      ("Entregas a tiempo", "miles", "mayor", {"Uno": [254, 266]})], periods=QUARTERS[:2], entities=("Uno",))
        _r, got = report_two(files, {"id": "A1", "op": "ratio", "indicator": "I02", "per": "I01"})
        self.assertIn("2,099", got["A1"]["stat"]["note"])
        self.assertIn("2,906", got["A1"]["stat"]["note"])
        _r, got = report_two(files, {"id": "A1", "op": "ratio", "indicator": "I03", "per": "I01"})
        for figure in ("96,6 %", "89,3 %", "−7,3 pp"):
            self.assertIn(figure, got["A1"]["stat"]["note"])

    def test_dependent_series_without_direction_gets_no_p_value(self):
        wave = [100, 104, 109, 115, 120, 124, 127, 126, 122, 117, 111, 106, 102, 100, 101, 104, 108, 112, 115, 116, 114, 110]
        files = bank([("Consultas", "casos", "menor", {"Uno": wave[:12]})], entities=("Uno",))
        claim = {"id": "A1", "op": "series", "indicator": "I01", "what": "trend"}
        _r, got = report(files, [claim], [fact("A1")])
        self.assertNotIn("p =", got["A1"]["text"])
        self.assertNotIn("p <", got["A1"]["text"])


class DeclaredUnits(unittest.TestCase):                                                          # RA-02
    def test_scale_and_currency_come_only_from_what_the_unit_says(self):
        for unit, expected in (("millones de USD", ("money", "USD", 6)), ("miles de millones de EUR", ("money", "EUR", 9)),
                               ("MM US$", ("money", "USD", 6)), ("kUSD", ("money", "USD", 3)), ("miles", ("count", None, 3)),
                               ("millones de pesos", ("money", "pesos", 6)), ("toneladas", ("measure", None, 0))):
            got = series.parse_unit(unit)
            self.assertEqual((got["kind"], got["currency"], got["scale"], got["problem"]), (*expected, None), unit)
        for unit in ("M$", "MUSD", "M USD", "$", "MM$", "billones de USD", "MM pasajeros"):
            self.assertIsNotNone(series.parse_unit(unit)["problem"], unit)
        self.assertEqual(series.parse_unit("USD por envío")["per"], "envío")
        for unit in ("%", "pp", "pb", "puntos básicos", "bps", "veces", "puntos (0-10)"):
            self.assertEqual(series.parse_unit(unit)["kind"], "rate", unit)

    def test_percentages_points_and_basis_points_have_no_relative_change(self):
        for unit in ("%", "pp", "pb", "puntos básicos"):
            self.assertIsNone(series._rel(Decimal(200), Decimal(250), unit), unit)
        self.assertEqual(series._rel(Decimal(200), Decimal(250), "USD"), 25)


class DependenceDiagnosis(unittest.TestCase):                                                    # RA-05
    @staticmethod
    def residuals(values):
        fit = stats.linear_fit(list(range(len(values))), values)
        return [v - fit["intercept"] - fit["slope"] * i for i, v in enumerate(values)]

    def test_cycles_of_three_four_six_and_twelve_are_seen(self):
        for period in (3, 4, 6, 12):
            values = [100 + 5 * i + ([11] + [0] * (period - 1))[i % period] for i in range(36)]
            self.assertTrue(series.dependence_check(self.residuals(values))["dependent"], period)

    def test_no_signal_is_not_enough_when_the_series_is_short_irregular_or_exact(self):
        noise = random.Random(1)
        values = [100 + 2 * i + round(noise.gauss(0, 6)) for i in range(60)]
        full = series.dependence_check(self.residuals(values))
        self.assertEqual((full["dependent"], full["abstain"]), (False, None))
        self.assertEqual([t["lags"] for t in full["portmanteau"]], [10, 12])
        self.assertEqual(series.dependence_check(self.residuals(values[:36]))["abstain"], "corta")
        self.assertEqual(series.dependence_check(self.residuals(values), regular=False)["abstain"], "irregular")
        self.assertEqual(series.dependence_check([0.0] * 60)["abstain"], "constante")


def report_two(files, claim, **kw):
    plan = {"version": "0.2", "claims": [claim],
            "pages": [{"role": "analysis", "topic": "Cifras", "question": "¿Qué pasó?", "headline": "{A1}",
                       "statements": [], "exhibits": [{"chart": "table", "indicators": ["I01"]}]}]}
    result = build(plan, files=files, brief={**BRIEF, "organization": "Uno", "content_pages": 1}, **kw)
    return result, {c["id"]: c for c in result.get("claims") or []}

if __name__ == "__main__":
    unittest.main()
