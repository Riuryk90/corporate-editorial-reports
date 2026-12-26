"""Control semántico de dos canales y revisión versionada (CER-MACRO-08). Datos ficticios."""

import copy
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

import charts  # noqa: E402
import premium  # noqa: E402
import question_report  # noqa: E402
import request_brief  # noqa: E402
import review  # noqa: E402
from test_planned import BRIEF, COMPETITIVE, DATA, all_visible, codes, plan  # noqa: E402
from test_planned import build as build_unmeasured  # noqa: E402


def build(doc=None, **kw):
    kw.setdefault("measure", lambda _doc: {"tight": [], "gaps": {}, "boxes": {}, "fitted": {}})   # medición fija, sin navegador
    kw.setdefault("see", all_visible)
    return build_unmeasured(doc, **kw)


def payload(result):
    """Lo que la hoja de revisión lleva dentro: los mismos datos que vería la persona."""
    found = re.search(r'<script type="application/json" id="data">(.*?)</script>', result["review_sheet"], re.S)
    return json.loads(found[1])


def items(result):
    return {i["key"]: i for i in payload(result)["items"]}


def decide(result, default="accept", **special):
    """Archivo de decisiones de PRUEBA (textos, páginas y versión). No representa la aprobación de ninguna persona."""
    data = payload(result)
    decisions = {key: {"decision": special.get(key.replace(".", "_"), default), "digest": item["digest"], "comment": ""}
                 for key, item in items(result).items()}
    pages = {g["key"]: {"decision": "accept", "digest": g["digest"], "parts": g["parts"], "comment": ""}
             for g in data["page_reviews"]}
    return {"review_version": review.REVIEW_VERSION, "decisions": decisions, "pages": pages,
            "approval": {"decision": "approve", "version_digest": data["version_digest"]}}


def with_page(**change):
    doc = plan()
    doc["pages"][0].update(change)
    return doc


class Channels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc = plan()
        doc["claims"].append({"id": "A1", "op": "change", "indicator": "I02"})
        doc["pages"][0]["statements"].append({"kind": "fact", "text": "{A1}."})
        cls.result = build(doc)
        cls.items = items(cls.result)

    def test_only_claim_sentences_are_verified(self):
        factual = {k for k, i in self.items.items() if i["channel"] == "factual"}
        self.assertEqual(factual, {"p1.s2"})
        self.assertEqual(self.items["p1.s2"]["verdict"], "verificada por cálculo")
        self.assertTrue(all(i["verdict"] == "sin verificar" for k, i in self.items.items() if k not in factual))

    def test_every_authored_text_is_listed(self):
        for key in ("summary.headline", "summary.s1", "p1.question", "p1.headline", "p1.s1", "p2.headline", "p2.s1"):
            self.assertIn(key, self.items)

    def test_every_text_says_where_it_is_printed(self):
        data = payload(self.result)
        self.assertEqual(set(data["pages"]), {i["key"] for i in data["items"]})
        self.assertEqual(data["pages"]["summary.headline"], "página impresa 2")

    def test_evidence_operation_and_source_travel_with_the_claim(self):
        item = self.items["p1.s2"]
        self.assertEqual(item["operations"][0]["status"], "verified")
        self.assertEqual({d["period"] for d in item["data"]}, {"2025", "2026"})
        self.assertEqual(item["sources"], ["Cuadro ficticio 2025", "Cuadro ficticio 2026"])

    def test_free_headline_is_marked_in_the_document(self):
        self.assertIn('class="chip"', self.result["html"])
        self.assertEqual(self.items["p1.headline"]["channel"], "interpretive")

    def test_ready_for_review_is_not_approval(self):
        self.assertEqual(self.result["status"], "ready_for_review")
        state = self.result["review"]
        self.assertEqual((state["technical"], state["editorial"], state["approved"]),
                         ("validación técnica superada", "pendiente de revisión editorial", False))

    def test_kind_does_not_turn_free_text_into_a_fact(self):
        result = build(with_page(statements=[{"kind": "fact", "text": "El margen es el mejor.", "basis": ["A901"]}]))
        self.assertIn("PLAN-FACT", codes(result))
        self.assertIsNone(result["html"])
        self.assertFalse(result["review"]["approved"])


