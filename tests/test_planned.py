"""Informe redactado por el agente: hechos, reglas de evidencia, estados financieros TXT, composición y verificación."""

import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))

import chart_check  # noqa: E402
import charts  # noqa: E402
import narrative  # noqa: E402
import pdf_build  # noqa: E402
import premium  # noqa: E402
import quality  # noqa: E402
import question_report  # noqa: E402
import request_brief  # noqa: E402
import statements  # noqa: E402

COMPETITIVE = """Período: {year}
Fuente: Cuadro ficticio {year}
Entidad foco: Banco Uno
Composición: Ingresos = Margen + Comisiones
Indicador | Unidad | Banco Uno | Banco Dos | Banco Tres | Mejor
Margen | MUSD | {m} | mayor
Comisiones | MUSD | {c} | mayor
Ingresos | MUSD | {i} | mayor
Índice de eficiencia | % | {e} | menor
"""
DATA = [("a.txt", COMPETITIVE.format(year=2025, m="100 | 200 | 50", c="20 | 40 | 10", i="120 | 240 | 60",
                                      e="50,0 | 45,0 | 60,0").encode()),
        ("b.txt", COMPETITIVE.format(year=2026, m="130 | 210 | 40", c="25 | 38 | 12", i="155 | 248 | 52",
                                      e="44,0 | 46,0 | 61,0").encode())]
BRIEF = {"content_pages": 2, "organization": "Banco Uno", "synthetic": True}

STATEMENT = """Institución: Banco Ficticio Cordillera
Código de institución: 099
Fecha de corte: 31/12/{year}
Estado: Estado de situación financiera
Unidad: millones de pesos
Total de cuentas: 4
Relación: 1000 = 1100 + 1200
Cuadratura: 1000 = 1100 + 1200

Cuenta\tDescripción\tMonto
1000\tTotal activos\t{t}
1100\tEfectivo\t{a}
1200\tColocaciones\t{b}
1300\tProvisiones\t({p})
"""


def statement_files(**override):
    values = {2025: dict(t="3.000", a="1.000", b="2.000", p="10"), 2026: dict(t="3.600", a="900", b="2.700", p="12")}
    for year, change in override.items():
        values[int(year[1:])].update(change)
    return [(f"e{year}.txt", STATEMENT.format(year=year, **v).encode()) for year, v in values.items()]


def premise(ident, indicator):
    """Afirmación calculada que sirve de premisa (identificador reservado para no chocar con los de cada prueba)."""
    return {"id": ident, "op": "change", "indicator": indicator}


def plan():
    return {"version": "0.2", "claims": [premise("A901", "I01"), premise("A902", "I03"), premise("A903", "I04")],
            "summary": {"headline": "Banco Uno gana margen", "basis": ["A901"], "statements": [
                {"kind": "conclusion", "text": "Los ingresos pasan de {I03.old} a {I03.new}.", "evidence": ["I03.delta"],
                 "basis": ["A902"]}]},
        "pages": [
            {"question": "¿Cómo cambió el margen?", "headline": "El margen llega a {I01.new}", "composition": "split",
             "basis": ["A901"],
             "figures": [{"fact": "I01.new", "context": ["I01.delta"]}],
             "exhibits": [{"chart": "bridge", "indicators": ["I03"]}],
             "statements": [{"kind": "reading", "text": "El margen sube {I01.delta_abs}.", "evidence": ["I01.delta"],
                             "basis": ["A901"]}]},
            {"question": "¿Y la eficiencia?", "headline": "El índice de eficiencia queda en {I04.new}",
             "composition": "stack", "exhibits": [{"chart": "dumbbell", "indicators": ["I04"]}], "basis": ["A903"],
             "statements": [{"kind": "strength", "text": "El índice mejora: {I04.old} antes.", "evidence": ["I04.delta"],
                             "basis": ["A903"]}]}]}


def all_visible(document):
    """Vista fingida para las pruebas sin navegador: dice que todo gráfico del documento se ve."""
    return [{"charts": [{"seen": {"n": 1, "hidden": []}} for _ in chart_check.charts_of(page)]}
            for page in quality.pages_of(document)]


def build(doc=None, files=DATA, brief=BRIEF, **kw):
    kw.setdefault("measure", None)
    return question_report.build(request_brief.from_object(dict(brief)), list(files), plan=doc, **kw)


def codes(result):
    return [f["code"] for f in result["findings"] if f["severity"] == "ERROR"]


def checks(result):
    return {c["id"]: c["result"] for c in result.get("checks", [])}


