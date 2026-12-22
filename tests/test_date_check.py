# -*- coding: utf-8 -*-
"""Pruebas de tools/date_check.py (D-01): cronología de las fuentes frente a la fecha de emisión explícita.
Solo biblioteca estándar; documentos sintéticos y ficticios."""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(ROOT, "tools")
sys.dont_write_bytecode = True
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import date_check as dc  # noqa: E402

EXT_V01 = os.path.join(ROOT, "examples", "synthetic-editorial-extended-input.json")
EXT_V02 = os.path.join(ROOT, "examples", "synthetic-editorial-extended-input-v02.json")
DIRECTIVES = os.path.join(ROOT, "examples", "synthetic-editorial-extended-directives.json")
CLI = os.path.join(TOOLS, "report_build.py")


def load(path):
    with open(path, "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))


def doc(**sources):
    return {"report": {"id": "r", "period": {"start": "2026-01-01", "end": "2026-06-30"}},
            "sources": [dict(id=k, locator="x", **v) for k, v in sources.items()]}


def codes(res):
    return [f["code"] for f in res["findings"]]


class Rules(unittest.TestCase):
    def test_without_an_explicit_issue_date_nothing_is_checked(self):
        self.assertEqual(dc.check_dates(load(EXT_V01), None)["status"], "N/A")
        self.assertEqual(dc.check_dates(load(EXT_V01), "no-es-fecha")["status"], "N/A")
        self.assertEqual(dc.check_dates(load(EXT_V01), None)["findings"], [])

    def test_the_v01_example_has_ambiguous_dates_after_the_demo_issue_date(self):
        res = dc.check_dates(load(EXT_V01), "2026-12-21")
        self.assertEqual(res["status"], "WARNINGS")
        self.assertEqual([f["element_id"] for f in res["findings"] if f["code"] == "DAT-DATE-AMBIGUOUS"], ["S-01", "S-02"])
        msg = res["findings"][0]["message"]
        self.assertIn("2027-02-01", msg)
        self.assertIn("no se declara su significado", msg)

    def test_the_corrected_v02_example_declares_publication_dates_before_the_issue_date(self):
        res = dc.check_dates(load(EXT_V02), "2026-12-21")
        self.assertEqual([f["severity"] for f in res["findings"] if f["severity"] == "WARNING"], [])
        self.assertEqual(codes(res), ["DAT-PERIOD-AFTER-ISSUE"])  # el período termina el 2026-12-31: solo informativo

    def test_a_publication_after_the_issue_is_an_inconsistency_not_an_ambiguity(self):
        res = dc.check_dates(doc(A=dict(date="2027-01-01", date_kind="publication")), "2026-12-21")
        self.assertEqual(codes(res), ["DAT-PUBLICATION-AFTER-ISSUE"])

    def test_a_projection_after_the_issue_is_expected_and_a_coverage_is_informative(self):
        res = dc.check_dates(doc(A=dict(date="2027-01-01", date_kind="projection"),
                                 B=dict(date="2027-01-01", date_kind="coverage_end")), "2026-12-21")
        self.assertEqual([(f["element_id"], f["code"]) for f in res["findings"] if f["element_id"] in "AB"],
                         [("B", "DAT-COVERAGE-AFTER-ISSUE")])

    def test_an_undeclared_or_other_meaning_is_ambiguous(self):
        res = dc.check_dates(doc(A=dict(date="2027-01-01"), B=dict(date="2027-01-01", date_kind="other")), "2026-12-21")
        self.assertEqual(codes(res).count("DAT-DATE-AMBIGUOUS"), 2)

    def test_an_access_date_after_the_issue_is_reported_whatever_the_date_kind(self):
        res = dc.check_dates(doc(A=dict(date="2020-01-01", date_kind="publication", retrieved_at="2027-02-01")), "2026-12-21")
        self.assertIn("DAT-ACCESS-AFTER-ISSUE", codes(res))

    def test_dates_on_or_before_the_issue_date_pass(self):
        d = doc(A=dict(date="2026-12-21", date_kind="publication", retrieved_at="2026-12-21"))
        d["report"]["period"]["end"] = "2026-12-21"
        res = dc.check_dates(d, "2026-12-21")
        self.assertEqual((res["status"], res["findings"]), ("PASS", []))

    def test_source_dates_are_never_modified_and_the_check_is_deterministic(self):
        d = load(EXT_V01)
        before = copy.deepcopy(d)
        a, b = dc.check_dates(d, "2026-12-21"), dc.check_dates(d, "2026-12-21")
        self.assertEqual(d, before)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_malformed_values_do_not_crash(self):
        for bad in (None, [], "x", {"sources": "no"}, {"sources": [None, 3, {"id": 4, "date": "2030-01-01"}]},
                    {"sources": [{"id": "S", "date": "2030-13-45"}]}, {"report": []}):
            self.assertIn(dc.check_dates(bad, "2026-12-21")["status"], ("N/A", "PASS", "INFO", "WARNINGS"))

    def test_the_module_uses_only_the_standard_library(self):
        with open(os.path.join(TOOLS, "date_check.py"), encoding="utf-8") as fh:
            imports = [l.split()[1].split(".")[0] for l in fh.read().splitlines() if l.startswith(("import ", "from ")) and "__future__" not in l]
        self.assertTrue(set(imports) <= set(sys.stdlib_module_names), imports)


class Build(unittest.TestCase):
    def run_build(self, input_path, presentation=None):
        tmp = tempfile.mkdtemp()
        out = os.path.join(tmp, "out")
        args = [sys.executable, "-I", "-B", "-X", "utf8", CLI, input_path, "--directives", DIRECTIVES, "--out", out]
        if presentation is not None:
            pres = os.path.join(tmp, "p.json")
            with open(pres, "w", encoding="utf-8") as fh:
                json.dump(presentation, fh)
            args += ["--presentation", pres]
        proc = subprocess.run(args, capture_output=True, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout.decode("utf-8"))

    def test_the_build_report_carries_the_date_check_and_flags_it_for_strict_runs(self):
        rep = self.run_build(EXT_V01, {"presentation_version": "0.1", "issue_date": "21 de diciembre de 2026", "issue_date_iso": "2026-12-21"})
        self.assertEqual(rep["date_checks"]["status"], "WARNINGS")
        self.assertEqual(rep["date_checks"]["issue_date"], "2026-12-21")
        self.assertEqual(sum(1 for f in rep["date_checks"]["findings"] if f["code"] == "DAT-DATE-AMBIGUOUS"), 2)

    def test_a_display_date_without_an_iso_date_cannot_be_checked(self):
        rep = self.run_build(EXT_V01, {"presentation_version": "0.1", "issue_date": "21 de diciembre de 2026"})
        self.assertEqual(rep["date_checks"]["status"], "N/A")

    def test_an_iso_issue_date_alone_is_enough(self):
        rep = self.run_build(EXT_V01, {"presentation_version": "0.1", "issue_date": "2026-12-21"})
        self.assertEqual(rep["date_checks"]["status"], "WARNINGS")

    def test_without_an_issue_date_the_check_is_not_applicable(self):
        rep = self.run_build(EXT_V01)
        self.assertEqual((rep["date_checks"]["status"], rep["date_checks"]["findings"]), ("N/A", []))

    def test_the_v02_example_builds_without_date_warnings(self):
        rep = self.run_build(EXT_V02, {"presentation_version": "0.1", "issue_date": "21 de diciembre de 2026", "issue_date_iso": "2026-12-21"})
        self.assertNotEqual(rep["date_checks"]["status"], "WARNINGS")


if __name__ == "__main__":
    unittest.main()
