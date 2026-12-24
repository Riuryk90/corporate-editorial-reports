"""Pruebas de `tools/pdf_build.py` (FUNC-05.2, [PROPUESTO], preliminar).

Las que imprimen con Edge se omiten si no está instalado (no se cuentan como PASS).
Los controles negativos mutan el resultado de la inspección o el HTML y exigen
que el oráculo correspondiente falle; el desbordamiento real se prueba con un
defecto auténtico (la capacidad `high` de 56 u. de 05.1, ya corregida).
"""

import copy
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _pdf_fixture as fx
import layout_html
import layout_plan
import pdf_build as pb

CLI = os.path.join(fx.TOOLS, "pdf_build.py")
needs_edge = unittest.skipUnless(fx.EDGE, "Edge no está instalado: prueba omitida (NOT TESTED)")


def rd(path, mode="rb", **kw):
    with open(path, mode, **kw) as fh:
        return fh.read()


def cli(args):
    p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", CLI] + args, capture_output=True, check=False)
    return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")


def main_inproc(args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = pb.main(args)
    return code, out.getvalue(), err.getvalue()


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pdfb-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        return path


class HtmlHelpers(unittest.TestCase):
    def test_titulo_es_solo_el_de_cabecera_no_el_de_las_figuras(self):
        doc = pb.parse_html(fx.gold_html())
        self.assertEqual(doc["title"], "Informe integral de operaciones 2022–2026 (ESCENARIO SINTÉTICO FICTICIO)")
        self.assertEqual(len(doc["pages"]), 8)
        self.assertEqual([p["kind"] for p in doc["pages"]][:2], ["cover", "index"])

    def test_marcadores_de_listas_ordenadas_cuentan_como_texto_dibujado(self):
        doc = pb.parse_html("<section class='page'><ol><li>uno</li><li>dos</li></ol><ul><li>x</li></ul></section>")
        self.assertEqual("".join(doc["pages"][0]["text"]), "1.uno2.dosx")

    def test_desc_y_title_de_svg_no_son_texto_visible(self):
        doc = pb.parse_html("<section class='page'><svg><title>t</title><desc>d</desc><text>visible</text></svg></section>")
        self.assertEqual("".join(doc["pages"][0]["text"]), "visible")

    def test_normalizacion(self):
        self.assertEqual(pb.norm_chars("ﬁ\u202f A\xa0b"), "fiab")
        self.assertEqual(pb.numbers("92\u202fMUSD y 1.200 y 9,5 y (0-10)"),
                         pb.collections.Counter(["92", "1.200", "9,5", "0"]))

    def test_union_de_tramos_tras_guion(self):
        page = {"runs": [{"text": "puntos (0-"}, {"text": "10)"}, {"text": "fin"}]}
        self.assertEqual(pb._join_runs(page), "puntos (0-10) fin")


@needs_edge
class Acceptance(unittest.TestCase):
    def test_pdf_de_oro_cumple_los_criterios_bloqueantes(self):
        doc = pb.parse_html(fx.gold_html())
        res = fx.results(doc, fx.gold_inspected())
        self.assertEqual([i for i, r in res.items() if r["blocking"]], [])
        for cid in ("PDF-PAGES", "PDF-BLANK", "PDF-A4-TOLERANCE", "PDF-ORIENTATION", "PDF-TEXT-BOUNDS", "PDF-OVERFLOW",
                    "PDF-TEXT-CONSERVED", "PDF-NUMBERS-CONSERVED", "PDF-BLOCKS", "PDF-NOT-APPROVED", "PDF-FOLIOS",
                    "PDF-FONTS-EMBEDDED", "PDF-FONTS-LICENSE", "PDF-LANG", "PDF-TITLE", "PDF-TAGGED", "PDF-NO-EXTERNAL-LINKS"):
            self.assertEqual(res[cid]["result"], "PASS", res[cid])
        self.assertEqual(res["PDF-PAGES"]["pdf_pages"], 8)

    def test_a4_estricto_falla_y_no_se_oculta(self):
        res = fx.results(pb.parse_html(fx.gold_html()), fx.gold_inspected())
        self.assertEqual(res["PDF-A4-STRICT"]["result"], "FAIL")
        self.assertFalse(res["PDF-A4-STRICT"]["blocking"])
        self.assertEqual(res["PDF-A4-TOLERANCE"]["sizes_pt"], [(595.91998, 841.91998)])

    def test_lo_no_automatizado_nunca_es_pass(self):
        res = fx.results(pb.parse_html(fx.gold_html()), fx.gold_inspected())
        for cid in ("PDF-VISUAL-COMPARE", "PDF-A11Y", "PDF-OTHER-VIEWERS", "PDF-PRINT", "PDF-PLATFORMS", "PDF-REPRODUCIBLE"):
            self.assertEqual(res[cid]["result"], "NOT_TESTED", cid)

    def test_todos_los_bloques_del_plan_estan_en_el_pdf(self):
        res = fx.results(pb.parse_html(fx.gold_html()), fx.gold_inspected())
        with open(fx.GOLD_PLAN, encoding="utf-8") as fh:
            plan = json.load(fh)
        placed = sum(len(p["block_ids"]) for p in plan["pages"])
        self.assertEqual(res["PDF-BLOCKS"]["blocks"], placed)
        self.assertEqual(res["PDF-BLOCKS"]["missing"], [])

    def test_licencias_registradas(self):
        res = fx.results(pb.parse_html(fx.gold_html()), fx.gold_inspected())
        lic = res["PDF-FONTS-LICENSE"]["licenses"]
        self.assertEqual(sorted(lic), ["NotoSans", "NotoSerif"])
        self.assertTrue(all("Open Font License" in v for v in lic.values()))

    def test_repeticion_da_el_mismo_contenido(self):
        again = fx.render_pdf(fx.gold_html())
        import pdf_inspect
        fp = pdf_inspect.inspect_pdf(again)["content_fingerprint"]
        res = fx.results(pb.parse_html(fx.gold_html()), fx.gold_inspected(), repeat=fp)
        self.assertEqual(res["PDF-REPRODUCIBLE"]["result"], "PASS")

    def test_densidades_balanced_y_high_no_desbordan(self):
        base = os.path.join(fx.ROOT, "examples", "synthetic-editorial-extended-output.json")
        with open(base, encoding="utf-8") as fh:
            sem0 = json.load(fh)
        for level in ("balanced", "high"):
            sem = copy.deepcopy(sem0)
            sem["editorial_profile"]["density"]["level"] = level
            plan = layout_plan.build_plan(sem)
            html = layout_html.render_html(sem, plan)
            res = fx.results(pb.parse_html(html), __import__("pdf_inspect").inspect_pdf(fx.render_pdf(html)),
                             expected=len(plan["pages"]))
            self.assertEqual([i for i, r in res.items() if r["blocking"]], [], level)
            self.assertEqual(res["PDF-PAGES"]["pdf_pages"], len(plan["pages"]), level)

    def test_capacidad_por_encima_del_cuerpo_fisico_se_detecta(self):
        """Control negativo: con un presupuesto de 60 u. (> 50,2 u. del cuerpo) PG-04 desborda 42,3 mm (medido en Edge).
        El contenido que queda por completo fuera de la página no se emite al PDF: lo detecta la conservación de
        texto y cifras (PDF-OVERFLOW se prueba aparte con tramos que cruzan el borde, ver los controles con PDF sintético más abajo).
        Reproduce el defecto real de 05.2 (`high` = 56 u. en la calibración anterior, desborde parcial)."""
        base = os.path.join(fx.ROOT, "examples", "synthetic-editorial-extended-output.json")
        with open(base, encoding="utf-8") as fh:
            sem = json.load(fh)
        sem["editorial_profile"]["density"]["level"] = "high"
        with mock.patch.dict(layout_plan.CAPACITY, {"high": 60.0}):
            plan = layout_plan.build_plan(sem)
            html = layout_html.render_html(sem, plan)
        res = fx.results(pb.parse_html(html), __import__("pdf_inspect").inspect_pdf(fx.render_pdf(html)),
                         expected=len(plan["pages"]))
        blocking = {i for i, r in res.items() if r["blocking"]}
        self.assertIn("PDF-TEXT-CONSERVED", blocking)
        self.assertIn("PDF-NUMBERS-CONSERVED", blocking)
        self.assertIn("PDF-NUMBERS-CONSERVED", blocking)


def _edge_cases():
    """Casos límite de FUNC-05.3B sobre el escenario extendido (contenido sintético modificado)."""
    base = os.path.join(fx.ROOT, "examples", "synthetic-editorial-extended-output.json")
    with open(base, encoding="utf-8") as fh:
        ext = json.load(fh)

    def blk(sem, bid):
        return next(b for s in sem["sections"] for b in s["blocks"] if b["id"] == bid)

    cases = {}
    sem = copy.deepcopy(ext)
    c = blk(sem, "SEC-04.chart_spec.bar-H-06")["content"]
    c["points"] = c["points"] + [dict(c["points"][i % 6], label=f"Categoría {i + 1} de servicio") for i in range(8)]
    cases["barras horizontales (14 categorías)"] = sem
    sem = copy.deepcopy(ext)
    c = blk(sem, "SEC-05.chart_spec.sum-T-01")["content"]
    c["points"] = c["points"] + [dict(c["points"][0], label=f"Segmento adicional {i}") for i in range(4)]
    c["total"]["calculation_status"] = "MISMATCH"
    cases["composición de 8 segmentos con total discrepante"] = sem
    sem = copy.deepcopy(ext)
    s8, s9 = (next(s for s in sem["sections"] if s["id"] == k) for k in ("SEC-08", "SEC-09"))
    new = []
    for i in range(3):  # 9 + 6 = 15 secciones: cerca del límite del índice de una página (INDEX_FIXED/INDEX_ENTRY)
        for src in (s8, s9):
            n = copy.deepcopy(src)
            n["id"] = f"{src['id']}-C{i}"
            for b in n["blocks"]:
                b["id"] = f"{b['id']}-C{i}"
            new.append(n)
    at = sem["sections"].index(s9) + 1
    sem["sections"][at:at] = new
    cases["15 secciones breves (cerca del límite del índice)"] = sem
    sem = copy.deepcopy(ext)
    r = blk(sem, "SEC-09.recommendation.C-14")
    r["content"]["text"] = (r["content"]["text"] + " ") * 12
    cases["recomendación muy larga"] = sem
    return cases


@needs_edge
class EdgeCases(unittest.TestCase):
    def test_indice_con_demasiadas_secciones_se_rechaza_antes_de_desbordar(self):
        """Defecto real hallado en 05.3B: con 23 secciones el índice desbordaba 40 mm sin aviso (medido en Edge)."""
        sem = copy.deepcopy(_edge_cases()["15 secciones breves (cerca del límite del índice)"])
        s8 = next(s for s in sem["sections"] if s["id"] == "SEC-08")
        for i in range(6):
            n = copy.deepcopy(s8)
            n["id"] = f"SEC-08-X{i}"
            for b in n["blocks"]:
                b["id"] = f"{b['id']}-X{i}"
            sem["sections"].append(n)
        plan = layout_plan.build_plan(sem)
        self.assertTrue(layout_plan.has_errors(plan))
        self.assertIn("índice", " ".join(f["message"] for f in plan["findings"]))


    def test_casos_limite_no_desbordan_en_ninguna_densidad(self):
        for name, sem0 in _edge_cases().items():
            for level in ("low", "balanced", "high"):
                sem = copy.deepcopy(sem0)
                sem["editorial_profile"]["density"]["level"] = level
                plan = layout_plan.build_plan(sem)
                self.assertFalse(layout_plan.has_errors(plan), (name, level, plan["findings"]))
                html = layout_html.render_html(sem, plan)
                res = fx.results(pb.parse_html(html), __import__("pdf_inspect").inspect_pdf(fx.render_pdf(html)),
                                 expected=len(plan["pages"]))
                self.assertEqual([i for i, r in res.items() if r["blocking"]], [], (name, level))
                self.assertEqual(res["PDF-PAGES"]["pdf_pages"], len(plan["pages"]), (name, level))


@needs_edge
class NegativeControls(unittest.TestCase):
    """Mutaciones del resultado de la inspección: cada una debe hacer fallar su oráculo."""

    def setUp(self):
        self.doc = pb.parse_html(fx.gold_html())
        self.pdf = fx.gold_inspected()

    def failing(self, pdf=None, doc=None, expected=8):
        res = fx.results(doc or self.doc, pdf or self.pdf, expected=expected)
        return {i for i, r in res.items() if r["result"] == "FAIL"}

    def test_pagina_extra(self):
        self.pdf["pages"].append(copy.deepcopy(self.pdf["pages"][-1]))
        self.pdf["page_count"] = 9
        self.assertIn("PDF-PAGES", self.failing())

    def test_pagina_en_blanco(self):
        self.pdf["pages"][3]["runs"] = []
        self.assertIn("PDF-BLANK", self.failing())

    def test_tamano_carta(self):
        for p in self.pdf["pages"]:
            p["width_pt"], p["height_pt"] = 612.0, 792.0
        self.assertIn("PDF-A4-TOLERANCE", self.failing())

    def test_tolerancia_de_un_punto(self):
        for p in self.pdf["pages"]:
            p["width_pt"], p["height_pt"] = 595.2756 + 1.2, 841.8898
        self.assertIn("PDF-A4-TOLERANCE", self.failing())
        for p in self.pdf["pages"]:
            p["width_pt"] = 595.2756 + 0.9
        self.assertNotIn("PDF-A4-TOLERANCE", self.failing())

    def test_orientacion_y_rotacion(self):
        self.pdf["pages"][0]["rotate"] = 90
        self.assertIn("PDF-ORIENTATION", self.failing())
        self.pdf["pages"][0]["rotate"] = 0
        self.pdf["pages"][1]["width_pt"], self.pdf["pages"][1]["height_pt"] = 841.92, 595.92
        self.assertIn("PDF-ORIENTATION", self.failing())

    def test_texto_fuera_de_la_pagina(self):
        self.pdf["pages"][2]["runs"][5]["x"] = 700.0
        self.assertIn("PDF-TEXT-BOUNDS", self.failing())

    def test_texto_de_cuerpo_bajo_el_borde(self):
        run = next(r for r in self.pdf["pages"][2]["runs"] if r["text"].strip())
        run["y"] = 800.0
        self.assertIn("PDF-OVERFLOW", self.failing())

    def test_pie_en_la_banda_no_cuenta_como_desbordamiento(self):
        self.assertNotIn("PDF-OVERFLOW", self.failing())

    def test_texto_perdido(self):
        del self.pdf["pages"][4]["runs"][20]
        self.assertIn("PDF-TEXT-CONSERVED", self.failing())

    def test_cifra_alterada(self):
        run = next(r for r in self.pdf["pages"][2]["runs"] if "92" in r["text"] or "9,5" in r["text"])
        run["text"] = run["text"].replace("9,5", "9,6").replace("92", "93")
        failing = self.failing()
        self.assertIn("PDF-NUMBERS-CONSERVED", failing)
        self.assertIn("PDF-TEXT-CONSERVED", failing)

    def test_bloque_perdido_en_la_pagina(self):
        title = next(r for r in self.pdf["pages"][5]["runs"] if "Interpretación" in r["text"] or "Otros indicadores" in r["text"])
        title["text"] = "x"
        self.assertIn("PDF-BLOCKS", self.failing())

    def test_html_sin_un_bloque_o_con_otra_cifra_no_coincide_con_el_pdf(self):
        mutated = fx.gold_html().replace("94,8", "94,9", 1)
        self.assertIn("PDF-NUMBERS-CONSERVED", self.failing(doc=pb.parse_html(mutated)))

    def test_rotulo_no_aprobado_ausente(self):
        for p in self.pdf["pages"]:
            for r in p["runs"]:
                r["text"] = r["text"].replace("No aprobado", "Aprobado")
        self.assertIn("PDF-NOT-APPROVED", self.failing())

    def test_rotulo_sintetico_ausente(self):
        for r in self.pdf["pages"][3]["runs"]:
            r["text"] = r["text"].replace("ESCENARIO SINTÉTICO FICTICIO", "ESCENARIO")
        self.assertIn("PDF-NOT-APPROVED", self.failing())

    def test_folio_erroneo(self):
        for r in self.pdf["pages"][3]["runs"]:
            r["text"] = r["text"].replace("Página 4 de 8", "Página 5 de 8")
        self.assertIn("PDF-FOLIOS", self.failing())

    def test_fuente_sin_incrustar_o_sin_subconjunto(self):
        self.pdf["fonts"][0]["embedded"] = False
        self.assertIn("PDF-FONTS-EMBEDDED", self.failing())
        self.pdf["fonts"][0].update(embedded=True, subset=False)
        self.assertIn("PDF-FONTS-EMBEDDED", self.failing())

    def test_fuente_sin_licencia_conocida(self):
        self.pdf["fonts"][0]["base_font"] = "ABCDEF+SegoeUI"
        res = fx.results(self.doc, self.pdf)
        self.assertEqual(res["PDF-FONTS-LICENSE"]["result"], "FAIL")
        self.assertFalse(res["PDF-FONTS-LICENSE"]["blocking"])

    def test_la_serif_del_estilo_predeterminado_tiene_licencia_registrada(self):
        # Con «Linux Libertine G» instalada el estilo premium la incrusta: sin registro, PDF-FONTS-LICENSE fallaba.
        for name in ("LinuxLibertineG", "LinuxLibertineGB", "LinuxLibertineGI", "LinuxLibertineGBI", "LinuxLibertineGZ",
                     "LinuxLibertineGZI", "LinuxLibertineDG"):
            self.pdf["fonts"][0]["base_font"] = "ABCDEF+" + name
            res = fx.results(self.doc, self.pdf)["PDF-FONTS-LICENSE"]
            self.assertEqual(res["result"], "PASS", res)
            self.assertIn("Open Font License", res["licenses"][name])

    def test_sin_fuentes(self):
        self.pdf["fonts"] = []
        self.assertTrue({"PDF-FONTS-EMBEDDED", "PDF-FONTS-LICENSE"} <= self.failing())

    def test_enlace_externo(self):
        self.pdf["pages"][1]["uri_annotations"] = 1
        self.assertIn("PDF-NO-EXTERNAL-LINKS", self.failing())

    def test_idioma_titulo_y_etiquetado(self):
        self.pdf.update(lang=None, title="otro", tagged=False)
        self.assertTrue({"PDF-LANG", "PDF-TITLE", "PDF-TAGGED"} <= self.failing())

    def test_huella_distinta_entre_impresiones(self):
        res = fx.results(self.doc, self.pdf, repeat="0" * 64)
        self.assertEqual(res["PDF-REPRODUCIBLE"]["result"], "FAIL")

    def test_plan_con_otro_numero_de_paginas(self):
        self.assertIn("PDF-PAGES", self.failing(expected=7))

    def test_bloqueante_se_marca_solo_en_fallos(self):
        res = fx.results(self.doc, self.pdf)
        self.assertTrue(all(not r["blocking"] for r in res.values() if r["result"] != "FAIL"))


class CliErrors(TmpCase):
    def test_html_inexistente_es_3(self):
        code, out, err = cli([os.path.join(self.tmp, "no.html"), "--out", os.path.join(self.tmp, "o")])
        self.assertEqual(code, 3)
        self.assertIn("No se puede leer", err)

    def test_sin_out_es_3(self):
        code, _, err = cli([fx.GOLD_HTML])
        self.assertEqual(code, 3)
        self.assertIn("Uso incorrecto", err)

    def test_html_sin_paginas_es_2_y_no_escribe(self):
        src = self.write("a.html", "<!DOCTYPE html><html><body><p>hola</p></body></html>")
        out = os.path.join(self.tmp, "o")
        code, stdout, _ = cli([src, "--out", out])
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(out))
        self.assertIn("PDF-HTML-NO-PAGES", [f["code"] for f in json.loads(stdout)["findings"]])

    def test_html_con_recursos_externos_es_2(self):
        html = fx.gold_html().replace("</body>", '<img src="https://example.org/x.png"></body>')
        src = self.write("a.html", html)
        code, stdout, _ = cli([src, "--out", os.path.join(self.tmp, "o")])
        self.assertEqual(code, 2)
        self.assertIn("PDF-HTML-NOT-SELF-CONTAINED", [f["code"] for f in json.loads(stdout)["findings"]])

    def test_html_no_utf8_es_2(self):
        path = os.path.join(self.tmp, "a.html")
        with open(path, "wb") as fh:
            fh.write(b"\xff\xfe<html>")
        code, _, _ = cli([path, "--out", os.path.join(self.tmp, "o")])
        self.assertEqual(code, 2)

    def test_plan_invalido_es_2(self):
        plan = self.write("p.json", "{no es json")
        code, stdout, _ = cli([fx.GOLD_HTML, "--plan", plan, "--out", os.path.join(self.tmp, "o")])
        self.assertEqual(code, 2)
        self.assertIn("PDF-PLAN-INVALID", [f["code"] for f in json.loads(stdout)["findings"]])

    def test_out_no_vacio_o_con_archivos_ajenos_es_3(self):
        out = os.path.join(self.tmp, "o")
        os.makedirs(out)
        self.write("o/mio.txt", "no tocar")
        code, _, err = cli([fx.GOLD_HTML, "--out", out])
        self.assertEqual(code, 3)
        self.assertIn("ajenos", err)
        self.assertEqual(os.listdir(out), ["mio.txt"])

    def test_out_es_un_archivo_es_3(self):
        target = self.write("f", "x")
        code, _, err = cli([fx.GOLD_HTML, "--out", target])
        self.assertEqual(code, 3)
        self.assertIn("no es un directorio", err)

    def test_edge_ausente_es_3_y_no_escribe(self):
        out = os.path.join(self.tmp, "o")
        with mock.patch.object(pb, "find_edge", return_value=None):
            code, _, err = main_inproc([fx.GOLD_HTML, "--out", out])
        self.assertEqual(code, 3)
        self.assertIn("Edge", err)
        self.assertFalse(os.path.exists(out))

    def test_edge_sin_respuesta_es_3_y_no_escribe(self):
        out = os.path.join(self.tmp, "o")
        with mock.patch.object(pb, "find_edge", return_value="C:/falso/msedge.exe"), \
                mock.patch.object(pb, "print_to_pdf", side_effect=pb._Exit(3, "Edge no respondió")):
            code, _, err = main_inproc([fx.GOLD_HTML, "--out", out])
        self.assertEqual(code, 3)
        self.assertFalse(os.path.exists(out))

    def test_ejecutable_inexistente_es_3(self):
        with self.assertRaises(pb._Exit) as ctx:
            pb.print_to_pdf(os.path.join(self.tmp, "no-existe.exe"), fx.GOLD_HTML, os.path.join(self.tmp, "x.pdf"), timeout=5)
        self.assertEqual(ctx.exception.code, 3)

    def test_pdf_ilegible_es_3(self):
        out = os.path.join(self.tmp, "o")

        def fake(edge, src, dst, timeout=0):
            with open(dst, "wb") as fh:
                fh.write(b"%PDF-1.4\nbasura\n%%EOF")

        with mock.patch.object(pb, "find_edge", return_value="x"), mock.patch.object(pb, "print_to_pdf", fake):
            code, _, err = main_inproc([fx.GOLD_HTML, "--out", out])
        self.assertEqual(code, 3)
        self.assertIn("no se pudo inspeccionar", err)
        self.assertFalse(os.path.exists(out))

    def test_error_interno_es_4_sin_trazas(self):
        with mock.patch.object(pb, "find_edge", side_effect=RuntimeError("secreto-de-entrada")):
            code, out, err = main_inproc([fx.GOLD_HTML, "--out", os.path.join(self.tmp, "o")])
        self.assertEqual(code, 4)
        self.assertNotIn("secreto-de-entrada", out + err)
        self.assertNotIn("Traceback", err)


