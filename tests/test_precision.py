"""Precisión contextual experimental (CER-MACRO-02, R2): opt-in; la política estándar no cambia."""

import json
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import number_policy as np  # noqa: E402
import report_build  # noqa: E402

STD = np.default_presentation()
CTX = np.parse_presentation({"precision": "contextual"})


def shown(presentation, *values, unit="%"):
    n = presentation.decimals_for([(v, unit, None) for v in values])
    return [np.present_number(v, n) for v in values]


class PrecisionContextual(unittest.TestCase):
    def test_la_politica_estandar_no_cambia(self):
        self.assertEqual(shown(STD, "99.95"), ["100,0"])
        self.assertEqual(shown(STD, "3.12", "3.14", "3.11"), ["3,1", "3,1", "3,1"])
        self.assertEqual(np.default_presentation().precision, "standard")

    def test_cerca_de_limites(self):
        self.assertEqual(shown(CTX, "99.95"), ["99,95"])
        self.assertEqual(shown(CTX, "99.996"), ["99,996"])
        self.assertEqual(shown(CTX, "100.04"), ["100,04"])
        self.assertEqual(shown(CTX, "100"), ["100,0"])
        self.assertEqual(shown(CTX, "0.03"), ["0,03"])
        self.assertEqual(shown(CTX, "-0.04"), ["(0,04)"])
        self.assertEqual(shown(CTX, "0"), ["0,0"])

    def test_series_indistinguibles_y_variaciones_pequenas(self):
        self.assertEqual(shown(CTX, "99.81", "99.87", "99.9", "99.92", "99.95"), ["99,81", "99,87", "99,90", "99,92", "99,95"])
        self.assertEqual(shown(CTX, "3.12", "3.14", "3.11"), ["3,12", "3,14", "3,11"])
        self.assertEqual(shown(CTX, "-12.51", "-12.54", unit="MUSD"), ["(12,51)", "(12,54)"])
        self.assertEqual(shown(CTX, "0.030000000000", unit="pp"), ["0,03"])
        self.assertEqual(shown(CTX, "0.4", unit="pb"), ["0,4"])

    def test_no_inventa_precision_ni_anade_ruido_inutil(self):
        self.assertEqual(shown(CTX, "8.616504854369"), ["8,6"])
        self.assertEqual(shown(CTX, "3.1", "3.1"), ["3,1", "3,1"])
        # valores extremos: añadir decimales no resolvería la cifra diminuta, así que se conserva «<0,1»
        self.assertEqual(shown(CTX, "1250000000", "0.000123", unit="MUSD"), ["1.250.000.000,0", "<0,1"])
        self.assertLessEqual(CTX.decimals_for([("0.00000001", "%", None)]), np.CONTEXT_CAP)

    def test_el_grupo_nunca_muestra_menos_que_una_cifra_sola(self):
        for values in (("99.996", "12"), ("99.95", "50"), ("0.03", "7.5", "7.5"), ("0.0004", "12", "40")):
            group = CTX.decimals_for([(v, "%", None) for v in values])
            for value in values:
                self.assertGreaterEqual(group, CTX.decimals_for([(value, "%", None)]), (values, value))

    def test_la_politica_estandar_anota_las_coincidencias_sin_cambiarlas(self):
        pres = np.default_presentation()
        self.assertEqual(shown(pres, "99.95"), ["100,0"])
        self.assertIn("precision_notes", pres.summary())
        clean = np.default_presentation()
        shown(clean, "12.5", "14.0")
        self.assertNotIn("precision_notes", clean.summary())

    def test_valor_de_precision_desconocido_se_rechaza(self):
        with self.assertRaises(np.PolicyError):
            np.parse_presentation({"precision": "exacta"})

    def test_la_cadena_conserva_los_datos_y_el_modelo(self):
        source = os.path.join(ROOT, "examples", "synthetic-editorial-extended-input-v02.json")
        with open(source, "rb") as fh:
            data = fh.read()
        pres = json.dumps({"precision": "contextual"}).encode()
        for style in ("classic", "candidate-c"):
            plain = report_build.build(data, None, None, None, None, style)
            contextual = report_build.build(data, None, None, pres, None, style)
            self.assertEqual(contextual["differences"], [], style)
            self.assertEqual(plain["semantic_sha256"], contextual["semantic_sha256"], "el modelo no cambia")

class AvisosDeFiguras(unittest.TestCase):
    def advise(self, points, kind="bar", total=None):
        block = {"id": "B", "type": "chart_spec", "content": {"suggested_type": kind, "points": points, "total": total}}
        return {a["code"] for a in report_build.chart_advisories({"sections": [{"blocks": [block]}]}, {})}

    def test_indicadores_distintos_y_escalas_dispares(self):
        mixed = [{"label": "Cobertura 2026", "period": "2026", "value": "112"}, {"label": "Morosidad 2026", "period": "2026", "value": "3.6"}]
        self.assertEqual(self.advise(mixed), {"CHT-CONFIRM-COMPARABLE"})
        extreme = [{"label": "Norte", "value": "13100000"}, {"label": "Sur", "value": "-12.5"}]
        self.assertEqual(self.advise(extreme), {"CHT-SCALE-DISPARITY"})

    def test_categorias_de_un_mismo_indicador_no_generan_aviso(self):
        plants = [{"label": "Planta Centro", "period": "2026", "value": "611"}, {"label": "Planta Norte", "period": "2026", "value": "482"}]
        self.assertEqual(self.advise(plants), set())
        self.assertEqual(self.advise([{"label": "Total", "value": "10"}, {"label": "Norte", "value": "4"}]), {"CHT-TOTAL-UNLINKED"})


if __name__ == "__main__":
    unittest.main()