class Premises(unittest.TestCase):
    def test_free_text_needs_premises_in_every_field(self):
        free = "La posición se consolida"
        cases = [("headline", lambda d: d["pages"][0].update(headline=free, basis=[])),
                 ("summary", lambda d: d["summary"].update(headline=free, basis=[])),
                 ("lead", lambda d: d["pages"][0].update(lead=free + ".", basis=[])),
                 ("note", lambda d: d["pages"][0].update(note=free + ".", basis=[])),
                 ("statement", lambda d: d["pages"][0].update(
                     statements=[{"kind": "recommendation", "text": "Sostener el margen.", "evidence": ["I01.delta"]}]))]
        for name, mutate in cases:
            doc = plan()
            mutate(doc)
            result = build(doc)
            self.assertIn("BASIS-MISSING", codes(result), name)
            self.assertIsNone(result["html"], name)

    def test_premises_must_be_verified_claims(self):
        self.assertIn("BASIS-UNKNOWN", codes(build(with_page(basis=["A999"]))))
        doc = plan()
        doc["claims"].append({"id": "A1", "op": "change", "indicator": "I01", "expect": "down"})
        doc["pages"][0]["basis"] = ["A1"]
        result = build(doc)
        self.assertIn("BASIS-UNKNOWN", codes(result))
        self.assertIsNone(result["html"])

    def test_old_plan_version_and_affirmative_question_are_rejected(self):
        self.assertIn("PLAN-VERSION", codes(build({**plan(), "version": "0.1"})))
        self.assertIn("PLAN-QUESTION", codes(build(with_page(question="El banco lidera el mercado"))))

    def test_level_is_not_change(self):
        for text in ("El margen suma {I01.delta_abs}.", "El margen sube {I01.new}."):
            result = build(with_page(statements=[{"kind": "reading", "text": text, "basis": ["A901"]}]))
            self.assertIn("LEVEL-CHANGE", codes(result), text)
        for text in ("El alza del margen suma {I01.delta_abs}.", "El margen sube {I01.delta_abs} hasta {I01.new}."):
            result = build(with_page(statements=[{"kind": "reading", "text": text, "basis": ["A901"]}]))
            self.assertEqual(codes(result), [], text)


class Claims(unittest.TestCase):
    def one(self, spec):
        doc = plan()
        doc["claims"].append(spec)
        return build(doc)["claims"][-1]

    def test_gap_states_distance_and_direction(self):
        item = self.one({"id": "A1", "op": "gap", "indicator": "I01", "reference": "E1"})
        self.assertEqual(item["status"], "verified")
        self.assertIn("80 MUSD por debajo de Banco Dos", item["text"].replace("\u202f", " "))
        item = self.one({"id": "A1", "op": "gap", "indicator": "I04", "reference": "E1", "period": "old"})
        self.assertIn("5,0 pp por encima de Banco Dos", item["text"].replace("\u202f", " "))
        self.assertIn("2025", item["text"])

    def refused(self, spec):
        doc = plan()
        doc["claims"].append(spec)
        result = build(doc)
        self.assertEqual(codes(result), ["CLAIM-SPEC"])
        self.assertIsNone(result["html"])

    def test_gap_refuses_itself(self):
        self.refused({"id": "A1", "op": "gap", "indicator": "I01", "reference": "E0"})

    def test_count_states_its_period(self):
        item = self.one({"id": "A1", "op": "count", "what": "lead", "period": "old"})
        self.assertIn("2025", item["text"])
        self.refused({"id": "A1", "op": "count", "what": "rank_up", "period": "old"})


class Decisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = plan()
        cls.first = build(copy.deepcopy(cls.doc))

    def again(self, approvals, doc=None, files=DATA):
        return build(copy.deepcopy(doc or self.doc), files=files, approvals=approvals)

    def states(self, result):
        return {k: i["state"] for k, i in items(result).items()}

    def test_accepting_everything_approves_that_exact_version(self):
        result = self.again(decide(self.first))
        self.assertEqual(result["review"]["editorial"], "aprobado por el propietario")
        self.assertIn('class="chip"', result["html"])                  # aprobar no convierte la prosa en dato calculado
        self.assertIn("◇: texto del redactor, sin verificar", result["html"])
        self.assertIn("Aprobado por el propietario", result["html"])
        self.assertEqual({i["verdict"] for i in items(result).values()}, {"sin verificar"})  # aceptar no es verificar

    def test_changed_text_loses_its_approval(self):
        doc = copy.deepcopy(self.doc)
        doc["pages"][0]["headline"] = "El margen se sitúa en {I01.new}"
        result = self.again(decide(self.first), doc)
        self.assertEqual(self.states(result)["p1.headline"], "invalidada")
        self.assertEqual(self.states(result)["p2.headline"], "aceptada")
        self.assertFalse(result["review"]["approved"])
        self.assertIn("REVIEW-STALE", [f["code"] for f in result["findings"]])

    def test_changed_evidence_loses_the_approval(self):
        other = [DATA[0], ("b.txt", COMPETITIVE.format(year=2026, m="131 | 210 | 40", c="25 | 38 | 12",
                                                       i="156 | 248 | 52", e="44,0 | 46,0 | 61,0").encode())]
        result = self.again(decide(self.first), files=other)
        self.assertEqual(self.states(result)["p1.headline"], "invalidada")
        self.assertEqual(self.states(result)["p2.headline"], "invalidada")      # lo libre depende de todos los datos
        self.assertFalse(result["review"]["approved"])

    def test_correction_requested(self):
        result = self.again(decide(self.first, p1_headline="correct"))
        self.assertEqual(result["review"]["editorial"], "correcciones requeridas")
        self.assertFalse(result["review"]["approved"])

    def test_excluded_statement_leaves_the_document(self):
        approvals = decide(self.first, p1_s1="exclude")
        result = self.again(approvals)
        self.assertEqual(self.states(result)["p1.headline"], "aceptada")
        self.assertNotIn("El margen sube 30", result["html"].replace("\u202f", " "))
        # excluir cambia la página: la versión aprobada ya no es esta y hay que ratificar lo afectado
        self.assertFalse(result["review"]["approved"])
        self.assertEqual(result["review"]["approval"], "caducada")
        again = decide(result)
        again["decisions"]["p1.s1"] = approvals["decisions"]["p1.s1"]
        done = self.again(again)
        self.assertTrue(done["review"]["approved"], done["review"])
        self.assertNotIn("El margen sube 30", done["html"].replace("\u202f", " "))

    def test_a_headline_cannot_be_excluded(self):
        result = self.again(decide(self.first, p1_headline="exclude"))
        self.assertEqual(result["review"]["editorial"], "correcciones requeridas")

    def test_partial_file_leaves_the_rest_pending(self):
        approvals = decide(self.first)
        del approvals["decisions"]["p1.s1"]
        result = self.again(approvals)
        self.assertEqual(self.states(result)["p1.s1"], "pendiente")
        self.assertFalse(result["review"]["approved"])

    def test_malformed_file_stops(self):
        for bad in ([], {"review_version": "9", "decisions": {}}, {"review_version": "1", "decisions": {"p1.s1": "accept"}}):
            result = self.again(bad)
            self.assertIn("REVIEW-FILE", codes(result), bad)
            self.assertIsNone(result["html"])

    def test_refuted_claim_cannot_be_approved(self):
        doc = copy.deepcopy(self.doc)
        doc["claims"].append({"id": "A1", "op": "change", "indicator": "I01", "expect": "down"})
        doc["pages"][0]["headline"] = "{A1}"
        result = self.again(decide(self.first), doc)
        self.assertIn("CLAIM-REFUTED", codes(result))
        self.assertIsNone(result["html"])
        self.assertFalse(result["review"]["approved"])


