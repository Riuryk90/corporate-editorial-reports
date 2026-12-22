"""Selector adaptativo, política numérica protegida, coherencia e integridad de la selección (CER-MACRO-04, experimental)."""
import copy
import json
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import coherence  # noqa: E402
import integrity  # noqa: E402
import number_policy  # noqa: E402
import report_build  # noqa: E402
import selector  # noqa: E402


def metric(ident, value, unit="MUSD", **extra):
    return {"id": ident, "label": f"Cifra {ident}", "kind": "value", "value": str(value), "unit": unit, "period": "2026",
            "nature": "measured", "traceability_status": "TRACEABLE", **extra}


def table_block(members):
    return {"id": "S.table", "type": "table", "content": {
        "columns": [{"key": k, "title": k} for k in ("label", "period", "value", "unit")],
        "rows": [{"data_id": m["id"], "label": m["label"], "period": m["period"], "value": m["value"], "unit": m["unit"]}
                 for m in members]}}


def model(blocks, role="analysis", **report):
    base = {"title": "Continuidad de bases", "organization": "Entidad Demo (FICTICIA)",
            "purpose": "Continuidad de las bases de datos", "period": {"start": "2025-01-01", "end": "2026-12-31"}}
    return {"report": {**base, **report}, "sections": [{"id": "SEC-01", "role": role, "blocks": blocks}]}


def group(members):
    return {"id": "S.group", "type": "metric_group", "content": {"members": members}}


class SelectorTests(unittest.TestCase):
    def test_un_registro_de_120_filas_no_genera_tarjetas(self):
        members = [metric(f"D{i}", 100 + i) for i in range(120)]
        sem = model([group(members), table_block(members)])
        decisions = selector.select(sem)
        self.assertEqual(decisions[0]["component"], "reference")
        out = selector.apply(sem, decisions)
        self.assertEqual([b["type"] for b in out["sections"][0]["blocks"]], ["table"])
        self.assertEqual(len(out["sections"][0]["blocks"][0]["referenced_ids"]), 120)
        self.assertEqual(integrity.selection(sem, out), [])

    def test_muchas_cifras_sin_tabla_se_vuelven_tabla_sin_perder_ninguna(self):
        sem = model([group([metric(f"D{i}", i + 1) for i in range(20)])])
        decisions = selector.select(sem)
        self.assertEqual(decisions[0]["component"], "table")
        out = selector.apply(sem, decisions)
        self.assertEqual(integrity.selection(sem, out), [])

    def test_las_tarjetas_pedidas_se_respetan(self):
        members = [metric(f"D{i}", 100 + i) for i in range(12)]
        sem = model([group(members), table_block(members)])
        decisions = selector.select(sem, selector.parse_overrides({"cards": ["D3"]}))
        out = selector.apply(sem, decisions)
        self.assertEqual([m["id"] for m in out["sections"][0]["blocks"][0]["content"]["members"]], ["D3"])
        self.assertEqual(integrity.selection(sem, out), [])

    def test_sin_relevancia_declarada_la_recomendacion_es_provisional(self):
        self.assertTrue(selector.select(model([group([metric("A", 1)])]))[0]["provisional"])
        self.assertFalse(selector.select(model([group([metric("A", 1)])], role="executive_summary"))[0]["provisional"])

    def test_cifra_en_disputa_no_admite_tabla(self):
        disputed = metric("A", 1, declared="1", computed="2", calculation_status="MISMATCH", value_status="unconfirmed")
        with self.assertRaises(selector.SelectionError):
            selector.select(model([group([disputed])]), selector.parse_overrides({"components": {"S.group": "table"}}))

    def test_desde_cinco_cifras_se_usa_banda_compacta(self):
        self.assertEqual(selector.select(model([group([metric(f"D{i}", i + 1) for i in range(5)])]))[0]["component"], "band")
        self.assertEqual(selector.select(model([group([metric(f"D{i}", i + 1) for i in range(4)])]))[0]["component"], "card")

    def test_una_cifra_declarada_distinta_impide_pasar_el_grupo_a_tabla(self):
        members = [metric(f"D{i}", i + 1) for i in range(20)]
        members[3]["declared"] = "999"
        self.assertNotEqual(selector.select(model([group(members)]))[0]["component"], "table")

    def test_integridad_detecta_un_bloque_perdido(self):
        finding = {"id": "S.f", "type": "finding", "content": {"text": "Hallazgo ficticio."}}
        sem = model([group([metric("A", 1)]), finding])
        out = copy.deepcopy(sem)
        del out["sections"][0]["blocks"][1]
        self.assertEqual([(f["code"], f["where"]) for f in integrity.selection(sem, out)], [("INT-SELECTION", "S.f")])

    def test_selecciones_invalidas(self):
        for bad in ([], {"otra": 1}, {"cover": "rojo"}, {"min_pt": 7}, {"selection_version": "9"}, {"cards": "A"}):
            with self.subTest(bad=bad), self.assertRaises(selector.SelectionError):
                selector.parse_overrides(bad)
        sem = model([group([metric("A", 1)])])
        for bad in ({"cards": ["NO"]}, {"components": {"NO": "table"}}, {"components": {"S.group": "chart"}}):
            with self.subTest(bad=bad), self.assertRaises(selector.SelectionError):
                selector.select(sem, selector.parse_overrides(bad))

    def test_integridad_detecta_una_cifra_perdida_o_alterada(self):
        sem = model([group([metric(f"D{i}", i + 1) for i in range(20)])])
        out = selector.apply(sem, selector.select(sem))
        lost = copy.deepcopy(out)
        del lost["sections"][0]["blocks"][0]["content"]["rows"][5]
        changed = copy.deepcopy(out)
        changed["sections"][0]["blocks"][0]["content"]["rows"][5]["value"] = "999"
        for bad in (lost, changed):
            self.assertEqual([f["code"] for f in integrity.selection(sem, bad)], ["INT-SELECTION"])


