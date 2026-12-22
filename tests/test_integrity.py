"""Integridad de extremo a extremo (CER-MACRO-02): conservación semántica, huellas y re-derivación."""

import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import integrity  # noqa: E402
import number_policy  # noqa: E402
import pdf_build  # noqa: E402
import report_build  # noqa: E402

EXAMPLE = os.path.join(ROOT, "examples", "synthetic-editorial-extended-input-v02.json")


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def run(module, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = module.main(argv)
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.input = read(EXAMPLE)
        cls.built = {style: report_build.build(cls.input, None, None, None, None, style) for style in ("classic", "candidate-c")}

    def codes(self, html=None, sem=None, style="candidate-c", with_input=False):
        art = self.built[style]
        return {f["code"] for f in integrity.conservation(sem or art["layout_semantic"], art["plan"], html or art["html"],
                                                          None, self.input if with_input else None)}

    def mutate(self, old, new, style="candidate-c", count=1):
        html = self.built[style]["html"]
        self.assertIn(old, html, "la mutación no se aplica: el texto de partida no está")
        return html.replace(old, new, count)


class Conservacion(Base):
    def test_total_repetido(self):
        html = self.built["candidate-c"]["html"]
        i = html.index("data-total-status")
        start = html.rindex("<tr", 0, i)
        end = html.index("</tr>", i) + 5
        self.assertIn("INT-TOTAL", self.codes(html[:end] + html[start:]))


    def test_las_construcciones_sin_alterar_no_tienen_diferencias(self):
        for style, art in self.built.items():
            self.assertEqual(art["differences"], [], style)
            self.assertIn({"id": "BLD-CONSERVATION", "result": "PASS"},
                          [{k: r[k] for k in ("id", "result")} for r in art["results"]])

    def test_modo_auditoria_y_ejemplos_sin_diferencias(self):
        pres = b'{"mode": "audit"}'
        for name in sorted(os.listdir(os.path.join(ROOT, "examples"))):
            if "input" not in name:
                continue
            art = report_build.build(read(os.path.join(ROOT, "examples", name)), None, None, pres, None, "candidate-c")
            self.assertEqual(art["differences"], [], name)

    def test_alteraciones_visibles_detectadas(self):
        cases = {
            "cifra sustituida": ('>+9,5\u202f%<', '>+19,5\u202f%<', "INT-VALUE"),
            "signo alterado": ('>\u22120,5\u202fpp<', '>+0,5\u202fpp<', "INT-VALUE"),
            "redondeo que cambia la cifra": ('>+9,5\u202f%<', '>+10\u202f%<', "INT-VALUE"),
            "unidad de tarjeta": ('class="vu">incidentes<', 'class="vu">reclamos<', "INT-VALUE"),
            "celda de tabla": ('<td class="num">15</td>', '<td class="num">51</td>', "INT-VALUE"),
            "unidad de tabla": ('<td>incidentes</td>', '<td>reclamos</td>', "INT-UNIT"),
            "período": ('<td>2026</td>', '<td>2025</td>', "INT-PERIOD"),
            "etiqueta de tarjeta": ('<div class="lbl">Ingresos 2026</div>', '<div class="lbl">Ingresos 2025</div>', "INT-LABEL"),
            "base de comparación": ('(84,0\u202fMUSD)', '(48,0\u202fMUSD)', "INT-COMPARISON"),
            "estado de evidencia": ('>Trazable, no verificado</span></div></div></div>', '>Verificado</span></div></div></div>', "INT-STATE"),
            "cifra en disputa presentada como cierta": ('>Cifra en disputa<', '>12<', "INT-STATE"),
            "total": ('<td class="num">92,0</td></tr></tbody>', '<td class="num">99,0</td></tr></tbody>', "INT-TOTAL"),
            "rótulo de no aprobación": ('No aprobado</span><span data-gen="folio">', 'Aprobado</span><span data-gen="folio">', "INT-APPROVAL"),
        }
        for label, (old, new, code) in cases.items():
            with self.subTest(label):
                if label == "total":
                    html = self.built["candidate-c"]["html"]
                    i = html.index('data-total-status')
                    j = html.index("</tr>", i)
                    row = html[i:j]
                    self.assertIn("92,0", row)
                    found = self.codes(html[:i] + row.replace("92,0", "99,0") + html[j:])
                else:
                    found = self.codes(self.mutate(old, new))
                self.assertIn(code, found)

    def test_advertencias_referencias_bloques_y_texto_anadido(self):
        html = self.built["candidate-c"]["html"]
        start = html.index('<li data-code="LMT-CALC-MISMATCH">')
        end = html.index("</li>", start) + 5
        self.assertIn("INT-WARNING", self.codes(html[:start] + html[end:]), "advertencia eliminada")
        note = html.index('<p class="dnote"')
        self.assertIn("INT-DISCREPANCY", self.codes(html[:note] + html[html.index("</p>", note) + 4:]), "nota de discrepancia eliminada")
        self.assertIn("INT-REFERENCE", self.codes(self.mutate("Registro operativo (ficticio)</b>", "Informe auditado</b>")))
        src = html.index('<div class="src"')
        self.assertTrue({"INT-MISSING-BLOCK", "INT-REFERENCE"} & self.codes(html[:src] + html[html.index("</div>", src) + 6:]))
        self.assertIn("INT-EXTRA-TEXT", self.codes(self.mutate('<div class="body">', '<div class="body"><p>Utilidad récord: 999</p>')))
        last = html.rindex('<section class="page')
        self.assertIn("INT-PAGES", self.codes(html[:last] + html[html.index("</section>", last) + 10:]))

    def test_alterar_solo_atributos_no_engana_a_la_comprobacion(self):
        html = self.mutate('>+9,5\u202f%<', '>+19,5\u202f%<').replace('data-calc-status="ROUNDED_MATCH"', 'data-calc-status="EXACT_MATCH"')
        self.assertIn("INT-VALUE", self.codes(html))

    def test_modelo_que_no_conserva_la_entrada(self):
        def altered(fn):
            sem = copy.deepcopy(self.built["candidate-c"]["layout_semantic"])
            blocks = [b for s in sem["sections"] for b in s["blocks"]]
            fn(blocks)
            return {f["code"] for f in integrity.conservation(sem, self.built["candidate-c"]["plan"],
                                                              self.built["candidate-c"]["html"], None, self.input)}

        def row(blocks):
            next(b for b in blocks if b["type"] == "table")["content"]["rows"][0]["value"] = "1000"

        def claim(blocks):
            next(b for b in blocks if b["type"] == "finding")["content"]["text"] = "Otra afirmación."

        def computed(blocks):
            member = next(m for b in blocks if b["type"] == "metric_group" for m in b["content"]["members"] if m.get("op") == "pct_change")
            member["computed"] = "77"

        self.assertIn("INT-INPUT", altered(row))
        self.assertIn("INT-INPUT", altered(claim))
        self.assertIn("INT-CALC", altered(computed))

    def test_el_redondeo_autorizado_y_el_menor_que_se_aceptan(self):
        pres = number_policy.default_presentation()
        ck = integrity._Check(pres)
        self.assertTrue(ck.quantity("+9,5 %", "9.523809523810", "%", "x"))
        self.assertTrue(ck.quantity("\u2212<0,1 pp", "-0.01", "pp", "x"))
        self.assertTrue(ck.quantity("(3,1) %", "-3.1", "%", "x"))
        self.assertTrue(ck.quantity("1.310.000.000,0 MUSD", "1310000000", "MUSD", "x"))
        self.assertFalse(ck.quantity("9 %", "9.5", "%", "x"), "menos decimales que la política")
        self.assertFalse(ck.quantity("3,1 %", "-3.1", "%", "x"), "signo perdido")
        self.assertFalse(ck.quantity("<0,1 pp", "0", "pp", "x"))

    def test_una_diferencia_en_la_construccion_invalida_el_informe(self):
        original = report_build.layout_html.render_html
        tmp = tempfile.mkdtemp(prefix="cer-integ-")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        report_build.layout_html.render_html = lambda *a, **k: original(*a, **k).replace(">+9,5\u202f%<", ">+19,5\u202f%<")
        try:
            code, out, err = run(report_build, [EXAMPLE, "--editorial", "candidate-c", "--out", tmp])
        finally:
            report_build.layout_html.render_html = original
        report = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "integrity_failed")
        self.assertTrue(report["integrity_findings"])
        self.assertIn("NO es válido", err)
        code, out, _ = run(pdf_build, [os.path.join(tmp, "report.html"), "--out", os.path.join(tmp, "pdf")])
        self.assertEqual((code, json.loads(out)["status"]), (1, "rejected_integrity"))
        self.assertFalse(os.path.exists(os.path.join(tmp, "pdf", "report.pdf")))