class Labels(unittest.TestCase):
    """Un rótulo libre no necesita premisas, pero si afirma algo se señala en la página hasta que alguien lo acepte."""

    def doc(self, text):
        doc = plan()
        doc["pages"][0]["figures"][0]["label"] = text
        return doc

    def test_asserting_label_stays_flagged_after_acceptance(self):
        doc = self.doc("margen claramente sólido")
        first = build(copy.deepcopy(doc))
        self.assertIn("margen claramente sólido\u00a0◇", first["html"])
        self.assertEqual(items(first)["p1.figure1.label"]["channel"], "label")
        done = build(copy.deepcopy(doc), approvals=decide(first))
        self.assertIn("margen claramente sólido\u00a0◇", done["html"])
        self.assertTrue(done["review"]["approved"])

    def test_free_lead_and_note_are_flagged(self):
        result = build(with_page(lead="La posición se consolida.", note="Conviene seguirlo."))
        self.assertIn("La posición se consolida.\u00a0◇", result["html"])
        self.assertIn("Conviene seguirlo.\u00a0◇", result["html"])

    def test_free_statements_are_flagged_before_and_after_approval(self):
        doc = with_page()
        text = doc["pages"][0]["statements"][-1]["text"]
        self.assertNotIn("{A", text)
        first = build(copy.deepcopy(doc))
        done = build(copy.deepcopy(doc), approvals=decide(first))
        self.assertTrue(done["review"]["approved"], done["review"])
        for result in (first, done):
            flagged = [k for k in result["html"].split("</p>") if k.endswith("\u00a0◇")]
            self.assertTrue(flagged)

    def test_plain_label_is_not_flagged(self):
        result = build(self.doc("margen de 2026"))
        self.assertNotIn("margen de 2026\u00a0◇", result["html"])


class Sheet(unittest.TestCase):
    def test_self_contained_and_inert(self):
        doc = plan()
        doc["pages"][0]["statements"][0]["text"] = "</script><img src=x onerror=alert(1)> El margen sube."
        result = build(doc)
        sheet = result.get("review_sheet") or build(plan())["review_sheet"]
        self.assertNotRegex(sheet, r"(src|href)\s*=\s*[\"']?https?:")
        self.assertIn("default-src 'none'", sheet)
        self.assertNotIn("<img src=x", sheet)


class OtherFields(unittest.TestCase):
    def test_brief_headlines_are_not_a_back_door(self):
        brief = {**BRIEF, "questions": [{"question": "¿Cómo vamos?", "headline": "Somos líderes indiscutidos"}]}
        result = build(None, brief=brief)
        self.assertIsNone(result.get("html"))
        self.assertNotEqual(result["status"], "ready_for_review")

    def test_without_measurement_nothing_is_approved(self):
        first = build(plan())
        result = build(plan(), measure=None, approvals=decide(first))
        self.assertFalse(result["review"]["approved"])
        self.assertNotIn("Aprobado por el propietario", result["html"])

    def test_user_questions_reach_the_draft(self):
        brief = request_brief.interpret("Somos Banco Uno. Dos páginas de contenido. Dígannos dónde lideramos. "
                                        "¿Qué deberíamos hacer? Datos ficticios.")
        asked = brief["brief"]["user_questions"]
        self.assertEqual(len(asked), 2, asked)
        result = question_report.build(brief, list(DATA), facts_only=True)
        self.assertEqual(result["plan_draft"]["_preguntas_del_usuario"], asked)

    def test_columns_of_the_same_unit_share_their_scale(self):
        exhibits = [{"chart": "columns", "indicators": [name]} for name in ("I01", "I02")]
        result = build(with_page(exhibits=exhibits, composition="stack"))
        self.assertIn("con la misma escala en esta página", result["html"])

    def test_register_shows_what_each_recommendation_rests_on(self):
        advice = {"kind": "recommendation", "text": "Sostener el margen.", "evidence": ["I01.delta"], "basis": ["A901"]}
        result = build(with_page(composition="register", role="conclusions", exhibits=[], figures=[],
                                 statements=[advice, {**advice, "text": "Seguir los ingresos.", "basis": ["A902"]}]))
        self.assertEqual(codes(result), [])
        self.assertEqual(result["html"].count("Se apoya en"), 2)

    def test_cover_year_is_not_left_alone_and_label_is_configurable(self):
        result = build({**plan(), "title": "Balance comercial 2026", "cover": {"kicker": "Revisión anual"}})
        self.assertEqual(codes(result), [])
        self.assertIn("comercial\u00a02026", result["html"])
        self.assertIn("Revisión anual", result["html"])
        self.assertIn("cover.kicker", items(result))


