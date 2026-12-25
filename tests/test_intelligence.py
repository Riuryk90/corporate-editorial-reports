"""Mapa de evidencias, hallazgos y edición controlada: casos en que una lectura apresurada se equivocaría."""

import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

import evidence_map  # noqa: E402
import txt_intake  # noqa: E402
import findings  # noqa: E402
import style  # noqa: E402
from test_planned import BRIEF, COMPETITIVE, DATA, build, checks, plan  # noqa: E402

# Como DATA, pero el índice de eficiencia de la entidad propia empeora (sube y «menor» es mejor).
WORSE = [DATA[0], ("b.txt", COMPETITIVE.format(year=2026, m="130 | 210 | 40", c="25 | 38 | 12", i="155 | 248 | 52",
                                               e="56,0 | 46,0 | 61,0").encode())]


def files(rows, old, new, entities=("Uno", "Dos"), extra=""):
    """rows: [(indicador, unidad, mejor)]; old/new: una fila de cifras por indicador."""
    out = []
    for year, values in ((2025, old), (2026, new)):
        head = f"Período: {year}\nFuente: Cuadro ficticio {year}\nEntidad foco: {entities[0]}\n{extra}" \
               f"Indicador | Unidad | {' | '.join(entities)} | Mejor\n"
        body = "".join(f"{name} | {unit} | {' | '.join(str(v) for v in value)} | {better}\n"
                       for (name, unit, better), value in zip(rows, values))
        out.append((f"c{year}.txt", (head + body).encode()))
    return out


def facts_of(data, brief=None):
    result = build(files=data, brief={**BRIEF, "organization": "Uno", **(brief or {})}, facts_only=True)
    if result["status"] != "facts_ready":
        raise AssertionError(result["findings"])
    return result["facts_sheet"]


def family(sheet, name):
    return [f for f in sheet["hallazgos"]["findings"] if f["family"] == name]


class Discovery(unittest.TestCase):
    def test_aggregate_rising_while_every_group_falls_is_reported_as_mix(self):
        sheet = facts_of(files([("Aprobados", "casos", "mayor"), ("Postulantes", "casos", ""),
                                ("Tasa de aprobación", "%", "mayor")],
                               [(9, 20), (10, 100), ("90,0", "20,0")], [(80, 1), (100, 10), ("80,0", "10,0")]))
        found = family(sheet, "mezcla")
        self.assertEqual(len(found), 1)
        self.assertIn("bajan en todas las entidades", found[0]["statement"])
        self.assertIn("sube en el conjunto", found[0]["statement"])
        self.assertTrue(found[0]["alert"])

    def test_costs_growing_faster_than_income_is_a_contrast_not_a_cause(self):
        sheet = facts_of(files([("Ingresos", "MUSD", "mayor"), ("Costos", "MUSD", "menor")],
                               [(100, 90), (60, 50)], [(105, 92), (75, 51)]))
        found = family(sheet, "contraste")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["claim"]["op"], "compare_change")
        self.assertIn("no explica por qué", " ".join(found[0]["reservations"]))

    def test_adverse_count_growing_faster_than_the_population_is_contrasted(self):
        data = files([("Matriculados", "estudiantes", ""), ("Retiros", "casos", "menor")],
                     [(1180, 640), (41, 12)], [(1236, 618), (57, 10)])
        sheet = facts_of(data)
        found = family(sheet, "contraste de volumen")
        self.assertEqual(len(found), 1)
        self.assertIn("confírmelo", " ".join(found[0]["reservations"]))
        self.assertIn(found[0]["id"], sheet["hallazgos"]["top"])

    def test_two_periods_are_never_a_trend_and_why_stays_unanswered(self):
        sheet = facts_of(DATA, {"user_questions": ["¿Por qué subieron los ingresos?"], "organization": "Banco Uno"})
        unanswered = " ".join(sheet["hallazgos"]["unanswered"])
        self.assertIn("no se puede hablar de tendencia", unanswered)
        self.assertIn("no por qué", unanswered)
        self.assertNotIn("correlac", str(sheet["hallazgos"]).lower())

    def test_constant_denominator_and_duplicated_figures_are_not_second_findings(self):
        sheet = facts_of(files([("Clientes", "personas", "mayor"), ("Oficinas", "oficinas", ""), ("Usuarios", "personas", "mayor")],
                               [(100, 80), (10, 8), (100, 80)], [(120, 90), (10, 8), (120, 90)]))
        reasons = " ".join(d["reason"] for d in sheet["hallazgos"]["discarded"])
        self.assertIn("no cambia: el cociente repite", reasons)
        self.assertIn("no es un segundo hallazgo", reasons)
        self.assertIn("DUPLICATE-INDICATOR", [i["code"] for i in sheet["compatibilidad"]])

    def test_zero_base_does_not_break_discovery(self):
        sheet = facts_of(files([("Reclamos", "casos", "menor")], [(0, 3)], [(4, 3)]))
        self.assertTrue(family(sheet, "cambio"))

    def test_outliers_need_enough_peers_and_some_spread(self):
        row = lambda a, b: {"old": {"value": a}, "new": {"value": b}, "delta": b - a, "pct": 100 * (b - a) / a}
        few = {e: row(100, 110) for e in "abcd"}
        self.assertEqual(findings.outliers(few), ([], f"menos de {findings.MIN_PEERS_OUTLIER} entidades"))
        flat = {e: row(100, 110) for e in "abcde"}
        self.assertEqual(findings.outliers(flat)[1], "dispersión mediana cero")
        odd = {e: row(100, v) for e, v in zip("abcdef", (101, 102, 103, 104, 105, 400))}
        self.assertEqual([e for e, _z in findings.outliers(odd)[0]], ["f"])


