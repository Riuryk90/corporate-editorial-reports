"""Formatos de entrada y casos límite de datos para el informe por preguntas (CER-MACRO-05, experimental). Datos ficticios."""
import io
import json
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import inputs  # noqa: E402
import question_report as qr  # noqa: E402
import request_brief  # noqa: E402
import txt_intake  # noqa: E402

S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def parse(*texts):
    return txt_intake.parse([(f"f{i}.txt", t.encode("utf-8")) for i, t in enumerate(texts)])


def codes(intake):
    return {f["code"] for f in intake["findings"]}


def build(files, pages=2, request="Informe comparativo horizontal A4 con datos ficticios y {n} páginas de contenido.", **kw):
    kw.setdefault("measure", lambda _doc: [])
    kw.setdefault("draft", True)
    brief = request_brief.interpret(request.format(n=pages))
    brief["brief"]["organization"] = "Organización Demo"
    brief["questions_for_user"] = []
    named = [(n, t.encode("utf-8") if isinstance(t, str) else t) for n, t in files]
    return qr.build(brief, named, **kw)


def pair(rows_old, rows_new, head="Indicador | Unidad | Valor | Mejor", entity="Entidad Demo"):
    return [(f"{year}.txt", "\n".join([f"Período: {year}", f"Entidad: {entity}", head] + rows) + "\n")
            for year, rows in ((2025, rows_old), (2026, rows_new))]