class Artefactos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="cer-integ-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.build = os.path.join(self.tmp, "build")
        code, _out, _err = run(report_build, [EXAMPLE, "--editorial", "candidate-c", "--out", self.build])
        self.assertEqual(code, 0)
        self.html = os.path.join(self.build, "report.html")

    def alter(self, path, old, new):
        data = read(path)
        self.assertIn(old, data)
        with open(path, "wb") as fh:
            fh.write(data.replace(old, new, 1))

    def pdf(self, *extra):
        return run(pdf_build, [self.html, "--plan", os.path.join(self.build, "layout-plan.json"),
                               "--out", os.path.join(self.tmp, "pdf"), *extra])

    def verify(self, **kw):
        return integrity.verify(self.build, read(EXAMPLE), editorial="candidate-c", **kw)

    def assert_rejected(self):
        code, out, err = self.pdf()
        self.assertEqual(code, 1)
        report = json.loads(out)
        self.assertEqual(report["status"], "rejected_integrity")
        self.assertEqual(report["blocking_failures"], ["PDF-INTEGRITY"])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "pdf", "report.pdf")))
        self.assertIn("Integridad", err)

    def test_html_alterado_antes_de_imprimir_se_rechaza(self):
        self.alter(self.html, ">+9,5\u202f%<".encode(), ">+19,5\u202f%<".encode())
        self.assert_rejected()

    def test_plan_sustituido_se_rechaza(self):
        self.alter(os.path.join(self.build, "layout-plan.json"), b'"pages"', b'"pages" ')
        self.assert_rejected()

    def test_sin_informe_de_construccion_no_se_afirma_integridad(self):
        record = os.path.join(self.build, "build-report.json")
        os.remove(record)
        result = pdf_build.check_integrity(record, read(self.html), None, False)
        self.assertEqual((result["result"], result["blocking"]), ("NOT_TESTED", False))
        code, out, _ = self.pdf("--require-integrity")
        self.assertEqual((code, json.loads(out)["status"]), (1, "rejected_integrity"))

    def test_huellas_coincidentes_pasan(self):
        result = pdf_build.check_integrity(os.path.join(self.build, "build-report.json"), read(self.html),
                                           read(os.path.join(self.build, "layout-plan.json")), False)
        self.assertEqual(result["result"], "PASS")

    def test_verify_consistente(self):
        result = self.verify()
        self.assertEqual((result["status"], result["findings"]), ("consistent", []))
        self.assertFalse(result["approved"])

    def test_verify_detecta_html_y_huella_reescritos_a_la_vez(self):
        before = hashlib.sha256(read(self.html)).hexdigest()
        self.alter(self.html, ">+9,5\u202f%<".encode(), ">+19,5\u202f%<".encode())
        after = hashlib.sha256(read(self.html)).hexdigest()
        self.alter(os.path.join(self.build, "build-report.json"), before.encode(), after.encode())
        result = pdf_build.check_integrity(os.path.join(self.build, "build-report.json"), read(self.html), None, False)
        self.assertEqual(result["result"], "PASS", "las huellas solas no bastan: es el límite documentado")
        codes = {f["code"] for f in self.verify()["findings"]}
        self.assertTrue({"INT-REDERIVE", "INT-VALUE"} <= codes, codes)

    def test_verify_detecta_entrada_distinta(self):
        other = read(EXAMPLE).replace(b'"organization": "', b'"organization": "Otra ')
        self.assertNotEqual(other, read(EXAMPLE))
        result = integrity.verify(self.build, other, editorial="candidate-c")
        self.assertEqual(result["status"], "inconsistent")

    def test_cli(self):
        code, out, _ = run(integrity, ["verify", self.build, EXAMPLE, "--editorial", "candidate-c"])
        self.assertEqual((code, json.loads(out)["status"]), (0, "consistent"))
        code, _, _ = run(integrity, ["verify", self.build, os.path.join(self.tmp, "no-existe.json")])
        self.assertEqual(code, 3)

    @unittest.skipUnless(pdf_build.find_edge(), "Edge no instalado")
    def test_cadena_completa_y_pdf_intercambiado(self):
        code, out, _ = self.pdf()
        self.assertEqual(code, 0, out[-600:])
        report = json.loads(out)
        self.assertEqual({r["id"]: r["result"] for r in report["results"]}["PDF-INTEGRITY"], "PASS")
        pdf_dir = os.path.join(self.tmp, "pdf")
        self.assertEqual(self.verify(pdf_dir=pdf_dir)["findings"], [])
        with open(os.path.join(pdf_dir, "report.pdf"), "ab") as fh:
            fh.write(b"\n% cambiado")
        self.assertIn("INT-PDF-SWAPPED", {f["code"] for f in self.verify(pdf_dir=pdf_dir)["findings"]})