class Facts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = build(files=DATA, facts_only=True)
        cls.facts = cls.result["facts_sheet"]["hechos"]

    def test_status_and_draft(self):
        self.assertEqual(self.result["status"], "facts_ready")
        self.assertTrue(self.result["plan_draft"]["pages"])
        self.assertEqual(self.result["plan_draft"]["pages"][0]["headline"], "")

    def test_values_and_gap(self):
        text = lambda key: self.facts[key]["texto"].replace("\u202f", " ")
        self.assertEqual(text("I01.new"), "130 MUSD")
        self.assertEqual(text("I01.delta"), "+30 MUSD")
        self.assertEqual(text("I01.delta_abs"), "30 MUSD")
        self.assertIn("80", self.facts["I01.gap_abs"]["texto"])
        self.assertEqual(self.facts["count.indicators"]["texto"], "4")

    def test_shares_only_for_verified_totals(self):
        self.assertIn("I01.share_new", self.facts)
        self.assertNotIn("I04.share_new", self.facts)


class Rules(unittest.TestCase):
    def rejected(self, code, mutate):
        doc = plan()
        mutate(doc["pages"][0])
        result = build(doc)
        self.assertIn(code, codes(result), result["findings"])
        self.assertIsNone(result["html"])

    def say(self, kind, text, evidence=("I01.delta",)):
        return lambda page: page.update(statements=[{"kind": kind, "text": text, "evidence": list(evidence), "basis": ["A901"]}])

    def test_valid_plan_builds(self):
        result = build(plan())
        self.assertEqual(codes(result), [])
        self.assertIsNotNone(result["html"])
        self.assertEqual([k for k, v in checks(result).items() if v == "FAIL"], [])

    def test_hand_written_number(self):
        self.rejected("NUM-LITERAL", self.say("reading", "El margen sube 30 millones."))

    def test_unknown_fact(self):
        self.rejected("FACT-UNKNOWN", self.say("reading", "El margen queda en {I99.new}."))

    def test_cause_only_as_hypothesis(self):
        self.rejected("CAUSAL", self.say("reading", "El margen sube gracias a las comisiones."))
        self.assertIsNotNone(build(self.one("hypothesis", "Podría deberse a que sube el precio.")).get("html"))

    def one(self, kind, text):
        doc = plan()
        self.say(kind, text)(doc["pages"][0])
        return doc

    def test_hypothesis_needs_possibility_wording(self):
        self.rejected("HYPOTHESIS-WORDING", self.say("hypothesis", "El cambio viene del precio."))

    def test_no_trend_with_two_periods(self):
        self.rejected("TREND", self.say("reading", "El margen muestra una tendencia al alza."))

    def test_direction_must_match_sign(self):
        self.rejected("DIRECTION", self.say("reading", "El margen baja {I01.delta_abs}."))

    def test_verdict_must_match_declared_rule(self):
        self.rejected("VERDICT", self.say("weakness", "La eficiencia empeora {I04.delta}.", ("I04.delta",)))

    def test_leadership_must_match_rank(self):
        self.rejected("LEADER", self.say("strength", "Banco Uno lidera el margen: {I01.rank} puesto.", ("I01.rank",)))

    def test_metric_and_comparator_absent(self):
        self.rejected("METRIC-ABSENT", self.say("reading", "El ROE acompaña al margen."))
        self.rejected("COMPARATOR", self.say("reading", "El margen supera al promedio."))

    def test_interpretation_needs_evidence(self):
        bare = lambda page: page.update(statements=[{"kind": "reading", "text": "El banco está bien colocado."}])
        self.rejected("EVIDENCE-MISSING", bare)
        self.rejected("BASIS-MISSING", bare)

    def test_unknown_keys_and_html_not_executed(self):
        self.rejected("PLAN-KEY", lambda page: page.update(css="body{}"))
        doc = plan()
        doc["pages"][0]["headline"] = "<script>alert()</script> {I01.new}"
        html = build(doc)["html"]
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)

    def test_missing_photo_is_reported(self):
        doc = plan()
        doc["pages"][0]["photo"] = {"id": "NADA", "placement": "band", "why": "x"}
        result = build(doc)
        self.assertEqual(checks(result).get("PLAN-RENDER"), "FAIL")

    def test_statements_are_pending_review(self):
        result = build(plan())
        self.assertEqual(checks(result)["HUMAN-REVIEW"], "PENDING")
        self.assertTrue(result["pending_review"])
        claims = json.loads(result["report_input"])["claims"]
        self.assertTrue(all(c.get("review_status", "pending") == "pending" for c in claims))
        self.assertEqual(checks(result)["CLAIMS-TRACEABLE"], "PASS")