@needs_edge
class CliEdge(TmpCase):
    def test_exito_escribe_solo_dos_archivos_y_registra_hashes(self):
        out = os.path.join(self.tmp, "o")
        code, stdout, err = cli([fx.GOLD_HTML, "--plan", fx.GOLD_PLAN, "--out", out, "--repeat"])
        self.assertEqual(code, 0, err)
        self.assertEqual(sorted(os.listdir(out)), sorted(pb.OUTPUT_NAMES))
        rep = json.loads(stdout)
        self.assertEqual(rep, json.loads(rd(os.path.join(out, "pdf-report.json"), "r", encoding="utf-8")))
        data = rd(os.path.join(out, "report.pdf"))
        self.assertEqual(rep["pdf"]["sha256"], pb._sha256(data))
        self.assertEqual(rep["pdf"]["pages"], 8)
        self.assertEqual(rep["status"], "pdf_generated")
        self.assertIs(rep["approved"], False)
        self.assertEqual(rep["blocking_failures"], [])
        self.assertEqual(rep["failures"], ["PDF-A4-STRICT"])
        self.assertEqual({r["id"]: r["result"] for r in rep["results"]}["PDF-REPRODUCIBLE"], "PASS")
        self.assertEqual(rep["inputs"]["html_sha256"], pb._sha256(rd(fx.GOLD_HTML)))
        self.assertNotIn("\r", rd(os.path.join(out, "pdf-report.json"), "r", encoding="utf-8", newline=""))

    def test_strict_devuelve_1_por_el_fallo_no_bloqueante(self):
        out = os.path.join(self.tmp, "o")
        code, _, _ = cli([fx.GOLD_HTML, "--out", out, "--strict"])
        self.assertEqual(code, 1)
        self.assertEqual(sorted(os.listdir(out)), sorted(pb.OUTPUT_NAMES))

    def test_overwrite_reescribe_solo_los_propios(self):
        out = os.path.join(self.tmp, "o")
        self.assertEqual(cli([fx.GOLD_HTML, "--out", out])[0], 0)
        self.assertEqual(cli([fx.GOLD_HTML, "--out", out])[0], 3)
        self.assertEqual(cli([fx.GOLD_HTML, "--out", out, "--overwrite"])[0], 0)

    def test_defecto_bloqueante_devuelve_1_y_escribe_para_inspeccion(self):
        base = os.path.join(fx.ROOT, "examples", "synthetic-editorial-extended-output.json")
        with open(base, encoding="utf-8") as fh:
            sem = json.load(fh)
        sem["editorial_profile"]["density"]["level"] = "high"
        with mock.patch.dict(layout_plan.CAPACITY, {"high": 60.0}):
            html = layout_html.render_html(sem, layout_plan.build_plan(sem))
        src = self.write("a.html", html)
        out = os.path.join(self.tmp, "o")
        code, stdout, _ = cli([src, "--out", out])
        self.assertEqual(code, 1)
        rep = json.loads(stdout)
        self.assertEqual(rep["status"], "pdf_with_blocking_failures")
        self.assertIn("PDF-TEXT-CONSERVED", rep["blocking_failures"])
        self.assertTrue(os.path.exists(os.path.join(out, "report.pdf")))


