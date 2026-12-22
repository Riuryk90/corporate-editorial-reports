# -*- coding: utf-8 -*-
"""Pruebas de tools/number_policy.py (FUNC-05.6, [PROPUESTO], preliminar). Solo biblioteca estándar; datos ficticios.

Ejecución: python -I -B -X utf8 -m unittest discover -s tests -p "test_number_policy.py" -v
"""
from __future__ import annotations

import ast
import os
import sys
import unittest
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
sys.dont_write_bytecode = True
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import number_format as nf  # noqa: E402
import number_policy as np_  # noqa: E402

M = "\u2212"


class Families(unittest.TestCase):
    def test_family_of_each_unit_pattern(self):
        cases = {"%": "percent", "pp": "pp", "pb": "pb", "MUSD": "currency_scaled", "USD": "currency_scaled",
                 "USD por envío": "currency_unit", "miles de envíos": "scaled_quantity", "miles de m²": "scaled_quantity",
                 "incidentes": "count", "envíos": "count", "puntos (0-10)": "ratio", "días": "duration"}
        for unit, family in cases.items():
            self.assertEqual(np_.family_of(unit), family, unit)

    def test_unknown_or_empty_units_have_no_rule(self):
        for unit in ("zorks", "", "   ", None, 5):
            self.assertIsNone(np_.family_of(unit), repr(unit))

    def test_an_unknown_unit_falls_back_to_the_input_decimals_and_is_reported(self):
        pres = np_.default_presentation()
        self.assertEqual(pres.decimals_for([("12.345", "zorks", None)]), 3)
        self.assertEqual(pres.summary()["units_without_rule"], ["zorks"])

    def test_overrides_precedence_metric_then_unit_then_family(self):
        pres = np_.parse_presentation({"decimals": {"by_unit": {"%": 2}, "by_metric": {"V-01": 3}},
                                       "unit_families": {"zorks": "count"}})
        self.assertEqual(pres.rule("%", "V-01"), 3)
        self.assertEqual(pres.rule("%", "V-99"), 2)
        self.assertEqual(pres.rule("pp"), 1)
        self.assertEqual(pres.rule("zorks"), 0)


class Formatting(unittest.TestCase):
    def test_round_half_up_and_thousands(self):
        self.assertEqual(np_.present_number("2.25", 1), "2,3")
        self.assertEqual(np_.present_number("1234567.891", 1), "1.234.567,9")
        self.assertEqual(np_.present_number("0.5", 0), "1")

    def test_exact_decimal_arithmetic_never_float(self):
        self.assertEqual(np_.present_number("12345678901234567890.123", 2), "12.345.678.901.234.567.890,12")

    def test_levels_negative_in_parentheses_variations_signed(self):
        self.assertEqual(np_.present_number("-2.5", 1), "(2,5)")
        self.assertEqual(np_.present_number("-2.5", 1, variation=True), f"{M}2,5")
        self.assertEqual(np_.present_number("9.5", 1, variation=True), "+9,5")
        self.assertEqual(np_.present_number("9.5", 1), "9,5")
        self.assertEqual(np_.present_number("0", 1, variation=True), "0,0")  # el cero no lleva signo

    def test_near_zero_keeps_an_unambiguous_sign(self):  # NUM-07 B + condición 2 del propietario
        self.assertEqual(np_.present_number("0.04", 1, variation=True), "+<0,1")
        self.assertEqual(np_.present_number("-0.04", 1, variation=True), f"{M}<0,1")
        self.assertEqual(np_.present_number("-0.04", 1), "(<0,1)")
        self.assertEqual(np_.present_number("0.04", 1), "<0,1")
        self.assertEqual(np_.present_number("-0.4", 0, variation=True), f"{M}<1")
        for text in (np_.present_number("-0.04", 1, variation=True), np_.present_number("-0.04", 1)):
            self.assertNotEqual(text, np_.present_number("0.04", 1))  # un negativo nunca se lee como positivo

    def test_invalid_input_is_rejected(self):
        for value in ("abc", "", None, "1e3x"):
            with self.assertRaises(nf.NumberFormatError):
                np_.present_number(value, 1)
        for dec in (-1, True, 1.5, "1"):
            with self.assertRaises(nf.NumberFormatError):
                np_.present_number("1", dec)

    def test_units_stay_whole(self):
        self.assertEqual(np_.present_quantity("9.5", "%", 1, variation=True), "+9,5\u202f%")
        self.assertEqual(np_.present_quantity("92", "MUSD", 1), "92,0\u202fMUSD")
        long = np_.present_quantity("1200", "miles de envíos", 0)
        self.assertEqual(long, "1.200 miles\u00a0de\u00a0envíos")
        ratio = np_.present_quantity("-0.3", "puntos (0-10)", 1, variation=True)
        self.assertEqual(ratio, f"{M}0,3 puntos\u00a0(0\u201110)")
        self.assertNotIn("-", ratio.replace(M, ""))  # el guion de la unidad no permite cortar «(0-10)»
        with self.assertRaises(nf.NumberFormatError):
            np_.join_unit("1", "")

    def test_a_series_shares_its_decimals(self):  # NUM-04
        pres = np_.default_presentation()
        self.assertEqual(pres.decimals_for([("91.2", "%", None), ("92", "%", None), ("93.55", "%", None)]), 1)
        shown = [np_.present_number(v, 1) for v in ("91.2", "92", "93.55")]
        self.assertEqual({len(s.partition(",")[2]) for s in shown}, {1})

    def test_stored_values_are_not_rounded(self):
        pres = np_.default_presentation()
        value = "9.52380952381"
        pres.decimals_for([(value, "%", None)])
        self.assertEqual(value, "9.52380952381")  # la política solo formatea; no devuelve ni escribe valores