def xlsx(rows, percent_column=None):
    shared, cells = [], []
    for r, row in enumerate(rows, 1):
        xml = []
        for c, value in enumerate(row):
            ref = f"{chr(65 + c)}{r}"
            if isinstance(value, str):
                shared.append(value)
                xml.append(f'<c r="{ref}" t="s"><v>{len(shared) - 1}</v></c>')
            elif value is not None:
                style = ' s="1"' if c == percent_column else ""
                xml.append(f'<c r="{ref}"{style}><v>{value}</v></c>')
        cells.append(f'<row r="{r}">{"".join(xml)}</row>')
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("xl/sharedStrings.xml", f"<sst {S}>" + "".join(f"<si><t>{s}</t></si>" for s in shared) + "</sst>")
        z.writestr("xl/styles.xml", f'<styleSheet {S}><cellXfs><xf numFmtId="0"/><xf numFmtId="10"/></cellXfs></styleSheet>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {S}><sheetData>{''.join(cells)}</sheetData></worksheet>")
    return out.getvalue()


def docx(paragraphs, table, doctype=""):
    p = "".join(f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>" for t in paragraphs)
    rows = "".join("<w:tr>" + "".join(f"<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>" for c in row) + "</w:tr>" for row in table)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("word/document.xml", f"{doctype}<w:document {W}><w:body>{p}<w:tbl>{rows}</w:tbl></w:body></w:document>")
    return out.getvalue()


def observed(name, raw):
    intake = txt_intake.parse([inputs.as_text(name, raw)])
    return {(o["entity"], o["indicator"], o["period"][2]): (str(o["value"]), o["unit"]) for o in intake["observations"]}


EXPECTED = {("Entidad Demo", "Ingresos", "2025"): ("1250.5", "MUSD"), ("Entidad Demo", "Ingresos", "2026"): ("1301", "MUSD"),
            ("Entidad Demo", "ROE", "2025"): ("12.5", "%"), ("Entidad Demo", "ROE", "2026"): ("13", "%")}


class FormatTests(unittest.TestCase):
    def test_periodos_escritos_en_espanol(self):
        for text, label in (("1er semestre 2025", "S1 2025"), ("Primer semestre de 2025", "S1 2025"),
                            ("2.º semestre 2025", "S2 2025"), ("Semestre 1 2025", "S1 2025"),
                            ("segundo trimestre de 2025", "T2 2025"), ("3er trimestre 2025", "T3 2025"),
                            ("4º trimestre del 2025", "T4 2025")):
            self.assertEqual(txt_intake.parse_period(text)[2], label, text)
        for wrong in ("3er semestre 2025", "semestre 2025", "enero-junio 2025", "1er cuatrimestre 2025"):
            self.assertIsNone(txt_intake.parse_period(wrong), wrong)

    def test_celda_opcional_vacia_al_final_de_la_fila(self):
        rows = [["Entidad", "Indicador", "Unidad", "Período", "Valor", "Mejor"]]
        rows += [["Entidad Demo", "Sucursales", "oficinas", year, value, None] for year, value in ((2025, 88), (2026, 84))]
        got = observed("datos.xlsx", xlsx(rows))
        self.assertEqual(got[("Entidad Demo", "Sucursales", "2026")], ("84", "oficinas"))

    def test_una_fila_incompleta_no_desplaza_cifras(self):
        raw = "Período: 2025\nIndicador | Unidad | Banco A | Banco B | Mejor\nROE | % | 12,1 | mayor\n"
        self.assertEqual(observed("datos.txt", raw.encode("utf-8")), {})

    def test_csv_con_punto_y_coma_y_coma_decimal(self):
        raw = "Entidad: Entidad Demo\r\nIndicador;Unidad;2025;2026\r\nIngresos;MUSD;1250,5;1301\r\nROE;%;12,5;13\r\n"
        self.assertEqual(observed("datos.csv", raw.encode("utf-8")), EXPECTED)

    def test_xlsx_con_formato_de_porcentaje(self):
        raw = xlsx([["Entidad", "Indicador", "Unidad", "Período", "Valor"],
                    ["Entidad Demo", "Ingresos", "MUSD", 2025, 1250.5], ["Entidad Demo", "Ingresos", "MUSD", 2026, 1301]])
        got = observed("datos.xlsx", raw)
        self.assertEqual(got, {k: v for k, v in EXPECTED.items() if k[1] == "Ingresos"})
        raw = xlsx([["Entidad", "Indicador", "Unidad", "Período", "Valor"],
                    ["Entidad Demo", "ROE", "%", 2025, 0.125], ["Entidad Demo", "ROE", "%", 2026, 0.13]], percent_column=4)
        self.assertEqual(observed("datos.xlsx", raw), {k: v for k, v in EXPECTED.items() if k[1] == "ROE"})

    def test_docx_parrafos_y_tabla(self):
        raw = docx(["Entidad: Entidad Demo"], [["Indicador", "Unidad", "2025", "2026"], ["Ingresos", "MUSD", "1.250,5", "1.301"],
                                               ["ROE", "%", "12,5", "13"]])
        self.assertEqual(observed("datos.docx", raw), EXPECTED)

    def test_json_de_registros(self):
        records = [{"entidad": "Entidad Demo", "indicador": i, "unidad": u, "periodo": p, "valor": v}
                   for i, u, p, v in (("Ingresos", "MUSD", 2025, 1250.5), ("Ingresos", "MUSD", 2026, 1301),
                                      ("ROE", "%", 2025, 12.5), ("ROE", "%", 2026, 13))]
        self.assertEqual(observed("datos.json", json.dumps({"records": records}).encode("utf-8")), EXPECTED)

    def test_formatos_no_leidos_y_archivos_danados(self):
        with self.assertRaisesRegex(inputs.InputError, "anclado"):
            inputs.as_text("informe.pdf", b"%PDF-1.7")
        with self.assertRaises(inputs.InputError):
            inputs.as_text("roto.xlsx", b"no es un zip")
        with self.assertRaises(inputs.InputError):
            inputs.as_text("x.docx", docx([], [], doctype='<!DOCTYPE x [<!ENTITY a "b">]>'))
        with self.assertRaises(inputs.InputError):
            inputs.as_text("x.json", b"{")

    def test_transcripcion_anclada_a_un_texto_narrativo(self):
        original = "Memoria ficticia.\nEn 2025 los ingresos fueron de 1.250,5 MUSD.\nEn 2026 alcanzaron 1.301 MUSD.\n"
        table = ("Entidad | Indicador | Unidad | Período | Valor | Archivo | Línea\n"
                 "Entidad Demo | Ingresos | MUSD | 2025 | 1250,5 | memoria.txt | 2\n"
                 "Entidad Demo | Ingresos | MUSD | 2026 | 1301 | memoria.txt | {line}\n")
        originals = [("memoria.txt", original.encode("utf-8"))]
        good = txt_intake.verify_anchors(parse(table.format(line=3)), originals)
        self.assertEqual({f["code"] for f in good}, {"ANCHOR-OK"})
        bad = txt_intake.verify_anchors(parse(table.format(line=2)), originals)
        self.assertIn("ANCHOR-MISMATCH", {f["code"] for f in bad})
        result = build([("t.txt", table.format(line=2))], pages=1, originals=originals)
        self.assertNotEqual(result["status"], "ready_for_review")
        self.assertIsNone(result["html"])


    def test_dato_directo_junto_a_una_transcripcion_anclada(self):
        direct = ("a.txt", "Entidad: Entidad Demo\nIndicador | Unidad | 2025\nVentas | MUSD | 10\n")
        table = ("Entidad | Indicador | Unidad | Período | Valor | Archivo | Línea\n"
                 "Entidad Demo | Ventas | MUSD | 2026 | 12 | m.txt | 1\n")
        originals = [("m.txt", "En 2026 las ventas fueron de 12 MUSD.".encode("utf-8"))]
        intake = txt_intake.parse([(n, t.encode("utf-8")) for n, t in (direct, ("t.txt", table))])
        found = {f["code"]: f["severity"] for f in txt_intake.verify_anchors(intake, originals)}
        self.assertEqual(found, {"ANCHOR-DIRECT": "WARNING", "ANCHOR-OK": "INFO"})
        forgotten = txt_intake.parse([(direct[0], direct[1].encode("utf-8"))])      # original entregado y no citado
        self.assertIn("ANCHOR-ORIGINAL-UNUSED", {f["code"] for f in txt_intake.verify_anchors(forgotten, originals)})


class LimitTests(unittest.TestCase):
    def test_la_tabla_competitiva_no_omite_indicadores_en_silencio(self):
        names = [f"Cuenta {i}" for i in range(1, 8)]
        many = [(f"{y}.txt", f"Período: {y}\nEntidad foco: Banco Demo Uno\nIndicador | Unidad | Banco Demo Uno | Banco Ficticio Dos\n"
                             + "".join(f"{n} | MUSD | {10 + y - 2025} | 11\n" for n in names)) for y in (2025, 2026)]
        brief = request_brief.from_object({"organization": "Banco Demo Uno", "content_pages": 1,
                                           "questions": [{"text": "¿Dónde estamos?", "indicators": names, "layout": "matrix"}]})
        with self.assertRaisesRegex(qr.QuestionError, "admite 6"):
            qr.build(brief, [(n, t.encode("utf-8")) for n, t in many], measure=lambda _doc: [])

    def test_dos_temas_distintos_no_se_titulan_con_uno(self):
        many = [(f"{y}.txt", f"Período: {y}\nEntidad foco: Banco Demo Uno\nIndicador | Unidad | Banco Demo Uno | Banco Ficticio Dos "
                             f"| Mejor\nROE | % | {a} | 9 | mayor\nÍndice de eficiencia | % | 50 | 45 | menor\n")
                for y, a in ((2025, 10), (2026, 11))]
        brief = request_brief.from_object({"organization": "Banco Demo Uno", "content_pages": 1, "questions": [
            {"text": "¿Rendimos y gastamos bien?", "indicators": ["ROE", "Índice de eficiencia"]}]})
        result = qr.build(brief, [(n, t.encode("utf-8")) for n, t in many], measure=lambda _doc: [])
        headline = result["pages"][0]["headline"]
        self.assertIn("en ROE", headline)
        self.assertIn("en índice de eficiencia", headline)

    def test_tabla_jerarquica_multiples_cifra_conclusiones_y_metodo(self):
        rows = {2025: ("10 | ", "6 | ", "4 | "), 2026: ("15 | ", "8 | ", "7 | ")}
        files = [(f"{y}.txt", f"Período: {y}\nEntidad: Entidad Demo\nComposición: Total = Parte A + Parte B\n"
                              "Indicador | Unidad | Valor | Mejor\n" + "".join(
                                  f"{n} | MUSD | {v}mayor\n" for n, v in zip(("Total", "Parte A", "Parte B"), values)))
                 for y, values in rows.items()]
        names = ["Parte A", "Parte B", "Total"]
        layouts = (("table", names), ("multiples", names), ("hero", ["Total"]), ("conclusions", []), ("method", []))
        brief = request_brief.from_object({"organization": "Entidad Demo", "content_pages": 5, "questions": [
            {"text": f"¿Pregunta {i}?", "indicators": who, "layout": layout} for i, (layout, who) in enumerate(layouts, 1)]})
        result = qr.build(brief, [(n, t.encode("utf-8")) for n, t in files], measure=lambda _doc: [])
        self.assertEqual([p["layout"] for p in result["pages"]], [layout for layout, _who in layouts])
        self.assertEqual([c["id"] for c in result["checks"] if c["result"] == "FAIL"], [])
        self.assertIn('<tr class="total"><th scope="row">Total</th>', result["html"])
        self.assertIn('<tr class="part"><th scope="row">Parte A</th>', result["html"])

    def test_sin_fotografias_la_contraportada_no_las_menciona(self):
        result = build(pair(["Ventas | MUSD | 10 |"], ["Ventas | MUSD | 12 |"]), pages=1)
        self.assertNotIn("Las fotografías acompañan", result["html"])
        self.assertIn('class="motif"', result["html"])

    def test_un_solo_periodo_y_periodos_de_distinta_clase(self):
        one = "Período: 2025\nIndicador | Unidad | Valor\nVentas | MUSD | 1\n"
        self.assertIn("PER-ONE", codes(parse(one)))
        self.assertIn("PER-MIXED", codes(parse(one, one.replace("2025", "T1 2026"))))
        self.assertIsNone(build([("a.txt", one)])["html"])

    def test_sin_unidad_la_cifra_no_se_usa_y_se_dice(self):
        intake = parse("Período: 2025\nIndicador | Unidad | Valor\nVentas | | 1\nCostos | MUSD | 2\n")
        self.assertEqual([o["indicator"] for o in intake["observations"]], ["Costos"])
        self.assertTrue(any("falta la unidad" in f["message"] for f in intake["findings"]))

    def test_contradiccion_detiene_y_pregunta(self):
        files = pair(["Ventas | MUSD | 10 |"], ["Ventas | MUSD | 12 |"])
        files.append(("c.txt", "Período: 2026\nEntidad: Entidad Demo\nIndicador | Unidad | Valor\nVentas | MUSD | 13\n"))
        result = build(files, pages=1)
        self.assertEqual(result["status"], "needs_information")
        self.assertIsNone(result["html"])
        self.assertTrue(any("valores distintos" in q for q in result["questions_for_user"]))

    def test_ceros_y_negativos_no_inventan_porcentajes(self):
        result = build(pair(["Resultado neto | MUSD | -5 | mayor", "Castigos | MUSD | 0 | menor"],
                            ["Resultado neto | MUSD | 3 | mayor", "Castigos | MUSD | 4 | menor"]), pages=2)
        self.assertFalse([c for c in result["checks"] if c["result"] == "FAIL"])
        ops = [d["op"] for d in json.loads(result["report_input"])["derivations"]]
        self.assertNotIn("pct_change", ops)
        self.assertIn("+8\u202fMUSD", result["html"])

    def test_cambio_de_unidad_entre_periodos_no_se_compara(self):
        files = pair(["Ventas | MUSD | 10 |", "Costos | MUSD | 4 |"], ["Ventas | miles | 9000 |", "Costos | MUSD | 5 |"])
        self.assertIn("DATA-UNITS", codes(txt_intake.parse([(n, t.encode()) for n, t in files])))
        result = build(files, pages=1)
        self.assertNotIn("9.000", result["html"])

    def test_entidades_con_unidades_distintas_no_se_ordenan_entre_si(self):
        head = "Entidad | Indicador | Unidad | Período | Valor | Mejor"
        rows = [f"{e} | Cartera | {u} | {y} | {v} | mayor" for e, u, values in
                (("Banco Demo Uno", "MUSD", (10, 12)), ("Banco Ficticio Dos", "miles de USD", (9000, 9500)),
                 ("Banco Ficticio Tres", "MUSD", (8, 9))) for y, v in zip((2025, 2026), values)]
        text = "Entidad foco: Banco Demo Uno\n" + head + "\n" + "\n".join(rows) + "\n"
        self.assertIn("DATA-UNITS-ENTITY", codes(parse(text)))
        result = build([("a.txt", text)], pages=1)
        self.assertNotIn("9.500", result["html"])
        self.assertIn("de 2", result["pages"][0]["headline"] + result["html"])

    def test_total_que_no_cuadra_se_avisa_y_no_se_descompone(self):
        composition = "Composición: Total = Parte A + Parte B"
        files = pair(["Total | MUSD | 10 |", "Parte A | MUSD | 6 |", "Parte B | MUSD | 4 |"],
                     ["Total | MUSD | 15 |", "Parte A | MUSD | 7 |", "Parte B | MUSD | 5 |"])
        files = [(n, composition + "\n" + t) for n, t in files]
        result = build(files, pages=2)
        self.assertIn("DATA-TOTAL-MISMATCH", codes(result))
        self.assertNotIn("bridge", [p["layout"] for p in result["pages"]])

    def test_una_institucion_y_varias(self):
        single = build(pair(["Ventas | MUSD | 10 | mayor"], ["Ventas | MUSD | 12 | mayor"]), pages=1)
        self.assertEqual(single["benchmark"], "temporal")
        self.assertIn("Revisión comparativa", single["html"])
        many = [(f"{y}.txt", f"Período: {y}\nEntidad foco: Banco Demo Uno\nIndicador | Unidad | Banco Demo Uno | Banco Ficticio "
                             f"Dos\nVentas | MUSD | {a} | {b}\n") for y, a, b in ((2025, 10, 11), (2026, 12, 13))]
        result = build(many, pages=1)
        self.assertEqual(result["benchmark"], "competitive")
        self.assertIn("Benchmark comercial", result["html"])

    def test_informacion_incompleta_no_se_rellena(self):
        result = build(pair(["Ventas | MUSD | 10 |", "Costos | MUSD | 3 |"], ["Ventas | MUSD | 12 |"]), pages=4, draft=False)
        self.assertEqual(result["status"], "needs_information")
        self.assertIsNone(result["html"])
        self.assertIn("DATA-INCOMPLETE", codes(result))
        self.assertTrue(any("No se rellena" in q for q in result["questions_for_user"]))


if __name__ == "__main__":
    unittest.main()
