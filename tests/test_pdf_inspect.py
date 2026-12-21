"""Pruebas de `tools/pdf_inspect.py` (FUNC-05.2, [PROPUESTO], preliminar).

Las pruebas con PDF real necesitan el Edge instalado y se omiten si falta.
Las demás usan contenido construido a mano.
"""

import unittest
import zlib

import _pdf_fixture as fx
import pdf_inspect as pi


class Parser(unittest.TestCase):
    def test_no_es_pdf(self):
        with self.assertRaises(pi.PdfInspectError):
            pi.inspect_pdf(b"hola")

    def test_pdf_sin_objetos(self):
        with self.assertRaises(pi.PdfInspectError):
            pi.inspect_pdf(b"%PDF-1.4\n%%EOF")

    def test_formatos_no_soportados_se_rechazan(self):
        base = b"%PDF-1.4\n1 0 obj\n<</Type /Catalog>>\nendobj\n"
        for marker in (b"/ObjStm", b"/Encrypt"):
            with self.assertRaises(pi.PdfInspectError, msg=marker):
                pi.inspect_pdf(base + marker + b"\n%%EOF")

    def test_objeto_sin_endobj(self):
        with self.assertRaises(pi.PdfInspectError):
            pi.inspect_pdf(b"%PDF-1.4\n1 0 obj\n<</Type /Catalog>>\n")

    def test_flujo_flate_danado(self):
        data = b"%PDF-1.4\n1 0 obj\n<</Filter /FlateDecode /Length 5>>\nstream\nXXXXX\nendstream\nendobj\n"
        with self.assertRaises(pi.PdfInspectError):
            pi.inspect_pdf(data)

    # AUDIT-01: estructuras malformadas deben fallar con PdfInspectError, no con excepciones internas.
    @staticmethod
    def _pdf(*objs):
        body = b"".join(b"%d 0 obj\n%s\nendobj\n" % (n, b) for n, b in objs)
        return b"%PDF-1.4\n" + body + b"trailer\n<</Root 1 0 R>>\n%%EOF"

    def test_arbol_de_paginas_ciclico(self):
        data = self._pdf((1, b"<</Type/Catalog/Pages 2 0 R>>"), (2, b"<</Type/Pages/Kids[2 0 R]/Count 1>>"))
        with self.assertRaisesRegex(pi.PdfInspectError, "cíclico"):
            pi.inspect_pdf(data)

    def test_hijo_o_raiz_de_paginas_inexistente(self):
        for kids in (b"<</Type/Pages/Kids[9 0 R]/Count 1>>", None):
            objs = [(1, b"<</Type/Catalog/Pages %s 0 R>>" % (b"7" if kids is None else b"2"))]
            if kids:
                objs.append((2, kids))
            with self.assertRaisesRegex(pi.PdfInspectError, "inexistente"):
                pi.inspect_pdf(self._pdf(*objs))

    def test_catalogo_sin_paginas(self):
        with self.assertRaises(pi.PdfInspectError):
            pi.inspect_pdf(self._pdf((1, b"<</Type/Catalog>>")))

    def test_mediabox_no_numerica(self):
        data = self._pdf((1, b"<</Type/Catalog/Pages 2 0 R>>"), (2, b"<</Type/Pages/Kids[3 0 R]/Count 1>>"),
                         (3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 abc 842]>>"))
        with self.assertRaisesRegex(pi.PdfInspectError, "MediaBox"):
            pi.inspect_pdf(data)

    def test_mediabox_valida_sigue_funcionando(self):
        data = self._pdf((1, b"<</Type/Catalog/Pages 2 0 R>>"), (2, b"<</Type/Pages/Kids[3 0 R]/Count 1>>"),
                         (3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595.92 841.92]>>"))
        info = pi.inspect_pdf(data)
        self.assertEqual(len(info["pages"]), 1)
        self.assertAlmostEqual(info["pages"][0]["width_pt"], 595.92, places=2)

    def test_sin_catalogo(self):
        with self.assertRaises(pi.PdfInspectError):
            pi.inspect_pdf(b"%PDF-1.4\n1 0 obj\n<</Foo 1>>\nendobj\n")

    def test_cadenas_literales_y_hexadecimales(self):
        self.assertEqual(pi._literal(b"/Title (Hola)", b"Title"), "Hola")
        self.assertEqual(pi._literal(b"/Title <FEFF0048006F>", b"Title"), "Ho")
        self.assertEqual(pi._literal(b"/Lang (es-CL)>>", b"Lang"), "es-CL")
        self.assertIsNone(pi._literal(b"/Otro (x)", b"Title"))

    def test_tounicode_bfchar_y_bfrange(self):
        cmap = b"1 beginbfchar\n<0003> <0020>\nendbfchar\n1 beginbfrange\n<0010> <0012> <0041>\nendbfrange\n"
        self.assertEqual(pi._tounicode(cmap), {3: " ", 0x10: "A", 0x11: "B", 0x12: "C"})
        self.assertEqual(pi._tounicode(None), {})

    def test_interprete_de_contenido_posicion_y_texto(self):
        font = {"base_font": "AAAAAA+Prueba", "to_unicode": {1: "H", 2: "o", 3: " ", 4: "!"}}
        content = (b".24 0 0 -.24 0 841.92 cm\n3.125 0 0 3.125 0 0 cm\nBT\n/F1 10 Tf\n1 0 0 -1 100 200 Tm\n"
                   b"<0001> Tj\n6 0 Td <0002> Tj\nET\nBT\n/F1 10 Tf\n1 0 0 -1 100 300 Tm\n[<00030004>] TJ\nET\n")
        runs = pi._runs(content, {"F1": font}, 841.92)
        self.assertEqual([r["text"] for r in runs], ["Ho", " !"])
        self.assertAlmostEqual(runs[0]["x"], 75.0, places=2)           # 100 px CSS × 0,75
        self.assertAlmostEqual(runs[0]["y"], 841.92 - (841.92 - 150.0), places=2)  # 200 px × 0,75 = 150 pt desde arriba
        self.assertAlmostEqual(runs[0]["size"], 7.5, places=2)
        self.assertAlmostEqual(runs[1]["y"], 225.0, places=2)

    def test_q_y_Q_restauran_la_matriz(self):
        font = {"base_font": "F", "to_unicode": {1: "A"}}
        content = b"q\n2 0 0 2 0 0 cm\nQ\nBT\n/F1 10 Tf\n1 0 0 1 10 20 Tm\n<0001> Tj\nET\n"
        run = pi._runs(content, {"F1": font}, 100.0)[0]
        self.assertEqual((run["x"], run["y"]), (10.0, 80.0))

    def test_operador_con_operandos_incompletos_falla_limpio(self):
        font = {"base_font": "F", "to_unicode": {}}
        # `Td` con un solo operando no se interpreta: no debe lanzar una excepción distinta de PdfInspectError.
        try:
            pi._runs(b"BT\n/F1 10 Tf\n5 Td\nET\n", {"F1": font}, 100.0)
        except pi.PdfInspectError:
            pass

    def test_page_text_une_tramos_con_espacio(self):
        self.assertEqual(pi.page_text({"runs": [{"text": "a"}, {"text": "b"}]}), "a b")

    def test_zlib_se_aplica_en_flujos_flate(self):
        payload = b"BT ET"
        comp = zlib.compress(payload)
        data = (b"%PDF-1.4\n1 0 obj\n<</Filter /FlateDecode /Length " + str(len(comp)).encode() + b">>\nstream\n") + comp + b"\nendstream\nendobj\n"
        objs = pi._parse_objects(data)
        self.assertEqual(objs[1][1], payload)


@unittest.skipUnless(fx.EDGE, "Edge no está instalado: prueba omitida (NOT TESTED)")
class RealPdf(unittest.TestCase):
    def test_hechos_del_pdf_de_oro(self):
        r = fx.gold_inspected()
        self.assertEqual(r["page_count"], 8)
        self.assertEqual(r["lang"], "es-CL")
        self.assertTrue(r["tagged"])
        self.assertTrue(r["producer"].startswith("Skia/PDF"))
        self.assertTrue(r["title"].startswith("Informe integral de operaciones"))
        self.assertTrue(all(f["embedded"] and f["subset"] for f in r["fonts"]))
        for p in r["pages"]:
            self.assertEqual((p["rotate"], round(p["width_pt"], 2), round(p["height_pt"], 2)), (0, 595.92, 841.92))
        self.assertEqual(sum(p["uri_annotations"] for p in r["pages"]), 0)

    def test_inspeccion_repetida_es_igual(self):
        self.assertEqual(pi.inspect_pdf(fx.gold_pdf()), pi.inspect_pdf(fx.gold_pdf()))

    def test_el_texto_se_extrae_con_ligaduras_y_acentos(self):
        text = " ".join(pi.page_text(p) for p in fx.gold_inspected()["pages"])
        self.assertIn("Logística Demo Ficticia", text)
        self.assertIn("No aprobado", text)
        self.assertIn("Página 8 de 8", text)

    def test_un_pdf_truncado_se_rechaza_sin_adivinar(self):
        data = fx.gold_pdf()
        with self.assertRaises(pi.PdfInspectError):
            pi.inspect_pdf(data[: len(data) // 3])


if __name__ == "__main__":
    unittest.main()
