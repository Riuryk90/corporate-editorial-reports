"""La medición no depende de una sola vía y un gráfico que no se ve no aprueba (RA-03 y RA-04).

Datos ficticios. Las pruebas que necesitan el navegador local se omiten de forma visible si falta."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

import chart_check  # noqa: E402
import layout_probe  # noqa: E402
import pdf_build  # noqa: E402
import quality  # noqa: E402
import quality_diff  # noqa: E402

EDGE = pdf_build.find_edge()
NEEDS_EDGE = unittest.skipUnless(EDGE, "NOT TESTED: requiere el navegador local")
PATRON = ('<!DOCTYPE html><html><head><style>section.page{width:100mm;height:60mm}</style></head><body>'
          '<section class="page"><p>PATRON ñandú</p></section></body></html>')

# Un gráfico mínimo y fiel: dos barras en proporción a su cifra y sus rótulos.
CHART = ('<svg class="chart" data-chart="ranked" width="100mm" height="40mm" viewBox="0 0 100 40">'
         '<rect x="10" y="5" width="60" height="6" fill="#1b4f72" data-t="60"/>'
         '<rect x="10" y="18" width="30" height="6" fill="#1b4f72" data-t="30"/>'
         '<text x="72" y="10" font-size="4">60</text><text x="42" y="23" font-size="4">30</text>'
         '<text x="10" y="35" font-size="4">Marca ficticia</text></svg>')
REPORT = ('<!DOCTYPE html><html><head><style>body{margin:0}section.page{position:relative;width:120mm;height:60mm;'
          'overflow:hidden;background:#fff}.box{margin:5mm}@media print{.page{margin:0}}</style></head><body>'
          f'<section class="page"><div class="box">{CHART}</div></section></body></html>')


def style(rule):
    return REPORT.replace("</style>", rule + "</style>", 1)


def drawn(extra):
    return REPORT.replace("</svg>", extra + "</svg>", 1)


# nombre → (documento, ¿lo detecta la lectura del código sin navegador?)
HIDDEN = {
    "rectángulo blanco al final": (drawn('<rect width="100%" height="100%" fill="#fff"/>'), True),
    "style interno": (drawn("<style>rect{opacity:0}</style>"), True),
    "viewBox reducido": (REPORT.replace('viewBox="0 0 100 40"', 'viewBox="0 0 6 3"'), True),
    "regla global visibility": (style(".chart rect{visibility:hidden}"), True),
    "fill none": (REPORT.replace('fill="#1b4f72"', 'fill="none"'), True),
    "fill blanco": (REPORT.replace('fill="#1b4f72"', 'fill="#FFFFFF"'), True),
    "opacidad por atributo": (REPORT.replace('fill="#1b4f72"', 'fill="#1b4f72" opacity="0"'), True),
    "clip-path": (style(".chart [data-t]{clip-path:inset(50%)}"), True),
    "filtro": (style(".chart{filter:opacity(0)}"), True),
    "máscara": (style(".chart [data-t]{mask-image:linear-gradient(transparent,transparent)}"), True),
    "solo al imprimir": (style("@media print{.chart{visibility:hidden}}"), True),
    "ancestro display:none": (style(".box{display:none}"), False),
    "capa HTML encima": (REPORT.replace("</section>", '<div style="position:absolute;left:0;top:0;width:120mm;'
                                        'height:60mm;background:#fff;pointer-events:none"></div></section>'), False),
    "contenedor desplazado": (style(".box{transform:translate(500mm,0)}"), False),
    "capa por pseudoelemento que no recibe el puntero": (style("section.page::after{content:'';position:absolute;inset:0;"
                                                          "background:#fff;pointer-events:none}"), False),
    "gráfico diminuto": (style(".chart{width:6mm;height:2.4mm}"), False),
    "texto superpuesto": (drawn('<text x="8" y="13" font-size="14" fill="#000" textLength="66" '
                                'lengthAdjust="spacingAndGlyphs">████</text>'), False),
}


def statics(doc):
    return {c["id"]: c["result"] for c in quality.static_checks(quality.pages_of(doc)) if c["dimension"] == "graficos"}


def silent(real):
    """Navegador cuya salida estándar llega vacía; el resto de sus funciones sigue igual (lo medido en RA-03)."""
    def run(command, **kw):
        if "--dump-dom" in command:
            return subprocess.CompletedProcess(command, 0, b"", b"")
        return real(command, **kw)
    return run


def dead(command, **_kw):
    return subprocess.CompletedProcess(command, 0, b"", b"")


class Environment(unittest.TestCase):
    def test_the_compatibility_layer_is_removed_only_for_the_browser(self):
        with mock.patch.dict(os.environ, {"__COMPAT_LAYER": "RunAsInvoker"}):
            self.assertNotIn("__COMPAT_LAYER", pdf_build.browser_env())
            self.assertEqual(os.environ["__COMPAT_LAYER"], "RunAsInvoker")

    def test_a_file_that_never_appears_is_not_given_as_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(pdf_build.wait_for_file(os.path.join(tmp, "no.pdf"), b"%%EOF", 0.3))
            partial = os.path.join(tmp, "a-medias.pdf")
            with open(partial, "wb") as fh:
                fh.write(b"%PDF-1.4 sin terminar")
            self.assertFalse(pdf_build.wait_for_file(partial, b"%%EOF", 0.6))


class Transport(unittest.TestCase):
    def test_a_model_is_rebuilt_only_from_a_complete_and_intact_answer(self):
        raw = json.dumps([{"a": "ñ"}], ensure_ascii=False).encode("utf-8")
        total = __import__("zlib").adler32(raw)
        half = len(raw) // 2
        links = [b"/URI (https://cer.invalid/m/%d/2/%d/%s)" % (i, total, part.hex().encode())
                 for i, part in enumerate((raw[:half], raw[half:]))]
        self.assertEqual(layout_probe.from_pdf(b"".join(links)), [{"a": "ñ"}])
        self.assertIsNone(layout_probe.from_pdf(links[0]))
        self.assertIsNone(layout_probe.from_pdf(links[0] + links[1].replace(b"%d/" % total, b"%d/" % (total + 1))))
        self.assertIsNone(layout_probe.from_pdf(b"%PDF sin enlaces"))

    def test_without_any_answer_the_result_is_not_tested_with_its_reason(self):
        with mock.patch.object(pdf_build, "find_edge", lambda: sys.executable), \
                mock.patch.object(layout_probe.subprocess, "run", dead):
            found = layout_probe.measure_detail(REPORT, timeout=0.5)
            self.assertIsNone(found["model"])
            self.assertIn("--dump-dom", found["reason"])
            self.assertIn("impresión PDF", found["reason"])
            with tempfile.TemporaryDirectory() as tmp:
                with open(os.path.join(tmp, "report.html"), "w", encoding="utf-8") as fh:
                    fh.write(REPORT)
                with mock.patch.object(layout_probe, "TIMEOUT_S", 0.5), \
                        mock.patch.object(layout_probe.measure_detail, "__defaults__", (0.5,)):
                    report = quality.inspect(tmp)
        states = {c["id"]: c["result"] for c in report["checks"]}
        for ident in ("QE-CHART-VISIBLE", "QE-OVERLAP-CHART", "QE-BOUNDS", "QE-CONTRAST"):
            self.assertEqual(states[ident], "NOT_TESTED", ident)
        self.assertEqual(report["visual_measurement"]["result"], "NOT_TESTED")
        self.assertFalse(report["visual_measurement"]["complete"])
        self.assertIn("medición visual: NOT_TESTED", quality.summary(report))

    @NEEDS_EDGE
    def test_an_empty_stdout_is_still_measured_and_says_how(self):
        direct = layout_probe.measure_detail(PATRON)
        self.assertEqual(direct["via"], "dump-dom", direct["reason"])
        with mock.patch.object(layout_probe.subprocess, "run", silent(subprocess.run)):
            fallback = layout_probe.measure_detail(PATRON)
        self.assertEqual(fallback["via"], "pdf", fallback["reason"])
        self.assertIn("0 bytes", fallback["reason"])
        self.assertEqual(fallback["model"], direct["model"])
        self.assertEqual(fallback["model"][0]["els"][0]["text"], "PATRON ñandú")

    @NEEDS_EDGE
    def test_the_compatibility_layer_does_not_empty_the_measurement(self):
        with mock.patch.dict(os.environ, {"__COMPAT_LAYER": "RunAsInvoker"}):
            found = layout_probe.measure_detail(PATRON)
        self.assertEqual(found["via"], "dump-dom", found["reason"])


class Structure(unittest.TestCase):
    def test_the_faithful_chart_passes_the_code_checks(self):
        self.assertEqual({s for s in statics(REPORT).values()} - {"N/A"}, {"PASS"}, statics(REPORT))

    def test_known_hiding_mechanisms_fail_without_a_browser(self):
        for name, (doc, in_code) in HIDDEN.items():
            with self.subTest(name):
                self.assertNotEqual(doc, REPORT)
                self.assertEqual("FAIL" in statics(doc).values(), in_code, statics(doc))

    def test_translucent_shine_over_a_bar_is_not_hiding_it(self):
        sheen = ('<defs><linearGradient id="s"><stop offset="0" stop-color="#fff" stop-opacity=".24"/></linearGradient></defs>'
                 '<rect x="10" y="5" width="60" height="6" fill="url(#s)"/>')
        self.assertEqual(chart_check.structure(chart_check.charts_of(quality.pages_of(drawn(sheen))[0])[0]), [])

    def test_no_browser_no_visual_pass(self):
        check = quality.visual_check(None, quality.pages_of(REPORT))
        self.assertEqual(check["result"], "NOT_TESTED")
        unmarked = [{"charts": [{"box": [0, 0, 1, 1], "type": "ranked", "seen": {"n": 0, "hidden": [], "cover": 0}}]}]
        self.assertEqual(quality.visual_check(unmarked, quality.pages_of(REPORT))["result"], "NOT_TESTED")


@NEEDS_EDGE
class Visible(unittest.TestCase):
    def seen(self, doc):
        model = layout_probe.measure(doc)
        self.assertIsNotNone(model)
        return quality.visual_check(model, quality.pages_of(doc))

    def test_the_faithful_chart_is_seen(self):
        found = self.seen(REPORT)
        self.assertEqual(found["result"], "PASS", found["detail"])

    def test_each_way_of_hiding_it_fails_in_the_render(self):
        for name, (doc, _in_code) in HIDDEN.items():
            with self.subTest(name):
                found = self.seen(doc)
                self.assertEqual(found["result"], "FAIL", found["detail"])

    def test_a_dashed_line_is_seen_and_its_gaps_are_not_an_occlusion(self):
        dashed = drawn('<polyline points="5,30 95,30" fill="none" stroke="#1b4f72" stroke-width=".8" stroke-dasharray="1.6 1.1"/>')
        self.assertEqual(self.seen(dashed)["result"], "PASS")
        self.assertEqual(self.seen(dashed.replace('"1.6 1.1"', '"0.1 40"'))["result"], "FAIL")

    def test_the_comparison_of_two_versions_names_the_lost_visibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            folders = []
            for name, doc in (("antes", REPORT), ("despues", style(".box{display:none}"))):
                folders.append(os.path.join(tmp, name))
                os.makedirs(folders[-1])
                with open(os.path.join(folders[-1], "report.html"), "w", encoding="utf-8") as fh:
                    fh.write(doc)
            found = quality_diff.compare(*(quality_diff.read(folder) for folder in folders))
        self.assertIn("D-VISIBILITY", re.findall(r"D-[A-Z]+", json.dumps(found)))


if __name__ == "__main__":
    unittest.main()