class NoIndex(unittest.TestCase):
    def test_without_index_the_summary_keeps_its_own_page(self):
        result = build(plan(), brief=dict(BRIEF, executive_index=False, cover=False))
        kinds = [s.split('data-kind="')[1].split('"')[0] for s in result["html"].split("<section ")[1:]]
        self.assertEqual(kinds, ["summary", "question", "question", "back"])
        self.assertEqual(result["total_pages"], 4)
        self.assertIn("Banco Uno gana margen", result["html"])
        self.assertEqual([c["result"] for c in result["checks"] if c["id"] in ("VALUES-CONSERVED", "PAGES-TOTAL")],
                         ["PASS", "PASS"])


class OptionalPhoto(unittest.TestCase):
    def test_an_optional_photo_leaves_when_the_fixed_layout_does_not_fit(self):
        import test_question_report
        with tempfile.TemporaryDirectory() as folder:
            test_question_report.png(os.path.join(folder, "a.png"), 2400, 3200)
            catalog = os.path.join(folder, "catalogo.json")
            with open(catalog, "w", encoding="utf-8") as fh:
                json.dump({"photos": [{"id": "IMG-01", "file": "a.png", "concepts": ["camino"]}]}, fh)
            doc = plan()
            doc["pages"][0]["photo"] = {"id": "IMG-01", "placement": "side-right", "why": "prueba", "optional": True}

            def crowded_with_photo(html):
                pages = html.split("<section ")[1:]
                return {"tight": [n for n, s in enumerate(pages, 1) if 'data-question="1"' in s and "<figure" in s],
                        "boxes": {}, "gaps": {}, "fill": {}, "fitted": {}, "wrapped": {}}

            result = build(doc, photos_path=catalog, measure=crowded_with_photo)
        self.assertIsNone(result["pages"][0]["photo"])
        self.assertEqual(result["composition_choices"][-1]["dropped_photo"], "IMG-01")
        self.assertEqual(result["status"], "ready_for_review", result.get("plan_errors"))


class Statements(unittest.TestCase):
    def test_reads_institution_codes_unit_and_relations(self):
        got = statements.convert(statement_files())
        self.assertTrue(got["ok"], got["findings"])
        self.assertEqual(got["summary"]["institutions"], [{"name": "Banco Ficticio Cordillera", "code": "099"}])
        self.assertEqual(got["summary"]["relations_verified"],
                         [{"total": "1000", "parts": ["1100", "1200"], "signs": [1, 1]}])
        self.assertEqual({c["result"] for c in got["summary"]["controls"]}, {"PASS"})
        self.assertEqual(got["codes"]["Efectivo"], "1100")
        self.assertIn("-10", got["files"][0][1].decode())

    def test_pipeline_marks_temporal_and_keeps_labels(self):
        result = build(files=statement_files(), facts_only=True, brief={"content_pages": 2, "synthetic": True})
        self.assertEqual(result["status"], "facts_ready", result["questions_for_user"])
        sheet = result["facts_sheet"]
        self.assertEqual(sheet["benchmark"], "temporal")
        self.assertEqual(sheet["periodos"], ["Diciembre 2025", "Diciembre 2026"])
        self.assertIn("MM$", sheet["hechos"]["I01.new"]["texto"])
        self.assertIn("no se calculan", sheet["estados_financieros"]["not_computed"].lower())

    def test_wrong_total_and_broken_balance(self):
        got = statements.convert(statement_files(y2026={"t": "3.700"}))
        found = [f["code"] for f in got["findings"]]
        self.assertIn("STMT-RELATION-MISMATCH", found)
        self.assertIn("STMT-BALANCE", found)
        self.assertFalse(got["ok"])
        self.assertEqual(got["summary"]["relations_verified"], [])

    def test_truncated_file_and_units(self):
        files = statement_files()
        cut = files[1][1].replace(b"1300\tProvisiones\t(12)\n", b"")
        self.assertIn("STMT-COUNT", [f["code"] for f in statements.convert([files[0], (files[1][0], cut)])["findings"]])
        other = files[1][1].replace("millones de pesos".encode(), b"miles de pesos")
        self.assertIn("STMT-UNITS", [f["code"] for f in statements.convert([files[0], (files[1][0], other)])["findings"]])

    def test_candidate_hierarchy_is_not_used(self):
        files = [(n, raw.replace(b"Relaci\xc3\xb3n: 1000 = 1100 + 1200\n", b"")) for n, raw in statement_files()]
        got = statements.convert(files)
        self.assertEqual(got["summary"]["relations_verified"], [])

    def test_ordinary_tables_are_not_statements(self):
        self.assertIsNone(statements.convert(DATA))


