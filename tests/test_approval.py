"""Aprobación de tres niveles: texto, página y versión (CER-RELEASE-CLOSURE-01, hallazgos IA-01 e IA-02).

Todo con datos e imágenes ficticios. Los archivos de decisiones son de PRUEBA: no representan la aprobación de ninguna persona."""

import copy
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

import claims_stats  # noqa: E402
import photo_library  # noqa: E402
import review  # noqa: E402
from test_planned import all_visible, build as build_plan  # noqa: E402

FIXED = {"tight": [], "gaps": {}, "boxes": {}, "fitted": {}}
BRIEF = {"content_pages": 1, "organization": "Uno", "synthetic": True}
S9 = ([3, 4, 9, 5, 4, 1, 7, 4, 5], [1, 3, 5, 7, 9, 10, 14, 17, 19])


def data(x, y, names=("Carga", "Demora"), unit="casos", source="Prueba ficticia", start=2000):
    lines = ["Entidad foco: Uno", f"Fuente: {source}", "Indicador | Unidad | Mejor | Entidad | "
             + " | ".join(str(start + i) for i in range(len(x)))]
    lines += [f"{n} | {unit} | mayor | Uno | " + " | ".join(str(v) for v in values) for n, values in zip(names, (x, y))]
    return [("datos.txt", "\n".join(lines).encode())]


def relation_plan(chart="series", indicator="I01", statement="{A1}.", kind="fact"):
    return {"version": "0.2", "claims": [{"id": "A1", "op": "relation", "indicator": "I01", "per": "I02"}],
            "pages": [{"role": "analysis", "topic": "Indicadores", "question": "¿Qué ocurrió?",
                       "headline": "Comparación de resultados", "basis": ["A1"],
                       "statements": [{"kind": kind, "text": statement, "evidence": [], "basis": ["A1"]}],
                       "exhibits": [{"chart": chart, "indicators": [indicator]}]}]}


def build(plan, files, approvals=None, brief=BRIEF, **kw):
    kw.setdefault("measure", lambda _doc: copy.deepcopy(FIXED))
    kw.setdefault("see", all_visible)
    result = build_plan(copy.deepcopy(plan), files=files, brief=brief, approvals=approvals, **kw)
    if result.get("html") is None:
        raise AssertionError(f"no se construyó: {[f['message'] for f in result['findings']]}")
    return result


def payload(result):
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', result["review_sheet"], re.S)[1])


def accept_all(result, keep=None):
    """Lo que exportaría la hoja si alguien aceptara todo. `keep` conserva decisiones anteriores aún vigentes."""
    sheet = payload(result)
    out = {"review_version": sheet["version"], "data_digest": sheet["data_digest"],
           "decisions": {i["key"]: {"decision": "accept", "digest": i["digest"], "comment": ""} for i in sheet["items"]}}
    if "page_reviews" in sheet:
        out["pages"] = {g["key"]: {"decision": "accept", "digest": g["digest"], "parts": g["parts"], "comment": ""}
                        for g in sheet["page_reviews"]}
        out["approval"] = {"decision": "approve", "version_digest": sheet["version_digest"]}
    return out


def states(result):
    return {i["key"]: i["state"] for i in payload(result)["items"]}


def page_states(result):
    return {g["key"]: (g["state"], g["changed"]) for g in payload(result)["page_reviews"]}


