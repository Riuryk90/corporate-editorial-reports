"""Ruta de aceptación: solicitud, TXT, períodos, preguntas y maquetación horizontal (CER-MACRO-04, experimental)."""
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import question_report as qr  # noqa: E402
import request_brief  # noqa: E402
import txt_intake  # noqa: E402

REQUEST = ("Necesito un benchmark de banca con datos sintéticos, horizontal A4, con {n} páginas de contenido, una pregunta por "
           "página, portada, índice ejecutivo y contraportada. Evitar fotografías de personas con traje en oficinas.")
NAMES = ("Ingresos operativos|MUSD", "Comisiones netas|MUSD", "Colocaciones totales|MUSD", "Depósitos totales|MUSD", "ROE|%",
         "Índice de eficiencia|%", "Morosidad de 90 días o más|%", "Capital CET1|%", "Margen financiero|%", "Clientes activos|miles",
         "Uso digital|%", "Liquidez LCR|%")


def txt(year, offset, entities=("Banco Demo Uno", "Banco Ficticio Dos"), names=NAMES, focus=True):
    lines = [f"Período: {year}", f"Fuente: Cuadro ficticio {year}"] + ([f"Entidad foco: {entities[0]}"] if focus else [])
    lines.append("Indicador | Unidad | " + " | ".join(entities))
    for i, name in enumerate(names):
        label, unit = name.split("|")
        lines.append(f"{label} | {unit} | " + " | ".join(f"{10 + i + k},{offset}" for k in range(len(entities))))
    return ("\n".join(lines) + "\n").encode("utf-8")


def files(**kw):
    return [("a.txt", txt(2025, 1, **kw)), ("b.txt", txt(2026, 4, **kw))]


def build(pages=10, data=None, **kw):
    kw.setdefault("measure", lambda _doc: [])   # la medición real usa el navegador local; aquí se fija para no depender de él
    return qr.build(request_brief.interpret(REQUEST.format(n=pages)), data or files(), **kw)


def png(path, width=900, height=1200):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\x40\x60\x80" * width for _ in range(height))
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                           + chunk(b"tEXt", b"Comment\x00privado") + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class BriefTests(unittest.TestCase):
    def test_reconoce_lo_explicito_e_informa_lo_demas(self):
        r = request_brief.interpret(REQUEST.format(n=10) + " Que además cante una ópera.")
        b = r["brief"]
        self.assertEqual((b["content_pages"], b["orientation"], b["page_size"], b["sector"]), (10, "landscape", "A4", "banca"))
        self.assertIn("traje", b["avoid_imagery"])
        self.assertEqual(r["unrecognized"], ["Que además cante una ópera."])

    def test_ejemplos_de_imagen_y_numero_en_palabras(self):
        r = request_brief.interpret("Diez páginas. Usar imágenes. Por ejemplo:\n- Visión de futuro: un camino largo.\n")
        self.assertEqual(r["brief"]["content_pages"], 10)
        self.assertEqual(r["brief"]["imagery_hints"], [{"concept": "Visión de futuro", "image": "un camino largo"}])

    def test_las_negaciones_y_las_paginas_en_letras_se_respetan(self):
        r = request_brief.interpret("Cuatro páginas de contenido, sin portada ni contraportada y sin índice. Sin fotos.")
        b = r["brief"]
        self.assertEqual((b["content_pages"], b["cover"], b["back_cover"], b["executive_index"], b["imagery"]),
                         (4, False, False, False, "none"))
        self.assertEqual(r["unrecognized"], [])
        b = request_brief.interpret("Editorial visual, con el índice de eficiencia y sin imágenes de ejecutivos.")["brief"]
        self.assertEqual((b["photography"], b["imagery"], b["executive_index"]), ("visual", "conceptual", True))

    def test_lo_que_la_persona_quiere_saber_queda_como_pregunta(self):
        asked = ["La gerencia quiere saber por qué subió el costo.", "Me interesa saber si conviene subir la tarifa.",
                 "Quiero ver la tendencia y confirmar la mejora."]
        self.assertEqual(request_brief.interpret(" ".join(asked))["brief"]["user_questions"], asked)

    def test_formatos_no_preparados_y_claves_desconocidas(self):
        self.assertTrue(request_brief.interpret("Informe vertical en orientación vertical de 3 páginas.")["problems"])
        with self.assertRaises(request_brief.BriefError):
            request_brief.from_object({"paginas": 10})