class Verification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = cls.tmp.name
        cls.paths = {}
        for name, raw in statement_files() + [("plan.json", json.dumps(temporal_plan()).encode()),
                                              ("brief.json", json.dumps({"content_pages": 1, "synthetic": True}).encode())]:
            cls.paths[name] = os.path.join(root, name)
            with open(cls.paths[name], "wb") as fh:
                fh.write(raw)
        cls.out = os.path.join(root, "out")
        cls.args = ["--brief", cls.paths["brief.json"], "--data", cls.paths["e2025.txt"], cls.paths["e2026.txt"],
                    "--plan", cls.paths["plan.json"], "--out", cls.out]
        cls.first = cls.run_cli([])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def run_cli(cls, extra):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            code = question_report.main(cls.args + extra)
        return code, stream.getvalue()

    def edited(self, old, new):
        path = os.path.join(self.out, "report.html")
        with open(path, "rb") as fh:
            original = fh.read()
        self.assertIn(old.encode(), original)
        try:
            with open(path, "wb") as fh:
                fh.write(original.replace(old.encode(), new.encode(), 1))
            return self.run_cli(["--verify"])
        finally:
            with open(path, "wb") as fh:
                fh.write(original)

    def test_untouched_output_verifies(self):
        self.assertTrue(os.path.isfile(os.path.join(self.out, "build.json")), self.first[1])
        code, text = self.run_cli(["--verify"])
        self.assertEqual(code, 0, text)
        self.assertIn("PASS: DISK-CONSERVATION", text)

    def test_altered_figure_row_and_text_are_detected(self):
        for old, new in (("3.600", "3.690"), ("Efectivo</th>", "Caja</th>"), ("El total llega", "El total cae")):
            with self.subTest(old=old):
                code, text = self.edited(old, new)
                self.assertEqual(code, 1, text)
                self.assertIn("FAIL", text)


INCOME = """Institución: Banco Ficticio Araucaria
Período: {year}
Estado: Estado de resultados
Unidad: millones de pesos
Menor es mejor: 5000, 6000
{relation}

Cuenta|Descripción|Monto
4000|Ingresos operacionales|{i}
4100|Margen de intereses|{m}
4200|Comisiones netas|{c}
5000|Gastos operacionales|{g}
5100|Gastos de administración|{a}
6000|Provisiones del período|{p}
7000|Resultado antes de impuesto|{r}
"""
FORMS = "Relación: 4000 = 4100 + 4200\nRelación: 7000 = 4000 - 5000 - 6000"


def income_files(relation=FORMS):
    values = {2025: dict(i="400", m="300", c="100", g="200", a="90", p="60", r="140"),
              2026: dict(i="450", m="320", c="130", g="210", a="95", p="90", r="150")}
    return [(f"r{y}.txt", INCOME.format(year=y, relation=relation, **v).encode()) for y, v in values.items()]


def income_plan(headline="El resultado llega a {I07.new}", chart="bridge"):
    return {"version": "0.2", "claims": [premise("A901", "I07")],
            "pages": [{"question": "¿Qué forma el resultado?", "headline": headline, "composition": "split", "basis": ["A901"],
                                        "figures": [{"fact": "I07.new"}],
                                        "exhibits": [{"chart": chart, "indicators": ["I07"]}]}]}


def build_income(doc=None, files=None, **kw):
    return build(doc, files or income_files(), {"content_pages": 1, "synthetic": True}, **kw)


EXAMPLES = [p for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), *way) for way in
                        (("..", "skill", "examples"), ("..", "..", "examples"))) if os.path.isdir(p)]


@unittest.skipUnless(EXAMPLES and pdf_build.find_edge(), "NOT TESTED: faltan los ejemplos o el navegador local")
class ShippedExamples(unittest.TestCase):
    """Cada ejemplo distribuido sale listo para revisión, medido y visto en el navegador: es lo primero que prueba alguien."""

    def test_every_shipped_example_is_ready_for_review(self):
        for name in sorted(os.listdir(EXAMPLES[0])):
            folder = os.path.join(EXAMPLES[0], name)

            def read(file):
                with open(os.path.join(folder, file), "rb") as fh:
                    return fh.read()

            data = sorted(f for f in os.listdir(folder) if f not in ("plan.json", "solicitud.txt"))
            with self.subTest(name):
                result = question_report.build(request_brief.interpret(read("solicitud.txt").decode("utf-8-sig")),
                                               [(f, read(f)) for f in data], plan=json.loads(read("plan.json")))
                self.assertEqual([c for c in result.get("checks", []) if c["result"] == "FAIL"], [])
                self.assertEqual(result["status"], "ready_for_review", result.get("plan_errors"))
                self.assertEqual(result["visual_measurement"]["result"], "PASS", result["visual_measurement"])