class ThreeLevels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files, cls.plan = data(*S9), relation_plan()
        cls.first = build(cls.plan, cls.files)
        cls.approvals = accept_all(cls.first)

    def test_full_approval_holds_and_is_deterministic(self):
        done = build(self.plan, self.files, self.approvals)
        self.assertTrue(done["review"]["approved"], done["review"])
        self.assertEqual(done["review"]["approval"], "vigente")
        self.assertIn("Aprobado por el propietario", done["html"])
        self.assertIn('class="chip"', done["html"])                  # la prosa del redactor sigue señalada al aprobar
        self.assertIn("◇: sin verificar", done["html"])
        self.assertNotIn("requieren revisión de una persona", done["html"])      # ya la hizo quien aprobó
        self.assertIn("requieren revisión de una persona", self.first["html"])
        again = build(self.plan, self.files, self.approvals)
        self.assertEqual(done["html"], again["html"])
        self.assertEqual(payload(done)["version_digest"], payload(self.first)["version_digest"])   # sin circularidad

    def test_texts_alone_do_not_approve(self):
        only = {k: v for k, v in self.approvals.items() if k not in ("pages", "approval")}
        result = build(self.plan, self.files, only)
        self.assertFalse(result["review"]["approved"])
        self.assertEqual(result["review"]["approval"], "no registrada")
        self.assertEqual(set(states(result).values()), {"aceptada"})

    def test_pages_without_the_version_do_not_approve(self):
        only = dict(self.approvals, approval=None)
        self.assertFalse(build(self.plan, self.files, only)["review"]["approved"])

    def test_a_page_left_out_blocks_approval(self):
        partial = copy.deepcopy(self.approvals)
        del partial["pages"]["page.c1"]
        result = build(self.plan, self.files, partial)
        self.assertFalse(result["review"]["approved"])
        self.assertEqual(page_states(result)["page.c1"][0], "pendiente")

    def test_a_page_marked_for_correction_blocks_approval(self):
        wanted = copy.deepcopy(self.approvals)
        wanted["pages"]["page.c1"]["decision"] = "correct"
        self.assertEqual(build(self.plan, self.files, wanted)["review"]["editorial"], "correcciones requeridas")

    def test_malformed_levels_stop(self):
        for change in ({"pages": {"page.c1": "accept"}}, {"approval": {"decision": "yes", "version_digest": "x"}},
                       {"approval": "approve"}):
            result = build_plan(self.plan, files=self.files, brief=BRIEF, approvals=dict(self.approvals, **change))
            self.assertIn("REVIEW-FILE", [f["code"] for f in result["findings"]], change)