class IntakeTests(unittest.TestCase):
    def codes(self, *texts):
        return {f["code"] for f in txt_intake.parse([(f"f{i}.txt", t.encode()) for i, t in enumerate(texts)])["findings"]}

    def test_periodos(self):
        self.assertEqual(txt_intake.parse_period("T2 2025")[0], "quarter")
        self.assertEqual(txt_intake.parse_period("1S 2026")[2], "S1 2026")
        self.assertEqual(txt_intake.parse_period("Diciembre 2025")[0], "month")
        head = "Entidad: X\nIndicador | Unidad | {} | {}\nROE | % | 1,0 | 2,0\n"
        self.assertIn("PER-MIXED", self.codes(head.format("2025", "T1 2026")))
        self.assertIn("PER-ONE", self.codes("Entidad: X\nPeríodo: 2025\nROE: 1,0 %\n"))
        three = "Entidad: X\nIndicador | Unidad | 2024 | 2025 | 2026\nROE | % | 1,0 | 2,0 | 3,0\n"
        self.assertIn("PER-SERIES", self.codes(three))                       # tres o más: serie, no un rechazo
        self.assertNotIn("PER-TOO-MANY", self.codes(three))
        years = " | ".join(str(1900 + i) for i in range(121))
        long = f"Entidad: X\nIndicador | Unidad | {years}\nROE | % | " + " | ".join(["1,0"] * 121) + "\n"
        self.assertIn("PER-TOO-MANY", self.codes(long))

    def test_nada_se_descarta_en_silencio(self):
        r = txt_intake.parse([("a.txt", "Entidad: X\nPeríodo: 2025\nfrase suelta\nROE: mucho\n".encode())])
        self.assertEqual([x["line"] for x in r["rejected"]], [3, 4])

    def test_cifra_ambigua_hueco_y_conflicto(self):
        r = txt_intake.parse([("a.txt", "Entidad: X\nPeríodo: 2025\nClientes: 1.234 miles\n".encode())])
        self.assertFalse(r["observations"])
        self.assertIn("TXT-VALUE-MISSING", self.codes("Entidad: X\nPeríodo: 2025\nIndicador | Unidad | Valor\nROE | % | s/d\n"))
        base = "Entidad: X\nPeríodo: 2025\nROE: 1,0 %\nROE: 2,0 %\n"
        self.assertIn("DATA-CONFLICT", self.codes(base))

    def test_celda_final_vacia_no_rompe_la_fila(self):
        r = txt_intake.parse([("a.txt", "Entidad: X\nPeríodo: 2025\nIndicador | Unidad | Valor | Mejor\nROE | % | 1,5 | \n".encode())])
        self.assertEqual(len(r["observations"]), 1)

    def test_las_cifras_llegan_exactas_al_contrato(self):
        data = "Entidad: X\nIndicador | Unidad | 2025 | 2026\nCartera | MUSD | 123.456.789.012,30 | 123.456.789.012,45\n"
        intake = txt_intake.parse([("a.txt", data.encode())])
        doc, _i, _l = txt_intake.to_report_input(intake, {"title": "t", "organization": "X", "audience": "a", "purpose": "p"})
        self.assertIn(b'"value": 123456789012.30', doc)


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = build()

    def test_diez_paginas_mas_portada_indice_y_contraportada(self):
        r = self.result
        self.assertEqual(r["status"], "ready_for_review", r.get("checks"))
        self.assertEqual(r["total_pages"], 13)
        self.assertEqual(len(r["pages"]), 10)
        self.assertEqual(r["html"].count('data-kind="question"'), 10)
        self.assertIn("size:297.0mm 210.0mm", r["html"])

    def test_revision_propia_sin_fallos(self):
        self.assertEqual([c for c in self.result["checks"] if c["result"] == "FAIL"], [])

    def test_indice_y_paginas_dicen_lo_mismo_y_citan_calculos(self):
        for page in self.result["pages"]:
            self.assertTrue(page["traces"] and page["sources"])
            self.assertEqual(self.result["html"].count(qr.esc(page["answer"]) + "<"), 2)

    def test_revision_detecta_una_cifra_sin_origen_y_una_pagina_de_menos(self):
        r = self.result
        intake = txt_intake.parse(files())
        fig = qr.Figures(intake["observations"])
        _doc, index, links = txt_intake.to_report_input(intake, {"title": "t", "organization": "o", "audience": "a", "purpose": "p"})
        intake["by_id"] = index
        intake["ids"] = {(o["entity"], o["indicator"], o["period"][2]): did for did, o in index.items()}
        built = build()
        table = qr.comparable(intake, links, built["semantic"])
        doc = r["html"].replace('<p class="kicker">Pregunta 1 de 10</p>', '<p class="kicker">Pregunta 1 de 10 987654</p>')
        checks = {c["id"]: c["result"] for c in qr.review(doc, r["brief"]["brief"], intake, [dict(p) for p in r["pages"]], fig, table,
                                                          [], 13)}
        self.assertEqual(checks["NUMBERS-SOURCED"], "FAIL")
        brief = dict(r["brief"]["brief"], content_pages=11)
        checks = {c["id"]: c["result"] for c in qr.review(r["html"], brief, intake, [dict(p) for p in r["pages"]], fig, table, [], 13)}
        self.assertEqual(checks["PAGES-CONTENT"], "FAIL")

    def test_no_rellena_cuando_faltan_datos(self):
        r = build(data=files(names=NAMES[:1], entities=("Banco Demo Uno",), focus=False))
        self.assertEqual(r["status"], "needs_information")
        self.assertIsNone(r["html"])
        self.assertTrue(r["questions_for_user"] and r["missing_for_pages"])
        draft = build(data=files(names=NAMES[:1], entities=("Banco Demo Uno",), focus=False), draft=True)
        self.assertEqual((draft["status"], len(draft["pages"])), ("needs_information", 1))

    def test_sin_comparadores_no_se_presenta_como_benchmark_competitivo(self):
        r = build(data=files(entities=("Banco Demo Uno",), focus=False))
        self.assertEqual(r["benchmark"], "temporal")
        self.assertIn("no hay comparadores externos", r["html"])
        self.assertNotIn("frente a las entidades", r["html"])

    def test_sin_polaridad_no_hay_juicio(self):
        self.assertNotIn("mejora", self.result["html"])

    def test_sin_logotipo_ni_fotos_lo_dice(self):
        self.assertEqual(self.result["logo"], "wordmark")
        self.assertNotIn("<img", self.result["html"])
        self.assertEqual(len(self.result["photos"]["needed"]), 12)

    def test_fotos_por_concepto_sin_repetir_sin_metadatos_y_evitando_lo_pedido(self):
        with tempfile.TemporaryDirectory() as d:
            png(os.path.join(d, "a.png"))
            png(os.path.join(d, "b.png"), 901)
            manifest = {"photos": [
                {"id": "buena", "file": "a.png", "concepts": ["camino", "horizonte"], "distribution": False},
                {"id": "de-traje", "file": "b.png", "concepts": ["vision", "panorama", "portada", "camino"], "tags": ["traje"]},
                {"id": "fuera", "file": "../x.png", "concepts": ["camino"]}]}
            path = Path(d) / "m.json"
            path.write_text(json.dumps(manifest), "utf-8")
            r = build(photos_path=str(path))
        self.assertEqual([p["photo"] for p in r["photos"]["placed"]], ["buena"])
        self.assertNotIn("privado", r["html"])
        self.assertTrue(any(f["code"] == "IMG-SKIPPED" for f in r["findings"]))
        self.assertEqual({c["id"]: c["result"] for c in r["checks"]}["PHOTO-RIGHTS"], "WARN")
        self.assertTrue(all(p["surface_pct"] < 50 or p.get("exception") for p in r["photos"]["placed"]))

    def test_pregunta_propia_con_indicador_inexistente(self):
        brief = request_brief.from_object({"content_pages": 2, "organization": "Banco Demo Uno",
                                           "questions": [{"text": "¿Y esto?", "indicators": ["No existe"]}]})
        with self.assertRaises(qr.QuestionError):
            qr.build(brief, files(), measure=lambda _doc: [])

    def test_dos_construcciones_iguales(self):
        self.assertEqual(build()["html"], self.result["html"])

    def test_sin_concepto_comun_no_se_elige_fotografia(self):
        photos = [{"id": "a", "concepts": ["puente"], "tags": set()}]
        self.assertIsNone(qr.pick_photo(photos, ["ballet"], set(), True))
        self.assertEqual(qr.pick_photo(photos, ["puente"], set(), True)["id"], "a")

    def test_lo_que_no_cabe_se_ajusta_y_si_no_se_dice(self):
        calls = []

        def crowded(doc):
            calls.append(doc)
            return [4]

        r = build(measure=crowded)
        self.assertEqual(len(calls), 3)
        self.assertEqual(r["status"], "needs_information")
        self.assertEqual(r["photos"]["adjusted_for_fit"], {"4": 2})
        self.assertEqual({c["id"]: c["result"] for c in r["checks"]}["FIT-MEASURED"], "FAIL")
        once = build(measure=lambda doc: [] if 'class="page dense"' in doc else [4])
        self.assertEqual(once["status"], "ready_for_review")

    def test_sin_medicion_no_se_declara_listo(self):
        r = build(measure=lambda _doc: None)
        self.assertEqual(r["status"], "needs_information")
        self.assertEqual({c["id"]: c["result"] for c in r["checks"]}["FIT-MEASURED"], "NOT_TESTED")

    @unittest.skipUnless(qr.pdf_build.find_edge(), "sin navegador local")
    def test_medicion_real_en_el_navegador(self):
        page = ('<!DOCTYPE html><html><body><section class="page"><div class="content" style="height:100px">'
                '<p style="height:{}px;margin:0">x</p></div></section></body></html>')
        self.assertEqual(qr.measure_with_browser(page.format(50)), [])
        self.assertEqual(qr.measure_with_browser(page.format(150)), [1])

    def test_solo_biblioteca_estandar(self):
        local = {"charts", "identity", "inputs", "number_policy", "pageplan", "pdf_build", "pdf_inspect", "photo", "photo_library",
                 "premium", "request_brief", "txt_intake", "geometry",
                 "claims", "claims_check", "compose", "variants", "review", "facts", "integrity", "layout_html", "narrative", "planned", "statements", "art_direction", "quality", "layout_probe", "chart_check", "quality_diff",
                 "charts_pro", "evidence_map", "findings", "style", "photo_contrast",
                 "charts_series", "claims_stats", "series", "stats_core", "assertions"}
        # photo_library queda fuera: usa Pillow de forma opcional (sin él no reduce imágenes; el resto funciona)
        for name in ("question_report.py", "txt_intake.py", "request_brief.py", "inputs.py", "pageplan.py", "premium.py",
                     "charts.py", "compose.py", "claims.py", "claims_check.py", "variants.py", "facts.py", "narrative.py", "planned.py", "statements.py", "art_direction.py", "quality.py", "layout_probe.py", "chart_check.py", "quality_diff.py",
                     "charts_pro.py", "evidence_map.py", "findings.py", "style.py", "photo_contrast.py",
                     "charts_series.py", "claims_stats.py", "series.py", "stats_core.py", "geometry.py", "assertions.py"):
            for line in (ROOT / "tools" / name).read_text("utf-8").splitlines():
                words = line.split()
                if words[:1] in (["import"], ["from"]) and words[1] != "__future__":
                    self.assertIn(words[1].split(".")[0], set(sys.stdlib_module_names) | local, f"{name}: {line}")


if __name__ == "__main__":
    unittest.main()