class SignedRelations(unittest.TestCase):
    def test_bridge_shows_each_effect_and_ledger_checks_the_identity(self):
        result = build_income(income_plan())
        self.assertEqual(codes(result), [], result["findings"])
        self.assertEqual([k for k, v in checks(result).items() if v == "FAIL"], [])
        for text in ("Gastos operacionales (resta)", "−10", "−30", "+50"):
            self.assertIn(text.split()[0], result["html"])
        derivations = json.loads(result["report_input"])["derivations"]
        self.assertTrue(any(d["op"] == "sum" and len(d["inputs"]) == 3 for d in derivations))

    def test_share_is_rejected_and_two_positive_terms_are_not_used(self):
        self.assertIn("PLAN-CHART", codes(build_income(income_plan(chart="share"))))
        got = statements.convert(income_files("Relación: 7000 = 4100 + 4200 - 5000 - 6000"))
        self.assertIn("STMT-RELATION-UNSUPPORTED", [f["code"] for f in got["findings"]])
        self.assertEqual(got["summary"]["relations_verified"], [])

    def test_wrong_signed_relation_is_not_used(self):
        got = statements.convert(income_files("Relación: 7000 = 4000 - 5000"))
        self.assertIn("STMT-RELATION-MISMATCH", [f["code"] for f in got["findings"]])

    def test_draft_starts_with_the_result_and_declared_polarity_judges(self):
        result = build_income(files=income_files(), facts_only=True)
        self.assertEqual(result["plan_draft"]["pages"][0]["exhibits"][0]["chart"], "bridge")
        signals = {s["indicador"]: s for s in result["facts_sheet"]["senales"]}
        self.assertEqual(signals["Provisiones del período"]["veredicto"], "retroceso")
        self.assertNotIn("Cobertura", json.dumps(result["plan_draft"], ensure_ascii=False))


class FalseClaims(unittest.TestCase):
    def headline(self, text):
        return build_income(income_plan(text))

    def test_false_comparison_superlative_and_share_are_rejected(self):
        for code, text in (("COMPARISON", "Los gastos crecen más que los ingresos"),
                           ("SUPERLATIVE", "Las comisiones son el mayor cambio relativo del período"),
                           ("SHARE", "Las comisiones explican casi toda el alza de ingresos")):
            result = self.headline(text)
            self.assertIn(code, codes(result), text)
            self.assertIsNone(result["html"])

    def test_true_statements_pass(self):
        for text in ("Margen y comisiones explican casi toda el alza de ingresos",
                     "Las comisiones crecen más que el margen de intereses en variación relativa",
                     "Las provisiones son el mayor cambio relativo del período",
                     "Las comisiones son el mayor alza entre las líneas de ingresos en monto"):
            result = self.headline(text)
            self.assertEqual(codes(result), [], (text, result["findings"]))

    def test_unverifiable_comparison_is_warned_not_hidden(self):
        result = self.headline("La posición es más sólida que antes")
        self.assertIn("COMPARISON-UNVERIFIED", [f["code"] for f in result["findings"]])
        self.assertEqual(checks(result)["NARRATIVE-RULES"], "WARN")


def temporal_plan():
    return {"version": "0.2", "claims": [premise("A901", "I01")], "pages": [{
        "question": "¿Cómo cambió el balance?", "headline": "El total llega a {I01.new}", "composition": "stack", "basis": ["A901"],
        "figures": [{"fact": "I01.new"}], "exhibits": [{"chart": "table", "indicators": ["I01", "I02", "I03", "I04"]}]}]}


class Charts(unittest.TestCase):
    def test_long_amounts_stay_inside_the_chart(self):
        rows = [{"label": "Colocaciones netas", "value": 586100.0, "text": "+586.100 MM$"},
                {"label": "Efectivo", "value": -111200.0, "text": "−111.200 MM$"}]
        svg = charts.diverging(rows, 170.0, 60.0, premium.palette(None))
        import re
        zero = max(float(x) for x in re.findall(r'<line x1="([\d.]+)" y1="0', svg))
        bars = [(float(x), float(w)) for x, w in re.findall(r'<rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)"', svg)]
        self.assertTrue(all(x >= 0 and x + w <= 170 - len("+586.100 MM$") * 2.0 for x, w in bars), bars)
        self.assertGreater(zero, 0)


if __name__ == "__main__":
    unittest.main()