class Changes(unittest.TestCase):
    """Cada cambio material caduca la aprobación integral y solo vuelve a pedir lo afectado."""

    @classmethod
    def setUpClass(cls):
        cls.files, cls.plan = data(*S9), relation_plan()
        cls.approvals = accept_all(build(cls.plan, cls.files))

    def after(self, plan=None, files=None):
        result = build(plan or self.plan, files or self.files, self.approvals)
        self.assertFalse(result["review"]["approved"], "la aprobación sobrevivió a un cambio")
        self.assertNotIn("Aprobado por el propietario", result["html"])
        return result

    def test_series_selection(self):                                  # IA-01: el gráfico pasa de Carga a Demora
        result = self.after(relation_plan(indicator="I02"))
        self.assertEqual(page_states(result)["page.c1"][0], "invalidada")
        self.assertIn("gráficos", page_states(result)["page.c1"][1])
        self.assertEqual(set(states(result).values()), {"aceptada"})        # ningún texto cambió
        self.assertEqual(page_states(result)["page.cover"][0], "aceptada")

    def test_chart_type(self):
        result = self.after(relation_plan(chart="table"))
        self.assertEqual(page_states(result)["page.c1"][0], "invalidada")
        self.assertEqual(set(states(result).values()), {"aceptada"})

    def test_text_change_keeps_the_other_decisions(self):
        plan = copy.deepcopy(self.plan)
        plan["pages"][0]["headline"] = "Resultados frente a la demora"
        result = self.after(plan)
        self.assertEqual(states(result)["p1.headline"], "invalidada")
        self.assertEqual(states(result)["p1.s1"], "aceptada")
        self.assertEqual(page_states(result)["page.c1"][0], "invalidada")

    def test_assumptions_change_with_identical_text(self):            # IA-01: la nota y los supuestos se sellan
        original = claims_stats.OPERATIONS["relation"]

        def altered(c, spec, out):
            original(c, spec, out)
            out["stat"]["assumptions"] = [*out["stat"]["assumptions"], "supuesto añadido"]

        claims_stats.OPERATIONS["relation"] = altered
        try:
            result = self.after()
        finally:
            claims_stats.OPERATIONS["relation"] = original
        self.assertEqual(states(result)["p1.s1"], "invalidada")
        self.assertEqual(states(result)["p1.question"], "aceptada")        # no depende del cálculo

    def test_calculation_note_change(self):
        original = claims_stats.OPERATIONS["relation"]

        def altered(c, spec, out):
            original(c, spec, out)
            out["stat"]["note"] = out["stat"]["note"].replace("Correlación no es causa.", "Pearson 0,99 sin excepciones.")

        claims_stats.OPERATIONS["relation"] = altered
        try:
            result = self.after()
        finally:
            claims_stats.OPERATIONS["relation"] = original
        self.assertEqual(states(result)["p1.s1"], "invalidada")

    def test_source_change(self):
        result = self.after(files=data(*S9, source="Otra fuente ficticia"))
        self.assertEqual(states(result)["p1.s1"], "invalidada")
        self.assertEqual(payload(result)["approval"], "caducada")

    def test_unit_change(self):
        self.assertEqual(states(self.after(files=data(*S9, unit="pedidos")))["p1.s1"], "invalidada")

    def test_new_warning_needs_the_version_again_but_nothing_else(self):
        plan = copy.deepcopy(self.plan)
        plan["claims"].append({"id": "A2", "op": "value", "indicator": "I02", "period": "2050"})   # sin dato: avisa
        result = self.after(plan)
        self.assertEqual(set(states(result).values()), {"aceptada"})
        self.assertEqual({s for s, _c in page_states(result).values()}, {"aceptada"})
        self.assertEqual(payload(result)["approval"], "caducada")

    def test_a_second_relation_changes_what_the_first_one_admits(self):
        plan = copy.deepcopy(self.plan)                       # con dos pares examinados, el primero lo tiene que decir
        plan["claims"].append({"id": "A2", "op": "relation", "indicator": "I02", "per": "I01"})
        result = self.after(plan)
        self.assertEqual(states(result)["p1.s1"], "invalidada")
        self.assertEqual(states(result)["p1.question"], "aceptada")
        self.assertEqual(payload(result)["approval"], "caducada")

    def test_successive_revisions_keep_what_still_holds(self):
        second = relation_plan(indicator="I02")
        draft = build(second, self.files, self.approvals)
        accepted = accept_all(draft)
        done = build(second, self.files, accepted)
        self.assertTrue(done["review"]["approved"], done["review"])
        third = build(self.plan, self.files, accepted)            # volver atrás tampoco hereda la aprobación
        self.assertFalse(third["review"]["approved"])


class FullEvidence(unittest.TestCase):
    """IA-02: con 45 períodos y dos series, cambiar la última cifra cambia la huella aunque la frase no cambie."""

    def test_last_observation_is_sealed_at_any_length(self):
        for periods in (40, 41, 45, 120):
            x = [1000000 + (37 * i) % 257 for i in range(periods)]
            y = [1000000 + (17 * i) % 177 for i in range(periods)]
            plan = relation_plan(chart="table")
            first = build(plan, data(x, y, start=1900))
            changed = build(plan, data(x, y[:-1] + [y[-1] + 1], start=1900), accept_all(first))
            self.assertEqual(states(changed)["p1.s1"], "invalidada", periods)
            record = next(i for i in payload(first)["items"] if i["key"] == "p1.s1")
            self.assertEqual(len(record["data"]), 2 * periods, periods)