class NumericPolicyTests(unittest.TestCase):
    def shown(self, values, unit="%", text="", variation=False):
        """Cifras tal como se muestran tras fijar la precisión común (modo lector)."""
        members = [metric(f"V{i}", v, unit) for i, v in enumerate(values)]
        blocks = [group(members)] + ([{"id": "S.f", "type": "finding", "content": {"text": text}}] if text else [])
        presentation = number_policy.Presentation()
        sem = selector.apply_precision(model(blocks), presentation)
        n = presentation.decimals_for([(str(v), unit, None) for v in values])
        return [number_policy.present_number(str(v), n, variation=variation) for v in values], sem

    def test_1_texto_y_figura_coinciden(self):
        out, _ = self.shown(["99.95"], text="Disponibles el 99,95 % del período.")
        self.assertEqual(out, ["99,95"])

    def test_1b_la_figura_conserva_los_decimales_que_escribe_el_texto(self):
        out, _ = self.shown(["12.35"], text="La participación fue de 12,35 % en el período.")
        self.assertEqual(out, ["12,35"])

    def test_2_no_se_confunde_con_el_cien_por_ciento(self):
        out, _ = self.shown(["99.95", "100"])
        self.assertNotEqual(out[0], out[1])

    def test_3_dos_cifras_cercanas_se_distinguen(self):
        out, _ = self.shown(["99.92", "99.95"])
        self.assertEqual(out, ["99,92", "99,95"])

    def test_4_variacion_pequena_no_se_anula(self):
        out, _ = self.shown(["0.03"], unit="pp", variation=True)
        self.assertEqual(out, ["+0,03"])

    def test_5_declarado_y_recalculado_con_diferencia_declarado_menos_recalculado(self):
        n = number_policy.note_decimals("-9.90", "-9.89", 1)
        self.assertEqual(n, 2)
        self.assertEqual(format(number_policy.difference("-9.90", "-9.89"), "f"), "-0.01")

    def test_6_cerca_de_cero_conserva_el_signo(self):
        out, _ = self.shown(["0.04", "-0.04"], unit="pp", variation=True)
        self.assertNotEqual(out[0], out[1])
        self.assertNotIn("0,0", [o.strip("+-−()") for o in out])

    def test_7_si_siguen_iguales_se_avisa_con_los_valores_de_origen(self):
        _, sem = self.shown(["12.345641", "12.345642"], unit="MUSD")
        codes = [l["code"] for b in sem["sections"][0]["blocks"] for l in b.get("limitations", [])]
        shown, _ = self.shown(["12.345641", "12.345642"], unit="MUSD")
        self.assertTrue(shown[0] != shown[1] or "LMT-PRECISION-INSUFFICIENT" in codes)

    def test_los_valores_del_modelo_no_cambian(self):
        _, sem = self.shown(["99.92", "99.95"])
        self.assertEqual([m["value"] for m in sem["sections"][0]["blocks"][0]["content"]["members"]], ["99.92", "99.95"])

    def test_sin_activar_la_proteccion_nada_cambia(self):
        presentation = number_policy.Presentation()
        self.assertFalse(presentation.protect)
        self.assertEqual(presentation.floors, {})