class Compatibility(unittest.TestCase):
    def test_declared_definition_change_and_mixed_basis_are_flagged(self):
        sheet = facts_of(files([("Cartera promedio", "MUSD", "mayor"), ("Depósitos al cierre", "MUSD", "mayor")],
                               [(100, 90), (80, 70)], [(110, 95), (85, 72)],
                               extra="Nota: cifras reexpresadas por cambio de criterio\n"))
        codes = [i["code"] for i in sheet["compatibilidad"]]
        self.assertIn("DEFINITION-CHANGE", codes)
        self.assertIn("BASIS-MIXED", codes)

    def test_missing_data_narrows_the_universe(self):
        sheet = facts_of(files([("Ventas", "MUSD", "mayor"), ("Visitas", "personas", "mayor")],
                               [(100, 90), (80, "")], [(110, 95), (85, "")]))
        self.assertIn("UNIVERSE", [i["code"] for i in sheet["compatibilidad"]])


class EvidenceInTheReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc = plan()
        doc["summary"]["headline"] = "Año sólido en todos los frentes"        # juicio general no afirmable por regla: se confronta
        weak = doc["pages"][1]["statements"][0]                              # con WORSE el índice empeora, y así se dice
        weak.update(kind="weakness", text="El índice empeora: {I04.old} antes.")
        cls.result = build(doc, files=WORSE)
        cls.map = cls.result["evidence_map"]
        cls.records = {r["key"]: r for r in cls.map["propositions"]}

    def test_each_proposition_has_class_support_and_location(self):
        lead = self.records["p1.headline"]
        self.assertIn(lead["class"], ("hecho declarado", "cálculo reproducible", "interpretación"))
        self.assertTrue(lead["support"] and lead["locators"])
        self.assertIn(".txt, línea ", lead["locators"][0])

    def test_a_general_headline_is_confronted_with_what_went_the_other_way(self):
        self.assertTrue(self.records["summary.headline"]["against"])
        self.assertIn("En contra", evidence_map.notes_by_key(self.map)["summary.headline"])
        self.assertIn("En contra", self.result["review_sheet"])

    def test_it_warns_without_blocking_and_is_written_in_words(self):
        self.assertEqual(checks(self.result)["EVIDENCE-MAP"], "WARN")
        self.assertIn(self.result["status"], ("ready_for_review", "needs_information"))
        self.assertIn("## Proposiciones que piden mirada", evidence_map.markdown(self.map))

    def test_chart_style_is_optional_and_reversible(self):
        classic, chosen = build(plan()), build(dict(plan(), chart_style="premium"))
        again = build(dict(plan(), chart_style="classic"))
        self.assertEqual(classic["html"], again["html"])
        self.assertNotEqual(classic["html"], chosen["html"])
        self.assertEqual(chosen["chart_style"], "premium")
        self.assertEqual([c for c in chosen["checks"] if c["result"] == "FAIL"], [])