class LegacyFiles(unittest.TestCase):
    """Un archivo en formato 1 conserva solo lo que sellaba y nunca adquiere una aprobación que no registró."""

    @classmethod
    def setUpClass(cls):
        cls.files, cls.plan = data(*S9), relation_plan()
        sheet = payload(build(cls.plan, cls.files))
        cls.old = {"review_version": "1", "data_digest": "", "decisions": {
            i["key"]: {"decision": "accept", "digest": i["digest_v1"], "comment": ""} for i in sheet["items"]}}

    def test_partial_and_never_integral(self):
        result = build(self.plan, self.files, self.old)
        self.assertEqual(states(result)["p1.question"], "aceptada")       # sin cálculo detrás: el formato 1 lo sellaba
        self.assertEqual(states(result)["p1.s1"], "pendiente")            # supuestos y límites no sellados: confirmar
        self.assertEqual(payload(result)["approval"], "no registrada")
        self.assertFalse(result["review"]["approved"])
        self.assertIn("REVIEW-LEGACY", [f["code"] for f in result["findings"]])
        self.assertEqual({s for s, _c in page_states(result).values()}, {"pendiente"})

    def test_a_forged_approval_block_in_the_old_format_is_ignored(self):
        forged = dict(self.old, approval={"decision": "approve", "version_digest": payload(build(self.plan, self.files))["version_digest"]})
        self.assertFalse(build(self.plan, self.files, forged)["review"]["approved"])

    def test_changed_data_is_still_stale(self):
        x, y = S9
        result = build(self.plan, data(x, y[:-1] + [y[-1] + 2]), self.old)
        self.assertEqual(states(result)["p1.question"], "invalidada")


class IssuerIsConfirmed(unittest.TestCase):                                                      # RA-07
    OTHER = dict(BRIEF, organization="Otra Entidad")

    @staticmethod
    def confirmed(result):
        out = accept_all(result)
        out["attribution"] = {"digest": payload(result)["attribution"]["digest"], "confirmed": True}
        return out

    def codes(self, result):
        return [f["code"] for f in result["findings"]]

    def test_a_third_party_issuer_blocks_approval_until_a_person_confirms_it(self):
        plan, files = relation_plan(), data(*S9)
        first = build(plan, files, brief=self.OTHER)
        self.assertIn("ORG-MISMATCH", self.codes(first))
        self.assertEqual(payload(first)["attribution"]["confirmed"], False)
        self.assertEqual(payload(first)["attribution"]["entities"], ["Uno"])
        everything = build(plan, files, accept_all(first), brief=self.OTHER)
        self.assertFalse(everything["review"]["approved"], everything["review"])
        self.assertEqual(payload(everything)["attribution"]["confirmed"], False)            # nada se confirma solo
        done = build(plan, files, self.confirmed(first), brief=self.OTHER)
        self.assertTrue(done["review"]["approved"], done["review"])
        self.assertEqual(done["approval_version"], first["approval_version"])

    def test_the_confirmation_is_sealed_to_the_issuer_and_the_entities(self):
        plan, files = relation_plan(), data(*S9)
        given = self.confirmed(build(plan, files, brief=self.OTHER))
        moved = build(plan, files, given, brief=dict(BRIEF, organization="Tercera Entidad"))
        self.assertFalse(moved["review"]["approved"])
        self.assertEqual(payload(moved)["attribution"]["confirmed"], False)

    def test_the_same_entity_written_differently_needs_nothing(self):
        for organization in ("Uno", "  UNO ", "uno"):
            result = build(relation_plan(), data(*S9), brief=dict(BRIEF, organization=organization))
            self.assertNotIn("ORG-MISMATCH", self.codes(result), organization)
            self.assertIsNone(payload(result)["attribution"])

    def test_a_focus_the_data_do_not_contain_does_not_silence_the_check(self):
        entities = ["Banco Álamo", "Banco Boldo"]
        self.assertIsNone(review.attribution("banco  alamo", None, entities))
        self.assertIsNone(review.attribution("Consultora", "Consultora", ["__organizacion__"]))
        self.assertIsNotNone(review.attribution("Consultora", "Consultora", entities))
        self.assertIsNotNone(review.attribution("Consultora", "Banco Álamo", entities))