class ResumenEjecutivoLleno(unittest.TestCase):
    """P2 (CER-MACRO-02): un resumen ejecutivo al límite del presupuesto no debe perder texto en el PDF. Sin la
    calibración `exec_block_extra` este caso sintético desborda la página (antes ninguna prueba lo vigilaba)."""

    @unittest.skipUnless(pdf_build.find_edge(), "Edge no instalado")
    def test_sin_texto_perdido_con_quince_afirmaciones_en_el_resumen(self):
        data = json.loads(read(os.path.join(ROOT, "tests", "p2_resumen_lleno.json")))  # entrada sintética
        section = data["suggested_sections"][0]
        for k in range(14):
            extra = dict(data["claims"][0], id=f"C-X{k:02d}", text=f"Observación ficticia {k + 1} del resumen: la cartera mantiene su perfil declarado.")
            data["claims"].append(extra)
            section["claim_ids"].append(extra["id"])
        tmp = tempfile.mkdtemp(prefix="cer-p2-")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        source = os.path.join(tmp, "entrada.json")
        with open(source, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        build, pdf = os.path.join(tmp, "build"), os.path.join(tmp, "pdf")
        directives = os.path.join(tmp, "directivas.json")
        with open(directives, "w", encoding="utf-8") as fh:
            json.dump({"directives_version": "0.1", "synthesis_level": "balanced", "density": "high"}, fh)
        code, out, err = run(report_build, [source, "--editorial", "candidate-c", "--directives", directives, "--out", build])
        self.assertEqual(code, 0, out[-400:] + err)
        code, out, _ = run(pdf_build, [os.path.join(build, "report.html"), "--out", pdf])
        self.assertEqual(code, 0, json.loads(out)["blocking_failures"])


if __name__ == "__main__":
    unittest.main()