class EdgeProfileCleanup(unittest.TestCase):
    """AUDIT-01: el perfil temporal de Edge no debe quedar como residuo silencioso (sin necesitar Edge)."""

    def _fake_run(self, profiles):
        def run(cmd, **kw):
            pdf = next(c for c in cmd if c.startswith("--print-to-pdf=")).split("=", 1)[1]
            profiles.append(next(c for c in cmd if c.startswith("--user-data-dir=")).split("=", 1)[1])
            with open(pdf, "wb") as fh:
                fh.write(b"%PDF-1.4\n" + b"x" * 100 + b"\n%%EOF\n")
            return mock.Mock(returncode=0)
        return run

    @staticmethod
    def _source(work):
        """El HTML que se imprime tiene que existir: un archivo ausente se rechaza antes de llamar a Edge (IA-14)."""
        with open(os.path.join(work, "a.html"), "w", encoding="utf-8") as fh:
            fh.write("<!DOCTYPE html><title>a</title>")

    @staticmethod
    def _locked(path, ignore_errors=False, **kw):
        """Simula un directorio bloqueado por Edge: falla siempre; con `ignore_errors` no lanza (como el real)."""
        if not ignore_errors:
            raise OSError("bloqueado")

    def test_el_perfil_se_elimina_en_el_caso_normal(self):
        profiles, work = [], tempfile.mkdtemp(prefix="audit01-t-")
        try:
            self._source(work)
            with mock.patch.object(pb.subprocess, "run", self._fake_run(profiles)), mock.patch.object(pb.time, "sleep"):
                pb.print_to_pdf("edge", os.path.join(work, "a.html"), os.path.join(work, "a.pdf"), timeout=5)
            self.assertEqual(len(profiles), 1)
            self.assertFalse(os.path.exists(profiles[0]))
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def test_si_no_se_puede_borrar_se_avisa_por_stderr(self):
        profiles, work, err = [], tempfile.mkdtemp(prefix="audit01-t-"), io.StringIO()
        try:
            self._source(work)
            with mock.patch.object(pb.subprocess, "run", self._fake_run(profiles)), mock.patch.object(pb.time, "sleep"), \
                    mock.patch.object(pb.shutil, "rmtree", side_effect=self._locked), redirect_stderr(err):
                pb.print_to_pdf("edge", os.path.join(work, "a.html"), os.path.join(work, "a.pdf"), timeout=5)
            self.assertTrue(os.path.isdir(profiles[0]))  # el simulacro dejó el residuo
            self.assertIn(os.path.basename(profiles[0]), err.getvalue())
            self.assertNotIn(os.path.dirname(profiles[0]), err.getvalue())  # solo el nombre, no la ruta del usuario
        finally:
            shutil.rmtree(profiles[0], ignore_errors=True)
            shutil.rmtree(work, ignore_errors=True)