class NothingIsApprovedUnseen(unittest.TestCase):
    """Gate A: que falte la medición visual nunca vale como validación técnica completa."""

    def setUp(self):
        self.decided = accept_all(build(relation_plan(), data(*S9)))

    def seen(self, result):
        return next(c["result"] for c in result["checks"] if c["id"] == "QE-CHART-VISIBLE")

    def test_the_same_decisions_approve_only_when_the_charts_were_seen(self):
        done = build(relation_plan(), data(*S9), self.decided)
        self.assertEqual(self.seen(done), "PASS")
        self.assertTrue(done["review"]["approved"], done["review"])
        for see in (None, lambda _doc: None, lambda _doc: []):
            blind = build(relation_plan(), data(*S9), self.decided, see=see)
            self.assertEqual(self.seen(blind), "NOT_TESTED")
            self.assertFalse(blind["review"]["approved"])
            self.assertIn("incompleta", blind["review"]["technical"])
            self.assertEqual(blind["status"], "ready_for_review", "se puede revisar, no aprobar")

    def test_a_chart_that_does_not_show_stops_the_report(self):
        def hidden(document):
            model = all_visible(document)
            for page in model:
                for chart in page["charts"]:
                    chart["seen"]["hidden"] = ["una marca tapada"]
            return model

        result = build(relation_plan(), data(*S9), self.decided, see=hidden)
        self.assertEqual(self.seen(result), "FAIL")
        self.assertEqual(result["status"], "needs_information")
        self.assertFalse(result["review"]["approved"])


class FreeProseIsNeverVerified(unittest.TestCase):
    """B1.4: citar cifras ciertas no convierte una frase libre en verificada."""

    def statement(self, text, kind="reading"):
        return build_plan(relation_plan(statement=text, kind=kind), files=data(*S9), brief=BRIEF,
                          measure=lambda _doc: copy.deepcopy(FIXED))

    def test_universal_claim_stays_unverified_and_flagged(self):
        result = self.statement("La demora siempre fue mayor que la carga en {I01.new}.")
        item = next(i for i in payload(result)["items"] if i["key"] == "p1.s1")
        self.assertEqual((item["channel"], item["verdict"]), ("interpretive", "sin verificar"))
        self.assertIn("certeza", item["signals"])
        self.assertIn('class="chip"', result["html"])
        self.assertNotIn("p1.s1", {a["where"] for a in result["assertions"] if a["status"] == "verified"})

    def test_causal_verbs_are_refused_outside_a_hypothesis(self):
        for text in ("La demora causó el descenso de carga.", "La demora provoca el descenso de carga.",
                     "La demora originó la caída de la carga.", "La demora explica la caída de la carga."):
            result = self.statement(text)
            self.assertIn("CAUSAL", [f["code"] for f in result["findings"] if f["severity"] == "ERROR"], text)
            self.assertIsNone(result["html"], text)

    def test_an_open_question_is_not_a_causal_claim_but_a_loaded_one_is(self):
        plan = relation_plan()
        for question, refused in (("¿Qué explica la carga?", False), ("¿La demora explica la caída de la carga?", True),
                                  ("¿Qué parte de la caída provocó la demora?", True)):
            plan["pages"][0]["question"] = question
            result = build_plan(copy.deepcopy(plan), files=data(*S9), brief=BRIEF, measure=lambda _d: copy.deepcopy(FIXED))
            self.assertEqual("CAUSAL" in [f["code"] for f in result["findings"]], refused, question)

    def test_indirect_questions_ask_and_later_claims_still_count(self):
        for text, refused in (("Identificar qué cartera originó la caída de la carga.", False),
                              ("Qué partidas explican la carga.", False),
                              ("Confirmar que la demora explica la caída de la carga.", True),
                              ("Falta saber qué explica la carga. La demora provocó la caída.", True),
                              ("La carga no explica la demora. La demora provocó la caída.", True)):
            result = self.statement(text, "recommendation")
            self.assertEqual("CAUSAL" in [f["code"] for f in result["findings"]], refused, text)

    def test_negated_explanation_and_hypothesis_are_allowed(self):
        for text, kind in (("La carga no explica la demora observada.", "reading"),
                           ("La demora podría haber causado parte del descenso.", "hypothesis")):
            self.assertNotIn("CAUSAL", [f["code"] for f in self.statement(text, kind)["findings"]], text)