class Discrepancy(unittest.TestCase):
    def test_difference_is_declared_minus_recalculated(self):  # D3 de VIS-QA-01 Paquete A
        self.assertEqual(np_.difference("1.2", "0.8"), Decimal("0.4"))
        self.assertEqual(np_.difference("0.8", "1.2"), Decimal("-0.4"))

    def test_note_decimals_never_hide_the_difference(self):
        self.assertEqual(np_.note_decimals("9.5", "9.52380952381", 1), 2)
        self.assertEqual(np_.note_decimals("1.2", "0.8", 1), 1)
        self.assertEqual(np_.note_decimals("92", "92", 1), 1)
        a, b = np_.present_number("9.5", 2), np_.present_number("9.52380952381", 2)
        self.assertNotEqual(a, b)

    def test_note_decimals_has_a_ceiling(self):
        self.assertLessEqual(np_.note_decimals("1", "1.00000000000001", 1), 10)
        self.assertEqual(np_.note_decimals("x", "1", 2), 2)


class PresentationFile(unittest.TestCase):
    def test_defaults(self):
        pres = np_.parse_presentation({})
        self.assertEqual(pres.mode, "reader")
        self.assertIsNone(pres.issue_date)
        self.assertIsNone(pres.version)
        self.assertEqual(pres.warnings, [])

    def test_dates_and_version_are_only_what_the_file_says(self):
        pres = np_.parse_presentation({"issue_date": "21 de diciembre de 2026", "version": "Borrador 0.1"})
        self.assertEqual((pres.issue_date, pres.version), ("21 de diciembre de 2026", "Borrador 0.1"))

    def test_unknown_keys_warn_and_are_ignored(self):
        pres = np_.parse_presentation({"mode": "audit", "colors": {"x": 1}, "decimals": {"by_unit": {}, "extra": 1}})
        self.assertEqual(len(pres.warnings), 2)
        self.assertEqual(pres.mode, "audit")

    def test_invalid_files_are_rejected(self):
        bad = [[], "x", {"mode": "otro"}, {"decimals": []}, {"decimals": {"by_unit": {"%": True}}},
               {"decimals": {"by_unit": {"%": 9}}}, {"decimals": {"by_unit": {"%": -1}}}, {"decimals": {"by_metric": []}},
               {"unit_families": {"zorks": "inventada"}}, {"issue_date": ""}, {"version": "a\nb"}, {"footer_text": "x" * 500},
               {"issue_date": 20261221}, {"issue_date_iso": "21/12/2026"}, {"issue_date_iso": "2026-13-40"}, {"issue_date_iso": 20261221}]
        for obj in bad:
            with self.assertRaises(np_.PolicyError, msg=repr(obj)):
                np_.parse_presentation(obj)


class ChronologyDate(unittest.TestCase):
    def test_the_iso_date_is_separate_from_the_displayed_text_and_preferred_for_the_check(self):
        pres = np_.parse_presentation({"issue_date": "21 de diciembre de 2026", "issue_date_iso": "2026-12-21"})
        self.assertEqual((pres.issue_date, pres.issue_date_iso, pres.chronology_date()), ("21 de diciembre de 2026", "2026-12-21", "2026-12-21"))
        self.assertEqual(np_.parse_presentation({"issue_date": "2026-12-21"}).chronology_date(), "2026-12-21")
        self.assertIsNone(np_.parse_presentation({}).chronology_date())


class Isolation(unittest.TestCase):
    def test_only_the_standard_library_and_number_format(self):
        with open(os.path.join(TOOLS, "number_policy.py"), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        stdlib = set(sys.stdlib_module_names)
        for node in ast.walk(tree):
            names = [a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import) else \
                [node.module.split(".")[0]] if isinstance(node, ast.ImportFrom) and node.module else []
            for name in names:
                self.assertTrue(name in stdlib or name == "number_format", name)
            if isinstance(node, ast.Name):
                self.assertNotEqual(node.id, "float")  # nunca aritmética de coma flotante
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("open", "eval", "exec"):
                self.fail("number_policy no debe abrir archivos ni evaluar código")


if __name__ == "__main__":
    unittest.main()