class CoherenceTests(unittest.TestCase):
    def codes(self, blocks, role="analysis", **report):
        return [f["code"] for f in coherence.check(model(blocks, role, **report))["findings"]]

    def finding(self, text, ident="S.f"):
        return {"id": ident, "type": "finding", "content": {"text": text}}

    def test_palabras_genericas_no_disimulan_un_proposito_ajeno(self):
        """Control negativo: propósito bancario en un informe de operaciones TI que solo comparte «calidad» y «ficticio»."""
        codes = self.codes([self.finding("La calidad de las copias de respaldo y la cartera de proyectos de los servidores."),
                            self.finding("Disponibilidad de servidores, incidentes críticos y avance de la migración.")],
                           purpose="Evaluar rentabilidad, calidad de cartera y solvencia de un banco ficticio.",
                           title="Operaciones de servidores")
        self.assertIn("COH-PURPOSE-UNRELATED", codes)

    def test_proposito_heredado_de_otra_materia(self):
        blocks = [self.finding("Las bases de datos estuvieron disponibles.")]
        self.assertIn("COH-PURPOSE-UNRELATED", self.codes(blocks, purpose="Evaluar cartera, solvencia y capital bancario."))
        self.assertNotIn("COH-PURPOSE-UNRELATED", self.codes(blocks))

    def test_anio_fuera_del_periodo_salvo_que_se_mire_adelante(self):
        self.assertIn("COH-PERIOD-MISMATCH", self.codes([self.finding("En 2030 las bases cayeron.")]))
        forward = {"id": "S.r", "type": "recommendation", "content": {"text": "Revisar las bases en 2027."}}
        self.assertNotIn("COH-PERIOD-MISMATCH", self.codes([forward]))

    def test_cifra_del_texto_sin_dato(self):
        blocks = [group([metric("A", "12.5", "%")]), self.finding("Las bases llegaron al 45,0 %.")]
        self.assertIn("COH-FIGURE-WITHOUT-DATA", self.codes(blocks))

    def test_no_modifica_el_modelo(self):
        sem = model([self.finding("En 2030 las bases cayeron.")])
        before = copy.deepcopy(sem)
        coherence.check(sem)
        self.assertEqual(sem, before)