class Isolation(unittest.TestCase):
    NAMES = ("pdf_inspect.py", "pdf_build.py")

    def source(self, name):
        with open(os.path.join(fx.TOOLS, name), encoding="utf-8") as fh:
            return fh.read()

    def test_solo_biblioteca_estandar_y_modulos_locales(self):
        local = {"pdf_inspect", "pdf_build", "layout_html", "layout_plan", "number_format"}
        for name in self.NAMES:
            for line in self.source(name).splitlines():
                line = line.strip()
                if line.startswith(("import ", "from ")) and not line.startswith("from __future__"):
                    mod = line.split()[1].split(".")[0]
                    self.assertTrue(mod in sys.stdlib_module_names or mod in local, f"{name}: {line}")

    def test_no_importa_las_etapas_anteriores_ni_toca_la_red_ni_las_fuentes(self):
        for name in self.NAMES:
            src = self.source(name).lower()
            for banned in ("import validate_input", "import evidence_ledger", "import editorial_composer",
                           "urllib", "socket", "http.client", "requests", "assets-reference", "envato", ".ttf", ".otf",
                           "pypdf", "fitz", "numpy"):
                self.assertNotIn(banned, src, f"{name}: {banned}")

    def test_no_se_distribuyen_archivos_de_fuentes(self):
        for name in self.NAMES:
            self.assertNotIn("copyfile", self.source(name))
        for root, _, files in os.walk(os.path.join(fx.ROOT, "tools")):
            self.assertEqual([f for f in files if f.lower().endswith((".ttf", ".otf", ".woff", ".woff2"))], [])


if __name__ == "__main__":
    unittest.main()