def compared(rows, extra="", op="compare_change", headline="{A1}", statements=(), old=((100, 90), (80, 70)),
             new=((110, 95), (85, 72)), metric="pct"):
    """Informe mínimo cuyo titular es una afirmación calculada sobre los dos primeros indicadores."""
    claim = {"id": "A1", "op": op, "subject": "I01", "reference": "I02", "metric": metric} if op == "compare_change" else \
        {"id": "A1", "op": op, "indicator": "I01"}
    doc = {"version": "0.2", "claims": [claim],
           "summary": {"headline": "Lectura de dos períodos", "basis": ["A1"], "statements": [
               {"kind": "conclusion", "text": "Se comparan dos períodos declarados.", "evidence": ["I01.delta"],
                "basis": ["A1"]}]},
           "pages": [{"question": "¿Qué pasó?", "headline": headline, "basis": ["A1"], "composition": "stack",
                      "exhibits": [{"chart": "table", "indicators": ["I01", "I02"]}],
                      "statements": [{"kind": k, "text": t, "evidence": ["I01.delta"], "basis": ["A1"]}
                                     for k, t in statements]}]}
    return build(doc, files=files(rows, list(old), list(new), extra=extra),
                 brief={**BRIEF, "organization": "Uno", "content_pages": 1})


def states(result):
    return {r["key"]: r["state"] for r in result["evidence_map"]["propositions"]}


def blocked(result):
    return [f["where"] for f in result["findings"] if f["code"] == "EVIDENCE-INCOMPATIBLE"]


class Adversarial(unittest.TestCase):
    """Cada caso engañoso lleva un gemelo válido: bloquear todo también sería un fallo."""

    def assert_blocked(self, result, key="p1.headline"):
        self.assertIn(key, blocked(result), result["findings"])
        self.assertEqual(states(result)[key], "incompatible")
        self.assertEqual(result["status"], "needs_information")
        self.assertIsNone(result.get("html"))

    def assert_passes(self, result, key="p1.headline", state="compatible"):
        self.assertEqual(blocked(result), [])
        self.assertEqual(states(result)[key], state, result["evidence_map"]["propositions"])
        self.assertIsNotNone(result["html"], result["findings"])

    def test_different_scope(self):
        self.assert_blocked(compared([("Costo consolidado", "MUSD", "menor"), ("Costo individual", "MUSD", "menor")]))
        self.assert_passes(compared([("Costo consolidado", "MUSD", "menor"), ("Ingreso consolidado", "MUSD", "mayor")]))

    def test_different_denominators(self):
        rows = [("Gasto sobre ingresos", "%", "menor"), ("Gasto sobre activos", "%", "menor")]
        self.assert_blocked(compared(rows, metric="abs"))
        self.assert_passes(compared([("Mora sobre base", "%", "menor"), ("Pago sobre base", "%", "mayor")],
                                    metric="abs"))

    def test_average_balance_is_not_compared_with_closing_balance(self):
        self.assert_blocked(compared([("Cartera promedio", "MUSD", "mayor"), ("Depósitos al cierre", "MUSD", "mayor")]))
        self.assert_passes(compared([("Plan medio ambiente", "MUSD", "mayor"), ("Fondos al cierre", "MUSD", "mayor")]))

    def test_one_partial_period_blocks_flows_but_not_rates(self):
        note = "Nota: 2026 corresponde a seis meses\n"
        rows = [("Ventas", "MUSD", "mayor"), ("Margen", "%", "mayor")]
        result = compared(rows, extra=note, op="change")
        self.assertIn("PERIOD-PARTIAL", [i["code"] for i in result["evidence_map"]["compatibility"]])
        self.assert_blocked(result)
        self.assert_passes(compared([("Margen", "%", "mayor"), ("Ventas", "MUSD", "mayor")], extra=note, op="change"))

    def test_declared_method_change_blocks_only_the_named_indicator(self):
        note = "Nota: cambio de metodología en Morosidad\n"
        rows = [("Morosidad", "%", "menor"), ("Cobertura", "%", "mayor")]
        self.assert_blocked(compared(rows, extra=note, op="change"))
        self.assert_passes(compared(rows[::-1], extra=note, op="change"))
        self.assert_passes(compared(rows, extra="Nota: sin cambio de metodología en Morosidad\n", op="change"))

    def test_an_identified_hypothesis_or_a_declared_limit_is_still_allowed(self):
        note = "Nota: cambio de metodología en Morosidad\n"
        result = compared([("Morosidad", "%", "menor"), ("Cobertura", "%", "mayor")], extra=note, op="change",
                          headline="La morosidad no es comparable: cambio de metodología",
                          statements=(("hypothesis", "La Morosidad podría reflejar otra forma de medir."),))
        self.assertEqual(blocked(result), [])
        self.assertIsNotNone(result["html"], result["findings"])
        self.assertEqual(states(result)["p1.s1"], "incompatible")          # se muestra para revisión, no se borra
        self.assertIn("Evidencia incompatible", result["review_sheet"])

    def test_a_general_warning_is_insufficient_not_incompatible(self):
        result = compared([("Ventas", "MUSD", "mayor"), ("Visitas", "personas", "mayor")],
                          extra="Aviso: nueva metodología de cálculo\n", op="change")
        self.assert_passes(result, state="insuficiente")

    def test_contradicting_evidence_is_shown_and_does_not_block(self):
        result = compared([("Ventas", "MUSD", "mayor"), ("Visitas", "personas", "mayor")], op="change",
                          headline="Año sólido en todos los frentes", new=((110, 95), (60, 72)))
        self.assert_passes(result, state="contradictoria")

    def test_a_direct_claim_that_the_data_contradicts_blocks(self):
        result = compared([("Ventas", "MUSD", "mayor"), ("Visitas", "personas", "mayor")], op="change",
                          headline="Todo mejora en el año", new=((110, 95), (60, 72)))
        self.assertIn("CONTRADICTS", [f["code"] for f in result["findings"] if f["severity"] == "ERROR"])
        self.assertIsNone(result.get("html"))

    def test_correlation_and_cause_are_never_confirmed_by_two_periods(self):
        rows = [("Ventas", "MUSD", "mayor"), ("Visitas", "personas", "mayor")]
        result = compared(rows, op="change", statements=(
            ("hypothesis", "Las ventas podrían haber subido por la campaña comercial."),
            ("reading", "Las ventas van de la mano de las visitas."),))
        found = states(result)
        self.assertEqual((found["p1.s1"], found["p1.s2"]), ("insuficiente", "insuficiente"))
        self.assertEqual(blocked(result), [])

    def test_a_cost_and_income_of_different_basis_are_not_contrasted(self):
        sheet = facts_of(files([("Ingresos anualizados", "MUSD", "mayor"), ("Costos acumulados", "MUSD", "menor")],
                               [(100, 90), (60, 50)], [(105, 92), (75, 51)]))
        self.assertEqual(family(sheet, "contraste"), [])