class EndToEndTests(unittest.TestCase):
    data = (ROOT / "tests" / "p2_resumen_lleno.json").read_bytes()

    def test_adaptativo_conserva_el_modelo(self):
        art = report_build.build(self.data, None, None, None, None, "candidate-c-adaptive")
        self.assertEqual(art["differences"], [])
        self.assertEqual(art["selection"]["version"], "0.1")
        base = report_build.build(self.data, None, None, None, None, "candidate-c")
        self.assertEqual(art["semantic_sha256"], base["semantic_sha256"])
        self.assertIsNone(base["selection"])

    def test_dos_construcciones_son_identicas(self):
        a, b = (report_build.build(self.data, None, None, None, None, "candidate-c-adaptive") for _ in range(2))
        self.assertEqual(a["html"], b["html"])

    def test_seleccion_solo_con_el_estilo_adaptativo(self):
        with self.assertRaises(report_build._Exit) as ctx:
            report_build.build(self.data, None, None, None, None, "classic", selection_bytes=b"{}")
        self.assertEqual(ctx.exception.code, 3)
        with self.assertRaises(report_build._Exit) as ctx:
            report_build.build(self.data, None, None, None, None, "candidate-c-adaptive", selection_bytes=b"{mal")
        self.assertEqual(ctx.exception.code, 2)

    def test_tabla_alta_con_etiquetas_largas_sigue_siendo_maquetable(self):
        """Regresión: un gráfico de 60 puntos con etiquetas largas pasa a tabla; su último tramo debe caber en una página."""
        doc = json.loads(self.data)
        data = [{"id": f"F-{i:03d}", "value": 100 + i, "unit": "MUSD", "period": "2026", "kind": "measured", "source_id": "S-01",
                 "label": f"Fila ficticia {i}" + " con una descripción extensa del concepto medido" * 7} for i in range(1, 61)]
        doc["data"], doc["derivations"] = data, []
        doc["claims"] = [{"id": "C-01", "text": "Afirmación ficticia de apertura.", "type": "fact", "data_refs": ["F-001"],
                          "reference_ids": ["R-01"]}]
        doc["suggested_sections"] = [{"id": "SEC-01", "role": "executive_summary", "title": "Resumen", "claim_ids": ["C-01"]},
                                     {"id": "SEC-02", "role": "findings", "title": "Detalle", "data_ids": [d["id"] for d in data]}]
        directives = json.dumps({"directives_version": "0.1", "synthesis_level": "balanced", "density": "high"}).encode()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.json"
            path.write_bytes(directives)
            for style in ("candidate-c", "candidate-c-adaptive"):
                with self.subTest(style=style):
                    art = report_build.build(json.dumps(doc).encode(), directives, str(path), b'{"mode": "audit"}', None, style)
                    self.assertEqual(art["differences"], [])

    def test_una_comparacion_sin_etiqueta_disponible_no_escribe_none(self):
        """El libro de evidencia recorta identificadores largos y la composición pierde la etiqueta de cada lado."""
        doc = json.loads(self.data)
        ids = [f"SEGMENTO-OPERATIVO-REGION-01-LINEA-DE-NEGOCIO-02-{y}" for y in (2025, 2026)]
        doc["data"] = [{"id": i, "label": f"Margen {y}", "value": v, "unit": "%", "period": str(y), "kind": "measured",
                        "source_id": "S-01"} for i, y, v in zip(ids, (2025, 2026), (8.7, 8.1))]
        doc["derivations"] = [{"id": "V-01", "op": "delta_pp", "inputs": ids}]
        doc["claims"] = [{"id": "C-01", "text": "Afirmación ficticia.", "type": "fact", "data_refs": ids, "reference_ids": ["R-01"],
                          "derivation_ids": ["V-01"]}]
        doc["suggested_sections"] = [{"id": "SEC-01", "role": "findings", "title": "Detalle", "claim_ids": ["C-01"], "data_ids": ids}]
        art = report_build.build(json.dumps(doc).encode(), None, None, None, None, "candidate-c-adaptive")
        self.assertIn("8,7", art["html"])
        self.assertNotIn("None (", art["html"])
        self.assertNotIn(">None<", art["html"])

    def test_portada_oscura_usa_el_color_corporativo(self):
        art = report_build.build(self.data, None, None, None, None, "candidate-c-adaptive",
                                 selection_bytes=json.dumps({"cover": "dark"}).encode())
        self.assertNotIn(".cv-dark .cover{background:{{", art["html"])
        rule = art["html"].split(".ed-ad.cv-dark .cover{background:")[1].split(";")[0]
        band = art["html"].split(".ed-c .cv-band{")[1].split("background:")[1].split(";")[0]
        self.assertEqual(rule, band)

    def test_variantes_de_portada_y_cuerpo_minimo(self):
        art = report_build.build(self.data, None, None, None, None, "candidate-c-adaptive",
                                 selection_bytes=json.dumps({"cover": "dark", "min_pt": 8}).encode())
        self.assertIn(" cv-dark pt8", art["html"])
        self.assertEqual(art["differences"], [])


if __name__ == "__main__":
    unittest.main()