class Fingerprints(unittest.TestCase):
    DOC = ('<head><title>t</title>\n<style>a{}</style></head><section class="page" data-kind="question" data-question="1">'
           '<h2>Titular</h2><svg class="chart" data-chart="series"><circle cx="10.0" cy="20.0"/></svg>'
           '<div class="foot"><span>Fuente</span><span>2 / 3</span></div></section>')

    def test_coordinates_change_the_page(self):
        a, b = review.page_reviews(self.DOC)[0], review.page_reviews(self.DOC.replace('cy="20.0"', 'cy="21.0"'))[0]
        self.assertNotEqual(a["digest"], b["digest"])
        self.assertNotEqual(a["parts"]["gráficos"], b["parts"]["gráficos"])
        self.assertEqual(a["parts"]["textos"], b["parts"]["textos"])

    def test_total_page_count_alone_does_not_change_a_page(self):
        a, b = review.page_reviews(self.DOC)[0], review.page_reviews(self.DOC.replace("2 / 3", "2 / 4"))[0]
        self.assertEqual(a["digest"], b["digest"])

    def test_style_and_order_change_the_version(self):
        intake = {"sources": [], "observations": [], "compositions": []}
        pages = review.page_reviews(self.DOC + self.DOC.replace('data-question="1"', 'data-question="2"'))
        base = review.version_digest(intake, self.DOC, pages, [], [])
        self.assertNotEqual(base, review.version_digest(intake, self.DOC.replace("a{}", "a{color:red}"), pages, [], []))
        self.assertNotEqual(base, review.version_digest(intake, self.DOC, pages[::-1], [], []))
        self.assertNotEqual(base, review.version_digest(intake, self.DOC, pages, [], ["X: aviso nuevo"]))


@unittest.skipUnless(photo_library.PILImage is not None, "NOT TESTED: sin Pillow no se recortan fotografías")
class Photographs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="approval-")
        image = photo_library.PILImage.new("RGB", (2400, 1600), (40, 60, 90))
        for x in range(0, 2400, 240):
            image.paste((x % 255, 120, 90), (x, 200, x + 120, 1400))
        image.save(os.path.join(cls.tmp.name, "a.jpg"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def catalogue(self, focal):
        path = os.path.join(self.tmp.name, f"c{int(focal * 100)}.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"photos": [{"id": "f1", "file": "a.jpg", "concepts": ["panorama"], "distribution": True,
                                   "license": "propia", "focal": [focal, 0.5]}]}, fh)
        return path

    def test_crop_change_invalidates_only_that_page(self):
        plan = relation_plan()
        plan["cover"] = {"photo": "f1"}
        files = data(*S9)
        first = build(plan, files, photos_path=self.catalogue(0.5))
        self.assertIn('data-photo="f1"', first["html"])
        moved = build(plan, files, accept_all(first), photos_path=self.catalogue(0.9))
        self.assertFalse(moved["review"]["approved"])
        self.assertEqual(page_states(moved)["page.cover"], ("invalidada", ["fotografías"]))
        self.assertEqual(page_states(moved)["page.c1"][0], "aceptada")
        self.assertEqual(set(states(moved).values()), {"aceptada"})
        same = build(plan, files, accept_all(first), photos_path=self.catalogue(0.5))
        self.assertTrue(same["review"]["approved"], same["review"])


if __name__ == "__main__":
    unittest.main()
