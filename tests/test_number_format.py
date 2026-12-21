"""Pruebas de `tools/number_format.py` (FUNC-05.1, [PROPUESTO], preliminar).

Solo biblioteca estándar (`unittest`). Datos sintéticos.
Ejecutar desde la raíz: python -I -B -X utf8 -m unittest discover -s tests -v
"""

import os
import sys
import unittest

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import number_format as nf  # noqa: E402

N = nf.NNBSP

# (valor, cifra esperada) — convención es-CL propuesta: coma decimal, punto de miles
# desde 1.000, negativos entre paréntesis, decimales tal como vienen.
NUMBER_CASES = [
    ("0", "0"), ("7", "7"), ("92", "92"), ("999", "999"), ("1000", "1.000"), ("1290", "1.290"),
    ("12345", "12.345"), ("1234567", "1.234.567"), ("9.5", "9,5"), ("0.5", "0,5"), ("0.05", "0,05"),
    ("8.10", "8,10"), ("92.0", "92,0"), ("1290.5", "1.290,5"), ("9.52380952381", "9,52380952381"),
    ("8.928571428571", "8,928571428571"), ("-0.5", "(0,5)"), ("-0.3", "(0,3)"), ("-12", "(12)"),
    ("-1290", "(1.290)"), ("-1290.25", "(1.290,25)"), ("-0.0", "0,0"), ("-0", "0"), ("0.0", "0,0"),
    ("100", "100"), ("21.5", "21,5"), ("78.5", "78,5"), ("4.5", "4,5"), ("2026", "2.026"),
]

BAD_VALUES = ["", " ", "1e5", "1E3", "1,5", "1 000", "1_000", "abc", "--1", "+1", "01", "00.5", ".5", "5.", "NaN",
              "Infinity", "−0.5", "1.2.3", None, 1.5, True, False, [], {}]


class NumberCases(unittest.TestCase):
    def test_tabla_de_casos(self):
        self.assertGreaterEqual(len(NUMBER_CASES), 29)
        for value, expected in NUMBER_CASES:
            with self.subTest(value=value):
                self.assertEqual(nf.format_number(value), expected)

    def test_negativos_nunca_llevan_signo_menos(self):
        for value in ("-0.5", "-3", "-1290.5"):
            out = nf.format_number(value)
            self.assertTrue(out.startswith("(") and out.endswith(")"), out)
            self.assertNotIn("-", out)
            self.assertNotIn("\u2212", out)

    def test_cero_negativo_no_se_marca_como_negativo(self):
        self.assertEqual(nf.format_number("-0.0"), "0,0")
        self.assertFalse(nf.is_negative("-0.0"))

    def test_positivos_sin_signo_mas(self):
        self.assertNotIn("+", nf.format_number("9.5"))

    def test_decimales_son_los_de_entrada(self):
        for value, decimals in (("92", 0), ("8.10", 2), ("9.52380952381", 11), ("0.5", 1)):
            self.assertEqual(nf.decimals_of(value), decimals)
            out = nf.format_number(value)
            self.assertEqual(len(out.split(",")[1]) if "," in out else 0, decimals)

    def test_opcion_signo_menos_explicita(self):
        self.assertEqual(nf.format_number("-0.5", negative_parens=False), "-0,5")

    def test_entrada_int_se_acepta_float_no(self):
        self.assertEqual(nf.format_number(1290), "1.290")
        with self.assertRaises(nf.NumberFormatError):
            nf.format_number(1290.5)

    def test_valores_invalidos(self):
        for value in BAD_VALUES:
            with self.subTest(value=value):
                with self.assertRaises(nf.NumberFormatError):
                    nf.format_number(value)

    def test_sin_float_en_el_modulo(self):
        with open(os.path.join(TOOLS, "number_format.py"), encoding="utf-8") as fh:
            source = fh.read()
        code = "\n".join(l for l in source.splitlines() if not l.strip().startswith(("#", '"""')))
        self.assertNotIn("float(", code)


class QuantityCases(unittest.TestCase):
    CASES = [
        ("9.5", "%", f"9,5{N}%"), ("-0.5", "pp", f"(0,5){N}pp"), ("-0.3", "puntos (0-10)", f"(0,3){N}puntos (0-10)"),
        ("92", "MUSD", f"92{N}MUSD"), ("1290", "miles de envíos", f"1.290{N}miles de envíos"),
        ("4.6", "USD por envío", f"4,6{N}USD por envío"), ("3", "incidentes", f"3{N}incidentes"),
        ("2.4", "días", f"2,4{N}días"), ("480", "miles de m²", f"480{N}miles de m²"),
        ("0.8", "MUSD", f"0,8{N}MUSD"), ("-2.0", "%", f"(2,0){N}%"),
    ]

    def test_cifra_y_unidad(self):
        for value, unit, expected in self.CASES:
            with self.subTest(value=value, unit=unit):
                self.assertEqual(nf.format_quantity(value, unit), expected)

    def test_la_unidad_es_obligatoria(self):
        for unit in (None, "", "   ", 3):
            with self.subTest(unit=unit):
                with self.assertRaises(nf.NumberFormatError):
                    nf.format_quantity("9.5", unit)

    def test_separador_es_espacio_fino_no_separable(self):
        self.assertEqual(nf.NNBSP, "\u202f")
        self.assertIn("\u202f", nf.format_quantity("9.5", "%"))

    def test_la_unidad_se_recorta_pero_no_se_altera(self):
        self.assertEqual(nf.format_quantity("5", " MUSD "), f"5{N}MUSD")


if __name__ == "__main__":
    unittest.main()
