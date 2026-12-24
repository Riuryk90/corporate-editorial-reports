"""Formatos de página (CER-ADAPTIVE-LAYOUT-01): carta horizontal de principio a fin, A4 horizontal sin cambios y el resto
rechazado. Solo datos sintéticos; los archivos de decisiones son de PRUEBA y no representan la aprobación de nadie."""

import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

import geometry  # noqa: E402
import pdf_build  # noqa: E402
import photo_library  # noqa: E402
import question_report  # noqa: E402
import request_brief  # noqa: E402
import review  # noqa: E402
from test_approval import accept_all, page_states, payload  # noqa: E402
from test_planned import BRIEF, DATA, EXAMPLES, all_visible, build as build_plan, plan  # noqa: E402

FIXED = {"tight": [], "gaps": {}, "boxes": {}, "fitted": {}}
LETTER = dict(BRIEF, page_size="Letter")


def build(brief, approvals=None):
    result = build_plan(plan(), DATA, brief, approvals=approvals, measure=lambda _doc: dict(FIXED), see=all_visible)
    if result.get("html") is None:
        raise AssertionError(f"no se construyó: {[f['message'] for f in result['findings']]}")
    return result


def check(result, ident):
    return next(c for c in result["checks"] if c["id"] == ident)


class Geometries(unittest.TestCase):
    def test_only_tested_combinations_exist(self):
        self.assertEqual(sorted(geometry.SUPPORTED), [("A4", "landscape"), ("Letter", "landscape")])
        for size, orientation in (("A4", "portrait"), ("Letter", "portrait"), ("A3", "landscape"), ("A3", "portrait")):
            self.assertIsNone(geometry.get(size, orientation))
            with self.assertRaises(KeyError):                     # nunca se dibuja en A4 lo que se pidió en otro formato
                geometry.from_brief({"page_size": size, "orientation": orientation})
        self.assertTrue(geometry.from_brief({}).default)

    def test_physical_sizes(self):
        a4, letter = geometry.A4_LANDSCAPE, geometry.LETTER_LANDSCAPE
        self.assertEqual((a4.size_px, letter.size_px), ((1123, 794), (1056, 816)))
        self.assertEqual(tuple(round(v) for v in letter.size_pt), (792, 612))
        self.assertIs(geometry.from_document(f"<style>@page{{size:{letter.css_size};margin:0}}</style>"), letter)
        self.assertIsNone(geometry.from_document("<style>@page{size:100.0mm 100.0mm}</style>"))

    def test_photo_slots_follow_the_format_and_are_restored(self):
        self.assertEqual(geometry.A4_LANDSCAPE.slots, photo_library.SLOTS)
        with photo_library.page_slots(geometry.LETTER_LANDSCAPE.slots):
            self.assertEqual(photo_library.slot_size("cover"), (279.4, 215.9))
            self.assertAlmostEqual(photo_library.effective_ppi((1100, 3000), "side"), 25.4 * 1100 / 96)
        self.assertEqual(photo_library.slot_size("cover"), (297.0, 210.0))


class Requests(unittest.TestCase):
    def test_letter_landscape_is_admitted_and_the_rest_is_declared(self):
        for text in ("Informe en tamaño carta.", "Carta horizontal.", "US Letter."):
            out = request_brief.interpret(text)
            self.assertEqual((out["brief"]["page_size"], out["brief"]["orientation"], out["problems"]),
                             ("Letter", "landscape", []), text)
        for text in ("En A4 vertical.", "En carta vertical.", "En A3.", "Informe A4 horizontal o A3."):
            problems = request_brief.interpret(text)["problems"]
            self.assertEqual(len(problems), 1, text)
            self.assertIn("no está disponible", problems[0])

    def test_two_admitted_sizes_are_not_chosen_silently(self):
        self.assertIn("más de un tamaño", request_brief.interpret("A4 o carta.")["problems"][0])

    def test_unavailable_format_builds_nothing(self):
        for extra in ({"orientation": "portrait"}, {"page_size": "A3"}):
            result = build_plan(plan(), DATA, dict(BRIEF, **extra))
            self.assertEqual((result["status"], result["html"]), ("needs_information", None), extra)
            self.assertTrue(any("no está disponible" in q for q in result["questions_for_user"]))


class LetterReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a4, cls.letter = build(BRIEF), build(LETTER)

    def test_page_rule_checks_and_dimensions(self):
        self.assertIn("@page{size:279.4mm 215.9mm;margin:0}", self.letter["html"])
        self.assertIn("@page{size:297.0mm 210.0mm;margin:0}", self.a4["html"])
        self.assertNotRegex(self.letter["html"], r"(?<![\d.])(297\.0|210\.0)mm")
        self.assertEqual(check(self.letter, "ORIENTATION"),
                         {"id": "ORIENTATION", "result": "PASS", "detail": "todas las páginas en carta horizontal"})
        self.assertEqual(check(self.a4, "ORIENTATION")["detail"], "todas las páginas en A4 horizontal")

    def test_changing_the_format_invalidates_the_approval(self):
        decisions = accept_all(self.a4)
        same = build(BRIEF, decisions)
        self.assertTrue(same["review"]["approved"])
        other = build(LETTER, decisions)
        self.assertFalse(other["review"]["approved"])
        self.assertNotEqual(payload(other)["version_digest"], payload(self.a4)["version_digest"])
        self.assertNotIn("accepted", {state for state, _changed in page_states(other).values()})

    def test_identical_page_markup_still_carries_the_format(self):
        section = '<section class="page back" data-kind="back"><p>x</p></section>\n'
        def digest(size):
            return review.page_reviews(f"<style>@page{{size:{size};margin:0}}</style>{section}")[0]["digest"]
        self.assertEqual(digest(geometry.A4_LANDSCAPE.css_size), review._sha(section.strip()))     # A4: huella de siempre
        self.assertNotEqual(digest(geometry.LETTER_LANDSCAPE.css_size), digest(geometry.A4_LANDSCAPE.css_size))

    def test_deterministic_draft_uses_the_format(self):
        out = build_plan(None, DATA, LETTER)
        self.assertIn("@page{size:279.4mm 215.9mm;margin:0}", out["html"])


@unittest.skipUnless(pdf_build.find_edge(), "NOT TESTED: falta el navegador local")
class CommandLine(unittest.TestCase):
    def test_page_size_option_prints_letter_and_verifies(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            paths = []
            for name, raw in DATA:
                paths.append(os.path.join(tmp, name))
                with open(paths[-1], "wb") as fh:
                    fh.write(raw)
            brief, plan_path, out = (os.path.join(tmp, n) for n in ("brief.json", "plan.json", "out"))
            with open(brief, "w", encoding="utf-8") as fh:
                json.dump(BRIEF, fh)
            with open(plan_path, "w", encoding="utf-8") as fh:
                json.dump(plan(), fh)
            args = ["--brief", brief, "--data", *paths, "--plan", plan_path, "--out", out, "--page-size", "carta"]
            with contextlib.redirect_stdout(io.StringIO()) as printed:
                code = question_report.main([*args, "--pdf"])
            report = json.loads(printed.getvalue())
            results = {c["id"]: c["result"] for c in report["checks"]}
            self.assertEqual(code, 0, report["checks"])
            self.assertEqual((results["PDF-LANDSCAPE-LETTER"], results["ORIENTATION"]), ("PASS", "PASS"))
            self.assertNotIn("PDF-LANDSCAPE-A4", results)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(question_report.main([*args, "--verify"]), 0)
                self.assertEqual(question_report.main([*args[:-2], "--verify"]), 1)      # sin la opción sería otro documento


@unittest.skipUnless(EXAMPLES and pdf_build.find_edge(), "NOT TESTED: faltan los ejemplos o el navegador local")
class ShippedExamplesPerFormat(unittest.TestCase):
    """En cada formato habilitado, cada ejemplo distribuido (con un lenguaje gráfico distinto) sale listo, visto y con su tamaño."""

    def test_every_shipped_example_is_ready_in_a4(self):
        self.every_example("A4 horizontal", geometry.A4_LANDSCAPE)

    def test_every_shipped_example_is_ready_in_letter(self):
        self.every_example("carta horizontal", geometry.LETTER_LANDSCAPE)

    def every_example(self, asked, page_format):
        styles = ("premium", "classic", "editorial")
        for number, name in enumerate(sorted(os.listdir(EXAMPLES[0]))):
            folder = os.path.join(EXAMPLES[0], name)

            def read(file):
                with open(os.path.join(folder, file), "rb") as fh:
                    return fh.read()

            text = read("solicitud.txt").decode("utf-8-sig")
            text, changed = re.subn(r"A4 horizontal", asked, text)
            data = sorted(f for f in os.listdir(folder) if f not in ("plan.json", "solicitud.txt"))
            brief = request_brief.interpret(text)
            self.assertEqual((changed, brief["brief"]["page_size"], brief["problems"]), (1, page_format.page_size, []), name)
            with self.subTest(name), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                result = question_report.build(brief, [(f, read(f)) for f in data], plan=json.loads(read("plan.json")),
                                               default_chart_style=styles[number % 3])
                self.assertEqual([c for c in result.get("checks", []) if c["result"] == "FAIL"], [])
                self.assertEqual(result["status"], "ready_for_review", result.get("plan_errors"))
                self.assertEqual(result["visual_measurement"]["result"], "PASS", result["visual_measurement"])
                source, target = os.path.join(tmp, "report.html"), os.path.join(tmp, "report.pdf")
                with open(source, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(result["html"])
                pdf_build.print_to_pdf(pdf_build.find_edge(), source, target)
                with open(target, "rb") as fh:
                    found = question_report.check_pdf(fh.read(), result["total_pages"], page_format)
                sizes = {c["id"]: c["result"] for c in found}
                self.assertEqual((sizes[page_format.pdf_check], [c for c in found if c["result"] == "FAIL"]), ("PASS", []))


if __name__ == "__main__":
    unittest.main()