class Series(unittest.TestCase):
    """Con tres períodos o más se compara un par declarado y la serie completa se conserva (CER-FINAL-VALIDATION)."""
    ROWS = [("Ventas", "MUSD", "mayor")]

    def test_more_than_two_periods_are_kept_as_a_series(self):
        data = files(self.ROWS, [(100, 90)], [(120, 95)])
        data.append(("c2027.txt", data[1][1].replace(b"2026", b"2027")))
        result = build(files=data, brief={**BRIEF, "organization": "Uno"}, facts_only=True)
        self.assertEqual(result["status"], "facts_ready")
        self.assertIn("PER-SERIES", [f["code"] for f in result["findings"]])
        self.assertEqual(len(result["facts_sheet"]["periodos"]), 2)                        # la comparación sigue siendo un par
        intake = txt_intake.parse(data)
        self.assertEqual([p[2] for p in intake["series_periods"]][-1], "2027")
        self.assertEqual(len(txt_intake.all_observations(intake)), len(intake["observations"]) + 2)    # una por entidad


class ControlledEditing(unittest.TestCase):
    BASE = {"summary": {"headline": "La morosidad no mejora en 2026", "statements": [
        {"text": "Las comisiones podrían seguir bajando: {I02.delta}."}]}, "pages": []}

    def changes(self, headline=None, statement=None):
        after = copy.deepcopy(self.BASE)
        if headline:
            after["summary"]["headline"] = headline
        if statement:
            after["summary"]["statements"][0]["text"] = statement
        return {c["what"] for c in style.preservation(self.BASE, after)}

    def test_dropping_a_negation_or_a_modal_is_reported(self):
        self.assertIn("negaciones", self.changes(headline="La morosidad mejora en 2026"))
        self.assertIn("modalidad", self.changes(statement="Las comisiones seguirán bajando: {I02.delta}."))

    def test_changing_a_cited_fact_a_direction_or_removing_a_text_is_reported(self):
        self.assertIn("hechos citados", self.changes(statement="Las comisiones podrían seguir bajando: {I03.delta}."))
        self.assertIn("sentido", self.changes(statement="Las comisiones podrían seguir subiendo: {I02.delta}."))
        removed = {"summary": {"headline": self.BASE["summary"]["headline"], "statements": []}, "pages": []}
        self.assertEqual([c["what"] for c in style.preservation(self.BASE, removed)], ["texto retirado"])

    def test_a_pure_rewording_passes(self):
        self.assertEqual(self.changes(statement="Las comisiones podrían continuar bajando: {I02.delta}."), set())

    def meaning(self, before, after):
        doc = lambda text: {"summary": {"headline": text, "statements": []}, "pages": []}
        return {c["what"] for c in style.preservation(doc(before), doc(after))}

    def test_percentages_points_and_basis_points_are_not_interchangeable(self):
        for before, after, expected in (
                ("La tasa sube 0,4 pp.", "La tasa sube 0,4 %.", "unidades"),                       # el caso no detectado antes
                ("La tasa pasa de 10 % a 12 %: 2 puntos porcentuales más.", "La tasa crece 20 %.", "unidades"),
                ("El diferencial sube 25 puntos básicos.", "El diferencial sube 25 puntos porcentuales.", "unidades"),
                ("La tasa crece 20 % en términos relativos.", "La tasa crece 20 puntos.", "magnitud relativa o absoluta"),
                ("Las ventas suben el doble.", "Las ventas suben un tercio.", "magnitud relativa o absoluta"),
                ("El resultado es -3 millones.", "El resultado es 3 millones.", "signo"),
                ("El saldo cierra con superávit.", "El saldo cierra con déficit.", "signo"),
                ("El costo llega a 5 MUSD.", "El costo llega a 5 millones.", "unidades"),
                ("En el primer trimestre la cartera baja.", "En el cuarto trimestre la cartera baja.", "períodos"),
                ("El saldo promedio baja.", "El saldo al cierre baja.", "períodos"),
                ("La cartera crece 4,7 %.", "Los depósitos crecen 4,7 %.", "sujeto"),
                ("Banco Uno gana margen.", "Banco Dos gana margen.", "sujeto"),
                ("Ingresos sube 2 %.", "Costos sube 2 %.", "sujeto"),
                ("Hay que revisar la mora.", "Conviene revisar la mora.", "modalidad"),
                ("Los datos sugieren un cambio de mezcla.", "Los datos confirman un cambio de mezcla.", "modalidad"),
                ("El alza podría continuar.", "El alza continuará, sin duda.", "modalidad")):
            self.assertIn(expected, self.meaning(before, after), f"{before} → {after}")

    def test_rewordings_that_keep_the_meaning_pass(self):
        for before, after in (("La tasa sube 0,4 pp.", "La tasa sube 0,4 puntos porcentuales."),
                              ("La tasa sube 0,4 %.", "La tasa sube 0,4 por ciento."),
                              ("Cabe destacar que la cartera crece 4,7 %.", "La cartera crece 4,7 %."),
                              ("En 2026 la morosidad no mejora.", "La morosidad no mejora en 2026."),
                              ("Las comisiones podrían seguir bajando.", "Las comisiones podrían continuar bajando.")):
            self.assertEqual(self.meaning(before, after), set(), f"{before} → {after}")

    def test_computed_and_repeated_headlines_are_noticed(self):
        fact = {"A1": {"text": "Ventas: de 1 a 2.", "claim": True, "status": "verified", "kind": "calculado"}}
        doc = {"summary": {"headline": "{A1}", "statements": [{"text": "{A1}", "kind": "conclusion"}]}, "pages": []}
        codes = [n["code"] for n in style.lint(doc, fact)]
        self.assertIn("STYLE-MECHANICAL", codes)
        self.assertIn("STYLE-REPEATED-CLAIM", codes)

    def test_fillers_nominal_headlines_and_repeated_openings_are_noticed(self):
        statement = lambda t: {"text": t, "kind": "reading"}
        doc = {"summary": None, "pages": [{"headline": "Evolución de ingresos y costos", "lead": "", "note": "", "exhibits": [],
                                           "statements": [statement("Cabe destacar un robusto desempeño."),
                                                          statement("En el periodo hubo ventas."),
                                                          statement("En el periodo hubo costos."),
                                                          statement("En el periodo hubo visitas.")]}]}
        codes = {n["code"] for n in style.lint(doc, {})}
        self.assertGreaterEqual(codes, {"STYLE-NOMINAL", "STYLE-FILLER", "STYLE-OPENING"})


if __name__ == "__main__":
    unittest.main()
