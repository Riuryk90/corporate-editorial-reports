"""Robustez de maquetación del candidato C (CER-MACRO-02, R3): figuras y grupos de tarjetas que no caben en una página."""

import copy
import json
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import editorial  # noqa: E402
import report_build  # noqa: E402

with open(os.path.join(ROOT, "tests", "p2_resumen_lleno.json"), encoding="utf-8") as fh:
    BASE = json.load(fh)


def table_input(n, long=""):
    doc = copy.deepcopy(BASE)
    doc["data"] = [{"id": f"F-{i:03d}", "label": f"Fila ficticia {i}{long}", "value": 100 + i, "unit": "MUSD", "period": "2026",
                    "kind": "measured", "source_id": "S-01"} for i in range(1, n + 1)]
    doc["derivations"] = []
    doc["claims"] = [{"id": "C-01", "text": "Afirmación ficticia.", "type": "fact", "data_refs": ["F-001"], "reference_ids": ["R-01"]}]
    doc["suggested_sections"] = [{"id": "SEC-01", "role": "executive_summary", "title": "Resumen ficticio", "claim_ids": ["C-01"]},
                                 {"id": "SEC-02", "role": "findings", "title": "Serie ficticia", "data_ids": [d["id"] for d in doc["data"]]}]
    return json.dumps(doc, ensure_ascii=False).encode("utf-8")


def blocks(art, key):
    return [b for s in art[key]["sections"] for b in s["blocks"]]


class Maquetacion(unittest.TestCase):
    def test_figuras_y_tarjetas_grandes_se_maquetan_sin_perder_datos(self):
        for n in (24, 60):
            art = report_build.build(table_input(n), None, None, None, None, "candidate-c")
            self.assertEqual(art["differences"], [], n)
            laid = blocks(art, "layout_semantic")
            self.assertEqual(sum(len(b["content"]["members"]) for b in laid if b["type"] == "metric_group"), n)
            tables = [b for b in laid if b["type"] == "table" and b["id"].startswith("SEC-02.chart_spec")]
            self.assertEqual([len(t["content"]["rows"]) for t in tables], [n])
            self.assertIn("LMT-FIGURE-AS-TABLE", [x["code"] for x in tables[0]["limitations"]])
            # el modelo semántico (FUNC-04) no cambia: la conversión es solo de maquetación
            self.assertEqual([b["type"] for b in blocks(art, "semantic") if b["id"].startswith("SEC-02.chart_spec")], ["chart_spec"])

    def test_dentro_de_los_limites_no_se_toca_nada(self):
        art = report_build.build(table_input(8), None, None, None, None, "candidate-c")
        self.assertEqual(art["layout_semantic"], art["semantic"])
        self.assertIs(editorial.adapt_figures(art["semantic"], "candidate-c"), art["semantic"])
        self.assertIs(editorial.adapt_figures(art["semantic"], "candidate-a"), art["semantic"])

    def test_el_motor_clasico_declara_que_no_puede_maquetar(self):
        with self.assertRaises(report_build._Exit) as ctx:
            report_build.build(table_input(60), None, None, None, None, "classic")
        self.assertEqual(ctx.exception.payload["status"], "not_layoutable")
        self.assertIn("candidate-c", ctx.exception.payload.get("suggestion", ""))



class LogotipoEditorial(unittest.TestCase):
    def test_el_logotipo_para_fondo_oscuro_no_va_sobre_zona_clara(self):
        import types

        import layout_html as lh
        identity = types.SimpleNamespace(treatment="expressive", logo={"alt": "x", "data_uri": "data:claro"},
                                         logo_dark={"data_uri": "data:oscuro"})
        previous = lh._ED
        try:
            lh._ED = {"key": "candidate-c"}
            self.assertIn("data:claro", lh._logo_img(identity))
            lh._ED = None  # motor clásico: hay banda de marca y la variante oscura es la correcta
            self.assertIn("data:oscuro", lh._logo_img(identity))
        finally:
            lh._ED = previous


class AvisosEnProsa(unittest.TestCase):
    def test_una_variacion_negativa_no_lleva_doble_parentesis(self):
        doc = copy.deepcopy(BASE)
        doc["data"] = [{"id": f"M-{y}", "label": f"Merma 20{y}", "value": v, "unit": "%", "period": f"20{y}", "kind": "measured",
                        "source_id": "S-01"} for y, v in ((25, 2.1), (26, 1.7))]
        doc["derivations"] = [{"id": "V-M", "op": "delta_pp", "inputs": ["M-25", "M-26"], "declared_result": -0.6}]
        doc["claims"] = [{"id": "C-01", "text": "La merma bajó (dato ficticio).", "type": "fact", "data_refs": ["M-25", "M-26"],
                          "derivation_ids": ["V-M"], "reference_ids": ["R-01"]}]
        doc["suggested_sections"] = [{"id": "SEC-01", "role": "findings", "title": "Merma", "claim_ids": ["C-01"]}]
        for style in ("classic", "candidate-c"):
            html = report_build.build(json.dumps(doc).encode(), None, None, None, None, style)["html"]
            self.assertNotIn("((0,", html, style)
            self.assertIn("\u22120,6", html, style)


if __name__ == "__main__":
    unittest.main()