class Coverage(unittest.TestCase):
    ROW = {"question": "¿Cómo vamos?", "status": "partial", "pages": [1], "why": "falta el costo"}

    def test_a_declared_coverage_is_listed_unverified_and_pending(self):
        result = build({**plan(), "coverage": [self.ROW]})
        self.assertEqual(codes(result), [])
        item = items(result)["coverage.1"]
        self.assertEqual((item["verdict"], item["state"], item["excludable"]), ("sin verificar", "pendiente", False))
        self.assertIn("falta el costo", item["text"])
        self.assertEqual(result["coverage"][0]["status"], "partial")

    def test_incomplete_coverage_is_rejected(self):
        for change in ({"status": "yes"}, {"pages": [9]}, {"why": ""}, {"pages": []}):
            result = build({**plan(), "coverage": [{**self.ROW, **change}]})
            self.assertIn("PLAN-COVERAGE", codes(result), change)


class Differential(unittest.TestCase):
    def test_keeps_what_did_not_change_and_invalidates_what_did(self):
        before = decide(build(plan()), p2_s1="correct")
        doc = with_page(headline="El margen se sostiene")
        doc["pages"][0]["statements"].append({"kind": "implication", "text": "Conviene seguir el margen.",
                                              "evidence": ["I01.delta"], "basis": ["A901"]})
        result = build(doc, approvals=before, review_notes={"p1.headline": {"before": "Antes", "note": "se reescribió"}})
        found = items(result)
        self.assertEqual(found["p1.headline"]["change"], "cambió")
        self.assertEqual(found["p1.headline"]["state"], "invalidada")
        self.assertEqual(found["p1.headline"]["was"]["note"], "se reescribió")
        self.assertEqual(found["p1.s2"]["change"], "nueva")
        self.assertEqual(found["p1.s2"]["state"], "pendiente")           # nada se acepta por omisión
        self.assertEqual(found["p2.s1"]["change"], "corrección pendiente")
        self.assertEqual(found["p1.s1"]["change"], "sin cambios")
        self.assertTrue(payload(result)["differential"])
        self.assertFalse(result["review"]["approved"])

    def test_first_review_is_not_differential(self):
        self.assertFalse(payload(build(plan()))["differential"])


class Drafts(unittest.TestCase):
    def test_route_without_plan_is_a_draft_that_cannot_be_approved(self):
        result = build(None)
        self.assertIsNotNone(result["html"])
        self.assertFalse(result["review"]["approved"])
        self.assertIn("no aprobable", result["html"])
        self.assertNotIn("Aprobado por el propietario", result["html"])

    def test_route_without_plan_refuses_decisions(self):
        result = build(None, approvals=decide(build(plan())))
        self.assertIsNone(result.get("html"))
        self.assertNotEqual(result["status"], "ready_for_review")


class Preferences(unittest.TestCase):
    def test_photography_preference_comes_from_the_request(self):
        cases = [("Informe con imágenes, estilo institucional.", "institucional"),
                 ("Quiero fotografías en la mayoría de las páginas.", "premium"),
                 ("Editorial visual con fotografías.", "visual"), ("Con fotografías cuando corresponda.", None)]
        for text, expected in cases:
            brief = request_brief.interpret(f"Somos Banco Uno. Dos páginas de contenido. {text}")["brief"]
            self.assertEqual(brief["photography"], expected, text)

    def test_cover_label_does_not_repeat_the_title(self):
        self.assertEqual(premium.cover_kicker("Cómo cambió el balance", False, "banca"),
                         "Revisión comparativa · Sector bancario")
        self.assertEqual(premium.cover_kicker("Benchmark comercial 2026", True, None), "")
        self.assertNotIn("comercial", premium.cover_kicker("Avance comercial", True, "banca").casefold())


class Legibility(unittest.TestCase):
    def test_a_crushed_chart_says_so(self):
        rows = [{"label": f"Banco {n}", "value": 10 + n, "old": 9 + n, "text": "10 h", "old_text": "9 h",
                 "change": "+1 h", "focus": not n} for n in range(6)]
        colours = premium.palette(None)
        heads = ("2025", "2026", "Cambio")
        self.assertIn('data-cramped="1"', charts.ranked(rows, 120, 40, colours, heads))
        self.assertNotIn("data-cramped", charts.ranked(rows, 120, 100, colours, heads))


if __name__ == "__main__":
    unittest.main()
